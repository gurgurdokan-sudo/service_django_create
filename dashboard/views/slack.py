import hashlib
import hmac
import json
import logging
import time
from datetime import date
import urllib.request

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_not_required
from django.db import transaction
from django.db.models import QuerySet
from django.http import (
    HttpResponse,
    HttpResponseBadRequest,
    HttpResponseForbidden,
    JsonResponse,
)
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from dashboard.management.commands.notify_daily_assignments import (
    CLEAR_SCHEDULE_OPTION_VALUE,
)
from dashboard.management.commands.notify_daily_report import (
    get_daily_check_items,
)
from dashboard.services.daily_report_modal import (
    build_daily_report_modal,
)
from dashboard.models import Office, ServiceMonthlyRecord, ServicePlan, UseUser
from dashboard.utils import (
    _get_daily_report_target_users,
    _handle_open_daily_report_modal,
    send_slack_message,
)
from diary.models import Entry
from employees.models import Assignment, Staff

logger = logging.getLogger(__name__)

# Block Kit の action_id 定義（送信側と合わせる）
ACTION_SAVE_ASSIGNMENTS = "save_assignments"
ACTION_CLOCK_IN = "clock_in"
ACTION_CLOCK_OUT = "clock_out"
BLOCK_DAILY_REPORTER = "daily_reporter_block"
ACTION_SELECT_REPORTER_USERS = "select_daily_reporter_users"
ACTION_SELECT_ASSIGNEES = "select_assignees"


def _valid_slack_signature(request):
    secret = getattr(settings, "SLACK_SIGNING_SECRET", "")
    timestamp = request.headers.get("X-Slack-Request-Timestamp", "")
    signature = request.headers.get("X-Slack-Signature", "")

    if not secret or not timestamp.isdigit() or not signature:
        return False

    # 古いリクエストの再送を拒否する
    if abs(time.time() - int(timestamp)) > 60 * 5:
        return False

    base = b"v0:" + timestamp.encode() + b":" + request.body
    digest = hmac.new(
        secret.encode(),
        base,
        hashlib.sha256,
    ).hexdigest()
    expected = f"v0={digest}"

    return hmac.compare_digest(expected, signature)


def _get_scheduled_user_ids(office, target_date, user_ids):
    if not user_ids:
        return set()
    plans: QuerySet[ServicePlan] = ServicePlan.objects.filter(
        monthly_record__office=office,
        year=target_date.year,
        month=target_date.month,
        user_id__in=user_ids,
    ).only("user_id", "schedule_json")

    return {
        plan.user_id
        for plan in plans
        if (plan.schedule_json or {}).get(str(target_date.day)) == "1"
    }


