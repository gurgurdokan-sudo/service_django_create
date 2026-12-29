from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError
from datetime import datetime, date
from .const import LEVEL_CHOICES, SERVICE_TYPE_CHOICES, SERVICE_TYPE_CODE

from dashboard.calendar_table import get_month_days
from .master import AddOnService, OfficeAddOnSetting, ServiceMaster
import logging

logger = logging.getLogger(__name__)
def _plan_office(plan):
    try:
        record = plan.monthly_record
    except Exception:
        return None
    return getattr(record, 'office', None) if record else None


def _price_override_for(office, addon_ids):
    if office is None:
        return None
    setting = OfficeAddOnSetting.objects.filter(office=office, addon_id__in=list(addon_ids)).exclude(price_override__isnull=True).first()
    return setting.price_override if setting else None


def _snapshot_for(addon, office=None, extra_ids=()):
    snap = addon.snapshot()
    override = _price_override_for(office, [addon.id, *extra_ids])
    if override is not None:
        snap['price'] = override
    return snap



class ServiceMonthlyRecord(models.Model):
    """実際に提供されたサービスの記録を管理するモデル"""

    class Meta:
        verbose_name_plural = "利用者-月間提供表"
        unique_together = ('office', 'user', 'date')  # その月のサービス提供票は1件のみ

    office = models.ForeignKey('Office', on_delete=models.PROTECT, verbose_name='サービス提供の事業所')
    user = models.ForeignKey('UseUser', on_delete=models.CASCADE, related_name="monthly_records")
    updated_at = models.DateTimeField(auto_now=True)
    confirmed = models.BooleanField(default=False)  # 確定フラグ
    confirmed_at = models.DateField(verbose_name='確定日', blank=True, null=True)
    date = models.DateField(help_text="月初の日付（例: 2026-07-01）")
    path = models.CharField(max_length=100, blank=True, null=True)  # サービス提供票の格納Path FileFieldに変更するか検討
    weekday_pattern = models.JSONField(default=list, blank=True, null=True)  # 0=月曜日, 6=日曜日
    addon_pattern = models.JSONField(default=list, blank=True, null=True)
    start_time = models.TimeField(default="09:00")
    end_time = models.TimeField(default="17:00")

    # 単位関連
    total_units = models.IntegerField(verbose_name='総単位数', default=0,
                                      help_text='サービス＋加算等の総単位')  # （限度内＋超過）
    within_units = models.IntegerField(verbose_name='区分支給限度内単位数', default=0)
    over_units = models.IntegerField(verbose_name='限度超過単位数', default=0)

    # 金額関連
    total_cost = models.IntegerField(verbose_name='総費用', default=0)  # （給付対象＋超過分）
    benefit_amount = models.IntegerField(verbose_name='給付費請求額', default=0)  # （国保連に請求する額）
    user_share_amount = models.IntegerField(verbose_name='利用者負担額', default=0)  # （生活保護０,1〜3割＋超過分自己負担）
    public_amount = models.IntegerField(verbose_name='公費請求額', default=0)  # 公費請求額

    # csv出力用
    actual_count = models.IntegerField(verbose_name='実績日数', default=0)
    service_units = models.IntegerField(verbose_name='サービス＋加算などの単位数合計', default=0)

    @property
    def all_addons(self):
        addon_summary = {}

        for plan in self.plans.all():
            for item in plan.get_addon_summary.values():
                addon_obj = item["addon"]

                if not addon_obj:
                    continue

                code = str(addon_obj.service_code)
                if code not in addon_summary:
                    addon_summary[code] = {
                        "addon": addon_obj,
                        "days": [],
                    }

                addon_summary[code]["days"].extend(item["days"])

        return addon_summary

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")
        if update_fields:
            # auto_now only fires when updated_at is in update_fields.
            kwargs["update_fields"] = list(dict.fromkeys([*update_fields, "updated_at"]))
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.user} - {self.date.strftime("%Y-%m")}'


    def reapply_master(self, dry_run=False):
        if self.confirmed:
            raise ValueError('確定済みの月次レコードには再適用できません')
        counts = {'plans': 0, 'addons': 0, 'pattern': 0, 'skipped': 0}
        year, month = self.date.year, self.date.month
        # addon_pattern のIDを適用版へ付け替える
        pattern = self.addon_pattern or []
        new_pattern = []
        if isinstance(pattern, (list, tuple)):
            for pid in pattern:
                addon = AddOnService.objects.filter(id=pid).first()
                if addon is None:
                    new_pattern.append(pid); continue
                resolved = addon.version_for_month(year, month)
                if resolved.id not in new_pattern:
                    new_pattern.append(resolved.id)
                counts['pattern'] += 1
            self.addon_pattern = new_pattern
        for plan in self.plans.all():
            counts['plans'] += 1
            plan.apply_service_master()
            office = _plan_office(plan) or self.office
            actual = plan.actual_dict
            for day, day_info in list(actual.items()):
                if not isinstance(day_info, dict):
                    continue
                addon_dict = day_info.get('addon') or {}
                if not isinstance(addon_dict, dict):
                    continue
                new_addon = {}
                for old_id, value in addon_dict.items():
                    base_id = value.get('id') if isinstance(value, dict) else old_id
                    addon = AddOnService.objects.filter(id=base_id).first()
                    if addon is None:
                        new_addon[str(old_id)] = value; counts['skipped'] += 1; continue
                    resolved = addon.version_for_month(year, month)
                    # 同一版へ収束した場合は1件に統合（日付はday単位なので重複なし）
                    new_addon[str(resolved.id)] = _snapshot_for(resolved, office, extra_ids=[old_id])
                    counts['addons'] += 1
                day_info['addon'] = new_addon
                actual[day] = day_info
            plan.actual_json = actual
            if not dry_run:
                plan.save()
        if not dry_run:
            self.save(update_fields=['addon_pattern'])
        return counts


