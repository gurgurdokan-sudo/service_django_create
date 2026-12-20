import json
import re
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db.models import QuerySet
from django.utils import timezone

from dashboard.models import Office, UseUser, AddOnService, OfficeAddOnSetting
from dashboard.utils import send_slack_message
from diary.models import Entry
from employees.models import Staff


def get_extra_addon_options(office):
    """予定外加算として追加できる加算・諸費用の選択肢を返す（Slack上限: 100件）。"""
    settings_qs:QuerySet[OfficeAddOnSetting] = (
        OfficeAddOnSetting.objects.filter(
            office=office,
            is_enabled=True,
            is_archived=False,
        )
        .select_related("addon")
        .order_by("addon__service_code", "addon__id")
    )
    addons = [s.addon for s in settings_qs if s.addon_id]
    if not addons:
        addons = list(AddOnService.objects.order_by("service_code", "id")[:100])

    options = []
    for addon in addons[:100]:
        prefix = "諸費用" if getattr(addon, "insurance_type", "") == "self_pay" else "加算"
        label = f"{prefix}: {addon.service_name}"[:75]
        options.append({
            "text": {"type": "plain_text", "text": label},
            "value": str(addon.pk),
        })
    return options

def _extract_addon_ids_from_pattern(addon_pattern):
    """record.addon_pattern から加算IDのリストを抽出する。"""
    if not addon_pattern:
        return []

    raw_ids = []
    if isinstance(addon_pattern, dict):
        raw_ids = list(addon_pattern.keys())
    elif isinstance(addon_pattern, (list, tuple, set)):
        raw_ids = list(addon_pattern)
    else:
        return []

    ids = []
    for raw_id in raw_ids:
        try:
            addon_id = int(raw_id)
        except (TypeError, ValueError):
            continue
        if addon_id > 0:
            ids.append(addon_id)
    return ids


def _collect_addon_entries_for_day(record, plans, day_key):
    """実績（all_addons）と予定（addon_pattern × 当日schedule_json=='1'）から加算を収集する。"""
    collected = {}

    # 既存の実績ベース集計（事前流し込み分を含む）
    for item in (getattr(record, "all_addons", {}) or {}).values():
        addon = item.get("addon")
        if addon is None:
            continue
        days = {str(d) for d in (item.get("days") or [])}
        if day_key in days:
            collected[addon.pk] = addon

    #  予定側：当日に schedule_json == '1' の plan があれば addon_pattern を確認対象に追加
    has_scheduled_day = False
    for plan in plans:
        schedule = getattr(plan, "schedule_dict", None)
        if not isinstance(schedule, dict):
            schedule = getattr(plan, "schedule_json", None) or {}
        if schedule.get(day_key) == "1":
            has_scheduled_day = True
            break

    if has_scheduled_day:
        pattern_ids = _extract_addon_ids_from_pattern(getattr(record, "addon_pattern", None))
        missing_ids = [addon_id for addon_id in pattern_ids if addon_id not in collected]
        if missing_ids:
            for addon in AddOnService.objects.filter(pk__in=missing_ids):
                collected[addon.pk] = addon

    return collected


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


def get_daily_check_items(office, target_date, user):
    """指定利用者の当日確認対象（基本サービス・加算・諸費用）を重複なく返す。"""
    if user is None:
        return []

    record = (
        user.monthly_records.filter(
            office=office,
            date__year=target_date.year,
            date__month=target_date.month,
        )
        .prefetch_related("plans")
        .first()
    )
    if record is None:
        return []

    day_key = str(target_date.day)
    plans = list(record.plans.all())
    scheduled_plan = next(
        (p for p in plans if p.schedule_dict.get(day_key) == "1"),
        plans[0] if plans else None,
    )
    primary_plan_id = scheduled_plan.pk if scheduled_plan else None
    items = []

    for plan in plans:
        schedule = getattr(plan, "schedule_dict", {}) or {}
        actual = getattr(plan, "actual_dict", {}) or {}
        day_actual = actual.get(day_key) if isinstance(actual.get(day_key), dict) else {}

        is_scheduled = schedule.get(day_key) == "1"
        is_actual_main = day_actual.get("main") == "1"
        if is_scheduled or is_actual_main:
            items.append({
                "key": f"plan:{plan.pk}",
                "kind": "plan",
                "plan_id": plan.pk,
                "label": f"基本サービス: {plan.service_name}（{plan.unit}単位）",
                "checked": is_actual_main,
            })

    addon_map = _collect_addon_entries_for_day(record, plans, day_key)
    for addon_id, addon in addon_map.items():
        addon_id_str = str(addon_id)
        has_actual_addon = any(
            isinstance((getattr(p, "actual_dict", {}) or {}).get(day_key), dict)
            and addon_id_str in (
                ((getattr(p, "actual_dict", {}) or {}).get(day_key) or {}).get("addon") or {}
            )
            for p in plans
        )
        label_prefix = (
            "諸費用"
            if getattr(addon, "insurance_type", "") == "self_pay"
            else "加算"
        )
        items.append({
            "key": f"addon:{addon_id}",
            "kind": "addon",
            "plan_id": primary_plan_id,
            "addon_id": addon_id,
            "addon_name": addon.service_name,
            "label": f"{label_prefix}: {addon.service_name}",
            "checked": has_actual_addon,
        })

    return items


