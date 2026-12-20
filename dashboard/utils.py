import json
import urllib.request
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from datetime import date as date_cls, date

from django.http import JsonResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse

from dashboard.models import ServicePlan, UseUser, Office
from dashboard.services.daily_report_modal import (
    build_daily_report_modal,
    get_daily_check_items,
)

import logging

from employees.models import Assignment, Staff

logger = logging.getLogger(__name__)


class BreadcrumbUtil:
    @staticmethod
    def create(crumbs_list):
        """
        crumbs_list: [('ラベル', 'URL名' or None, [args]), ...] のリスト
        """
        items = [
            {"label": "利用者一覧", "url": reverse('dashboard:user_list')}
        ]
        for crumb in crumbs_list:
            url_name = None
            args = None
            match crumb:
                case (label, u_name, u_args):
                    url_name = u_name
                    args = u_args
                case (label, u_name):
                    url_name = u_name
                case (label, ):
                    pass
                case _:
                    logger.error("パンくずの形式が不正です: %s", crumb)
                    raise ValueError(f'パンくずの形式が不正です: {crumb}')
            url = reverse(url_name, args=args or []) if url_name else ''
            items.append({"label": label, "url": url})

        return json.dumps(items, ensure_ascii=False)


def get_users_scheduled_on(target_date: date_cls, office) -> list[UseUser]:
    """指定した日付に利用予定（schedule_json == '1'）がある利用者のリストを返す"""
    year = target_date.year
    month = target_date.month
    day_str = str(target_date.day)

    logger.info(
        "利用予定の抽出を開始します: 事業所=%s (ID: %s), 対象日=%s",
        office.name,
        office.pk,
        target_date,
    )

    plans = ServicePlan.objects.filter(
        monthly_record__office=office,
        year=year,
        month=month,
    ).select_related('user')

    # schedule_json から該当日の予定が '1' のものを抽出し、userを取り出す順序を保持
    plan:ServicePlan
    scheduled_users = [
        plan.user for plan in plans
        if (plan.schedule_json or {}).get(day_str) == '1'
    ]
    unique_users = list(dict.fromkeys(scheduled_users))  # 重複削除

    logger.info(
        "利用予定の抽出が完了しました: 事業所=%s, 対象計画数=%d件, 該当利用者=%d名",
        office.name,
        plans.count(),
        len(unique_users),
    )
    return unique_users


def send_slack_message(office, channel_id, text, blocks=None):
    """指定した事業所の設定を使ってSlackにメッセージを送信する"""
    raw_token = getattr(office, 'slack_bot_token', '') or ''
    token = raw_token.strip()

    if not token:
        logger.warning(
            "事業所 %s (ID: %s) にSlackトークンが設定されていません。",
            office.name,
            office.pk,
        )
        return False

    if raw_token != token:
        logger.warning(
            "事業所 %s (ID: %s) のSlackトークン前後に空白・改行が含まれていたためトリムしました。",
            office.name,
            office.pk,
        )

    token_preview = f"{token[:9]}... (長さ: {len(token)})" if len(token) >= 9 else f"(長さ: {len(token)})"
    logger.info(
        "Slackメッセージ送信を開始します: 事業所=%s (ID: %s), channel=%s, token=%s",
        office.name,
        office.pk,
        channel_id,
        token_preview,
    )

    client = WebClient(token=token)
    try:
        response = client.chat_postMessage(
            channel=channel_id,
            text=text,
            blocks=blocks,
        )
        logger.info(
            "Slackメッセージ送信に成功しました: 事業所=%s (ID: %s), channel=%s, ts=%s",
            office.name,
            office.pk,
            channel_id,
            response.get("ts"),
        )
        return True
    except SlackApiError as e:
        error_code = e.response.get("error", "unknown_error")
        logger.error(
            "Slack通知エラー: 事業所=%s (ID: %s), channel=%s, error=%s, detail=%s",
            office.name,
            office.pk,
            channel_id,
            error_code,
            dict(e.response.data) if hasattr(e.response, "data") else str(e),
        )
        return False
    except Exception:
        logger.exception(
            "Slack送信処理中に予期しない例外が発生しました: 事業所=%s (ID: %s), channel=%s",
            office.name,
            office.pk,
            channel_id,
        )
        return False


