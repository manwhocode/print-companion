"""Optional pause timer for a specific job."""
from pc_services import calibrating, cooling_or_drying
import copy
import json
import time
import uuid

from pc_storage import atomic
from pc_print_common import cover_connected, digest, numeric
from pc_print_control import PrintControl


class TimedPause(PrintControl):
    def prepare(self, store, payload):
        minutes = payload.get('minutes')
        if not numeric(minutes, 1, 1440): raise ValueError('Укажите интервал от 1 минуты до 24 часов.')
        if self.active or store.scheduler.active or calibrating(store):
            raise ValueError('Сначала отмените активный таймер или дождитесь операции.')
        if cooling_or_drying(store):
            raise ValueError('Сначала отмените сушку.')
        s, identity = self.snapshot()
        token = str(uuid.uuid4())
        self.plans = {token:{'createdAt':self.clock(),'identity':identity,'cover':cover_connected(s),'minutes':minutes,'filename':s['print_stats']['filename']}}
        return {**self.plans[token], 'token':token, 'alreadyPaused':s['print_stats']['state']=='paused'}

    def arm(self, store, payload):
        plan = self.plans.pop(payload.get('token'), None)
        if not plan or not 0 <= self.clock()-plan['createdAt'] <= 30 or payload.get('confirmed') is not True:
            raise ValueError('Подтверждение истекло. Проверьте таймер заново.')
        s, identity = self.snapshot()
        if self.active or store.scheduler.active or calibrating(store) or identity != plan['identity'] or cover_connected(s) != plan['cover']:
            raise ValueError('Печать или состояние изменились.')
        if self.file.exists(): atomic(self.folder/('before-'+str(uuid.uuid4())+'.json'), self.file.read_bytes())
        self.job = {}
        self.update(id=str(uuid.uuid4()), identity=identity, cover=plan['cover'], filename=plan['filename'], seconds=plan['minutes']*60,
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
            if identity != self.job['identity'] or cover_connected(s) != self.job['cover']: raise ValueError('Текущее задание изменилось.')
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
