import logging

from django.core.management.base import BaseCommand
from django.utils import timezone

from dashboard.models import Office
from dashboard.utils import get_users_scheduled_on, send_slack_message
from employees.models import Assignment, Employee

logger = logging.getLogger(__name__)

# 今日は来ない（予定クリア）を表す値
CLEAR_SCHEDULE_OPTION_VALUE = "__clear_schedule__"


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

            try:
                blocks = build_assignment_blocks(
                    target_users,
                    staff_members,
                    target_date,
                    office,
                )
                resource = send_slack_message(office, channel_id, text, blocks=blocks)
            except (TypeError, ValueError):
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


def build_assignment_blocks(target_users, staff_members, target_date, office):
    target_users = list(target_users)
    staff_members = list(staff_members)

    # Slackの選択肢と、IDから選択肢を引くための辞書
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
    options_by_id = {option["value"]: option for option in staff_options}

    if target_users and not staff_options:
        raise ValueError("選択可能なスタッフがいません。")

    clear_option = {
        "text": {"type": "plain_text", "text": "今日は来ない（予定クリア）"},
        "value": CLEAR_SCHEDULE_OPTION_VALUE,
    }
    select_options = [clear_option, *staff_options]
    if len(select_options) > 100:
        raise ValueError("スタッフの選択肢がSlackの上限を超えています。")

    # 当日の既存日報担当を、利用者IDごとにまとめる
    assigned_by_user = {user.pk: [] for user in target_users}

    assignments = Assignment.objects.filter(
        date=target_date,
        user_id__in=assigned_by_user.keys(),
        employee__office=office,
        is_daily_reporter=True,
    ).values_list("user_id", "employee_id")

    for user_id, employee_id in assignments:
        option = options_by_id.get(str(employee_id))

        if option is None:
            # 無効なスタッフなど、選択肢にない既存担当を黙って未選択にしない
            raise ValueError(
                "既存の日報担当に選択肢へ表示できないスタッフがいます。"
            )

        assigned_by_user[user_id].append(option)

    blocks = [{
        "type": "header",
        "text": {
            "type": "plain_text",
            "text": f"{target_date:%Y年%m月%d日} の担当者を選択",
        },
    }]

    for user in target_users:
        select = {
            "type": "multi_static_select",
            "action_id": "select_assignees",
            "placeholder": {
                "type": "plain_text",
                "text": "担当スタッフを選択",
            },
            "options": select_options,
        }

        # 既存担当がいる場合は選択済みで表示する
        initial_options = assigned_by_user[user.pk]
        if initial_options:
            select["initial_options"] = initial_options

        blocks.append({
            "type": "section",
            "block_id": f"user_{user.pk}",  # 利用者IDを保存時に識別
            "text": {
                "type": "mrkdwn",
                "text": f"*{user}*",
            },
            "accessory": select,
        })

    blocks.append({
        "type": "actions",
        "elements": [{
            "type": "button",
            "action_id": "save_assignments",
            "value": target_date.isoformat(),
            "text": {
                "type": "plain_text",
                "text": "担当を保存",
            },
            "style": "primary",
        }],
    })

    return blocks