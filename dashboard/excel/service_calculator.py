import logging
from decimal import Decimal, ROUND_DOWN

from dashboard.models.const import CARE_LEVEL_LIMIT_UNITS, benefit_limit_rate

logger = logging.getLogger(__name__)


class ServiceSheetCalculator:
    def __init__(self, context):
        self.office = context['office']
        self.user = context['user']
        self.plans = context['plans']
        self.add_codes = context.get('add_codes', {})
        self.year = int(context['dis_year'])
        self.month = int(context['dis_month'])
        # self.target_date = date(self.year, self.month, 1)

        cert = self.user.get_certificate(self.year, self.month)
        if not cert:
            raise ValueError("認定情報がありません")

        self.unit_price = float(self.office.unit_price)
        self.benefit_rate = float(cert.benefit_rate)  # 0.9など
        # 給付制限がある場合は一段さげる
        if cert.benefit_limit_flag:
            self.benefit_rate = benefit_limit_rate(self.benefit_rate)

        # 介護度別の支給限度額
        limits = CARE_LEVEL_LIMIT_UNITS
        self.max_payment = limits.get(cert.care_level, 0)
        # 任意の場合は上書き
        if cert.limit_amount_type == '任意' and cert.limit_amount_value:
            self.max_payment = cert.limit_amount_value
        # 生活保護判定
        self.pa_data = self.user.get_public_assistance(self.year, self.month)
        self.is_hogo = self.pa_data is not None

        self.total_act_price_unit = 0
        self.plan_items = []
        self.addon_items = []
        self.schedule_plan_items = []
        self._calculate_base_and_addons()

        logger.debug(
            "Service sheet calculation: year=%s month=%s care_level=%s "
            "limit_type=%s max_payment=%s benefit_limit=%s benefit_rate=%s->%s",
            self.year,
            self.month,
            cert.care_level,
            cert.limit_amount_type,
            self.max_payment,
            cert.benefit_limit_flag,
            float(cert.benefit_rate),
            self.benefit_rate,
        )

    def _calculate_base_and_addons(self):
        actual_days = set()

        for plan in self.plans:
            service_code = (
                f"{self.office.service_type_code}{plan.service_code}"
            )
            unit = int(plan.unit)
            count = int(plan.get_total_count("actual"))
            subtotal = unit * count

            # Sheet1用：予定・実績カレンダーはPlan単位で保持する。
            self.schedule_plan_items.append({
                "plan_id": plan.id,
                "name": plan.service_name,
                "code": service_code,
                "unit": unit,
                "start_time": plan.start_time,
                "end_time": plan.end_time,
                "schedule": plan.schedule_dict,
                "actual": plan.actual_dict,
                "service_type_code": plan.service_type_code,
            })

            # 実利用日数は、加算ループの外で集計する。
            for day, info in plan.actual_dict.items():
                if info.get("main") == "1":
                    actual_days.add(str(day))

            # Sheet2用の基本サービス明細。Plan単位の元データを保持する。
            if count > 0:
                self.plan_items.append({
                    "name": plan.service_name,
                    "code": service_code,
                    "unit": unit,
                    "count": count,
                    "subtotal": subtotal,
                    "service_type_code": plan.service_type_code,
                })

            self.total_act_price_unit += subtotal

            # 加算はこのPlanに紐づく分だけ処理する。
            for value in plan.get_addon_summary.values():
                addon_obj = value.get("addon")

                if not addon_obj:
                    continue
                if addon_obj.type == "rate":  # 率加算は別で計算
                    continue
                if addon_obj.insurance_type == "self_pay":  # 自費は別で集計
                    continue
                if addon_obj.unit is None:
                    raise ValueError(
                        f"加算単位が設定されていません: {addon_obj.service_code}"
                    )

                add_count = len(value.get("days", []))
                add_unit = int(addon_obj.unit)
                add_total = add_unit * add_count

                if add_total == 0:  # 0は載せない。減算のマイナスは残す
                    continue

                self.addon_items.append({
                    "id": addon_obj.id,
                    "plan_id": plan.id,
                    "name": addon_obj.service_name,
                    "code": (
                        f"{self.office.service_type_code}{addon_obj.service_code}"
                    ),
                    "unit": add_unit,
                    "count": add_count,
                    "subtotal": add_total,
                    "service_type_code": addon_obj.service_type_code,
                })
                self.total_act_price_unit += add_total

        self.actual_days = len(actual_days)

    def apply_detail_amounts(self, sheet2_rows, within_units):
        """Sheet2のサービスコード明細ごとに、限度額内の金額を計算する。

        限度額超過分は、Sheet2の明細順（サービス種類・コード順）で
        後続明細から順に利用者負担側へ回す。
        """
        details = [
            item for item in sheet2_rows
            if item.get("row_type") == "detail"
        ]
        negative_units = sum(
            min(0, int(item["subtotal"])) for item in details
        )
        remaining_covered_units = max(
            0, int(within_units) - negative_units
        )

        for item in details:
            line_units = int(item["subtotal"])
            if line_units < 0:
                covered_units = line_units
            else:
                covered_units = min(line_units, remaining_covered_units)
                remaining_covered_units -= covered_units

            cost_total = _yen(covered_units, self.unit_price)
            benefit_amount = _yen(cost_total, self.benefit_rate)
            rate = (100 - self.benefit_rate) or 10
            item.update({
                "cost_total": cost_total,
                "benefit_rate": self.benefit_rate,
                "benefit_amount": benefit_amount,
                "user_share_amount": (cost_total + 5) // rate,
                "over_units": max(0, self.total_act_price_unit - self.max_payment),
            })

        return sheet2_rows

    def get_results(self):
        # 限度額振り分け（処遇改善加算は限度額判定の対象外）
        within_units = min(self.total_act_price_unit, self.max_payment)
        over_units = max(0, self.total_act_price_unit - self.max_payment)

        # デフォルト加算（処遇改善加算）
        def_unit = 0
        _default = self.office.default_service_for(self.year, self.month)
        if _default:
            def_unit = _default.get_unit(within_units)

        # 合算ベースで費用総額・保険給付額を1回で切り捨て（国保連CSV/請求書/月次記録/Sheet2合計行の正）
        covered_units = within_units + def_unit
        total_cost = _yen(covered_units, self.unit_price)
        benefit_amount = _yen(total_cost, self.benefit_rate)

        # 集計行（限度内サービス）行ごと切り捨て、処遇改善行を端数調整として逆算
        service_total_cost = _yen(within_units, self.unit_price)
        def_total_cost = total_cost - service_total_cost
        over_cost = _yen(over_units, self.unit_price)

        service_benefit_amount = _yen(service_total_cost, self.benefit_rate)
        def_benefit_amount = benefit_amount - service_benefit_amount

        raw_user_share = total_cost - benefit_amount

        if self.is_hogo:
            # 生活保護：本来の負担分を「公費」へ、本人は「0円」
            public_amount = raw_user_share
            user_share_amount = 0
        else:
            # 一般：公費は「0円」、本人が「負担分」を払う
            public_amount = 0
            user_share_amount = raw_user_share

        return {
            'actual_count': self.actual_days,                    # 日数
            'within_units': within_units,                        # 限度内単位数
            'over_units': over_units,                            # 限度額を超えた単位数
            'total_cost': total_cost,                            # 合算ベースの費用総額(10割)
            'benefit_amount': benefit_amount,                    # 合算ベースの保険給付額
            'service_total_cost': service_total_cost,            # 集計行：限度内サービス費用
            'service_benefit_amount': service_benefit_amount,    # 集計行：限度内サービス保険給付額
            'public_amount': public_amount,                      # 公費請求
            'user_amount': raw_user_share + over_cost,           # 本人支払(超過分込)
            'user_share_amount': user_share_amount + over_cost,  # React用 本人支払(超過分込)
            'def_unit': def_unit,                                # 改善加算の単位数
            'def_total_cost': def_total_cost,                    # 端数調整後の処遇改善費用
            'def_benefit_amount': def_benefit_amount,            # 端数調整後の処遇改善保険給付額
            'plan_items': self.plan_items,
            'addon_items': self.addon_items,
            'total_units': self.total_act_price_unit + def_unit, # 処遇改善を含む単位数
            'service_units': self.total_act_price_unit,
            'schedule_plan_items': self.schedule_plan_items,
            'max_payment': self.max_payment,                     # 区分限度額
        }


def format_comma(value, default=""):
    """数値をカンマ区切りにする。0やNoneの扱いに対応"""
    try:
        val = int(value)
        if val == 0:
            return "0"
        return f"{val:,}"
    except (ValueError, TypeError):
        return default


def _yen(value, multiplier):
    """金額：1円未満切り捨て（floatを使わない）"""
    return int(
        (Decimal(value) * Decimal(str(multiplier))).quantize(
            Decimal('1'), rounding=ROUND_DOWN
        )
    )