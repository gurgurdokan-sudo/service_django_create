import calendar
from datetime import date, time
from typing import Optional, Any
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from django.utils.dateparse import parse_time
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from dashboard.services.addon_patterns import build_service_addon_record
from dashboard.services.office_scope import user_in_office
from dashboard.models import (
    AddOnService,
    OfficeAddOnSetting,
    ServiceMaster,
    ServiceMonthlyRecord,
    ServicePlan,
    UseUser,
)
from dashboard.services.summary import build_service_summary
import logging
logger = logging.getLogger(__name__)


# ------------------------------------------------------------
# 共通ヘルパー
# ------------------------------------------------------------
def _addon_snapshot(plan, addon):
    snap = addon.snapshot()
    office = getattr(getattr(plan, 'monthly_record', None), 'office', None)
    if office is not None:
        setting = OfficeAddOnSetting.objects.filter(office=office, addon=addon).exclude(price_override__isnull=True).first()
        if setting is not None:
            snap['price'] = setting.price_override
    return snap


def _error(message, s=400):
    return Response({"status": "error", "message": message}, status=s)


def _parse_int(value:Any, min_value=None, max_value=None):
    """数字に変換できなければ None を返す"""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    if min_value is not None and number < min_value:
        return None
    if max_value is not None and number > max_value:
        return None
    return number


def _parse_day(value):
    return _parse_int(value, 1, 31)


def _normalize_keys(data):
    """日付キーを必ず文字列にそろえる（"5" と 5 が混ざらないように）"""
    return {str(key): value for key, value in (data or {}).items()}


def _get_day(data, day_key):
    """1日分の実績データを取り出す（形が崩れていても直す）"""
    day_data = data.get(day_key) or {}
    return {
        "main": day_data.get("main", "") or "",
        "addon": dict(day_data.get("addon") or {}),
    }


def _put_day(data, day_key, day_data):
    """main も addon も空ならその日ごと消す"""
    if not day_data["main"] and not day_data["addon"]:
        data.pop(day_key, None)
    else:
        data[day_key] = day_data


def _count_schedule(data):
    return sum(1 for value in data.values() if value == "1")


def _count_actual(data):
    return sum(1 for day in data.values() if (day or {}).get("main") == "1")


def _count_addon(data, addon_id):
    return sum(
        1 for day in data.values()
        if addon_id in ((day or {}).get("addon") or {})
    )


def _locked(plan, day, row_type):
    logger.warning(
        "認定情報切り替え後のため編集できません: plan_id=%s, day=%s, row_type=%s",
        plan.id, day, row_type,
    )
    return _error("認定情報切り替え後のため編集できません", 409)


def _resolve_addon(request_data, name_key):
    """
    加算を探す。
    addon_id を優先し、無いときだけ名前で探す（同じ名前が複数あればエラー）。
    戻り値: (addon, エラーメッセージ)
    """
    addon_id = request_data.get("addon_id")
    if addon_id not in (None, ""):
        addon_id = _parse_int(addon_id, 1)
        if addon_id is None:
            return None, "addon_id が正しくありません"
        addon = AddOnService.objects.filter(id=addon_id).first()
        return (addon, None) if addon else (None, "加算が見つかりません")

    name = request_data.get(name_key)
    if not name:
        return None, "addon_id が指定されていません"

    addons = list(AddOnService.objects.filter(service_name=name)[:2])
    if not addons:
        return None, "加算が見つかりません"
    if len(addons) > 1:
        return None, "同じ名前の加算が複数あります。addon_id を指定してください"
    return addons[0], None


# ------------------------------------------------------------
# row_type ごとの処理
# 戻り値: Response（エラー） または (変更したか, 追加で返す値)
# ------------------------------------------------------------
def _handle_schedule(request, plan):
    day = _parse_day(request.data.get("day"))
    if day is None:
        return _error("day が正しくありません")
    if not plan.can_edit_day(day):
        return _locked(plan, day, "schedule")

    value = str(request.data.get("value", "") or "")
    day_key = str(day)
    data = _normalize_keys(plan.schedule_json)

    if data.get(day_key, "") == value:
        return False, {"total": _count_schedule(data)}

    if value:
        data[day_key] = value
    else:
        data.pop(day_key, None)

    plan.schedule_json = data
    plan.save()
    return True, {"total": _count_schedule(data)}


def _handle_actual_main(request, plan):
    day = _parse_day(request.data.get("day"))
    if day is None:
        return _error("day が正しくありません")
    if not plan.can_edit_day(day):
        return _locked(plan, day, "actual_main")

    value = str(request.data.get("value", "") or "")
    day_key = str(day)
    data = _normalize_keys(plan.actual_json)
    day_data = _get_day(data, day_key)

    if day_data["main"] == value:
        return False, {"total": _count_actual(data)}

    day_data["main"] = value
    _put_day(data, day_key, day_data)

    plan.actual_json = data
    plan.save()
    return True, {"total": _count_actual(data)}