def get_daily_check_summary(office, target_date, user):
    """後方互換用：当日確認対象のラベル一覧を返す。"""
    return [item["label"] for item in get_daily_check_items(office, target_date, user)]


def build_daily_report_modal(
    office,
    channel_id,
    target_date,
    assigned_users,
    selected_user=None,
    check_items=None,
    initial_title="",
    initial_body="",
    initial_mood=None,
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
    mood_element: dict[str, Any] = {
        "type": "static_select",
        "action_id": "mood_select",
        "options": mood_options,
    }
    if initial_mood is not None:
        matched_mood = next(
            (opt for opt in mood_options if opt["value"] == str(initial_mood)),
            None,
        )
        if matched_mood:
            mood_element["initial_option"] = matched_mood

    title_element = {
        "type": "plain_text_input",
        "action_id": "title_input",
    }
    if initial_title:
        title_element["initial_value"] = initial_title[:80]

    body_element = {
        "type": "plain_text_input",
        "action_id": "body_input",
        "multiline": True,
    }
    if initial_body:
        body_element["initial_value"] = initial_body

    resolved_items = (
        check_items
        if check_items is not None
        else get_daily_check_items(office, target_date, selected_user)
    )

    blocks = [
        {
            "type": "input",
            "block_id": "user_block",
            "dispatch_action": True,
            "label": {"type": "plain_text", "text": "利用者"},
            "element": user_element,
        },
    ]

    if selected_user is None:
        blocks.append({
            "type": "section",
            "block_id": "schedule_summary_block",
            "text": {
                "type": "mrkdwn",
                "text": "*当日の確認対象*\n利用者を選択すると確認項目が表示されます。",
            },
        })
    elif resolved_items:
        checkbox_options = [
            {
                "text": {"type": "plain_text", "text": item["label"][:75]},
                "value": item["key"],
            }
            for item in resolved_items
        ]
        initial_options = [
            opt
            for opt, item in zip(checkbox_options, resolved_items)
            if item.get("checked")
        ]
        checkbox_element = {
            "type": "checkboxes",
            "action_id": "check_select",
            "options": checkbox_options,
        }
        if initial_options:
            checkbox_element["initial_options"] = initial_options

        blocks.append({
            "type": "input",
            "block_id": "check_block",
            "optional": True,
            "label": {"type": "plain_text", "text": f"当日確認対象（{selected_user.name}）"},
            "element": checkbox_element,
        })
    else:
        blocks.append({
            "type": "section",
            "block_id": "schedule_summary_block",
            "text": {
                "type": "mrkdwn",
                "text": f"*当日の確認対象（{selected_user.name}）*\n該当日の基本サービス・加算・諸費用はありません。",
            },
        })

    blocks.extend([
        {
            "type": "input",
            "block_id": "title_block",
            "label": {"type": "plain_text", "text": "タイトル"},
            "element": title_element,
        },
        {
            "type": "input",
            "block_id": "body_block",
            "label": {"type": "plain_text", "text": "ご様子・報告"},
            "element": body_element,
        },
    ])

    extra_addon_options = get_extra_addon_options(office)
    if extra_addon_options:
        blocks.append({
            "type": "input",
            "block_id": "extra_addon_block",
            "optional": True,
            "label": {"type": "plain_text", "text": "予定外加算・諸費用の追加"},
            "element": {
                "type": "multi_static_select",
                "action_id": "extra_addon_select",
                "placeholder": {"type": "plain_text", "text": "追加する加算・諸費用を選択"},
                "options": extra_addon_options,
            },
        })

    if mood_options:
        blocks.append({
            "type": "input",
            "block_id": "mood_block",
            "label": {"type": "plain_text", "text": "気分"},
            "element": mood_element,
        })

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