import re

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from dashboard.models import Office
from dashboard.utils import send_slack_message
from employees.models import Staff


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
            "--channel-id",
            required=True,
            help="日報を投稿するSlackチャンネルのID",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Slackへ送信せず、設定のみ確認する",
        )

    def handle(self, *args, **options):
        office_id = options["office_id"]
        channel_id = options["channel_id"].strip()

        # SlackのチャンネルIDを指定する。チャンネル名ではない。
        if not re.fullmatch(r"[CG][A-Z0-9]+", channel_id):
            raise CommandError("チャンネルIDの形式を確認してください。")

        office = Office.objects.filter(pk=office_id).first()
        if office is None:
            raise CommandError("指定された事業所がありません。")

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
        mentions = " ".join(f"<@{slack_id}>" for slack_id in slack_ids)

        text = (
            f"{mentions}\n"
            f"{today:%m月%d日}の日報をお願いします。\n"
            "このチャンネルに感想・報告と写真1枚を投稿してください。"
        )

        if options["dry_run"]:
            self.stdout.write(
                self.style.SUCCESS(
                    f"設定確認OK: 事業所ID={office_id}, 管理者={len(slack_ids)}名"
                )
            )
            return

        if not send_slack_message(office, channel_id, text):
            raise CommandError("Slackへの送信に失敗しました。")

        self.stdout.write(self.style.SUCCESS("日報の投稿依頼を送信しました。"))