class ServicePlan(models.Model):
    class Meta:
        verbose_name_plural = "利用者-サービス利用計画"

    user = models.ForeignKey('UseUser', on_delete=models.CASCADE)
    monthly_record = models.ForeignKey(ServiceMonthlyRecord, on_delete=models.CASCADE, related_name="plans", )
    this_year = datetime.now().year
    year = models.IntegerField(choices=[(i, f"{i}年") for i in range(this_year - 1, this_year + 2)], default=this_year)
    month = models.IntegerField(choices=[(i, f"{i}月") for i in range(1, 13)], default=datetime.now().month)

    start_time = models.TimeField(default="09:00")
    end_time = models.TimeField(default="15:00")

    schedule_json = models.JSONField(default=dict, blank=True)
    actual_json = models.JSONField(default=dict, blank=True)

    service_name = models.CharField(max_length=50, null=True, blank=True)
    service_code = models.CharField(max_length=20, null=True, blank=True)
    unit = models.IntegerField(default=0)
    care_level = models.CharField(max_length=10, choices=LEVEL_CHOICES, null=True, blank=True)

    start_day = models.IntegerField(null=True, blank=True, default=1)
    end_day = models.IntegerField(verbose_name="介護認定情報が月の中で変わる時に代わる日を記録", null=True, blank=True)
    cert = models.ForeignKey('Certificate', null=True, blank=True, on_delete=models.CASCADE)

    service_type_code = models.IntegerField(
        choices=SERVICE_TYPE_CHOICES,
        default=SERVICE_TYPE_CODE,
        verbose_name='種類コード',
        help_text="""地域密着型通所介護 → 78
                    通所介護（通常規模） → 79
                    通所介護（大規模Ⅰ） → 80
                    通所介護（大規模Ⅱ） → 81"""
    )  # 種類コード: 78 （地域密着型通所介護）

    @property
    def stay_time_category(self):
        delta = datetime.combine(date.min, self.end_time) - datetime.combine(date.min, self.start_time)
        hours = delta.total_seconds() / 3600
        if hours < 3:
            return '<3'
        elif 3 <= hours < 4:
            return '3-4'
        elif 4 <= hours < 5:
            return '4-5'
        elif 5 <= hours < 6:
            return '5-6'
        elif 6 <= hours < 7:
            return '6-7'
        elif 7 <= hours < 8:
            return '7-8'
        elif 8 <= hours < 9:
            return '8-9'
        return None

    @property
    def schedule_dict(self):
        return self.schedule_json or {}  # keyが日付、valueが'1'（サービスあり）か''（なし）

    @property
    def actual_dict(self):
        target_date = self.actual_json or {}  # keyが日付、valueが{"main": "1" or "", "addon": {加算ID:加算NEME}}
        return {
            str(i): target_date.get(str(i), {'main': "", 'addon': {}}) for i in range(1, 32)
        }

    def can_edit_day(self, day: int) -> bool:
        """この plan が編集可能な日付かどうか"""
        if self.start_day and day < self.start_day:
            return False
        if self.end_day and day > self.end_day:
            return False
        return True

    @property
    def count_actual_main_days(self):
        actual_data = self.actual_dict or {}
        return sum(
            1
            for info in actual_data.values()
            if isinstance(info, dict) and info.get("main") == "1"
        )

    def get_total_count(self, row_type) -> int:  # scheduleなら予定の回数、actualなら実績の回数、addonなら全ての加算回数
        total = 0
        if row_type == "schedule":
            a_date = self.schedule_dict
            return sum(1 for v in a_date.values() if v == '1')
        elif row_type == "actual":
            a_date = self.actual_dict
            for key in a_date.values():
                if key.get("main") == '1':
                    total += 1
            return total
        # todo 加算の時は保険外は除外
        elif row_type == "addon_all":  # 全てのaddon
            a_date = self.actual_dict
            for key in a_date.values():
                total += len(key.get("addon", []))
            return total
        elif row_type == "addon":
            addon_data = self.get_addon_summary
            for key, value in addon_data.items():
                print(key, value)
        return total

    def get_actual_addons(self):
        """
        実績に登録されている加算を取得する。
        """

        result = []
        for day, day_info in self.actual_dict.items():

            addon_ids = day_info.get("addon", [])

            for addon_id in addon_ids:

                addon = AddOnService.objects.filter(
                    id=int(addon_id)
                ).first()

                if not addon:
                    continue

                result.append({
                    "day": day,
                    "addon": addon,
                })
        return result

    @property
    def get_addon_summary(
            self):  # ->{ "加算ID1(str)": {"addon": <AddOnService ...>,"days": ["1", "5", "12"]},"加算名ID2": ... }
        """
        actual_json に設定されている加算を、
        AddOnService単位で利用日と一緒にまとめる。
        """
        addon_ids = set()
        summary = {}

        # actual_jsonに保存されている加算IDを集める
        for day_info in self.actual_dict.values():
            addon_dict = day_info.get("addon") or {}
            addon_ids.update(str(addon_id) for addon_id in addon_dict.keys())

        if not addon_ids:
            return {}

        # 保存キーはAddOnService.idなので、idでマスタを取得する
        addons = {
            str(addon.id): addon
            for addon in AddOnService.objects.filter(id__in=addon_ids)
        }

        # 加算ごとに利用日を集約する
        for day, day_info in self.actual_dict.items():
            addon_dict = day_info.get("addon") or {}

            for addon_id, _value in addon_dict.items():
                addon_id = str(addon_id)
                if isinstance(_value, dict):
                    addon = AddOnService.from_snapshot(_value)
                else:
                    addon = addons.get(addon_id)
                    if addon is not None:
                        _ov = _price_override_for(_plan_office(self), [addon.id])
                        if _ov is not None:
                            addon.price = _ov

                # マスタが削除されているなどの場合はスキップ
                if addon is None:
                    logger.error(
                        "actual_jsonの加算ID=%sに対応するAddOnServiceマスタがありません",
                        addon_id,
                    )
                    continue

                if addon_id not in summary:
                    summary[addon_id] = {
                        "addon": addon,
                        "days": [],
                    }

                summary[addon_id]["days"].append(str(day))

        return summary  # keyが加算サービスID、valueがdict(addonMasterオブジェクト,加算が入った日付[])

    def total_addon(self, addon_id) -> int:
        """紐づいたAddonの実績の合計を返す"""
        for addon in self.get_actual_addons():
            addon = addon.get('addon')
            if addon and addon.id == addon_id:
                return len(addon.get('days'))
        return 0

    @property
    def get_insurance_addons(self):
        """請求データへの加算の振る舞い"""
        return {
            addon_id: data
            for addon_id, data in self.get_addon_summary.items()
            if data["addon"].insurance_type == "insurance"
        }

    @property
    def get_self_pay_addons(self):
        """本人負担用の加算"""
        return {
            addon_id: data
            for addon_id, data in self.get_addon_summary.items()
            if data["addon"].insurance_type == "self_pay"
        }

    def build_schedule(self, weekdays, start_day=1, end_day=None):
        """
        指定された期間内で、該当する曜日に '1' を立てる
        start_day: 開始日 (デフォルト1)
        end_day: 終了日 (Noneなら月末まで)
        """
        import calendar as calendar_module

        # 終了日が指定されていない場合は月末日を取得
        if end_day is None:
            _, end_day = calendar_module.monthrange(self.year, self.month)

        col = get_month_days(self.year, self.month)
        schedule = {}

        for day_info in col:
            d = day_info['day']
            # filler（空データ）は飛ばす
            if not d:
                continue

            # 指定された期間内（start_day ～ end_day）かつ、曜日が一致する場合のみ '1'
            if start_day <= int(d) <= end_day:
                if str(day_info['weekday']) in weekdays:
                    schedule[str(d)] = '1'

        self.schedule_json = schedule
        if schedule:
            scheduled_days = []
            for key in schedule.keys():
                scheduled_days.append(key)
            self.add_addon_pattern_to_actual(scheduled_days)

    def add_addon_pattern_to_actual(self, scheduled_days):
        if self.monthly_record_id is None:
            raise ValidationError(
                "このServicePlanはServiceMonthlyRecordに紐づいていません。"
            )
        addon_ids = self.monthly_record.addon_pattern or []
        addon_objects = AddOnService.objects.in_bulk(
            int(addon_id) for addon_id in addon_ids
        )

        actual = self.actual_json or {}

        for day in scheduled_days:
            day_key = str(day)
            day_data = dict(actual.get(day_key) or {})
            addon_data = dict(day_data.get("addon") or {})

            for addon_id in addon_ids:
                addon: AddOnService = addon_objects.get(int(addon_id))
                if addon:
                    _resolved = addon.version_for_month(self.year, self.month); addon_data.setdefault(str(_resolved.pk), _snapshot_for(_resolved, _plan_office(self), extra_ids=[addon.id]))

            day_data.setdefault("main", "")
            day_data["addon"] = addon_data
            actual[day_key] = day_data

        self.actual_json = actual
        self.save(update_fields=["actual_json"])

    def apply_service_master(self, target_care_level=None):
        level = target_care_level or self.user.current_certificate
        service: ServiceMaster = ServiceMaster.for_month(level, self.stay_time_category, self.service_type_code, self.year, self.month)
        if service:  # 値をコピー
            self.care_level = level
            self.service_name = service.service_name
            self.service_code = service.service_code
            self.unit = service.unit
            self.save()

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.monthly_record_id:
            # User list is ordered by monthly record updated_at (asc),
            # so touching a plan moves that user to the bottom.
            ServiceMonthlyRecord.objects.filter(pk=self.monthly_record_id).update(
                updated_at=timezone.now()
            )

    def __str__(self):
        return f"{self.user.name} - {self.year}年{self.month}月 - {self.service_name} - {self.care_level}"