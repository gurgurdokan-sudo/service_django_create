"""Slackチャンネルの定型フォーマットメッセージを日報に取り込む管理コマンド

使い方:
    python manage.py sync_slack
    python manage.py sync_slack --days 2
    python manage.py sync_slack --dry-run
    python manage.py sync_slack --no-notify   # スキップ時のSlack通知を止める

前提:
    - Office.slack_channel_id に取り込み元チャンネルIDが入っていること
      （未設定の事業所はスキップする。JSONへのフォールバックはしない）
    - Office._slack_bot_token にBotトークンが入っていること
    - スタッフの slack_user_id が登録されていること

投稿フォーマット:
    利用者: ○○○○
    ご様子: （任意）
    報告: ...

注意:
    self.stderr.write はターミナル／cronログに出るだけでSlackには届かない。
    そのためスキップ・失敗は warnings に集め、最後にまとめて
    同じチャンネルへ chat.postMessage で通知する（dry-run時は通知しない）。
"""
import gzip
import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError

from dashboard.models import Office, UseUser
from diary.models import Entry

JST = timezone(timedelta(hours=9))
API_BASE = 'https://slack.com/api/'
TITLE_MAX = 80

FORMAT_PATTERN = re.compile(
    r'利用者\s*[:：]\s*(?P<user>[^\n]+)\s*\n'
    r'(?:ご様子\s*[:：]\s*(?P<impression>.*?)\s*\n)?'
    r'報告\s*[:：]\s*(?P<report>.+)',
    re.DOTALL,
)


def normalize_name(name):
    """氏名比較用の正規化（空白除去・敬称除去）"""
    name = re.sub(r'[\s　]+', '', name or '')
    return re.sub(r'(様|さん)$', '', name)

class _BearerRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, token):
        super().__init__()
        self.token = token

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is not None:
            parsed = urllib.parse.urlparse(new_req.full_url)
            if parsed.hostname and (
                parsed.hostname == 'files.slack.com'
                or parsed.hostname.endswith('.slack.com')
                or parsed.hostname.endswith('.slack-edge.com')
            ):
                new_req.add_header('Authorization', f'Bearer {self.token}')
        return new_req
class SlackClient:
    """urllib だけで動く最小限のSlack APIクライアント"""

    def __init__(self, token):
        self.token = token

    def call(self, method, **params):
        data = urllib.parse.urlencode(params).encode()
        req = urllib.request.Request(
            API_BASE + method,
            data=data,
            headers={
                'Authorization': f'Bearer {self.token}',
                # 大きい応答が途中で切れる環境があるため圧縮して受け取る
                'Accept-Encoding': 'gzip',
            },
        )
        payload = json.loads(self._read_with_retry(req, timeout=30).decode())
        if not payload.get('ok'):
            raise CommandError(
                f'Slack API {method} がエラーを返しました: {payload.get("error")}'
            )
        return payload

    @staticmethod
    def _read_with_retry(req, timeout, attempts=3):
        for attempt in range(1, attempts + 1):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as res:
                    body = res.read()
                    if res.headers.get('Content-Encoding') == 'gzip':
                        body = gzip.decompress(body)
                    return body
            except (http.client.IncompleteRead, urllib.error.URLError, OSError):
                if attempt == attempts:
                    raise
                time.sleep(2 * attempt)
        raise RuntimeError('リトライに失敗しました')

    def download(self, url):
        """url_private / url_private_download からファイルをダウンロードする"""
        opener = urllib.request.build_opener(_BearerRedirectHandler(self.token))
        req = urllib.request.Request(
            url, headers={'Authorization': f'Bearer {self.token}'}
        )
        return self._read_with_retry_opener(opener, req, timeout=60)

    @staticmethod
    def _read_with_retry_opener(opener, req, timeout, attempts=3):
        for attempt in range(1, attempts + 1):
            try:
                with opener.open(req, timeout=timeout) as res:
                    body = res.read()
                    if res.headers.get('Content-Encoding') == 'gzip':
                        body = gzip.decompress(body)
                    content_type = (res.headers.get('Content-Type') or '').lower()
                    if 'text/html' in content_type and body.lstrip().startswith(b'<'):
                        raise OSError('HTML応答が返されました（認証または権限不足の可能性）')
                    return body
            except (http.client.IncompleteRead, urllib.error.URLError, OSError):
                if attempt == attempts:
                    raise
                time.sleep(2 * attempt)
        raise RuntimeError('リトライに失敗しました')