def _get_scheduled_users_for_day(office, target_date):
    """当日に予定（schedule_json[日] == '1'）がある利用者を重複なく返す。"""
    day_key = str(target_date.day)
    plans = (
        ServicePlan.objects.filter(
            monthly_record__office=office,
            monthly_record__date__year=target_date.year,
            monthly_record__date__month=target_date.month,
        )
        .select_related("user")
        .order_by("user__id", "id")
    )

    users_by_id = {}
    plan:ServicePlan
    for plan in plans:
        schedule = getattr(plan, "schedule_dict", None)
        if not isinstance(schedule, dict):
            schedule = getattr(plan, "schedule_json", None) or {}
        if schedule.get(day_key) == "1" and plan.user_id and plan.user_id not in users_by_id:
            users_by_id[plan.user_id] = plan.user

    return list(users_by_id.values())


def _get_daily_report_target_users(office, target_date, slack_user_id=None):
    """モーダル用の利用者候補を返す。割り当てが無ければ当日予定あり利用者にフォールバックする。"""
    scheduled_users = _get_scheduled_users_for_day(office, target_date)
    if not scheduled_users:
        scheduled_users = get_users_scheduled_on(target_date, office)
    if not scheduled_users:
        return []

    if not slack_user_id:
        return scheduled_users

    staff = Staff.objects.filter(
        office=office,
        slack_user_id=slack_user_id,
        is_active=True,
    ).first()
    if staff is None:
        return scheduled_users

    assigned_ids = set(
        Assignment.objects.filter(
            employee=staff,
            date=target_date,
            is_daily_reporter=True,
            user_id__in=[u.pk for u in scheduled_users],
        ).values_list("user_id", flat=True)
    )
    if not assigned_ids:
        # 担当割り当てが無い日は予定ベース全員を返す
        return scheduled_users

    # 担当ありは先頭に並べつつ、候補自体は予定ベースで維持する
    assigned = [u for u in scheduled_users if u.pk in assigned_ids]
    others = [u for u in scheduled_users if u.pk not in assigned_ids]
    return assigned + others


def _get_assigned_users_for_modal(office, target_date, slack_user_id):
    return _get_daily_report_target_users(
        office=office,
        target_date=target_date,
        slack_user_id=slack_user_id,
    )


def _load_modal_target_and_checks(office, target_date, slack_user_id, selected_user=None):
    """モーダル描画に必要な対象利用者一覧と、選択中ユーザーの当日確認項目を返す。"""
    assigned_users = _get_daily_report_target_users(
        office=office,
        target_date=target_date,
        slack_user_id=slack_user_id,
    )
    if not assigned_users:
        return [], None, []

    active_user = selected_user or assigned_users[0]
    check_items = get_daily_check_items(office, target_date, active_user)
    return assigned_users, active_user, check_items


def _handle_open_daily_report_modal(payload):
    actions = payload.get("actions") or []
    action = actions[0] if actions else {}
    meta = json.loads(action.get("value") or "{}")

    office = get_object_or_404(Office, pk=meta["office_id"])
    channel_id = meta.get("channel_id") or office.channel
    target_date = date.fromisoformat(meta["date"])
    slack_user_id = (payload.get("user") or {}).get("id", "")

    token = getattr(office, "_slack_bot_token", None)
    if not token:
        return JsonResponse({"ok": False, "error": "missing_bot_token"}, status=400)

    assigned_users, active_user, check_lines = _load_modal_target_and_checks(
        office=office,
        target_date=target_date,
        slack_user_id=slack_user_id,
    )
    if not assigned_users:
        if channel_id:
            _slack_api_post(
                token,
                "chat.postEphemeral",
                {
                    "channel": channel_id,
                    "user": slack_user_id,
                    "text": f"{target_date:%m月%d日} の日報担当利用者が登録されていないためモーダルを開けません。",
                },
            )
        return HttpResponse("", status=200)

    modal = build_daily_report_modal(
        office=office,
        channel_id=channel_id,
        target_date=target_date,
        assigned_users=assigned_users,
        selected_user=active_user,
        check_items=check_lines,
    )
    _slack_api_post(
        token,
        "views.open",
        {
            "trigger_id": payload["trigger_id"],
            "view": modal,
        },
    )
    return HttpResponse("", status=200)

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
        messages = (body.get("response_metadata") or {}).get("messages") or []
        detail = ": " + "; ".join(str(m) for m in messages) if messages else ""
        raise RuntimeError("Slack API %s failed: %s%s" % (method, body.get("error"), detail))
    return body