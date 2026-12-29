import csv
import io
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from dashboard.models import AddOnService
from employees.permissions import delete_permission_required

COLUMNS = ['service_type_code','service_code','type','unit','rate','service_name','price','category','is_tax','insurance_type','apply_unit','medical_deduction','valid_from']
EXAMPLE = ['78','6120','fixed','10','','例:加算名','','other','false','care','daily','false','2026-04-01']


def _parse_bool(value):
    v = str(value).strip().lower()
    if v in ('true','1','yes'):
        return True
    if v in ('false','0','no',''):
        return False
    raise ValueError(f'真偽値が不正です: {value}')


def _parse_row(row):
    def get(key):
        return (row.get(key) or '').strip()
    valid_from = None
    if get('valid_from'):
        valid_from = datetime.strptime(get('valid_from'), '%Y-%m-%d').date()
    return {
        'service_type_code': get('service_type_code'),
        'service_code': get('service_code') or None,
        'type': get('type') or 'fixed',
        'unit': int(get('unit')) if get('unit') else None,
        'rate': Decimal(get('rate')) if get('rate') else None,
        'service_name': get('service_name'),
        'price': int(get('price')) if get('price') else None,
        'category': get('category') or 'other',
        'is_tax': _parse_bool(get('is_tax')),
        'insurance_type': get('insurance_type') or 'care',
        'apply_unit': get('apply_unit') or 'daily',
        'medical_deduction': _parse_bool(get('medical_deduction')),
        'valid_from': valid_from,
    }


def import_addon_csv(text):
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None or [h.strip() for h in reader.fieldnames] != COLUMNS:
        raise ValueError('CSVのヘッダーが不正です: ' + ','.join(COLUMNS))
    rows, errors = [], []
    for lineno, row in enumerate(reader, start=2):
        if not any((v or '').strip() for v in row.values()):
            continue
        try:
            data = _parse_row(row)
            if data['service_name'].startswith('例:'):
                raise ValueError('記入例の行は取り込めません。実際の加算に書き換えてください')
            if not data['service_code']:
                raise ValueError('service_code は必須です')
            if not data['service_type_code'] or not data['service_name']:
                raise ValueError('service_type_code と service_name は必須です')
            rows.append(data)
        except (ValueError, InvalidOperation) as exc:
            errors.append(f'{lineno}行目: {exc}')
    if errors:
        raise ValueError('\n'.join(errors))
    created = updated = 0
    try:
        with transaction.atomic():
            for data in rows:
                lookup = {'service_type_code': data['service_type_code'], 'service_code': data['service_code'], 'valid_from': data['valid_from']}
                if data['service_code'] in ('0', '', None):
                    lookup['service_name'] = data['service_name']
                obj = AddOnService.objects.filter(**lookup).order_by('id').first()
                if obj is None:
                    AddOnService.objects.create(**data); created += 1
                else:
                    for key, value in data.items():
                        setattr(obj, key, value)
                    obj.save(); updated += 1
    except IntegrityError as exc:
        raise ValueError(f'データベースへの保存に失敗しました: {exc}') from exc
    return created, updated


@delete_permission_required
@require_POST
def addon_csv_import(request):
    upload = request.FILES.get('addon_csv')
    if not upload:
        output = io.StringIO(); writer = csv.writer(output)
        writer.writerow(COLUMNS); writer.writerow(EXAMPLE)
        response = HttpResponse(output.getvalue(), content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="addon_import_format.csv"'
        return response
    try:
        text = upload.read().decode('utf-8-sig')
        created, updated = import_addon_csv(text)
    except (ValueError, UnicodeDecodeError) as exc:
        messages.error(request, f'加算CSV取り込みに失敗しました: {exc}')
        return redirect('dashboard:user_list')
    messages.success(request, f'加算CSVを取り込みました（新規{created}件 / 更新{updated}件）')
    return redirect('dashboard:user_list')
