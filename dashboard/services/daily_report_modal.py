import json
from typing import Any

from django.db.models import QuerySet

from diary.models import Entry
from dashboard.models import AddOnService, OfficeAddOnSetting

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

    resolved_items = [
        item
        if isinstance(item, dict)
        else {"key": f"legacy:{idx}", "label": str(item), "checked": False}
        for idx, item in enumerate(resolved_items or [])
    ]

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
        plan_items = [item for item in resolved_items if item.get("kind") == "plan"]
        addon_items = [item for item in resolved_items if item.get("kind") == "addon"]
        basic_options = []
        initial_basic_option = None
        scheduled_basic_option = None
        for item in plan_items[:10]:
            option = {
                "text": {"type": "plain_text", "text": item["label"][:75]},
                "value": item["key"][:75],
            }
            basic_options.append(option)
            if initial_basic_option is None and item.get("checked"):
                initial_basic_option = option
            if scheduled_basic_option is None and item.get("is_scheduled"):
                scheduled_basic_option = option
        if basic_options:
            if initial_basic_option is None:
                initial_basic_option = scheduled_basic_option or basic_options[0]
            blocks.append({
                "type": "input",
                "block_id": "basic_block",
                "label": {"type": "plain_text", "text": f"基本サービス（{selected_user.name}）"},
                "element": {
                    "type": "radio_buttons",
                    "action_id": "basic_select",
                    "options": basic_options,
                    "initial_option": initial_basic_option,
                },
            })
        checkbox_options = []
        initial_options = []
        for item in addon_items[:10]:
            option = {
                "text": {"type": "plain_text", "text": item["label"][:75]},
                "value": item["key"][:75],
            }
            checkbox_options.append(option)
            if item.get("checked"):
                initial_options.append(option)
        if checkbox_options:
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
                "label": {"type": "plain_text", "text": f"加算・諸費用（{selected_user.name}）"},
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
        if plan.can_edit_day(target_date.day):
            items.append({
                "key": f"plan:{plan.pk}",
                "kind": "plan",
                "plan_id": plan.pk,
                "label": f"基本サービス: {plan.service_name}（{plan.unit}単位）",
                "checked": is_actual_main,
                "is_scheduled": is_scheduled,
            })

    addon_map = collect_addon_entries_for_day(record, plans, day_key)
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
    seen_pks = set()
    for addon in addons:
        if addon.pk in seen_pks:
            continue
        seen_pks.add(addon.pk)
        if len(options) >= 100:
            break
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


def collect_addon_entries_for_day(record, plans, day_key):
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


def get_daily_check_summary(office, target_date, user):
    """後方互換用：当日確認対象のラベル一覧を返す。"""
    return [item["label"] for item in get_daily_check_items(office, target_date, user)]
