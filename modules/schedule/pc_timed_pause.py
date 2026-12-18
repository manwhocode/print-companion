"""Live player, manual actions and pause timers for a specific print."""
import copy
import hashlib
import json
import time
import uuid
from pathlib import Path
from pc_storage import atomic
from pc_print_common import digest, numeric, native_pause_action


class TimedPause:
    """One-shot stock pause/resume. Never restore an armed timer after restart."""
    QUERY = '/printer/objects/query?webhooks&pause_resume&print_stats&virtual_sdcard&toolhead&heater_bed&purifier&machine_state_manager&exception_manager'
    ACTIVE = {'pausing', 'waiting_pause', 'armed', 'resuming', 'checking_resume'}

    def __init__(self, api, folder, control=None, clock=time.time, monotonic=time.monotonic):
        self.api, self.control, self.clock, self.monotonic = api, control or native_pause_action, clock, monotonic
        self.folder = Path(folder); self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.file = self.folder / 'state.json'; self.plans = {}; self.last_poll = -1e9
        try:
            self.job = json.loads(self.file.read_text()) if self.file.exists() else {'state':'idle', 'message':''}
            if not isinstance(self.job, dict) or self.job.get('state') not in self.ACTIVE | {'idle','cancelled','blocked','resumed','needs_review'}:
                raise ValueError('Invalid timer')
        except Exception:
            self.job = {'state':'needs_review','message':'Таймер повреждён; автоматическое продолжение отключено.'}
        if self.active:
            self.update(state='needs_review', message='Сервис или принтер перезапускался. Продолжите печать вручную после проверки.')
        self.wall, self.mono = self.clock(), self.monotonic()

    @property
    def active(self): return self.job.get('state') in self.ACTIVE

    def update(self, **values):
        value = {**self.job, **values, 'updatedAt':self.clock()}
        atomic(self.file, json.dumps(value, ensure_ascii=False, allow_nan=False).encode()); self.job = value

    def stock_bed_ack_supported(self):
        try:
            return hashlib.sha256(Path('/home/lava/printer_data/config/fluidd.cfg').read_bytes()).hexdigest() == 'ede05f50709c808e0775498f62e9c44a758f33c1f4684f51fb3cf0d87cb2b46e'
        except OSError:
            return False

    def bed_ack_allowed(self, s):
        stats = s.get('print_stats', {}); fault = stats.get('exception', {})
        return (self.stock_bed_ack_supported() and stats.get('state') == 'paused'
                and fault == {'id':532,'index':0,'code':1,'message':'detected dirty bed','level':2}
                and stats.get('info', {}).get('current_layer') == 0
                and stats.get('filament_used') == 0 and stats.get('print_duration') == 0
                and s.get('pause_resume', {}).get('is_paused') is True
                and set('xy').issubset(s.get('toolhead', {}).get('homed_axes', '')))

    def pause_fault_ack_allowed(self, s):
        stats=s.get('print_stats',{});fault=stats.get('exception',{})
        return (self.stock_bed_ack_supported() and stats.get('state')=='paused'
                and isinstance(fault,dict) and all(type(fault.get(k)) is int for k in ('id','index','code','level'))
                and any(fault=={'id':523,'index':i,'code':38,'message':'detect filament tangled!','level':2} for i in range(4))
                and s.get('pause_resume',{}).get('is_paused') is True
                and set('xyz').issubset(s.get('toolhead',{}).get('homed_axes','')))

    def snapshot(self, safety=True, acknowledge_bed=False, manual=False, acknowledge_fault=False, display=None):
        if display is None:
            s = self.api(self.QUERY)['status']
            history = self.api('/server/history/list?limit=1').get('jobs', [])
        else:
            s, history = display
        stats = s.get('print_stats', {}); machine = s.get('machine_state_manager', {})
        magnet = self.folder.parent / 'magnet-pauses' / 'state.json'
        if safety and not manual and magnet.exists() and json.loads(magnet.read_text()).get('requiresManualResume') is True:
            raise ValueError('После установки магнитов продолжите печать вручную. Автотаймер заблокирован.')
        if s.get('webhooks', {}).get('state') != 'ready' or stats.get('state') not in ('printing','paused'):
            raise ValueError('Нет активной печати или Klipper не готов.')
        main = machine.get('main_state'); action = machine.get('action_code')
        if safety and (not (main == 'PRINTING' or (type(main) is int and main == 1)) or not (action == 'IDLE' or (type(action) is int and action == 0))):
            raise ValueError('Дождитесь завершения штатной операции принтера.')
        acknowledged=(acknowledge_bed and self.bed_ack_allowed(s)) or (manual and acknowledge_fault and self.pause_fault_ack_allowed(s))
        if safety and (s.get('exception_manager', {}).get('exceptions', [True]) or (stats.get('exception') and not acknowledged)):
            raise ValueError('На принтере есть ошибка. Автоматическое продолжение запрещено.')
        if safety and s.get('purifier', {}).get('power_detected') is not True:
            raise ValueError('Подключение верхнего кожуха не подтверждено.')
        if not history or history[0].get('status') != 'in_progress' or history[0].get('filename') != stats.get('filename'):
            raise ValueError('Текущее задание не подтверждено историей печати.')
        row = history[0]
        if not row.get('job_id') or not numeric(row.get('start_time'), 1):
            raise ValueError('Не удалось определить экземпляр печати.')
        sd = s.get('virtual_sdcard', {}); position = sd.get('file_position')
        if not sd.get('file_path') or not numeric(position) or not numeric(sd.get('file_size'), 1):
            raise ValueError('Нет состояния штатного файла печати.')
        return s, digest([row['job_id'], row['start_time'], stats['filename'], sd['file_path'], sd['file_size']])

    def state(self):
        try:
            s, identity = self.snapshot(); eligible = True; problem = ''
        except Exception as error:
            s, identity, eligible, problem = {}, None, False, str(error)
        return {**copy.deepcopy(self.job), 'now':self.clock(), 'eligible':eligible, 'reason':problem,
                'printState':s.get('print_stats', {}).get('state'), 'currentJob':identity,
                'currentFilename':s.get('print_stats', {}).get('filename')}

    def player_state(self, panel=False):
        query = self.QUERY + ('&u1_filament_profiles=state,split_speed' if panel else '')
        s = self.api(query)['status']
        stats=s.get('print_stats',{}); machine=s.get('machine_state_manager',{})
        ready=s.get('webhooks',{}).get('state')=='ready'
        identity=None; safe=False; reason=''; can_ack_bed=False; can_ack_fault=False
        if stats.get('state') in ('printing','paused'):
            display=(s,[])
            try:
                display=(s,self.api('/server/history/list?limit=1').get('jobs', []))
                _,identity=self.snapshot(False,display=display)
                self.snapshot(display=display,manual=True);safe=True
            except Exception as error:reason=str(error)
            if self.bed_ack_allowed(s):
                try:
                    self.snapshot(acknowledge_bed=True,display=display); can_ack_bed=True
                except Exception: pass
            if self.pause_fault_ack_allowed(s):
                try:
                    self.snapshot(display=display,manual=True,acknowledge_fault=True);can_ack_fault=True
                except Exception:pass
        progress=s.get('virtual_sdcard',{}).get('progress',0)
        result = {'ready':ready,'state':stats.get('state','unknown'),'filename':stats.get('filename',''),
                'progress':min(1,max(0,progress)) if numeric(progress) else 0,'duration':stats.get('print_duration',0),'currentJob':identity,'reason':reason,
                'canStart':ready and stats.get('state') in ('standby','complete','cancelled') and machine.get('main_state') in (0,'IDLE') and machine.get('action_code') in (0,'IDLE'),
                'canPause':safe and stats.get('state')=='printing',
                'canResume':safe and stats.get('state')=='paused' and s.get('pause_resume',{}).get('is_paused') is True and set('xyz').issubset(s.get('toolhead',{}).get('homed_axes','')),
                'canAcknowledgeBed':can_ack_bed,
                'canAcknowledgeFault':can_ack_fault,'pauseFaultToken':digest(stats.get('exception')) if can_ack_fault else None,
                'canCancel':ready and identity is not None}
        if panel:
            profile = s.get('u1_filament_profiles') or {}
            result['profile'] = {key: profile.get(key) for key in ('state', 'split_speed')}
        return result

    def player_action(self, ident, payload):
        action=payload.get('action')
        if action not in ('pause','resume','cancel','ack_bed','ack_fault'):raise ValueError('Неизвестная команда плеера.')
        if action in ('resume','cancel','ack_bed','ack_fault') and payload.get('confirmed') is not True:raise ValueError('Подтвердите действие с текущей печатью.')
        s,identity=self.snapshot(safety=action!='cancel', acknowledge_bed=action=='ack_bed', manual=True,acknowledge_fault=action=='ack_fault')
        if payload.get('currentJob')!=identity:raise ValueError('Задание изменилось. Проверьте текущую печать.')
        state=s['print_stats']['state']
        if action=='ack_bed' and not self.bed_ack_allowed(s):raise ValueError('Предупреждение или стадия печати изменились. Проверьте U1.')
        if action=='ack_fault' and (not self.pause_fault_ack_allowed(s) or payload.get('faultToken')!=digest(s['print_stats'].get('exception'))):raise ValueError('Предупреждение или стадия печати изменились. Проверьте U1.')
        if action=='pause' and state!='printing':raise ValueError('Печать уже приостановлена.')
        if action=='resume' and (state!='paused' or s.get('pause_resume',{}).get('is_paused') is not True or not set('xyz').issubset(s.get('toolhead',{}).get('homed_axes',''))):
            raise ValueError('Штатная пауза или позиция осей не подтверждена.')
        ledger=self.folder/'player-requests.json'
        try:requests=json.loads(ledger.read_text()) if ledger.exists() else {}
        except (ValueError,OSError):raise ValueError('Журнал команд повреждён. Автоповтор запрещён; проверьте принтер.')
        if not isinstance(requests,dict):raise ValueError('Журнал команд повреждён.')
        if ident in requests:return {'message':'Этот запрос уже передавался. Проверьте состояние принтера; повтора не будет.'}
        requests={k:v for k,v in requests.items() if isinstance(v,dict) and v.get('job')==identity}
        if len(requests)>=512:raise ValueError('Журнал команд заполнен. Проверьте дополнение; команда не отправлена.')
        requests[ident]={'action':action,'job':identity,'phase':'sending','time':self.clock()}
        atomic(ledger,json.dumps(requests,ensure_ascii=False).encode())
        if self.active:self.update(state='cancelled',message='Таймер отключён ручной командой управления печатью.')
        try:
            self.control('resume' if action in ('ack_bed','ack_fault') else action)
            requests[ident]['phase']='accepted';message='Штатный запрос отправлен. Обновляется состояние принтера.'
        except Exception:
            requests[ident]['phase']='unknown';message='Ответ на команду не получен. Автоповтора нет; проверьте принтер.'
        atomic(ledger,json.dumps(requests,ensure_ascii=False).encode())
        return {'message':message}

    def prepare(self, store, payload):
        minutes = payload.get('minutes')
        if not numeric(minutes, 1, 1440): raise ValueError('Укажите интервал от 1 минуты до 24 часов.')
        if self.active or store.scheduler.active or store.calibration_jobs.active:
            raise ValueError('Сначала отмените активный таймер или дождитесь операции.')
        if store.dryer.state().get('state') in ('heating','running','paused','interrupted'):
            raise ValueError('Сначала отмените сушку.')
        s, identity = self.snapshot()
        token = str(uuid.uuid4())
        self.plans = {token:{'createdAt':self.clock(),'identity':identity,'minutes':minutes,'filename':s['print_stats']['filename']}}
        return {**self.plans[token], 'token':token, 'alreadyPaused':s['print_stats']['state']=='paused'}

    def arm(self, store, payload):
        plan = self.plans.pop(payload.get('token'), None)
        if not plan or not 0 <= self.clock()-plan['createdAt'] <= 30 or payload.get('confirmed') is not True:
            raise ValueError('Подтверждение истекло. Проверьте таймер заново.')
        s, identity = self.snapshot()
        if self.active or store.scheduler.active or store.calibration_jobs.active or identity != plan['identity']:
            raise ValueError('Печать или состояние изменились.')
        if self.file.exists(): atomic(self.folder/('before-'+str(uuid.uuid4())+'.json'), self.file.read_bytes())
        self.job = {}
        self.update(id=str(uuid.uuid4()), identity=identity, filename=plan['filename'], seconds=plan['minutes']*60,
                    originalBedTarget=s['heater_bed']['target'], originalBedTemperature=s['heater_bed']['temperature'],
                    state='pausing', message='Запрос штатной паузы отправляется один раз.')
        try:
            if s['print_stats']['state']=='printing': self.control('pause')
            self.update(state='waiting_pause', deadline=self.clock()+45, message='Ожидается подтверждение штатной паузы.')
            self.tick(store, force=True)
        except Exception as error:
            self.update(state='needs_review', message='Результат паузы не подтверждён: '+str(error)+'. Автоповтора нет.')
        return self.state()

    def cancel(self, payload):
        if payload.get('id') != self.job.get('id'): raise ValueError('Таймер изменился. Обновите окно.')
        if self.job.get('state') in ('resuming','checking_resume'): raise ValueError('Запрос продолжения уже отправлен. Используйте штатную паузу.')
        self.update(state='cancelled', message='Таймер отменён. Состояние печати не изменено.')
        return self.state()

    def tick(self, store, force=False):
        if not self.active: return
        now, mono = self.clock(), self.monotonic()
        if abs((now-self.wall)-(mono-self.mono)) > 10:
            self.update(state='needs_review', message='Системное время изменилось. Таймер отключён.'); return
        self.wall, self.mono = now, mono
        if not force and mono-self.last_poll < 2: return
        self.last_poll = mono
        try:
            s, identity = self.snapshot()
            if identity != self.job['identity']: raise ValueError('Текущее задание изменилось.')
            paused = s['print_stats']['state']=='paused' and s.get('pause_resume',{}).get('is_paused') is True
            phase = self.job['state']
            if phase == 'checking_resume':
                if s['print_stats']['state']=='printing' and not s.get('pause_resume',{}).get('is_paused'):
                    self.update(state='resumed', message='Штатное продолжение печати подтверждено.')
                elif now > self.job['deadline']: raise ValueError('Продолжение не подтверждено; автоматического повтора нет.')
                return
            if phase == 'waiting_pause':
                if not paused:
                    if now > self.job['deadline']: raise ValueError('Пауза не подтверждена.')
                    return
                if s['heater_bed']['target'] != self.job['originalBedTarget']:
                    raise ValueError('Во время паузы изменена температура стола.')
                self.update(state='armed', resumeAt=now+self.job['seconds'],
                            position=s['virtual_sdcard']['file_position'], bedTarget=s['heater_bed']['target'],
                            positionSnapshot=s['toolhead']['position'], message='Печать на паузе. Ожидается время продолжения.')
                return
            if phase != 'armed': raise ValueError('Неопределённый результат команды.')
            if not paused: raise ValueError('Пауза снята вручную или печать остановлена.')
            if s['virtual_sdcard']['file_position'] != self.job['position']: raise ValueError('Позиция файла изменилась.')
            if s['toolhead'].get('position') != self.job['positionSnapshot']: raise ValueError('Головка перемещалась во время паузы.')
            if not set('xyz').issubset(s['toolhead'].get('homed_axes','')): raise ValueError('Позиция осей потеряна.')
            bed = s['heater_bed']; target = self.job['bedTarget']
            if bed.get('target') != target or (target > 0 and bed.get('temperature',0) < target-10):
                raise ValueError('Настройка стола изменилась или стол остыл.')
            if self.job['originalBedTemperature'] > 40 and bed.get('temperature',0) < self.job['originalBedTemperature']-10:
                raise ValueError('Стол остыл относительно температуры перед паузой.')
            if now < self.job['resumeAt']: return
            if now-self.job['resumeAt'] > 15: raise ValueError('Время продолжения пропущено.')
            self.update(state='resuming', message='Отправляется одна штатная команда продолжения; без автоповтора.')
            self.control('resume')
            self.update(state='checking_resume', deadline=self.clock()+120, message='U1 принял запрос. Проверяется продолжение печати.')
        except Exception as error:
            self.update(state='blocked', message='Автоматическое продолжение отключено: '+str(error))
