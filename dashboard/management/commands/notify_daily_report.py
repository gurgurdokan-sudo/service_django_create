import json
import re

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from dashboard.models import Office, UseUser
from dashboard.services.daily_report_modal import get_daily_check_items
from dashboard.utils import send_slack_message, _get_scheduled_users_for_day
from employees.models import Staff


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


def _get_admin_mention_targets(office):
    """割り当てが無い日に催促を送る管理者スタッフ一覧を返す。"""
    return list(
        Staff.objects.filter(
            office=office,
            is_active=True,
            can_delete=True,
        )
        .exclude(slack_user_id__isnull=True)
        .exclude(slack_user_id="")
        .order_by("id")
    )


def get_daily_check_summary(office, target_date, user):
    """後方互換用：当日確認対象のラベル一覧を返す。"""
    return [item["label"] for item in get_daily_check_items(office, target_date, user)]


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
        scheduled_users = _get_scheduled_users_for_day(office, today)
        if not scheduled_users:
            self.stdout.write("対象の利用者が存在しない為正常終了")
            return

        report_users = list(
            UseUser.objects.filter(
                pk__in=[u.pk for u in scheduled_users],
                assignments__date=today,
                assignments__is_daily_reporter=True,
            ).distinct()
        )

        admin_targets = _get_admin_mention_targets(office)
        admin_mentions = " ".join(f"<@{s.slack_user_id}>" for s in admin_targets) or (
            " ".join(f"<@{slack_id}>" for slack_id in slack_ids)
        )

        if options["dry_run"]:
            self.stdout.write(
                self.style.SUCCESS(
                    f"設定確認OK: 事業所ID={office_id}, チャンネル={channel_id}, "
                    f"管理者={len(slack_ids)}名, 予定利用者={len(scheduled_users)}名, "
                    f"割当済={len(report_users)}名"
                )
            )
            return

        if not report_users:
            reminder_text = (
                f"{admin_mentions}\n"
                f"{today:%m月%d日} の日報担当割り当てがありません（予定あり: {len(scheduled_users)}名）。"
                "担当割り当てを確認するか、下のボタンから日報を入力してください。"
            )
            _, reminder_blocks = build_daily_report_prompt_blocks(
                office, channel_id, today, admin_mentions
            )
            reminder_blocks[0]["text"]["text"] = reminder_text
            try:
                sent = send_slack_message(office, channel_id, reminder_text, blocks=reminder_blocks)
            except TypeError:
                sent = send_slack_message(office, channel_id, reminder_text)
            if not sent:
                raise CommandError("Slackへの送信に失敗しました。")
            self.stdout.write(self.style.SUCCESS("担当未割当の催促を送信しました。"))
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