def _handle_actual_addon(request, plan):
    day = _parse_day(request.data.get("day"))
    if day is None:
        return _error("day が正しくありません")
    if not plan.can_edit_day(day):
        return _locked(plan, day, "actual_addon")

    addon_obj, message = _resolve_addon(request.data, "value")
    if addon_obj is None:
        return _error(message, 404)

    addon_id = str(addon_obj.id)
    day_key = str(day)
    data = _normalize_keys(plan.actual_json)
    day_data = _get_day(data, day_key)

    if addon_id in day_data["addon"]:
        day_data["addon"].pop(addon_id)
    else:
        day_data["addon"][addon_id] = _addon_snapshot(plan, addon_obj)

    _put_day(data, day_key, day_data)

    plan.actual_json = data
    plan.save()
    return True, {"total": _count_addon(data, addon_id), "addon_id": addon_obj.id}


def _handle_actual_full(request, plan):
    addon_obj, message = _resolve_addon(request.data, "addon_name")
    if addon_obj is None:
        return _error(message, 404)

    schedule_data = _normalize_keys(plan.schedule_json)
    if schedule_data:
        # 予定が「1」の日だけ対象（消した日は対象外）
        candidates = [key for key, value in schedule_data.items() if value == "1"]
    else:
        raw_days = request.data.get("days") or request.data.get("day") or []
        if not isinstance(raw_days, (list, tuple)):
            raw_days = [raw_days]
        candidates = [str(d) for d in raw_days]

    target_days, skipped_days = [], []
    for key in candidates:
        day = _parse_day(key)
        if day is None:
            continue
        if plan.can_edit_day(day):
            target_days.append(str(day))
        else:
            skipped_days.append(day)

    addon_id = str(addon_obj.id)
    data = _normalize_keys(plan.actual_json)
    changed = False
    if not target_days:
        return _error("加算を追加できる対象日がありません。予定日や認定期間を確認してください。",409,)
    for day_key in target_days:
        day_data = _get_day(data, day_key)
        if addon_id in day_data["addon"]:
            continue
        day_data["addon"][addon_id] = _addon_snapshot(plan, addon_obj)
        _put_day(data, day_key, day_data)
        changed = True

    if changed:
        plan.actual_json = data
        plan.save()

    return changed, {
        "total": _count_addon(data, addon_id),
        "addon_id": addon_obj.id,
        "skipped_days": sorted(skipped_days),
    }


def _handle_actual_addon_remove(request, plan):
    data = _normalize_keys(plan.actual_json)

    addon_id = request.data.get("addon_id")
    if addon_id not in (None, ""):
        target_ids = {str(addon_id)}
    else:
        addon_name = request.data.get("addon_name")
        if not addon_name:
            return _error("addon_id か addon_name を指定してください")
        target_ids = {
            aid
            for day_data in data.values()
            for aid, name in ((day_data or {}).get("addon") or {}).items()
            if name == addon_name
        }

    if not target_ids:
        return False, {}

    changed = False
    for day_key in list(data.keys()):
        day = _parse_day(day_key)
        if day is None or not plan.can_edit_day(day):
            continue
        day_data = _get_day(data, day_key)
        for aid in target_ids:
            if day_data["addon"].pop(aid, None) is not None:
                changed = True
        _put_day(data, day_key, day_data)

    if changed:
        plan.actual_json = data
        plan.save()
    return changed, {}


HANDLERS = {
    "schedule": _handle_schedule,
    "actual_main": _handle_actual_main,
    "actual_addon": _handle_actual_addon,
    "actual_full": _handle_actual_full,
    "actual_addon_remove": _handle_actual_addon_remove,
}


# ------------------------------------------------------------
# API
# ------------------------------------------------------------
@api_view(["PATCH"])
def update_schedule(request, plan_id):
    plan = get_object_or_404(ServicePlan, id=plan_id)

    row_type = request.data.get("row_type")
    handler = HANDLERS.get(row_type)
    if handler is None:
        logger.warning("不明な row_type: plan_id=%s, row_type=%s", plan.id, row_type)
        return _error("row_type が正しくありません")

    monthly_record:ServiceMonthlyRecord = (
        ServiceMonthlyRecord.objects
        .filter(plans=plan)
        .select_related("user")
        .first()
    )
    monthly_record.save(update_fields=["updated_at"])
    if monthly_record is None:
        return _error("このプランに対応する月次記録がありません", 409)

    year = monthly_record.date.year
    month = monthly_record.date.month

    with transaction.atomic():
        # 同時に更新されても上書きし合わないようにロック
        plan = ServicePlan.objects.select_for_update().get(id=plan.id)

        result = handler(request, plan)
        if isinstance(result, Response):
            return result

        changed, extra = result
        # 変わったときだけ保存（確定も外れる）
        summary = build_service_summary(
            monthly_record.user, year, month, save=changed,
        )

    logger.info(
        "予定・実績を更新: plan_id=%s, row_type=%s, changed=%s",
        plan.id, row_type, changed,
    )
    return Response({"status": "ok", "changed": changed, "summary": summary, **extra})