class Command(BaseCommand):
    help = '全事務所のSlackチャンネルから定型フォーマットのメッセージを日報に取り込む'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=1,
            help='何日前まで遡って取得するか（デフォルト: 1＝当日運用向け）',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='取り込まずに対象メッセージを表示するだけ（Slack通知もしない）',
        )
        parser.add_argument(
            '--no-notify',
            action='store_true',
            help='スキップ・失敗があってもSlackへ通知しない',
        )

    def handle(self, *args, **options):
        staff = get_user_model()
        offices = Office.objects.all().order_by('id')

        if not offices.exists():
            self.stdout.write('対象の事業所がありません。')
            return

        total_created = total_skipped = 0

        office: Office
        for office in offices:
            warnings = []

            token = getattr(office, '_slack_bot_token', None)
            if not token:
                self.warn(warnings, f'[事業所ID={office.pk}] Slack Botトークンが未設定です。')
                continue

            channel_id = office.channel
            if not channel_id:
                self.warn(warnings, f'[事業所ID={office.pk}] チャンネルIDが未設定です。')
                continue

            client = SlackClient(token)

            # 事務所に紐づく slack_user_id を設定済みのスタッフ（辞書）
            staff_by_slack_id = {
                s.slack_user_id: s
                for s in staff.objects.filter(
                    office=office,
                    is_active=True,
                ).exclude(slack_user_id__isnull=True).exclude(slack_user_id='')
            }
            if not staff_by_slack_id:
                self.warn(
                    warnings,
                    f'[事業所ID={office.pk}] SlackユーザーIDが登録された有効なスタッフがいません。',
                )
                self.notify(client, channel_id, warnings, options)
                continue

            try:
                messages = self.fetch_messages(client, channel_id, options['days'])
            except CommandError as e:
                self.warn(warnings, f'[事業所ID={office.pk}] {e}')
                self.notify(client, channel_id, warnings, options)
                continue

            targets = [
                m for m in messages
                if m.get('user') in staff_by_slack_id
                and m.get('type') == 'message'
                and not m.get('subtype')
                and m.get('text', '').strip()
                # APIトークン等の機密文字列を含むメッセージは日報にしない
                and not re.search(r'xox[a-z]-[0-9A-Za-z-]+', m.get('text', ''))
            ]

            # --- 一時デバッグ出力 ---
            self.stdout.write(
                f'[debug] office={office.pk} channel={channel_id} '
                f'fetched={len(messages)} targets={len(targets)} '
                f'registered_users={list(staff_by_slack_id.keys())}'
            )
            for m in messages:
                self.stdout.write(
                    f"[debug] user={m.get('user')} subtype={m.get('subtype')} "
                    f"text={m.get('text', '')[:40]!r}"
                )
            # ------------------------

            created = skipped = 0
            for msg in sorted(targets, key=lambda m: m['ts']):
                if Entry.objects.filter(slack_ts=msg['ts']).exists():
                    skipped += 1
                    continue

                raw_text = msg.get('text', '').replace('`', '').strip()
                parsed = self.parse_report(raw_text)
                if not parsed:
                    # フォーマット外の投稿は取り込まない（通常の会話も混ざるため通知もしない）
                    skipped += 1
                    continue

                staff = staff_by_slack_id[msg['user']]
                posted_at = datetime.fromtimestamp(float(msg['ts']), tz=JST)

                report_users = list(
                    UseUser.objects.filter(
                        assignments__employee=staff,
                        assignments__date=posted_at.date(),
                        assignments__is_daily_reporter=True,
                        monthly_records__office=office,
                        monthly_records__date__year=posted_at.year,
                        monthly_records__date__month=posted_at.month,
                    ).distinct()[:2]
                )

                if len(report_users) != 1:
                    self.warn(
                        warnings,
                        f'{posted_at:%Y-%m-%d} <@{msg["user"]}> の日報担当利用者を'
                        f'一意に特定できません（{len(report_users)}件）。'
                        '割り当てを確認してください。',
                    )
                    skipped += 1
                    continue

                report_user:UseUser = report_users[0]

                # フォーマットに書かれた利用者名と割り当て先が一致するか検証する
                if normalize_name(parsed['user']) != normalize_name(report_user.name):
                    self.warn(
                        warnings,
                        f'{posted_at:%Y-%m-%d} <@{msg["user"]}> の投稿は、'
                        '記載された利用者名が割り当てと一致しないため'
                        '取り込みませんでした。氏名の書き間違いがないか確認してください。',
                    )
                    skipped += 1
                    continue

                body_parts = [f'利用者: {parsed["user"]}']
                if parsed['impression']:
                    body_parts.append(f'ご様子: {parsed["impression"]}')
                body_parts.append(f'報告: {parsed["report"]}')
                body = '\n'.join(body_parts)

                first_line = parsed['report'].splitlines()[0].strip() or parsed['user']
                title = (
                    (first_line[:TITLE_MAX - 1] + '…')
                    if len(first_line) > TITLE_MAX
                    else first_line
                )

                if options['dry_run']:
                    self.stdout.write(
                        f'[dry-run] [事業所ID={office.pk}] '
                        f'{posted_at:%Y-%m-%d %H:%M} {staff} -> {report_user}: {title}'
                    )
                    created += 1
                    continue

                entry = Entry.objects.create(
                    user=report_user,
                    date=posted_at.date(),
                    title=title,
                    body=body,
                    slack_ts=msg['ts'],
                )
                image_warning = self.attach_image(client, entry, msg)
                if image_warning:
                    self.warn(
                        warnings,
                        f'{posted_at:%Y-%m-%d} <@{msg["user"]}> の日報は取り込みましたが、'
                        f'画像の取得に失敗しました（{image_warning}）。'
                        '画像は手動で添付してください。',
                    )
                self.stdout.write(
                    f'取り込み [事業所ID={office.pk}]: '
                    f'{posted_at:%Y-%m-%d %H:%M} {staff} -> {report_user}: {title}'
                )
                created += 1

            total_created += created
            total_skipped += skipped
            self.notify(client, channel_id, warnings, options)

        prefix = '[dry-run] ' if options['dry_run'] else ''
        self.stdout.write(
            self.style.SUCCESS(
                f'{prefix}完了: 新規 {total_created} 件 / スキップ {total_skipped} 件'
            )
        )

    def warn(self, warnings, message):
        """ログ（stderr）に出しつつ、Slack通知用にも集める"""
        self.stderr.write(message)
        warnings.append(message)

    def notify(self, client, channel_id, warnings, options):
        """スキップ・失敗をまとめてSlackチャンネルへ通知する"""
        if not warnings or options['dry_run'] or options['no_notify']:
            return
        text = (
            ':warning: 日報の自動取り込みで確認が必要なものがあります。\n'
            + '\n'.join(f'・{w}' for w in warnings)
        )
        try:
            client.call('chat.postMessage', channel=channel_id, text=text)
        except CommandError as e:
            # 通知自体の失敗で取り込み結果を失わないよう、ログにだけ残す
            self.stderr.write(f'Slackへの警告通知に失敗しました: {e}')


    def parse_report(self, text):
        """定型フォーマット（利用者・ご様子・報告）をパースする。一致しない場合は None"""
        match = FORMAT_PATTERN.search(text)
        if not match:
            return None
        return {
            'user': match.group('user').strip(),
            'impression': (match.group('impression') or '').strip(),
            'report': match.group('report').strip(),
        }

    def fetch_messages(self, client, channel_id, days):
        oldest = (datetime.now(tz=JST) - timedelta(days=days)).timestamp()
        messages = []
        cursor = None
        while True:
            params = {
                'channel': channel_id,
                'oldest': f'{oldest:.6f}',
                # 大きい応答は途中で切れる環境があるため1ページを絞り、cursorで辿る
                'limit': 15,
            }
            if cursor:
                params['cursor'] = cursor
            res = client.call('conversations.history', **params)
            messages.extend(res.get('messages', []))
            cursor = res.get('response_metadata', {}).get('next_cursor')
            if not cursor:
                break
        return messages

    def attach_image(self, client, entry, msg):
        """メッセージ添付の最初の画像をEntryに保存する。失敗したら理由を返す"""
        for f in msg.get('files', []):
            if not f.get('mimetype', '').startswith('image/'):
                continue
            url = f.get('url_private_download') or f.get('url_private')
            if not url:
                return '画像URLが取得できませんでした'
            try:
                data = client.download(url)
                name = f.get('name') or f'slack_{msg["ts"]}.png'
                entry.image.save(name, ContentFile(data), save=True)
            except (urllib.error.URLError, OSError) as e:
                return str(e)
            break
        return None