def _handle_save_assignments(payload, office, actor, target_date, _action):
    state_values = payload.get("state", {}).get("values")
    if not isinstance(state_values, dict):
        return HttpResponseBadRequest("選択された値が不足しています")

    selections = {}
    clear_user_ids = set()
    try:
        for block_id, action_values in state_values.items():
            if not block_id.startswith("user_"):
                continue

            user_id = int(block_id.removeprefix("user_"))
            if user_id <= 0 or user_id in selections:
                return HttpResponseBadRequest("Invalid user block")

            select_action = action_values.get("select_assignees")
            if not select_action:
                return HttpResponseBadRequest("Missing staff selector")

            selected_options = select_action.get("selected_options", [])
            selected_values = [option["value"] for option in selected_options]
            if CLEAR_SCHEDULE_OPTION_VALUE in selected_values:
                # 今日は来ない：予定をクリアし、担当は付けない
                clear_user_ids.add(user_id)
                employee_ids = set()
            else:
                employee_ids = {int(value) for value in selected_values}
            if any(employee_id <= 0 for employee_id in employee_ids):
                return HttpResponseBadRequest("Invalid staff selection")

            selections[user_id] = employee_ids
    except (TypeError, ValueError, KeyError):
        return HttpResponseBadRequest("Invalid selection data")

    if not selections:
        return HttpResponseBadRequest("No users found")

    user_ids = set(selections)
    if _get_scheduled_user_ids(office, target_date, user_ids) != user_ids:
        return HttpResponseForbidden("User is not scheduled for this office")

    employee_ids = set().union(*selections.values())
    if employee_ids:
        valid_employee_ids = set(
            Staff.objects.filter(
                id__in=employee_ids,
                office=office,
                is_active=True,
                is_superuser=False,
            ).values_list("id", flat=True)
        )
        if valid_employee_ids != employee_ids:
            return HttpResponseForbidden("Invalid staff selection")

    user_names = []
    try:
        with transaction.atomic():
            if clear_user_ids:
                day_str = str(target_date.day)
                plans = ServicePlan.objects.select_related("monthly_record").filter(
                    monthly_record__office=office,
                    user_id__in=clear_user_ids,
                    year=target_date.year,
                    month=target_date.month,
                )
                for plan in plans:
                    # 確定済み月の予定はクリアしない
                    if _is_monthly_record_confirmed(plan.monthly_record):
                        continue
                    schedule = dict(plan.schedule_json or {})
                    if day_str in schedule:
                        schedule.pop(day_str)
                        plan.schedule_json = schedule
                        plan.save(update_fields=["schedule_json"])
            for user_id, selected_employee_ids in selections.items():
                # 選択から外されたスタッフの日報担当フラグを解除
                Assignment.objects.filter(
                    user_id=user_id,
                    date=target_date,
                    is_daily_reporter=True,
                    employee__office_id=office.pk,  # 自事業所のスタッフに限定
                ).exclude(
                    employee_id__in=selected_employee_ids,
                ).update(is_daily_reporter=False)

                # 選択されたスタッフを日報担当(is_daily_reporter=True)で登録・更新
                for employee_id in selected_employee_ids:
                    Assignment.objects.update_or_create(
                        employee_id=employee_id,
                        user_id=user_id,
                        date=target_date,
                        defaults={"is_daily_reporter": True},
                    )
                if selected_employee_ids:
                    user_names.append(UseUser.objects.get(pk=user_id).name)

    except (TypeError, ValueError):
        logger.exception("Failed to save Slack assignment")
        return HttpResponse(status=500)

    send_slack_message(
        office,
        office._slack_channel,
        f"{target_date:%m月%d日} の日報担当を保存しました.登録者={actor} 利用者={'、'.join(user_names) or None}",
    )

    return HttpResponse(status=200)


@login_not_required
@csrf_exempt
@require_POST
def slack_interactions(request):
    if not _valid_slack_signature(request):
        return HttpResponseForbidden("無効なSlack署名")

    if request.content_type != "application/x-www-form-urlencoded":
        return HttpResponseBadRequest("予期しないcontent type")

    try:
        payload = json.loads(request.POST.get("payload", ""))
    except (json.JSONDecodeError, TypeError):
        return HttpResponseBadRequest("無効なpayload")

    actions = payload.get("actions", [])

    if any(
        action.get("action_id") in (ACTION_SELECT_ASSIGNEES, ACTION_SELECT_REPORTER_USERS)
        for action in actions
    ):
        return HttpResponse(status=200)

    payload_type = payload.get("type")
    if payload_type == "view_submission":
        if (payload.get("view") or {}).get("callback_id") == "daily_report_submit":
            return _handle_daily_report_submission(payload)

    if payload_type == "block_actions":
        actions = payload.get("actions") or []
        action_id = actions[0].get("action_id") if actions else ""
        if action_id == "user_select":
            return _handle_daily_report_user_select(payload)
        if action_id == "open_daily_report_modal":
            return _handle_open_daily_report_modal(payload)

    target_action = next(
        (
            action
            for action in actions
            if action.get("action_id")
            in (ACTION_SAVE_ASSIGNMENTS, ACTION_CLOCK_IN, ACTION_CLOCK_OUT)
        ),
        None,
    )
    if not target_action:
        return HttpResponseBadRequest("対応するアクションが見つかりません")

    try:
        raw_date = target_action.get("value")
        target_date = date.fromisoformat(raw_date) if raw_date else timezone.localdate()
    except (TypeError, ValueError):
        return HttpResponseBadRequest("無効なdate")

    if target_date != timezone.localdate():
        return HttpResponseForbidden("対象日は今日ではありません")

    channel_id = payload.get("channel", {}).get("id")
    actor_slack_id = payload.get("user", {}).get("id")
    if not channel_id or not actor_slack_id:
        return HttpResponseBadRequest("チャンネルまたはユーザーが見つかりません")

    office = Office.objects.filter(_slack_channel=channel_id).first()
    if not office:
        return HttpResponseForbidden("channelから事務所が見つかりません")

    actor = Staff.objects.filter(
        slack_user_id=actor_slack_id,
        office=office,
        is_active=True,
        is_superuser=False,
    ).first()
    if not actor:
        return HttpResponseForbidden("Staffが事務所で見つかりません")

    return _handle_save_assignments(payload, office, actor, target_date, target_action)


