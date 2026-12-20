import json
import re

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from dashboard.models import Office, UseUser
from dashboard.utils import send_slack_message
from diary.models import Entry
from employees.models import Staff


def get_daily_check_summary(office, target_date, user):
    """指定利用者の当日確認対象（基本サービス・加算・諸費用）を整形して返す。

    基本サービスは schedule_dict の該当日に '1' が立っているものを判定する。
    加算・諸費用は all_addons（実績/事前流し込みベース）から当日の確認対象を拾う。
    """
    if user is None:
        return []

    lines = []

    record = (
        user.monthly_records.filter(
            office=office,
            date__year=target_date.year,
            date__month=target_date.month,
        )
        .prefetch_related("plans")
        .first()
    )
    day_key = str(target_date.day)

    if record is not None:
        for plan in record.plans.all():
            schedule = getattr(plan, "schedule_dict", {}) or {}
            if schedule.get(day_key) == "1":
                lines.append(f"基本サービス: {plan.service_name}（{plan.unit}単位）")

        all_addons = getattr(record, "all_addons", {}) or {}
        for item in all_addons.values():
            addon = item.get("addon")
            days = {str(d) for d in (item.get("days") or [])}
            if addon and day_key in days:
                label = "諸費用" if getattr(addon, "insurance_type", "") == "self_pay" else "加算"
                lines.append(f"{label}: {addon.service_name}")

    return lines


def build_daily_report_schedule_blocks(selected_user, check_lines):
    """選択中利用者の当日確認対象ブロックを生成する"""
    if selected_user is None:
        text = "*当日の確認対象*\n利用者を選択すると、基本サービス・加算・諸費用が表示されます。"
    elif check_lines:
        bullets = "\n".join(f"• {line}" for line in check_lines)
        text = f"*当日の確認対象（{selected_user.name}）*\n{bullets}"
    else:
        text = f"*当日の確認対象（{selected_user.name}）*\n該当日の基本サービス・加算・諸費用はありません。"

    return [
        {
            "type": "section",
            "block_id": "schedule_summary_block",
            "text": {"type": "mrkdwn", "text": text},
        }
    ]


def build_daily_report_modal(
    office,
    channel_id,
    target_date,
    assigned_users,
    selected_user=None,
    check_lines=None,
):
    options = [
        {
            "text": {"type": "plain_text", "text": user.name[:75]},
            "value": str(user.pk),
        }
        for user in assigned_users
    ]
    if not options:
        raise ValueError("担当利用者が0件のためモーダルを生成できません。")

    user_element = {
        "type": "static_select",
        "action_id": "user_select",
        "placeholder": {"type": "plain_text", "text": "利用者を選択"},
        "options": options,
        # 選択変更時に block_actions を発火させ、views.update で確認対象欄を更新する
        "dispatch_action_config": {"trigger_actions_on": ["on_selected"]},
    }
    if selected_user is not None:
        user_element["initial_option"] = {
            "text": {"type": "plain_text", "text": selected_user.name[:75]},
            "value": str(selected_user.pk),
        }

    mood_field = Entry._meta.get_field("mood")
    mood_choices = getattr(mood_field, "choices", None) or []
    mood_options = [
        {
            "text": {"type": "plain_text", "text": str(label)[:75]},
            "value": str(value),
        }
        for value, label in mood_choices
    ]

    blocks = [
        {
            "type": "input",
            "block_id": "user_block",
            "dispatch_action": True,
            "label": {"type": "plain_text", "text": "利用者"},
            "element": user_element,
        },
        *build_daily_report_schedule_blocks(
            selected_user=selected_user,
            check_lines=(
                check_lines
                if check_lines is not None
                else get_daily_check_summary(office, target_date, selected_user)
            ),
        ),
        {
            "type": "input",
            "block_id": "title_block",
            "label": {"type": "plain_text", "text": "タイトル"},
            "element": {"type": "plain_text_input", "action_id": "title_input"},
        },
        {
            "type": "input",
            "block_id": "body_block",
            "label": {"type": "plain_text", "text": "ご様子・報告"},
            "element": {
                "type": "plain_text_input",
                "action_id": "body_input",
                "multiline": True,
            },
        },
    ]

    if mood_options:
        blocks.append(
            {
                "type": "input",
                "block_id": "mood_block",
                "label": {"type": "plain_text", "text": "気分"},
                "element": {
                    "type": "static_select",
                    "action_id": "mood_select",
                    "options": mood_options,
                },
            }
        )

    metadata = json.dumps(
        {
            "office_id": office.pk,
            "channel_id": channel_id,
            "date": target_date.isoformat(),
        },
        separators=(",", ":"),
    )

    return {
        "type": "modal",
        "callback_id": "daily_report_submit",
        "private_metadata": metadata,
        "title": {"type": "plain_text", "text": "日報入力"},
        "submit": {"type": "plain_text", "text": "送信"},
        "close": {"type": "plain_text", "text": "キャンセル"},
        "blocks": blocks,
    }


