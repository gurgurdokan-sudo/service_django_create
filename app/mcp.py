import hmac, json, os
from datetime import date
from django.conf import settings
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_not_required

def _tokens():
    raw = getattr(settings, 'MCP_API_TOKENS', None) or os.environ.get('MCP_API_TOKENS', '')
    if isinstance(raw, dict):
        return raw
    try:
        data = json.loads(raw) if raw else {}
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def _auth(request):
    tokens = _tokens()
    if not tokens:
        return None, JsonResponse({'error': 'MCP not configured'}, status=503)
    header = request.headers.get('Authorization', '')
    if not header.startswith('Bearer '):
        return None, JsonResponse({'error': 'unauthorized'}, status=401)
    given = header[7:].strip()
    for token, office_id in tokens.items():
        if hmac.compare_digest(str(token), given):
            return int(office_id), None
    return None, JsonResponse({'error': 'unauthorized'}, status=401)

def _err(rid, code, message):
    return JsonResponse({'jsonrpc': '2.0', 'id': rid, 'error': {'code': code, 'message': message}})

def _result(rid, result):
    return JsonResponse({'jsonrpc': '2.0', 'id': rid, 'result': result})

TOOLS = [
    {'name': 'list_users', 'description': 'List non-archived users linked to the office', 'inputSchema': {'type': 'object', 'properties': {}}},
    {'name': 'get_monthly_record', 'description': 'Monthly record and plans for a user', 'inputSchema': {'type': 'object', 'properties': {'user_id': {'type': 'integer'}, 'year': {'type': 'integer'}, 'month': {'type': 'integer'}}, 'required': ['user_id', 'year', 'month']}},
    {'name': 'list_diary_entries', 'description': 'List diary entries for the office', 'inputSchema': {'type': 'object', 'properties': {'date_from': {'type': 'string'}, 'date_to': {'type': 'string'}, 'category': {'type': 'string'}, 'limit': {'type': 'integer'}}}},
    {'name': 'list_unsubmitted_reports', 'description': 'Assignments without a diary entry on a date', 'inputSchema': {'type': 'object', 'properties': {'date': {'type': 'string'}}, 'required': ['date']}},
    {'name': 'get_calendar_day', 'description': 'Scheduled users and assigned staff on a date', 'inputSchema': {'type': 'object', 'properties': {'date': {'type': 'string'}}, 'required': ['date']}},
]

class ToolError(Exception):
    pass

def _parse_date(value):
    try:
        return date.fromisoformat(str(value))
    except Exception:
        raise ToolError('invalid date: %s' % value)

def _tool_list_users(office_id, args):
    from dashboard.models import OfficeUser
    rows = OfficeUser.objects.filter(office_id=office_id, is_archived=False).select_related('user').order_by('user_id')
    out = []
    for ou in rows:
        care = None
        certs = getattr(ou.user, 'certificates', None)
        if certs is not None:
            c = certs.order_by('-limit_start').first() if hasattr(certs, 'order_by') else None
            care = getattr(c, 'care_level', None)
        out.append({'id': ou.user_id, 'name': ou.user.name, 'care_level': care})
    return {'users': out}

def _tool_monthly(office_id, args):
    from dashboard.models import OfficeUser, ServiceMonthlyRecord
    uid, year, month = int(args['user_id']), int(args['year']), int(args['month'])
    if not OfficeUser.objects.filter(office_id=office_id, user_id=uid, is_archived=False).exists():
        raise ToolError('user not found in this office')
    rec = ServiceMonthlyRecord.objects.filter(office_id=office_id, user_id=uid, date=date(year, month, 1)).first()
    if rec is None:
        return {'user_id': uid, 'year': year, 'month': month, 'record': None, 'plans': []}
    plans = []
    for p in rec.plans.all():
        addons = set()
        for day in (p.actual_json or {}).values():
            if isinstance(day, dict):
                for v in (day.get('addon') or {}).values():
                    addons.add(v.get('service_name') if isinstance(v, dict) else str(v))
        plans.append({'service_name': p.service_name, 'unit': p.unit, 'care_level': p.care_level,
                      'schedule_days': sorted((p.schedule_json or {}).keys(), key=lambda x: int(x) if str(x).isdigit() else 0),
                      'actual_days': sorted((p.actual_json or {}).keys(), key=lambda x: int(x) if str(x).isdigit() else 0),
                      'addon_names': sorted(a for a in addons if a)})
    return {'user_id': uid, 'year': year, 'month': month,
            'record': {'total_units': rec.total_units, 'within_units': rec.within_units,
                       'total_amount': rec.total_amount, 'insurance_amount': rec.insurance_amount,
                       'user_share_amount': rec.user_share_amount, 'public_amount': rec.public_amount,
                       'is_confirmed': bool(getattr(rec, 'is_confirmed', False))},
            'plans': plans}

