"""Optional delayed start. A schedule needs a fresh explicit confirmation."""
import copy
import json
import time
import uuid

from pc_storage import atomic
from pc_print_start import PrintStart, ACTIVE
from pc_print_common import numeric, native_start, native_pause_action
from pc_timed_pause import TimedPause


class Scheduler(PrintStart):
    def prepare(self, store, payload):
        filename=payload.get('filename');mapping=payload.get('mapping',[0,1,2,3]);checked=self.check(store,filename,mapping)
        duration=checked['estimated'];overhead=payload.get('preparationMinutes',10)
        if not numeric(duration,1,30*86400) or not numeric(overhead,0,120):raise ValueError('Нет надёжного прогноза длительности или неверен запас подготовки.')
        duration+=overhead*60;mode=payload.get('mode');now=self.clock()
        if mode=='delay':
            delay=payload.get('delayMinutes')
            if not numeric(delay,1,30*24*60):raise ValueError('Интервал должен быть от 1 минуты до 30 дней.')
            start=now+delay*60
        elif mode in ('at','finish'):
            start=payload.get('when')
            if not numeric(start):raise ValueError('Выберите дату и время.')
            if mode=='finish':start-=duration
        else:raise ValueError('Выберите режим расписания.')
        if not now+60<=start<=now+30*86400:raise ValueError('Начало должно быть через 1 минуту — 30 дней. Для окончания выберите более позднее время.')
        for key in ('bedLevel','flowCalibration'):
            if type(payload.get(key)) is not bool:raise ValueError('Выберите параметры штатной подготовки.')
        plan={'id':str(uuid.uuid4()),'filename':filename,'mapping':mapping,'mode':mode,'startAt':start,'finishAt':start+duration,'duration':duration,
              'preparationMinutes':overhead,'options':{'map_table':json.dumps([[i,h] for i,h in enumerate(mapping)]),'bed_level':int(payload['bedLevel']),'flow_calibrate':int(payload['flowCalibration']),'shaper_calibrate':0},
              **checked,'createdAt':now,'replaces':self.job.get('id')}
        self.plans={plan['id']:copy.deepcopy(plan)}
        return plan

    def arm(self, store, payload):
        plan=self.plans.get(payload.get('planId'))
        if not plan or self.clock()-plan['createdAt']>600 or plan['startAt']<self.clock()+30:raise ValueError('Предпросмотр истёк. Проверьте расписание заново.')
        if self.job.get('id')!=plan['replaces'] or self.job.get('state')=='starting':raise ValueError('Расписание изменилось; обновите окно.')
        if payload.get('consent') is not True or payload.get('bedClear') is not True:raise ValueError('Явно разрешите автоматический запуск и подтвердите свободный стол.')
        if self.check(store,plan['filename'],plan['mapping'])['fingerprint']!=plan['fingerprint']:raise ValueError('Файл, катушки или задание изменились. Повторите проверку.')
        if self.file.exists():atomic(self.folder/('before-'+str(uuid.uuid4())+'.json'),self.file.read_bytes())
        self.update(**plan,state='armed',message='Ожидается назначенное время. Перед стартом будет повторная проверка.')
        self.plans={};return self.state()

    def cancel(self, payload):
        if payload.get('id')!=self.job.get('id'):raise ValueError('Расписание изменилось.')
        if self.job.get('state') not in ('armed','blocked','needs_review'):raise ValueError('Запрос запуска уже отправлен. Для остановки печати используйте штатную отмену.')
        self.update(state='cancelled',message='Автоматический запуск отменён пользователем.');return self.state()

    def tick(self, store):
        now,mono=self.clock(),self.monotonic();jump=abs((now-self.last_wall)-(mono-self.last_mono))>15
        self.last_wall,self.last_mono=now,mono
        if self.job.get('state')!='armed':return
        if jump:
            self.update(state='needs_review',message='Изменилось системное время. Проверьте и перенесите расписание.');return
        if now<self.job['startAt']:return
        if now-self.job['startAt']>30:
            self.update(state='needs_review',message='Время запуска пропущено. Нужна новая проверка и подтверждение.');return
        try:
            checked=self.check(store,self.job['filename'],self.job['mapping'])
            if checked['fingerprint']!=self.job['fingerprint']:raise ValueError('После подтверждения изменились файл, катушки, параметры или история печати.')
        except Exception as error:
            self.update(state='blocked',message='Автоматический старт отменён: '+str(error));return
        if not self.job['startAt']<=self.clock()<=self.job['startAt']+30:
            self.update(state='needs_review',message='Срок изменился или проверка заняла слишком долго. Перенесите запуск.');return
        options=self.job.get('options',{})
        if (set(options)!={'map_table','bed_level','flow_calibrate','shaper_calibrate'} or options.get('map_table')!=json.dumps([[i,h] for i,h in enumerate(self.job['mapping'])]) or
                any(type(options.get(k)) is not int or options[k] not in (0,1) for k in ('bed_level','flow_calibrate','shaper_calibrate'))):
            self.update(state='needs_review',message='Параметры запуска повреждены. Автозапуск отключён.');return
        self.update(state='starting',message='Запрос штатного старта отправляется один раз; повтор после ошибки запрещён.')
        try:
            if self.start is None:raise RuntimeError('Штатный исполнитель не подключён.')
            result=self.start(self.job['filename'],self.job['options'])
            if not isinstance(result,dict) or result.get('state')!='success':raise RuntimeError(str(result))
            self.update(state='started',message='Штатный U1 принял запрос запуска. Следите за состоянием принтера.')
        except Exception as error:
            self.update(state='needs_review',message='Результат запроса не подтверждён: '+str(error)+'. Автоматического повтора не будет; проверьте принтер.')