@api_view(["POST"])
def create_plan(request, user_id):
    office = getattr(request.user, "office", None)
    if office is None:
        logger.error('ログインユーザーの事業所が設定されていません')
        return _error("ログインユーザーの事業所が設定されていません", 400)

    target_user = get_object_or_404(UseUser, id=user_id)
    if not user_in_office(request, target_user.id):
        return _error("利用者が見つかりません", 404)

    master_id = _parse_int(request.data.get("selected_service"), 1)
    year = _parse_int(request.data.get("year"), 2000, 2100)
    month = _parse_int(request.data.get("month"), 1, 12)
    start_time = request.data.get("start_time")
    end_time = request.data.get("end_time")

    start, end = parse_time(start_time), parse_time(end_time)
    if start is None or end is None:
        logger.error('時刻の形式が正しくありません')
        return _error("時刻の形式が正しくありません")
    if end <= start:
        return _error("終了時刻は開始時刻より後にしてください")

    cert = target_user.get_certificate(year, month)
    if cert is None:
        logger.error('対象月の認定情報がありません')
        return _error("対象月の認定情報がありません")
    change_cert = target_user.latest_changed_cert(year, month)
    if change_cert and change_cert.limit_start.day > 1:
        return _error("区分変更月は計画作成画面から作成してください")

    master = get_object_or_404(ServiceMaster, id=master_id)
    category = ServicePlan(start_time=start, end_time=end).stay_time_category
    if master.care_level != cert.care_level or master.stay_time_category != category:
        return _error("選択したサービスが介護度・利用時間と合っていません")

    with transaction.atomic():
        monthly_record: ServiceMonthlyRecord
        monthly_record, _ = ServiceMonthlyRecord.objects.select_for_update().get_or_create(
            office=office, user=target_user, date=date(year, month, 1),
        )
        if monthly_record.confirmed:
            return _error("確定済みのためプランを追加できません", 409)

        plan = ServicePlan.objects.create(
            monthly_record=monthly_record, user=target_user, year=year, month=month,
            start_time=start, end_time=end, cert=cert, care_level=cert.care_level,
            service_name=master.service_name, service_code=master.service_code, unit=master.unit,
        )
        monthly_record.save(update_fields=["updated_at"])  # updated_at
    logger.info("サービスプランを作成: user_id=%s, plan_id=%s", target_user.id, plan.id)
    return Response({
        "status": "ok",
        "plan_id": plan.id,
        "message": f"{target_user.name} のサービスプランを作成しました",
    })

