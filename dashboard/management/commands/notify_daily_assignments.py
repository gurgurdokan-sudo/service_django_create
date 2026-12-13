import logging

from django.core.management.base import BaseCommand
from django.utils import timezone

from dashboard.models import Office
from dashboard.utils import get_users_scheduled_on, send_slack_message
from employees.models import Employee

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "今日の利用予定をSlackに通知する"

    def handle(self, *args, **options):
        target_date = timezone.localdate()
        logger.info("日次担当通知バッチを開始します (対象日: %s)", target_date)
        sent = 0
        failed = 0

        office: Office
        for office in Office.objects.all():
            channel_id = getattr(office, "channel", "")
            if not channel_id:
                logger.info(
                    "Slackチャンネル未設定のためスキップしました: %s (ID: %s)",
                    office.name,
                    office.pk,
                )
                continue

            target_users = get_users_scheduled_on(target_date, office)
            text = "\n".join(
                f"・{user} の予定があります" for user in target_users
            ) or "本日の利用予定はありません。"

            # 選択肢は自事業所の有効なスタッフに限定
            staff_members = Employee.objects.filter(
                office=office,
                is_active=True,
                is_superuser=False,
            )
            logger.info(
                "通知データを構築しました: %s (利用予定: %d名, 対象スタッフ: %d名, channel: %s)",
                office.name,
                len(target_users),
                staff_members.count(),
                channel_id,
            )

            blocks = build_assignment_blocks(target_users, staff_members, target_date)
            try:
                resource = send_slack_message(office, channel_id, text, blocks=blocks)
            except Exception:
                failed += 1
                logger.exception(
                    "Slack通知の送信中に予期しない例外が発生しました: %s (ID: %s, channel: %s)",
                    office.name,
                    office.pk,
                    channel_id,
                )
                self.stderr.write(f"通知に失敗しました: {office.name}")
                continue

            if resource:
                sent += 1
                logger.info(
                    "Slack通知に成功しました: %s (ID: %s, channel: %s)",
                    office.name,
                    office.pk,
                    channel_id,
                )
                self.stdout.write(f"通知しました: {office.name}")
            else:
                failed += 1
                logger.error(
                    "Slack通知に失敗しました: %s (ID: %s, channel: %s)",
                    office.name,
                    office.pk,
                    channel_id,
                )
                self.stderr.write(f"通知に失敗しました: {office.name}")

        if failed > 0:
            logger.error(
                "日次担当通知バッチが完了しました (成功: %d事業所, 失敗: %d事業所)",
                sent,
                failed,
            )
        else:
            logger.info(
                "日次担当通知バッチが正常に完了しました (成功: %d事業所)",
                sent,
            )

        self.stdout.write(self.style.SUCCESS(f"完了: {sent}事業所"))


def build_assignment_blocks(target_users, staff_members, target_date):
    staff_options = [
        {
            "text": {
                "type": "plain_text",
                "text": str(staff)[:75],
            },
            "value": str(staff.pk),  # 保存時に使う従業員ID
        }
        for staff in staff_members
    ]

    blocks = [{
        "type": "header",
        "text": {
            "type": "plain_text",
            "text": f"{target_date:%Y年%m月%d日} の担当者を選択",
        },
    }]

    for user in target_users:
        blocks.append({
            "type": "section",
            "block_id": f"user_{user.pk}",  # 利用者IDを保存時に識別
            "text": {
                "type": "mrkdwn",
                "text": f"*{user}*",
            },
            "accessory": {
                "type": "multi_static_select",
                "action_id": "select_assignees",
                "placeholder": {
                    "type": "plain_text",
                    "text": "担当スタッフを選択",
                },
                "options": staff_options,
            },
        })

    blocks.append({
        "type": "actions",
        "elements": [{
            "type": "button",
            "action_id": "save_assignments",
            "value": target_date.isoformat(),
            "text": {"type": "plain_text", "text": "担当を保存"},
            "style": "primary",
        }],
    })
    return blocks