def _tool_diary(office_id, args):
    from diary.models import Entry
    qs = Entry.objects.filter(office_id=office_id).order_by('-date', '-id')
    if args.get('date_from'):
        qs = qs.filter(date__gte=_parse_date(args['date_from']))
    if args.get('date_to'):
        qs = qs.filter(date__lte=_parse_date(args['date_to']))
    if args.get('category'):
        qs = qs.filter(category=args['category'])
    limit = max(1, min(int(args.get('limit') or 50), 50))
    return {'entries': [{'id': e.id, 'date': str(e.date), 'category': e.category, 'title': e.title,
                         'is_public': e.is_public, 'user_id': e.user_id} for e in qs[:limit]]}

def _assignments(office_id, target):
    from employees.models import Assignment
    return Assignment.objects.filter(date=target, employee__office_id=office_id).select_related('employee', 'user')

def _tool_unsubmitted(office_id, args):
    from diary.models import Entry
    target = _parse_date(args['date'])
    done = set(Entry.objects.filter(office_id=office_id, date=target).values_list('user_id', flat=True))
    out = []
    for a in _assignments(office_id, target):
        if a.user_id not in done:
            out.append({'assignment_id': a.id, 'date': str(a.date), 'employee_id': a.employee_id,
                        'employee_name': a.employee.username, 'user_id': a.user_id,
                        'user_name': a.user.name if a.user_id else None})
    return {'date': str(target), 'unsubmitted': out}

def _tool_calendar(office_id, args):
    from dashboard.models import ServicePlan
    target = _parse_date(args['date'])
    plans = ServicePlan.objects.filter(year=target.year, month=target.month,
                                       monthly_record__office_id=office_id).select_related('user')
    scheduled = []
    for p in plans:
        sched = p.schedule_json or {}
        actual = p.actual_json or {}
        if str(target.day) in sched or str(target.day) in actual:
            scheduled.append({'user_id': p.user_id, 'user_name': p.user.name if p.user_id else None,
                              'service_name': p.service_name, 'scheduled': str(target.day) in sched,
                              'actual': str(target.day) in actual})
    assigned = [{'employee_id': a.employee_id, 'employee_name': a.employee.username,
                 'user_id': a.user_id, 'user_name': a.user.name if a.user_id else None}
                for a in _assignments(office_id, target)]
    return {'date': str(target), 'scheduled_users': scheduled, 'assigned_staff': assigned}

TOOL_FUNCS = {'list_users': _tool_list_users, 'get_monthly_record': _tool_monthly,
              'list_diary_entries': _tool_diary, 'list_unsubmitted_reports': _tool_unsubmitted,
              'get_calendar_day': _tool_calendar}

@csrf_exempt
@login_not_required
def mcp_view(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'SSE not supported; use POST'}, status=405)
    office_id, error = _auth(request)
    if error is not None:
        return error
    try:
        payload = json.loads(request.body or b'{}')
    except Exception:
        return _err(None, -32700, 'Parse error')
    if not isinstance(payload, dict):
        return _err(None, -32600, 'Invalid Request')
    rid = payload.get('id')
    method = payload.get('method')
    params = payload.get('params') or {}
    if method == 'notifications/initialized' or (rid is None and str(method).startswith('notifications/')):
        return HttpResponse(status=202)
    if method == 'initialize':
        return _result(rid, {'protocolVersion': params.get('protocolVersion') or '2025-03-26',
                             'capabilities': {'tools': {}},
                             'serverInfo': {'name': 'taminoie-mcp', 'version': '1.0.0'}})
    if method == 'ping':
        return _result(rid, {})
    if method == 'tools/list':
        return _result(rid, {'tools': TOOLS})
    if method == 'tools/call':
        name = params.get('name')
        args = params.get('arguments') or {}
        func = TOOL_FUNCS.get(name)
        if func is None:
            return _err(rid, -32602, 'Unknown tool: %s' % name)
        try:
            data = func(office_id, args)
        except ToolError as exc:
            return _result(rid, {'content': [{'type': 'text', 'text': str(exc)}], 'isError': True})
        except (KeyError, TypeError, ValueError) as exc:
            return _result(rid, {'content': [{'type': 'text', 'text': 'invalid arguments: %s' % exc}], 'isError': True})
        return _result(rid, {'content': [{'type': 'text', 'text': json.dumps(data, ensure_ascii=False)}],
                             'structuredContent': data, 'isError': False})
    return _err(rid, -32601, 'Method not found: %s' % method)