def _slack_api_post(token, method, payload):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"https://slack.com/api/{method}",
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as res:
        body = json.loads(res.read().decode("utf-8"))
    if not body.get("ok"):
        raise RuntimeError(f"Slack API {method} failed: {body.get('error')}")
    return body


def _get_assigned_users_for_modal(office, target_date, slack_user_id):
    user_model = get_user_model()
    staff = user_model.objects.filter(
        office=office,
        slack_user_id=slack_user_id,
        is_active=True,
    ).first()

    qs = UseUser.objects.filter(
        is_archived=False,
        assignments__date=target_date,
        assignments__is_daily_reporter=True,
        monthly_records__office=office, office_users__office=office, office_users__is_archived=False,
        monthly_records__date__year=target_date.year,
        monthly_records__date__month=target_date.month,
    )
    if staff is not None:
        staff_qs = qs.filter(assignments__employee=staff).distinct()
        if staff_qs.exists():
            return list(staff_qs)
    return list(qs.distinct())


def _resolve_daily_report_responder(office, target_date, use_user, slack_user_id):
    """日報・確認回答の権限者を返す。許可されない場合はエラーメッセージを返す。"""
    assigned_slack_ids = set(
        Staff.objects.filter(
            office=office,
            is_active=True,
            assignments__user=use_user,
            assignments__date=target_date,
            assignments__is_daily_reporter=True,
        )
        .exclude(slack_user_id__isnull=True)
        .exclude(slack_user_id="")
        .values_list("slack_user_id", flat=True)
    )

    if assigned_slack_ids:
        if slack_user_id not in assigned_slack_ids:
            return None, "この利用者の日報・確認回答は担当スタッフ本人のみ可能です。"
        staff = Staff.objects.filter(
            office=office,
            is_active=True,
            slack_user_id=slack_user_id,
        ).first()
        return staff, None

    # 割り当て無し：事務所管理者（消去権限保持者）1人のみ許可
    admins = list(
        Staff.objects.filter(
            office=office,
            is_active=True,
            can_delete=True,
        )
        .exclude(slack_user_id__isnull=True)
        .exclude(slack_user_id="")
        .order_by("id")
    )
    if len(admins) != 1:
        return None, "担当割り当てがないため、管理者が1名に特定できない場合は受付できません。"
    if admins[0].slack_user_id != slack_user_id:
        return None, "担当割り当てがないため、事務所管理者のみ回答できます。"
    return admins[0], None


def _is_monthly_record_confirmed(record):
    """月次記録が確定済みか判定する。"""
    if record is None:
        return False
    if bool(getattr(record, "confirmed", False)):
        return True
    for attr in ("is_confirmed", "is_locked", "is_finalized"):
        if bool(getattr(record, attr, False)):
            return True
    if getattr(record, "confirmed_at", None) is not None:
        return True
    return getattr(record, "status", None) in ("confirmed", "locked", "finalized", "submitted")


