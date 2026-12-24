"""Read-only U1 print-time ledger and user-confirmed maintenance intervals."""
import calendar
import copy
import datetime
import math
import re
import time
import uuid
from zoneinfo import ZoneInfo

from pc_maintenance_data import (
    KEY, MAX_JOBS, DEFAULT_PERIODS, periods, validate_periods, number, validate,
    totals, timezone, next_month, view, merge,
)


class Maintenance:
    def __init__(self, api):
        self.api = api
        self.last_poll = -math.inf
        self.checked_bed_job = None
        self.health = {'checkedAt':0,'message':'Данные ещё не обновлены.'}

    def poll(self, store, force=False):
        if not force and time.monotonic()-self.last_poll < 30: return
        original = store.get('b3_print_companion', KEY)
        data = copy.deepcopy(original) if original else {'version':1,'revision':str(uuid.uuid4()),'createdAt':time.time(), 'baseSeconds':0,'jobs':{},'service':None,'bed':None,'bedEnabled':True,'history':[]}
        try:
            native_before = self.api('/server/history/totals')['job_totals'] if original is None else None
            start = 0
            active_keys = set()
            candidate = None
            while True:
                jobs = self.api('/server/history/list?limit=100&order=desc&start='+str(start))['jobs']
                known_page = bool(original) and bool(jobs)
                for job in jobs:
                    ident, timestamp = str(job.get('job_id','')), job.get('start_time')
                    if not re.fullmatch(r'[0-9a-fA-F]{1,16}',ident) or not number(timestamp): raise ValueError('История U1 вернула неверный ID или время.')
                    key = ident.upper()+':'+format(timestamp,'.6f')
                    known_page = known_page and key in data['jobs']
                    seconds = job.get('print_duration')
                    if not number(seconds): raise ValueError('История U1 не содержит времени активной печати.')
                    old = data['jobs'].get(key, {'seconds':0,'completed':False})
                    # Live native print_duration freezes while paused. Never use wall time.
                    if job.get('status') == 'in_progress':
                        active_keys.add(key)
                        stats = self.api('/printer/objects/query?print_stats')['status']['print_stats']
                        wall = stats.get('total_duration')
                        current = start == 0 and job is jobs[0] and (not number(wall) or abs(time.time()-timestamp-wall) < 30)
                        if current and stats.get('filename') == job.get('filename') and stats.get('state') in ('printing','paused') and number(stats.get('print_duration')):
                            seconds = max(seconds, stats['print_duration'])
                            if number(wall):
                                candidate = (key, timestamp, time.time(), (stats.get('info') or {}).get('current_layer'))
                    elif (start == 0 and job is jobs[0] and job.get('status') in ('completed', 'cancelled')
                          and number(job.get('end_time')) and 0 <= time.time()-job['end_time'] <= 90):
                        # A short print can finish between two accounting polls.
                        candidate = (key, timestamp, job['end_time'], None)
                    data['jobs'][key] = {'seconds':max(old['seconds'],seconds), 'completed':old['completed'] or job.get('status') == 'completed'}
                if len(jobs) < 100 or known_page: break
                start += len(jobs)
                if start >= MAX_JOBS: raise ValueError('Достигнут предел истории наработки; данные не перезаписаны.')
            if original is None:
                native_after = self.api('/server/history/totals')['job_totals']
                if native_before != native_after: raise ValueError('История изменилась при первом чтении; повторю подсчёт.')
                native = native_after['total_print_time']
                if not number(native): raise ValueError('Штатный итог времени недоступен.')
                # Native totals contain finished jobs; live job is not in the total yet.
                active = sum(data['jobs'][key]['seconds'] for key in active_keys)
                data['baseSeconds'] = max(0, native-(totals(data)[0]-active))
            if candidate:
                self.observe_bed(data, *candidate)
            validate(data)
            if data != original: store.put('b3_print_companion',KEY,data)
            if candidate and data['bed'] and data['bed']['time'] >= candidate[1]:
                self.checked_bed_job = candidate[0]
            self.publish_status(store, data)
            self.health = {'checkedAt':time.time(),'message':''}
            self.last_poll = time.monotonic()
        except Exception as error:
            self.health = {**self.health,'message':str(error)[:500]}
            self.last_poll = time.monotonic()
            raise

    def state(self, store):
        data = store.get('b3_print_companion',KEY)
        health = dict(self.health)
        if health['checkedAt'] and time.time()-health['checkedAt'] > 90 and not health['message']:
            health['message'] = 'Наработка давно не обновлялась. Проверьте связь с U1.'
        jobs = getattr(store, 'calibration_jobs', None)
        job = jobs.state() if jobs else {}
        return {**(view(data) if data else {'value':None}), **health,
                'bedCalibration': job if job.get('kind') == 'bed' else None,
                'calibrationActive': bool(jobs and jobs.active)}

    def observe_bed(self, data, key, start, end, layer):
        # A previous mesh stays loaded even after an aborted probe. Require a
        # fresh firmware completion response within this exact job as well.
        ident = 'print-bed-' + key
        if key == self.checked_bed_job or (data['bed'] and data['bed']['time'] >= start):
            return
        if len(data['history']) >= 10000 or any(row['id'] == ident for row in data['history']):
            return
        try:
            mesh = self.api('/printer/objects/query?bed_mesh=progress,profile_name,probed_matrix')['status']['bed_mesh']
            if mesh['progress']['probe_state'] != 'completed' or mesh['profile_name'] != 'default':
                return
            matrix = mesh['probed_matrix']
            if (not isinstance(matrix, list) or len(matrix) < 3 or
                    any(not isinstance(row, list) or len(row) < 3 or len(row) != len(matrix[0])
                        or any(type(v) not in (int, float) or not math.isfinite(v) for v in row)
                        for row in matrix)):
                return
            logs = self.api('/server/gcode_store?count=1000')['gcode_store']
            stamp = max((row['time'] for row in logs if row.get('type') == 'response'
                         and number(row.get('time')) and start <= row['time'] <= end
                         and row.get('message', '').strip() == '// Mesh Bed Leveling Complete'), default=None)
        except Exception:
            # Optional telemetry must never prevent time accounting. Retry next poll.
            return
        if stamp is None:
            # Do not keep fetching the log for an old mesh once the model is printing.
            if number(layer) and layer >= 1:
                self.checked_bed_job = key
            return
        seconds, completed = totals(data)
        # Exclude this print from the baseline, including short completed jobs.
        current = data['jobs'][key]
        marker = dict(time=stamp, seconds=max(0, seconds-current['seconds']),
                      completed=completed-int(current['completed']), zone='UTC')
        data['bed'] = marker
        data['history'].append(dict(id=ident, kind='bed', **marker))
        data['revision'] = str(uuid.uuid4())

    def record_bed(self, store, ident):
        # Only the worker drains a verified native job; use the normal durable ledger.
        store.require_idle(calibration=True)
        self.poll(store, force=True)
        raw = store.raw()
        data = copy.deepcopy(raw.get(KEY))
        if not data:
            raise ValueError('Счётчики ещё не получены.')
        if any(row['id'] == ident for row in data['history']):
            return
        if len(data['history']) >= 10000:
            raise ValueError('История подтверждений заполнена. Экспортируйте данные.')
        seconds, completed = totals(data)
        marker = {'time': time.time(), 'seconds': seconds, 'completed': completed, 'zone': 'UTC'}
        data['bed'] = marker
        data['history'].append({'id': ident, 'kind': 'bed', **marker})
        data['revision'] = str(uuid.uuid4())
        validate(data)
        after = copy.deepcopy(raw)
        after[KEY] = data
        store.require_idle(calibration=True)
        store.commit(after)
        self.publish_status(store, data)

    def publish_status(self, store, data):
        value = view(data)
        store.put('b3_print_companion', 'u1_maintenance_status_v1', {'revision': data['revision'], 'checkedAt': time.time(),
                  **{k: value[k] for k in ('serviceDue', 'bedDue', 'serviceDueAt', 'bedDueAt')}})

    def change(self, store, ident, payload):
        store.require_idle(calibration=True)
        self.poll(store,force=True)
        raw = store.raw()
        data = copy.deepcopy(raw.get(KEY))
        if not data or payload.get('revision') != data['revision']: raise ValueError('Данные изменились. Обновите окно обслуживания.')
        action = payload.get('action')
        if action == 'bed_enabled' and type(payload.get('enabled')) is bool:
            data['bedEnabled'] = payload['enabled']
            if 'periods' in data:
                data['periods']['bed']['enabled'] = payload['enabled']
        elif action == 'periods':
            data['periods'] = copy.deepcopy(validate_periods(payload.get('value')))
            data['bedEnabled'] = data['periods']['bed']['enabled']
        elif action in ('delete_history', 'delete_bed_history') and payload.get('confirmed') is True:
            row = next((row for row in data['history'] if row['id'] == payload.get('id') and (action == 'delete_history' or row['kind'] == 'bed')), None)
            if row is None:
                raise ValueError('Данные изменились. Обновите окно обслуживания.')
            data['history'].remove(row)
        elif action in ('service','bed') and payload.get('confirmed') is True:
            if len(data['history']) >= 10000: raise ValueError('История подтверждений заполнена. Экспортируйте данные.')
            seconds, completed = totals(data)
            marker = {'time':time.time(),'seconds':seconds,'completed':completed,'zone':payload.get('timeZone','UTC')}
            data[action] = marker
            data['history'].append({'id':ident,'kind':action,**marker})
        else: raise ValueError('Подтвердите выполненные работы.')
        data['revision'] = str(uuid.uuid4());validate(data)
        after = copy.deepcopy(raw);after[KEY] = data
        store.require_idle(calibration=True)
        store.commit(after,ident,{**view(data),**self.health})
        self.publish_status(store, data)
        return self.state(store)
