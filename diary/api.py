import mimetypes
import re
from datetime import datetime, time
from zoneinfo import ZoneInfo

from django.db.models import Case, DateTimeField, Q, Value, When
from django.db.models.functions import Coalesce
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from diary.models import Entry

JST = ZoneInfo('Asia/Tokyo')

# 本文中の「利用者: ○○」行を除去するパターン（全角・半角コロン対応）
USER_LINE_PATTERN = re.compile(r'^\s*利用者\s*[:：].*?(?:\r?\n|$)', re.MULTILINE)


def _strip_user_line(body: str) -> str:
    if not body:
        return ''
    return USER_LINE_PATTERN.sub('', body).strip()


def _entry_date_to_dt(entry: Entry) -> datetime:
    return timezone.make_aware(datetime.combine(entry.date, time.min), JST)


def _public_office_id(request):
    raw = request.query_params.get('office') if hasattr(request, 'query_params') else request.GET.get('office')
    if raw:
        try:
            return int(raw)
        except (TypeError, ValueError):
            return -1
    from dashboard.models import Office
    first = Office.objects.order_by('id').values_list('id', flat=True).first()
    return first


@api_view(['GET'])
@permission_classes([AllowAny])
def public_entries(request):
    has_created_at = any(f.name == 'created_at' for f in Entry._meta.get_fields())

    qs = Entry.objects.filter(is_public=True).filter(office_id=_public_office_id(request)).exclude(
        Q(image__isnull=True) | Q(image='')
    )

    if has_created_at:
        qs = qs.annotate(
            effective_published_at=Coalesce('published_at', 'created_at')
        )
    else:
        # created_at が無い場合の暫定フォールバック（Entry.date のJST 0:00）
        fallback_dt = Value(datetime(1970, 1, 1, 0, 0, tzinfo=JST), output_field=DateTimeField())
        qs = qs.annotate(
            effective_published_at=Coalesce(
                'published_at',
                Case(
                    When(date__isnull=False, then=fallback_dt),
                    default=fallback_dt,
                    output_field=DateTimeField(),
                ),
            )
        )

    qs = qs.filter(office_id=_public_office_id(request))
    entries = list(qs.order_by('-effective_published_at', '-date', '-id')[:8])

    data = []
    entry: Entry
    for entry in entries:
        published_dt = entry.published_at or (
            entry.created_at if has_created_at and entry.created_at else _entry_date_to_dt(entry)
        )
        image_url = request.build_absolute_uri(
            reverse('diary:public_image', kwargs={'pk': entry.pk})
        )
        data.append({
            'id': entry.pk,
            'date': entry.date.isoformat(),
            'title': entry.title,
            'body': _strip_user_line(entry.body),
            'image_url': image_url,
            'published_at': timezone.localtime(published_dt, JST).isoformat(),
            'updated_at': timezone.localtime(entry.updated_at, JST).isoformat(),
        })
    return Response(data)


def public_entry_image(request, pk):
    """公開フラグがONかつ画像ありの日報の画像のみ返す（非公開・画像なしは404）"""
    entry: Entry
    entry = get_object_or_404(
        Entry.objects.exclude(Q(image__isnull=True) | Q(image='')),
        pk=pk,
        is_public=True,
        office_id=_public_office_id(request),
    )

    try:
        file_handle = entry.image.open('rb')
    except FileNotFoundError:
        raise Http404('画像ファイルが見つかりません。')

    content_type, _ = mimetypes.guess_type(entry.image.name)
    return FileResponse(file_handle, content_type=content_type or 'application/octet-stream')