def _apply_check_answers_to_actual(office, record, target_date, values):
    """確認チェックボックス＋予定外加算の回答を、対象分のみ ServicePlan.actual_json[日] へ反映する。"""
    check_block = values.get("check_block") or {}
    check_action = check_block.get("check_select") or {}
    basic_block = values.get("basic_block") or {}
    basic_action = basic_block.get("basic_select") or {}
    basic_option = basic_action.get("selected_option") or {}
    basic_key = str(basic_option.get("value")) if basic_option.get("value") else None
    selected_keys = {
        str(opt.get("value"))
        for opt in (check_action.get("selected_options") or [])
        if opt.get("value") is not None
    }

    extra_block = values.get("extra_addon_block") or {}
    extra_action = extra_block.get("extra_addon_select") or {}
    extra_addon_ids = {
        str(opt.get("value"))
        for opt in (extra_action.get("selected_options") or [])
        if opt.get("value") is not None
    }

    day_key = str(target_date.day)
    check_items = get_daily_check_items(office, target_date, record.user)
    plans = list(record.plans.all())
    if not plans:
        return

    plans_by_id = {plan.pk: plan for plan in plans}
    working_actual = {}
    for plan in plans:
        actual = dict(getattr(plan, "actual_dict", {}) or {})
        day_actual = dict(actual.get(day_key) or {}) if isinstance(actual.get(day_key), dict) else {}
        day_addon = dict(day_actual.get("addon") or {}) if isinstance(day_actual.get("addon"), dict) else {}
        day_actual["addon"] = day_addon
        actual[day_key] = day_actual
        working_actual[plan.pk] = actual

    dirty_plan_ids = set()

    # 画面に出た基本サービスだけ ON/OFF を反映（出なかった plan は触らない）
    for item in check_items:
        if item["kind"] != "plan":
            continue
        plan_id = item["plan_id"]
        if plan_id not in working_actual:
            continue
        working_actual[plan_id][day_key]["main"] = "1" if (item["key"] == basic_key if basic_key is not None else item["key"] in selected_keys) else ""
        dirty_plan_ids.add(plan_id)

    # 画面に出た加算・諸費用だけ ON/OFF を反映
    _addon_snapshots = {str(a.pk): a.snapshot() for a in AddOnService.objects.filter(pk__in=[item["addon_id"] for item in check_items if item["kind"] == "addon"])}
    addon_items_by_key = {
        item["key"]: item for item in check_items if item["kind"] == "addon"
    }
    target_plan_id = plans[0].pk
    if isinstance(basic_key, str) and basic_key.startswith("plan:"):
        try:
            selected_plan_id = int(basic_key.split(":", 1)[1])
        except ValueError:
            selected_plan_id = None
        if selected_plan_id in working_actual:
            target_plan_id = selected_plan_id
    for key, item in addon_items_by_key.items():
        addon_id_str = str(item["addon_id"])
        checked = key in selected_keys
        for plan in plans:
            day_addon = working_actual[plan.pk][day_key]["addon"]
            if checked and plan.pk == target_plan_id:
                day_addon[addon_id_str] = _addon_snapshots.get(addon_id_str, item["addon_name"])
            elif addon_id_str in day_addon:
                del day_addon[addon_id_str]
                dirty_plan_ids.add(plan.pk)
        if checked:
            dirty_plan_ids.add(target_plan_id)

    # 予定外加算の追加（multi_static_select: extra_addon_block / extra_addon_select）
    if extra_addon_ids:
        from dashboard.models import AddOnService

        addons = AddOnService.objects.filter(pk__in=extra_addon_ids)
        day_addon = working_actual[target_plan_id][day_key]["addon"]
        addon: AddOnService
        for addon in addons:
            day_addon[str(addon.pk)] = addon.snapshot()
            for plan in plans:
                if plan.pk == target_plan_id:
                    continue
                other_day_addon = working_actual[plan.pk][day_key]["addon"]
                if str(addon.pk) in other_day_addon:
                    del other_day_addon[str(addon.pk)]
                    dirty_plan_ids.add(plan.pk)
        dirty_plan_ids.add(target_plan_id)

    for plan_id in dirty_plan_ids:
        plan = plans_by_id[plan_id]
        plan.actual_json = working_actual[plan_id]
        plan.save(update_fields=["actual_json"])

def _handle_daily_report_user_select(payload):
    """モーダル内で利用者選択が変更されたときに views.update で再描画する。"""
    view = payload.get("view") or {}
    meta = json.loads(view.get("private_metadata") or "{}")
    values = (view.get("state") or {}).get("values") or {}

    office = get_object_or_404(Office, pk=meta["office_id"])
    channel_id = meta.get("channel_id") or office.channel
    target_date = date.fromisoformat(meta["date"])
    slack_user_id = (payload.get("user") or {}).get("id", "")

    actions = payload.get("actions") or []
    selected_opt = (actions[0] if actions else {}).get("selected_option") or {}
    selected_user_id = selected_opt.get("value")

    assigned_users = _get_daily_report_target_users(office, target_date, slack_user_id)
    selected_user = next(
        (u for u in assigned_users if str(u.pk) == str(selected_user_id)),
        assigned_users[0] if assigned_users else None,
    )

    title = (values.get("title_block") or {}).get("title_input", {}).get("value") or ""
    body = (values.get("body_block") or {}).get("body_input", {}).get("value") or ""
    mood_val = (
        ((values.get("mood_block") or {}).get("mood_select", {}).get("selected_option") or {}).get("value")
    )

    check_items = get_daily_check_items(office, target_date, selected_user)
    updated_modal = build_daily_report_modal(
        office=office,
        channel_id=channel_id,
        target_date=target_date,
        assigned_users=assigned_users,
        selected_user=selected_user,
        check_items=check_items,
        initial_title=title,
        initial_body=body,
        initial_mood=mood_val,
    )

    token = getattr(office, "_slack_bot_token", None)
    if not token:
        return JsonResponse({"ok": False, "error": "missing_bot_token"}, status=400)

    _slack_api_post(
        token,
        "views.update",
        {
            "view_id": view["id"],
            "hash": view.get("hash"),
            "view": updated_modal,
        },
    )
    return HttpResponse("", status=200)