@api_view(["DELETE"])
def delete_plan(request, plan_id):
    from employees.permissions import has_delete_permission

    if not has_delete_permission(request.user):
        return _error("削除権限がありません", 403)

    # 月次Recordをロックし、同じ月のPlan削除を直列化するため先に親IDを読む。
    plan_ref: ServicePlan = get_object_or_404(
        ServicePlan.objects.only("monthly_record_id"),
        id=plan_id,
    )

    summary = None
    record_deleted = False
    reassigned_addon_count = 0
    unassigned_addon_count = 0

    with transaction.atomic():
        monthly_record:ServiceMonthlyRecord = get_object_or_404(
            ServiceMonthlyRecord.objects.select_for_update(),
            id=plan_ref.monthly_record_id,
        )
        plan:ServicePlan = get_object_or_404(
            ServicePlan.objects.select_for_update(),
            id=plan_id,
            monthly_record=monthly_record,
        )

        if monthly_record.confirmed:
            return _error("確定済みのため削除できません", 409)

        other_plans: list[ServicePlan] = list(
            ServicePlan.objects.select_for_update()
            .filter(monthly_record=monthly_record)
            .exclude(pk=plan.pk)
            .order_by("pk")
        )

        source_actual = _normalize_keys(plan.actual_json)
        target_actual = {
            other.pk: _normalize_keys(other.actual_json)
            for other in other_plans
        }
        target_schedules = {
            other.pk: _normalize_keys(other.schedule_json)
            for other in other_plans
        }

        logger.info(
            "加算付け替え開始: source_plan=%s other_plan_ids=%s source_day_count=%s",
            plan.pk,
            [other.pk for other in other_plans],
            len(source_actual),
        )

        # actual_json[日付]["addon"]
        # 削除操作で月次Recordごと削除する。
        # 別のPlanがあるとき加算を同日対応のPlanへ移す。
        if other_plans:
            for day_key, source_day in source_actual.items():
                if not isinstance(source_day, dict):
                    return Response({
                        "status": "error",
                        "code": "ADDON_REASSIGN_FAILED",
                        "message": f"{day_key}日の実績データ形式が不正なため削除を中止しました。",
                    }, status=status.HTTP_409_CONFLICT)

                source_addons = source_day.get("addon")

                # addonキーなし／Noneは「加算なし」として扱う
                if source_addons is None:
                    source_addons = {}

                if not isinstance(source_addons, dict):
                    return Response({
                        "status": "error",
                        "code": "ADDON_REASSIGN_FAILED",
                        "message": f"{day_key}日の加算データ形式が不正なため削除を中止しました。",
                    }, status=status.HTTP_409_CONFLICT)

                if not source_addons:
                    continue

                day = _parse_day(day_key)
                if day is None:
                    logger.warning(
                        "加算付け替え中止: source_plan=%s day_key=%s reason=invalid_day",
                        plan.pk, day_key,
                    )
                    return Response({
                        "status": "error",
                        "code": "ADDON_REASSIGN_FAILED",
                        "message": f"日付キー {day_key} を解釈できないため削除を中止しました。",
                    }, status=status.HTTP_409_CONFLICT)

                logger.debug(
                    "加算付け替え対象: source_plan=%s day=%s addon_count=%s addon_ids=%s",
                    plan.pk, day_key, len(source_addons), sorted(source_addons.keys()),
                )
                candidates = []
                for other in other_plans:
                    # 認定期間外のPlanには付け替えない。
                    can_edit = other.can_edit_day(day)
                    target_day = _get_day(target_actual[other.pk], day_key)
                    main_value = target_day.get("main")
                    schedule_value = target_schedules[other.pk].get(day_key)
                    is_actual_main = str(main_value) == "1"
                    is_scheduled = str(schedule_value) == "1"

                    logger.debug(
                        "加算移し先判定: source_plan=%s target_plan=%s day=%s "
                        "can_edit=%s main=%r scheduled=%r target_addon_count=%s",
                        plan.pk, other.pk, day_key, can_edit, main_value,
                        schedule_value, len(target_day.get("addon", {})),
                    )

                    if not can_edit or not (is_actual_main or is_scheduled):
                        continue

                    candidates.append((other, is_actual_main))

                # 実績mainがあるPlanを優先し、それ以外は予定日が一致するPlanを使う。
                actual_candidates = [item[0] for item in candidates if item[1]]
                eligible = actual_candidates or [item[0] for item in candidates]
                logger.debug(
                    "加算候補確定: source_plan=%s day=%s candidate_ids=%s "
                    "actual_candidate_ids=%s eligible_ids=%s",
                    plan.pk, day_key,
                    [item[0].pk for item in candidates],
                    [item.pk for item in actual_candidates],
                    [item.pk for item in eligible],
                )

                if not eligible:
                    # 認定期間などの条件に合う移し先がなければ、加算は引き継がずPlanを削除する。
                    logger.warning(
                        "加算未付け替え: source_plan=%s day=%s addon_count=%s reason=no_eligible_target",
                        plan.pk, day_key, len(source_addons),
                    )
                    unassigned_addon_count += len(source_addons)
                    continue
                if len(eligible) > 1:
                    logger.info(
                        "複数の加算移し先候補からPK最小を選択: source_plan=%s day=%s eligible_ids=%s selected_plan=%s",
                        plan.pk, day_key,
                        [item.pk for item in eligible], eligible[0].pk,
                    )

                # other_plansはPK昇順。候補が複数なら、優先後の候補からPK最小を選ぶ。
                target = eligible[0]
                target_day = _get_day(target_actual[target.pk], day_key)
                duplicate_addon_ids = set(source_addons) & set(target_day["addon"])
                addons_to_move = {
                    addon_id: addon_name
                    for addon_id, addon_name in source_addons.items()
                    if addon_id not in target_day["addon"]
                }
                if duplicate_addon_ids:
                    logger.warning(
                        "同一加算IDは移し替えをスキップ: source_plan=%s target_plan=%s day=%s duplicate_addon_ids=%s",
                        plan.pk, target.pk, day_key, sorted(duplicate_addon_ids),
                    )
                logger.info(
                    "加算付け替え決定: source_plan=%s target_plan=%s day=%s moved_addon_ids=%s skipped_duplicate_ids=%s",
                    plan.pk, target.pk, day_key,
                    sorted(addons_to_move.keys()), sorted(duplicate_addon_ids),
                )
                target_day["addon"].update(addons_to_move)
                _put_day(target_actual[target.pk], day_key, target_day)
                reassigned_addon_count += len(addons_to_move)
        else: # 他Planが0件のため移し先がなく、Planと一緒に削除される加算数を数える。
            for source_day in source_actual.values():
                if not isinstance(source_day, dict):
                    continue
                source_addons = source_day.get("addon") or {}
                if isinstance(source_addons, dict):
                    unassigned_addon_count += len(source_addons)

        # 付け替え先が全日分決まってから保存する。途中で失敗した場合は何も変更しない。
        for other in other_plans:
            if target_actual[other.pk] != _normalize_keys(other.actual_json):
                other.actual_json = target_actual[other.pk]
                other.save(update_fields=["actual_json"])

        record_id = monthly_record.pk
        plan.delete()

        if not ServicePlan.objects.filter(monthly_record_id=record_id).exists():
            # ServiceMonthlyRecordに紐づくServicePlanがゼロなら空Recordも消して未確定アラートを残さない。
            monthly_record.delete()
            record_deleted = True
        else:
            summary = build_service_summary(
                monthly_record.user,
                monthly_record.date.year,
                monthly_record.date.month,
                save=True,
            )

    logger.info(
        "サービスプランを削除: plan_id=%s, record_id=%s, reassigned_addons=%s, record_deleted=%s, unassigned_addon_count=%s",
        plan_id, record_id, reassigned_addon_count, record_deleted, unassigned_addon_count
    )
    return Response({
        "status": "ok",
        "message": f"ServicePlan {plan_id} deleted",
        "reassigned_addon_count": reassigned_addon_count,
        "record_deleted": record_deleted,
        "summary": summary,
    })

