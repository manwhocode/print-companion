"""Read-only U1 print-time ledger and user-confirmed maintenance intervals."""
import calendar
import copy
import datetime
import math
import re
import time
import uuid
from zoneinfo import ZoneInfo

KEY = 'u1_maintenance_v1'
MAX_JOBS = 50000
DEFAULT_PERIODS = {
    'service': {'enabled': True, 'hours': 100, 'days': None, 'months': 1, 'prints': None},
    'bed': {'enabled': True, 'hours': 10, 'days': None, 'months': None, 'prints': 5},
}

def periods(data):
    value = copy.deepcopy(data.get('periods', DEFAULT_PERIODS))
    value['bed']['enabled'] = value['bed']['enabled'] and data['bedEnabled']
    return value

def validate_periods(value):
    if not isinstance(value, dict) or set(value) != {'service', 'bed'}:
        raise ValueError('Нужны отдельные периоды обслуживания и калибровки.')
    for row in value.values():
        if not isinstance(row, dict) or set(row) != {'enabled', 'hours', 'days', 'months', 'prints'} or type(row['enabled']) is not bool:
            raise ValueError('Некорректные настройки напоминания.')
        for key, maximum in [('hours', 100000), ('days', 36500), ('months', 120), ('prints', 100000)]:
            v = row[key]
            if v is not None and (type(v) is not int or not 1 <= v <= maximum):
                raise ValueError('Интервал должен быть положительным целым числом; пусто — не учитывать.')
        if row['enabled'] and all(row[key] is None for key in ('hours', 'days', 'months', 'prints')):
            raise ValueError('Для включённого напоминания укажите хотя бы один интервал.')
    return value

def number(value):
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 1e12

def validate(value):
    if not isinstance(value, dict) or set(value) - {'periods'} != {'version','revision','createdAt','baseSeconds','jobs','service','bed','bedEnabled','history'}:
        raise ValueError('Некорректные данные обслуживания.')
    if value['version'] != 1 or not isinstance(value['revision'], str) or type(value['bedEnabled']) is not bool:
        raise ValueError('Неизвестная версия обслуживания.')
    if 'periods' in value:
        validate_periods(value['periods'])
    for field in ('createdAt','baseSeconds'):
        if not number(value[field]) or (field == 'createdAt' and value[field] > 1e10): raise ValueError('Некорректный счётчик обслуживания.')
    jobs = value['jobs']
    if not isinstance(jobs, dict) or len(jobs) > MAX_JOBS: raise ValueError('Слишком большой журнал наработки.')
    for key, job in jobs.items():
        if (not isinstance(key, str) or len(key) > 100 or not isinstance(job, dict) or set(job) != {'seconds','completed'}
                or not number(job['seconds']) or type(job['completed']) is not bool):
            raise ValueError('Некорректная запись наработки.')
    def marker(row):
        if not isinstance(row, dict) or set(row) - {'zone'} != {'time','seconds','completed'} or any(not number(row[k]) for k in ('time','seconds','completed')):
            raise ValueError('Некорректное подтверждение обслуживания.')
        if 'zone' in row:
            if not isinstance(row['zone'],str) or len(row['zone']) > 80: raise ValueError('Некорректный часовой пояс.')
            timezone(row['zone'])
        if row['time'] > 1e10 or type(row['completed']) is not int: raise ValueError('Некорректный счётчик печатей.')
    for kind in ('service','bed'):
        if value[kind] is not None: marker(value[kind])
    if not isinstance(value['history'], list) or len(value['history']) > 10000: raise ValueError('Слишком большая история обслуживания.')
    seen = set()
    for event in value['history']:
        if not isinstance(event, dict) or set(event) - {'zone'} != {'id','kind','time','seconds','completed'} or event['kind'] not in ('service','bed'):
            raise ValueError('Некорректная история обслуживания.')
        if not isinstance(event['id'], str) or len(event['id']) > 120 or event['id'] in seen: raise ValueError('Повтор подтверждения обслуживания.')
        seen.add(event['id'])
        marker({k:v for k,v in event.items() if k not in ('id','kind')})
    return value

def totals(data):
    return data['baseSeconds'] + sum(j['seconds'] for j in data['jobs'].values()), sum(j['completed'] for j in data['jobs'].values())

def timezone(name):
    return datetime.timezone.utc if name == 'UTC' else ZoneInfo(name)

def next_month(timestamp, zone='UTC', months=1):
    date = datetime.datetime.fromtimestamp(timestamp, timezone(zone))
    year, month = divmod(date.year * 12 + date.month - 1 + months, 12)
    month += 1
    return date.replace(year=year, month=month, day=min(date.day, calendar.monthrange(year,month)[1])).timestamp()

def view(data, now=None):
    now = time.time() if now is None else now
    seconds, completed = totals(data)
    service, bed = data['service'], data['bed']
    service_seconds = max(0, seconds-service['seconds']) if service else None
    bed_seconds = max(0, seconds-bed['seconds']) if bed else None
    bed_jobs = max(0, completed-bed['completed']) if bed else None
    settings = periods(data)
    def calendar_due(marker, row):
        if marker is None: return None
        deadlines = []
        if row['days'] is not None:
            date = datetime.datetime.fromtimestamp(marker['time'], timezone(marker.get('zone', 'UTC')))
            deadlines.append((date + datetime.timedelta(days=row['days'])).timestamp())
        if row['months'] is not None:
            deadlines.append(next_month(marker['time'], marker.get('zone', 'UTC'), row['months']))
        return min(deadlines) if deadlines else None
    def is_due(marker, row):
        if not row['enabled']: return False
        if marker is None: return True
        date = calendar_due(marker, row)
        return ((row['hours'] is not None and seconds - marker['seconds'] >= row['hours'] * 3600)
                or (row['prints'] is not None and completed - marker['completed'] >= row['prints'])
                or (date is not None and now >= date))
    due_at = calendar_due(service, settings['service'])
    return {'value':data, 'totalSeconds':seconds, 'completedPrints':completed,
            'serviceSeconds':service_seconds, 'bedSeconds':bed_seconds, 'bedPrints':bed_jobs, 'serviceDueAt':due_at,
            'periods': settings, 'bedDueAt': calendar_due(bed, settings['bed']),
            'serviceDue':is_due(service, settings['service']),
            'bedDue':is_due(bed, settings['bed'])}

def merge(current, imported):
    if not current: return copy.deepcopy(validate(imported))
    result = copy.deepcopy(validate(current)); validate(imported)
    result['baseSeconds'] = max(result['baseSeconds'], imported['baseSeconds'])
    result['createdAt'] = min(result['createdAt'], imported['createdAt'])
    if 'periods' not in result and 'periods' in imported:
        result['periods'] = copy.deepcopy(imported['periods'])
    for key, job in imported['jobs'].items():
        old = result['jobs'].get(key, {'seconds':0,'completed':False})
        result['jobs'][key] = {'seconds':max(old['seconds'],job['seconds']), 'completed':old['completed'] or job['completed']}
    known = {e['id'] for e in result['history']}
    result['history'] += [copy.deepcopy(e) for e in imported['history'] if e['id'] not in known]
    for kind in ('service','bed'):
        newer = imported[kind]
        if newer and (not result[kind] or newer['time'] > result[kind]['time']): result[kind] = copy.deepcopy(newer)
    result['revision'] = str(uuid.uuid4())
    return validate(result)