def _handle_daily_report_submission(payload):
    """日報モーダル送信時の検証・Entry作成・確認実績反映を行う。"""
    view = payload.get("view") or {}
    meta = json.loads(view.get("private_metadata") or "{}")
    values = (view.get("state") or {}).get("values") or {}

    office = get_object_or_404(Office, pk=meta["office_id"])
    channel_id = meta.get("channel_id") or office.channel
    target_date = date.fromisoformat(meta["date"])
    slack_user_id = (payload.get("user") or {}).get("id", "")

    user_opt = (values.get("user_block") or {}).get("user_select", {}).get("selected_option") or {}
    title = ((values.get("title_block") or {}).get("title_input", {}).get("value") or "").strip()
    body = ((values.get("body_block") or {}).get("body_input", {}).get("value") or "").strip()
    mood_opt = (values.get("mood_block") or {}).get("mood_select", {}).get("selected_option") or {}

    errors = {}
    if not user_opt.get("value"):
        errors["user_block"] = "利用者を選択してください。"
    if not title:
        errors["title_block"] = "タイトルを入力してください。"
    if not body:
        errors["body_block"] = "ご様子・報告を入力してください。"
    if errors:
        return JsonResponse({"response_action": "errors", "errors": errors})

    use_user:UseUser = get_object_or_404(
        UseUser.objects.filter(
            pk=int(user_opt["value"]),
            monthly_records__office=office, office_users__office=office, office_users__is_archived=False,
            monthly_records__date__year=target_date.year,
            monthly_records__date__month=target_date.month,
        ).distinct()
    )

    responder, auth_error = _resolve_daily_report_responder(
        office=office,
        target_date=target_date,
        use_user=use_user,
        slack_user_id=slack_user_id,
    )
    if auth_error:
        return JsonResponse({"response_action": "errors", "errors": {"user_block": auth_error}})

    record = (
        ServiceMonthlyRecord.objects.filter(
            office=office,
            user=use_user,
            date__year=target_date.year,
            date__month=target_date.month,
        )
        .prefetch_related("plans")
        .first()
    )
    if _is_monthly_record_confirmed(record):
        return JsonResponse(
            {
                "response_action": "errors",
                "errors": {
                    "user_block": "確定済み月の実績は変更できないため、日報・確認回答を受け付けられません。"
                },
            }
        )

    create_kwargs = {
        "user": use_user,
        "date": target_date,
        "title": title[:80],
        "body": body,
        "is_public": False,
    }
    if mood_opt.get("value") and any(f.name == "mood" for f in Entry._meta.get_fields()):
        mood_field = Entry._meta.get_field("mood")
        raw_val = mood_opt["value"]
        try:
            create_kwargs["mood"] = (
                int(raw_val)
                if mood_field.get_internal_type()
                in ("IntegerField", "SmallIntegerField", "PositiveSmallIntegerField")
                else raw_val
            )
        except ValueError:
            create_kwargs["mood"] = raw_val

    with transaction.atomic():
        Entry.objects.create(**create_kwargs)
        if record is not None:
            _apply_check_answers_to_actual(office, record, target_date, values)

    token = getattr(office, "_slack_bot_token", None)
    if token and channel_id:
        _slack_api_post(
            token,
            "chat.postMessage",
            {
                "channel": channel_id,
                "text": (
                    f"<@{slack_user_id}> さんの日報・確認回答を受け付けました。\n"
                    f"利用者: {use_user.name} / タイトル: {title[:80]}"
                ),
            },
        )

    return JsonResponse({"response_action": "clear"})