@api_view(["GET"])
def service_summary(request, user_id):
    user = get_object_or_404(UseUser, id=user_id)
    year = _parse_int(request.GET.get("year"), 2000, 2100)
    month = _parse_int(request.GET.get("month"), 1, 12)
    if year is None or month is None:
        return _error("year と month を指定してください")

    return Response({
        "status": "ok",
        "summary": build_service_summary(user, year, month, save=False),
    })

@api_view(["GET"])
def validate_monthly_record(request, user_id):
    try:
        year = int(request.GET.get("year", 2000))
        month = int(request.GET.get("month", 10))
        if not 1 <= month <= 12:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return JsonResponse({
            "status": "error",
            "errors": ["年・月の指定が不正です。"],
            "warnings": [],
        }, status=400)

    plans: list[ServicePlan] = list(
        ServicePlan.objects.filter(
            user_id=user_id,
            year=year,
            month=month,
        ).order_by("id")
    )
    errors = []
    warnings = []

    def parse_to_int(value:Any, service_name:str, field_type:str) -> Optional[int]:
        """
        数値を安全にパースする。
        数値化できない不正な文字列の場合はエラーリストに追加し、Noneを返す。
        """
        if value in ("", None):
            return 0
        try:
            if isinstance(value, int):
                cunt = value
            elif isinstance(value, float) and value.is_integer():
                cunt = int(value)
            elif isinstance(value, str) and value.strip().isdigit():
                cunt = int(value.strip())
            else:
                raise ValueError
            if cunt < 0:
                raise ValueError
            return cunt
        except (ValueError, TypeError, OverflowError):
            errors.append(
                f"【{service_name}】{day}日: {field_type}に無効な値"
                f"（{value}）が入力されています。0以上の整数を指定してください。"
            )
            return None

    # 先に全Planの基本サービス実績日を集める。
    # 自費は、紐付け先Plan自身ではなく、同じ日に全Planのどれかで
    # 基本サービス実績があるかを判定する。
    actual_data_by_plan = {}
    main_count_by_plan_day = {}
    actual_main_days_all_plans = set()
    actual_main_plan_labels_by_day = {} # 実績のある日
    total_actual_main_count = 0

    for plan in plans:
        actual_data = plan.actual_dict
        actual_data_by_plan[plan.id] = actual_data

        if not isinstance(actual_data, dict):
            errors.append(f"【{plan.service_name}】: 実績データの形式が不正です。")
            continue

        for day, day_info in actual_data.items():
            if not isinstance(day_info, dict):
                errors.append(f"【{plan.service_name}】{day}日: 実績データの形式が不正です。")
                continue

            day_key = str(day)
            main_count = parse_to_int(
                day_info.get("main", ""), plan.service_name, "基本サービス"
            )
            main_count_by_plan_day[(plan.id, day_key)] = main_count

            if main_count is not None:
                total_actual_main_count += main_count
                if main_count > 0:
                    actual_main_days_all_plans.add(day_key)
                    actual_main_plan_labels_by_day.setdefault(day_key, []).append(
                        f"{plan.service_name}（{plan.start_time}〜{plan.end_time}）"
                    )

    # 同じ日に複数のPlanで基本サービス実績がある場合はエラー 別Plan間の同日実績を検出する。
    for day_key, plan_labels in actual_main_plan_labels_by_day.items():
        if len(plan_labels) > 1:
            errors.append(
                f"{day_key}日: 同日に複数のPlanで基本サービス実績があります"
                f"（{', '.join(plan_labels)}）。同日の別時間帯利用を確認してください。"
            )

    # 加算の月額算定回数を利用者・月単位で集計する。
    global_monthly_addon_counts = {}
    global_addons_master = {}
    addon_seen_by_day = {}

    for plan in plans:
        actual_data = actual_data_by_plan.get(plan.id)
        if not isinstance(actual_data, dict):
            continue

        # このPlanの実績JSONに含まれる加算マスタを取得する。
        addon_ids = set()
        snapshot_master = {}
        for day, day_info in actual_data.items():
            if not isinstance(day_info, dict):
                continue
            addon_dict = day_info.get("addon") or {}
            if not isinstance(addon_dict, dict):
                errors.append(f"【{plan.service_name}】{day}日: 加算データの形式が不正です。")
                continue
            addon_ids.update(str(addon_id) for addon_id in addon_dict.keys())
            for _aid, _aval in addon_dict.items():
                if isinstance(_aval, dict):
                    snapshot_master[str(_aid)] = AddOnService.from_snapshot(_aval)

        current_master = {
            str(addon.id): addon
            for addon in AddOnService.objects.filter(id__in=addon_ids)
        }
        current_master.update(snapshot_master)
        global_addons_master.update(current_master)

        for addon_id in addon_ids:
            if addon_id not in current_master:
                errors.append(
                    f"【{plan.service_name}】: 登録された加算データ"
                    f"（ID: {addon_id}）のマスタが見つかりません。"
                )

        # 自費: どのPlanに付いていても、同じ日に全Planのどこにも基本サービス実績がなければエラー
        for day, day_info in actual_data.items():
            if not isinstance(day_info, dict):
                continue

            day_key = str(day)
            main_count = main_count_by_plan_day.get((plan.id, day_key))
            addon_dict = day_info.get("addon") or {}
            if not isinstance(addon_dict, dict):
                continue

            daily_insurance_addons = []
            for addon_id, addon_value in addon_dict.items():
                addon_id = str(addon_id)
                if addon_value in (None, ""):
                    continue
                if not isinstance(addon_value, (str, dict)) or (isinstance(addon_value, dict) and not addon_value.get("service_name")):
                    errors.append(
                        f"【{plan.service_name}】{day_key}日: "
                        f"加算（ID:{addon_id}）のデータ形式が不正です。"
                    )
                    continue
                if isinstance(addon_value, str) and not addon_value.strip():
                    continue

                addon_obj: AddOnService = current_master.get(addon_id)
                if addon_obj is None:
                    # マスタがないエラーは上で記録済み。
                    continue
                addon_key = (day_key, addon_id)
                previous_plan_id = addon_seen_by_day.get(addon_key)
                if previous_plan_id is not None:
                    errors.append(
                        f"【{plan.service_name}】{day_key}日: 加算"
                        f"（{addon_obj.service_name}）が同日に複数Planへ登録されています。"
                    )
                else:
                    addon_seen_by_day[addon_key] = plan.id

                if addon_obj.insurance_type == "self_pay":
                    if day_key not in actual_main_days_all_plans:
                        errors.append(
                            f"【{plan.service_name}】{day_key}日: 自費項目"
                            f"（{addon_obj.service_name}）が登録されていますが、"
                            "同日にいずれのPlanにも基本サービス実績がありません。"
                        )
                    # 自費はPlan単体のmain実績との紐付け判定をしない。
                    continue

                if addon_obj.apply_unit == "monthly":
                    global_monthly_addon_counts[addon_id] = (
                            global_monthly_addon_counts.get(addon_id, 0) + 1
                    )
                else:
                    daily_insurance_addons.append(addon_obj)

            # 日ごとに算定する保険加算は、紐付いているPlanの基本実績を確認。
            if (
                    main_count is not None
                    and main_count <= 0
                    and daily_insurance_addons
            ):
                addon_names = [addon.service_name for addon in daily_insurance_addons]
                errors.append(
                    f"【{plan.service_name}】{day_key}日: 基本サービスの実績がないのに"
                    f"保険加算（{', '.join(addon_names)}）が登録されています。"
                )

        # Planごとの予定と実績の乖離を確認する。
        sched_count = plan.get_total_count("schedule")
        act_base_count = plan.count_actual_main_days
        if sched_count != act_base_count:
            warnings.append(
                f"【{plan.service_name}】: 予定{sched_count}回・"
                f"実績{act_base_count}回です。回数差を確認してください。"
            )

    # 月額算定の保険加算の重複チェック。
    for addon_id, count in global_monthly_addon_counts.items():
        if count > 1:
            addon_name = (
                global_addons_master[addon_id].service_name
                if addon_id in global_addons_master
                else f"ID:{addon_id}"
            )
            warnings.append(
                f"月額算定の加算（{addon_name}）が同月内に複数回"
                f"（{count}回）登録されています。算定単位を確認してください。"
            )

    if global_monthly_addon_counts and total_actual_main_count == 0:
        warnings.append(
            "月額加算がありますが、月内の基本サービス実績がありません。"
            "算定要件を確認してください。"
        )

    return JsonResponse({
        "status": "error" if errors else "warning" if warnings else "ok",
        "errors": errors,
        "warnings": warnings,
        "message": "チェックが完了しました。",
    })
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def service_master_preview(request):
    """
    介護度・開始時刻・終了時刻から、
    プレビュー用の時間区分とサービス名を返す。
    """

    care_level = request.query_params.get("care_level")
    start_time = parse_time(request.query_params.get("start_time", ""))
    end_time = parse_time(request.query_params.get("end_time", ""))

    if not care_level:
        return Response(
            {"detail": "care_level を指定してください"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if start_time is None or end_time is None:
        return Response(
            {"detail": "start_time と end_time を正しく指定してください"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if end_time <= start_time:
        return Response(
            {"detail": "終了時刻は開始時刻より後にしてください"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    # ServicePlanの既存プロパティで滞在時間区分を判定する。
    # 保存はしない。start_time / end_timeだけを使う一時インスタンス。
    preview_plan = ServicePlan(
        start_time=start_time,
        end_time=end_time,
    )
    category = preview_plan.stay_time_category

    if not category:
        return Response({
            "category": None,
            "service_name": None,
        })

    service: ServiceMaster = (
        ServiceMaster.objects
        .filter(
            care_level=care_level,
            stay_time_category=category,
        )
        .order_by("id")
        .first()
    )

    # 該当なし時間区分は返す
    return Response({
        "category": category,
        "service_name": service.service_name if service else None,
    })

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def copy_last_month(request, user_id):
    office = getattr(request.user, "office", None)
    if office is None:
        return _error("ログインユーザーの事業所が設定されていません", 403)

    year = _parse_int(request.data.get("year"), 2000, 2100)
    month = _parse_int(request.data.get("month"), 1, 12)
    if year is None or month is None:
        return _error("対象年月が正しくありません", 400)

    target_user = get_object_or_404(UseUser, pk=user_id)
    target_date = date(year, month, 1)
    prev_year, prev_month = (year - 1, 12) if month == 1 else (year, month - 1)
    prev_date = date(prev_year, prev_month, 1)

    previous_record: ServiceMonthlyRecord = ServiceMonthlyRecord.objects.filter(
        user=target_user, office=office, date=prev_date,
    ).first()
    if previous_record is None:
        return _error("前月のサービス提供票が見つかりません", 404)

    previous_plans = list(
        previous_record.plans.all().order_by("id")
    )
    if not previous_plans:
        return _error("前月に基本プランがありません", 400)
    last_day = calendar.monthrange(year, month)[1]
    month_end = date(year, month, last_day)

    certificates = list(target_user.certificates.filter(
        limit_start__lte=month_end,
        limit_end__gte=target_date,
    ).order_by("limit_start", "id"))

    # 前月Recordの曜日設定を予備として使い、Planごとの予定曜日を集約する。
    prev_last_day = calendar.monthrange(prev_year, prev_month)[1]
    fallback_weekdays = {
        int(value) for value in (previous_record.weekday_pattern or [])
        if str(value).isdigit() and 0 <= int(value) <= 6
    }
    groups: dict[tuple[time, time, str], dict[str, set[int]]] = {}
    for old_plan in previous_plans:
        key = (old_plan.start_time, old_plan.end_time, old_plan.service_type_code)
        group = groups.setdefault(key, {"weekdays": set()})
        for day_key, value in (old_plan.schedule_json or {}).items():
            if value != "1":
                continue
            try:
                day = int(day_key)
                if 1 <= day <= prev_last_day:
                    group["weekdays"].add(date(prev_year, prev_month, day).weekday())
            except (TypeError, ValueError):
                continue
        if not group["weekdays"]:
            group["weekdays"].update(fallback_weekdays)
        if not group["weekdays"]:
            groups.pop(key, None)

    if not groups:
        return _error("前月の基本プランに予定曜日がありません", 400)

    # 対象月の認定期間。月途中の区分変更にも対応する。

    cert_periods = []
    uncovered_days = []
    current_cert = None
    period_start = None
    for day in range(1, last_day + 1):
        service_date = date(year, month, day)
        candidates = [
            cert for cert in certificates
            if cert.limit_start <= service_date <= cert.limit_end
        ]
        day_cert = max(
            candidates,
            key=lambda cert: (cert.limit_start, cert.is_active, cert.pk),
            default=None,
        )

        if day_cert is None:
            uncovered_days.append(day)
        if day_cert != current_cert:
            if current_cert is not None:
                cert_periods.append((current_cert, period_start, day - 1))
            current_cert = day_cert
            period_start = day if day_cert is not None else None

    if current_cert is not None:
        cert_periods.append((current_cert, period_start, last_day))
    if not cert_periods:
        return _error("対象月に有効な介護認定情報がありません", 400)
        cert_periods = [
            (old_cert, 1, changed_cert.limit_start.day - 1),
            (changed_cert, changed_cert.limit_start.day, last_day),
        ]
    else:
        cert = target_user.get_certificate(year, month)
        if cert is None:
            return _error("対象月の認定情報がありません", 400)
        cert_periods = [(cert, 1, last_day)]

    addon_ids = build_service_addon_record(target_user, year, month)
    all_weekdays = sorted({
        weekday for group in groups.values() for weekday in group["weekdays"]
    })
    created_count = 0
    skipped_count = 0

    try:
        with transaction.atomic():
            target_record, _ = ServiceMonthlyRecord.objects.get_or_create(
                user=target_user,
                date=target_date,
                defaults={
                    "office": office,
                    "weekday_pattern": all_weekdays,
                    "addon_pattern": addon_ids,
                    "start_time": previous_record.start_time,
                    "end_time": previous_record.end_time,
                },
            )
            target_record = ServiceMonthlyRecord.objects.select_for_update().get(
                pk=target_record.pk
            )
            if target_record.office_id != office.pk:
                return _error("対象月のRecordは別事業所に紐づいています", 403)
            if target_record.confirmed:
                return _error("対象月のRecordは確定済みです", 409)

            # すでにある基本プランは残す
            def plan_key(plan):
                return (
                    plan.service_code, plan.start_time,
                    plan.end_time, plan.service_type_code,
                )

            existing_keys = {
                plan_key(plan)
                for plan in ServicePlan.objects.select_for_update().filter(
                    monthly_record=target_record
                )
            }

            if not target_record.weekday_pattern:
                target_record.weekday_pattern = all_weekdays
            if not target_record.addon_pattern:
                target_record.addon_pattern = addon_ids
            target_record.save(update_fields=[
                "weekday_pattern", "addon_pattern", "updated_at",
            ])

            for (start_time, end_time, service_type_code), group in groups.items():
                weekdays = [str(day) for day in sorted(group["weekdays"])]
                for cert, start_day, end_day in cert_periods:
                    draft = ServicePlan(
                        user=target_user,
                        monthly_record=target_record,
                        year=year,
                        month=month,
                        start_time=start_time,
                        end_time=end_time,
                        service_type_code=service_type_code,
                        care_level=cert.care_level,
                        cert=cert,
                        start_day=start_day,
                        end_day=end_day,
                    )
                    master: ServiceMaster = ServiceMaster.objects.filter(
                        care_level=cert.care_level,
                        stay_time_category=draft.stay_time_category,
                    ).first()
                    if master is None:
                        raise ValueError(
                            f"{cert.care_level}・利用時間{draft.stay_time_category}のサービスマスタがありません"
                        )
                    identity = (
                        master.service_code, start_time, end_time, service_type_code,
                    )
                    if identity in existing_keys:
                        skipped_count += 1
                        continue
                    draft.service_name = master.service_name
                    draft.service_code = master.service_code
                    draft.unit = master.unit
                    draft.save()
                    draft.build_schedule(weekdays, start_day=start_day, end_day=end_day)
                    draft.save(update_fields=["schedule_json", "actual_json"])
                    existing_keys.add(identity)
                    created_count += 1

        return Response({
            "status": "ok",
            "created_count": created_count,
            "skipped_count": skipped_count,
            "errors": [],
            "warnings": ([
                f"介護認定期間外のため、{', '.join(map(str, uncovered_days))}日は予定を作成していません"
            ] if uncovered_days else []),
        })
    except ValueError as exc:
        return _error(str(exc), 400)
    except Exception:
        logger.exception(
            "前月基本プランのコピーに失敗: user_id=%s, year=%s, month=%s",
            user_id, year, month,
        )
        return _error("前月の基本プランをコピーできませんでした", 500)