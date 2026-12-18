import hashlib
import hmac
import json
import logging
import time
from datetime import date

from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.db import transaction
from django.db.models import QuerySet
from django.http import (
    HttpResponse,
    HttpResponseBadRequest,
    HttpResponseForbidden,
)
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from dashboard.utils import send_slack_message
from dashboard.models import Office, ServicePlan, UseUser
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
            employee_ids = {int(option["value"]) for option in selected_options}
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

    user_name = None
    try:
        with transaction.atomic():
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
                    user_name = UseUser.objects.get(pk=user_id).name

    except (TypeError ,ValueError):
        logger.exception("Failed to save Slack assignment")
        return HttpResponse(status=500)

    send_slack_message(
        office,
        office._slack_channel,
        f"{target_date:%m月%d日} の日報担当を保存しました.登録者={actor} 利用者={user_name or None}",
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

    if payload.get("type") != "block_actions":
        return HttpResponseBadRequest("予期しないinteraction type")

    actions = payload.get("actions", [])

    if any(
            action.get("action_id") in (ACTION_SELECT_ASSIGNEES, ACTION_SELECT_REPORTER_USERS)
            for action in actions
    ):
        return HttpResponse(status=200)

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