def build_daily_report_prompt_blocks(office, channel_id, target_date, mentions):
    prompt_text = (
        f"{mentions}\n"
        f"{target_date:%m月%d日}の日報をお願いします。\n"
        "下のボタンから日報を入力してください。"
    )
    metadata = json.dumps(
        {
            "office_id": office.pk,
            "channel_id": channel_id,
            "date": target_date.isoformat(),
        },
        separators=(",", ":"),
    )
    return prompt_text, [
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": prompt_text},
        },
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "日報を書く"},
                    "action_id": "open_daily_report_modal",
                    "value": metadata,
                }
            ],
        },
    ]


class Command(BaseCommand):
    help = "事業所の管理者にSlackで日報の投稿を依頼する"

    def add_arguments(self, parser):
        parser.add_argument(
            "--office-id",
            type=int,
            required=True,
            help="対象事業所のID",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Slackへ送信せず、設定のみ確認する",
        )

    def handle(self, *args, **options):
        office_id = options["office_id"]

        office:Office = Office.objects.filter(pk=office_id).first()
        if office is None:
            raise CommandError("指定された事業所がありません。")

        channel_id = (office.channel or "").strip()
        if not channel_id:
            raise CommandError("事業所のSlackチャンネルIDが未設定です。")

        # その事業所の有効な管理者を対象とする
        admins_zim = list(
            Staff.objects.filter(
                office=office,
                is_active=True,
                can_delete=True,
            ).values_list("slack_user_id", flat=True)
        )

        if not admins_zim:
            raise CommandError("対象事業所に有効な管理者がいません。")

        slack_ids = [(value or "").strip() for value in admins_zim]

        if any(not re.fullmatch(r"[UW][A-Z0-9]+", value) for value in slack_ids):
            raise CommandError(
                "管理者のSlackユーザーIDが未設定、または形式が不正です。"
            )

        if len(set(slack_ids)) != len(slack_ids):
            raise CommandError("管理者のSlackユーザーIDが重複しています。")

        today = timezone.localdate()
        report_users = list(
            UseUser.objects.filter(
                assignments__date=today,
                assignments__is_daily_reporter=True,
                monthly_records__office=office,
                monthly_records__date__year=today.year,
                monthly_records__date__month=today.month,
            ).distinct()
        )

        if not report_users:
            self.stdout.write("対象の利用者が存在しない為正常終了")
            return

        if options["dry_run"]:
            self.stdout.write(
                self.style.SUCCESS(
                    f"設定確認OK: 事業所ID={office_id}, チャンネル={channel_id}, "
                    f"管理者={len(slack_ids)}名, 対象利用者={len(report_users)}名"
                )
            )
            return

        mentions = " ".join(f"<@{slack_id}>" for slack_id in slack_ids)
        text, blocks = build_daily_report_prompt_blocks(
            office, channel_id, today, mentions
        )

        try:
            sent = send_slack_message(office, channel_id, text, blocks=blocks)
        except TypeError:
            sent = send_slack_message(office, channel_id, text)

        if not sent:
            raise CommandError("Slackへの送信に失敗しました。")

        self.stdout.write(self.style.SUCCESS("日報の投稿依頼を送信しました。"))