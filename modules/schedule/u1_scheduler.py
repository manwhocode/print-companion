"""Persistent U1 scheduler. Only an explicitly armed job may call the stock start API."""
import copy
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import time
import urllib.parse
import uuid
from pc_storage import atomic
from u1_calibration_jobs import QUERY, reason, require_idle

from pc_print_common import digest, numeric, native_start, native_pause_action
from pc_timed_pause import TimedPause

ACTIVE = {'armed','starting'}


class Scheduler:
    def __init__(self, api, folder, root='/home/lava/printer_data/gcodes', start=None, clock=time.time, monotonic=time.monotonic):
        self.api, self.start, self.clock, self.monotonic = api, start, clock, monotonic
        self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.file=self.folder/'state.json';self.root=Path(root).resolve();self.plans={};self.instant={}
        try:
            self.job=json.loads(self.file.read_text()) if self.file.exists() else {'state':'idle','message':''}
            if not isinstance(self.job,dict) or self.job.get('state') not in ('idle','armed','starting','started','blocked','cancelled','needs_review'):raise ValueError('Некорректное состояние')
            if self.job.get('state')=='armed' and (not numeric(self.job.get('startAt')) or not re.fullmatch(r'[0-9a-f]{64}',str(self.job.get('fingerprint')))):raise ValueError('Повреждён план')
        except Exception:
            self.job={'state':'needs_review','message':'Файл расписания повреждён. Автозапуск отключён; подготовьте новое расписание.'}
        if self.job.get('state') == 'starting' or (self.job.get('state') == 'armed' and self.clock() >= self.job.get('startAt',0)):
            self.update(state='needs_review',message='Сервис перезапускался во время/после срока запуска. Проверьте принтер и перенесите расписание; автоматического повтора не будет.')
        self.last_wall,self.last_mono=self.clock(),self.monotonic()

    @property
    def active(self): return self.job.get('state') in ACTIVE

    def update(self, **values):
        after={**self.job,**values,'updatedAt':self.clock()}
        atomic(self.file,json.dumps(after,ensure_ascii=False,allow_nan=False).encode())
        self.job=after

    def state(self): return {**copy.deepcopy(self.job),'now':self.clock()}

    def path(self, filename):
        if (not isinstance(filename,str) or len(filename)>512 or not filename.lower().endswith('.gcode') or
                any(c in filename for c in '\\"\n\r;#') or filename.startswith('/') or '..' in PurePosixPath(filename).parts):
            raise ValueError('Выберите обычный .gcode внутри gcodes; кавычки, # и служебные символы не поддерживаются.')
        path=self.root/filename
        if path.is_symlink() or not path.resolve().is_relative_to(self.root) or not path.is_file(): raise ValueError('G-code удалён или расположен вне каталога печати.')
        return path

    def file_info(self, filename):
        path=self.path(filename);before=path.stat();sha=hashlib.sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda:stream.read(1024*1024),b''):sha.update(chunk)
        after=path.stat()
        if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):raise ValueError('Файл изменился при чтении.')
        metadata=self.api('/server/files/metadata?filename='+urllib.parse.quote(filename,safe=''))
        if metadata.get('size') != after.st_size or not numeric(metadata.get('modified')) or abs(metadata['modified']-after.st_mtime)>1:
            raise ValueError('Метаданные ещё не соответствуют файлу. Дождитесь обработки G-code.')
        return path,metadata,{'sha256':sha.hexdigest(),'size':after.st_size,'metadata':digest(metadata)}

    def check(self, store, filename, mapping, ready=None):
        if store.calibration_jobs.active:raise ValueError('Выполняется калибровка.')
        for name in ('drying','dryer'):
            file=store.folder/name/'state.json'
            if file.exists() and json.loads(file.read_text()).get('state') in ('running','heating','paused','cooling','starting','interrupted'):
                raise ValueError('Активна сушка. Отложенный старт отменён.')
        status=self.api(QUERY+'&heater_bed')['status']
        require_idle(status,cover=True)
        if any(status.get(name,{}).get('target',1)!=0 for name in ('extruder','extruder1','extruder2','extruder3','heater_bed')):
            raise ValueError('Есть активный нагрев или сушка. Сначала выключите нагрев.')
        queue=self.api('/server/job_queue/status')
        if queue.get('queued_jobs') or queue.get('queue_state') not in ('paused','ready'):
            raise ValueError('В штатной очереди есть задания или выполняется переход.')
        path,metadata,file_signature=self.file_info(filename)
        if ready is not None:
            from ready_models import ready_hash
            if file_signature['sha256'] != ready_hash(ready) or mapping != [0,1,2,3]:
                raise ValueError('Файл или назначение головок изменились. Откройте калибровку заново.')
        if metadata.get('slicer') not in ('SnapmakerOrca','OrcaSlicer'):raise ValueError('Для расписания нужен G-code Snapmaker Orca / OrcaSlicer с метаданными.')
        weights=metadata.get('filament_weight');lengths=metadata.get('filament_used_mm')
        if not isinstance(weights,list) or not 1<=len(weights)<=4 or any(not numeric(x) for x in weights):raise ValueError('Не определён расход до четырёх филаментов.')
        if not isinstance(lengths,list) or len(lengths)!=len(weights) or any(not numeric(x) for x in lengths):raise ValueError('Не определены длины филаментов.')
        used=[i for i,x in enumerate(weights) if x>0 or lengths[i]>0]
        if not used or any(weights[i]<=0 for i in used):raise ValueError('Не определена масса используемого филамента.')
        if not isinstance(mapping,list) or len(mapping)!=4 or any(type(x) is not int or x not in range(4) for x in mapping) or len({mapping[i] for i in used})!=len(used):
            raise ValueError('Каждому используемому филаменту назначьте отдельную головку.')
        types=(metadata.get('filament_type') or '').split(';')
        task=status['print_task_config'];inventory=store.get('b3_print_companion','u1_spool_inventory_v1',{});library=store.get('b3_print_companion','u1_filament_library_v1',{})
        usage=store.get('b3_print_companion','u1_spool_usage_v1',{});spools={s['id']:s for s in inventory.get('spools',[])};presets={p['id']:p for p in library.get('entries',[])}
        rows=[];bindings=[]
        for logical in used:
            head=mapping[logical];why=reason(status,head)
            if why:raise ValueError('Головка '+str(head+1)+': '+why)
            material=task['filament_type'][head].upper();hexcode='#'+task['filament_color_rgba'][head][:6].upper()
            file_material=types[logical].strip().upper() if logical<len(types) else ''
            if file_material!=material:
                raise ValueError('T%d: в файле %s, а в головке %d — %s.' % (logical+1,file_material or '—',head+1,material))
            spool=spools.get((inventory.get('heads') or [None]*4)[head])
            if not spool or spool['material'].upper()!=material or spool['hex'].upper()!=hexcode:raise ValueError('Привяжите подходящую «Мою катушку» к головке '+str(head+1)+'.')
            remaining=spool['grams']-max(0,usage.get('totals',{}).get(spool['id'],0)-spool.get('accountedGrams',0))
            if remaining+0.001<weights[logical]:raise ValueError('Головка '+str(head+1)+': недостаточно филамента ('+str(round(remaining,1))+' г).')
            diameter=metadata.get('nozzle_diameter')
            if not numeric(diameter,.1,1) or abs(status.get('extruder'+(str(head) if head else ''),{}).get('nozzle_diameter',0)-diameter)>.001:
                raise ValueError('Диаметр сопла не совпадает с G-code.')
            rows.append({'logical':logical,'head':head,'material':material,'hex':hexcode,'name':spool['name'],'required':weights[logical],'remaining':remaining})
            bindings.append({'head':head,'spool':spool,'preset':presets.get(spool['colorId']),'spent':usage.get('totals',{}).get(spool['id'],0)})
        data={'library':library,'inventory':inventory}
        from u1_filament_profiles import PrintPlan
        simulated=copy.deepcopy(task);simulated['extruder_map_table']=mapping+[0]*28
        PrintPlan(data,simulated,str(path))
        last=self.api('/server/history/list?limit=1')['jobs']
        firmware=self.api('/printer/info').get('software_version')
        if not isinstance(firmware,str) or not firmware:raise ValueError('Не определена версия прошивки U1.')
        snapshot={'firmware':firmware,'file':file_signature,'bindings':bindings,'individualCalibration':inventory.get('individualCalibration',False),
                  'lastJob':[{k:j.get(k) for k in ('job_id','start_time')} for j in last]}
        return {'fingerprint':digest(snapshot),'rows':rows,'estimated':metadata.get('estimated_time')}

    def prepare_start(self, store, payload):
        if self.active or getattr(getattr(store,'timed_pause',None),'active',False):raise ValueError('Сначала отмените активное расписание или таймер.')
        filename=payload.get('filename');mapping=payload.get('mapping',[0,1,2,3])
        if 'ready' in payload:
            checked=self.check(store,filename,mapping,ready=payload['ready'])
        else:
            checked=self.check(store,filename,mapping)
        if type(payload.get('bedLevel',True)) is not bool or type(payload.get('flowCalibration',False)) is not bool:
            raise ValueError('Некорректные параметры подготовки.')
        token=str(uuid.uuid4())
        value={**checked,'token':token,'filename':filename,'mapping':mapping,'createdAt':self.clock(),
               'options':{'map_table':json.dumps([[i,h] for i,h in enumerate(mapping)]),
                          'bed_level':int(payload.get('bedLevel',True)),'flow_calibrate':int(payload.get('flowCalibration',False)),'shaper_calibrate':0}}
        self.instant={token:copy.deepcopy(value)};return value

    def start_now(self, store, payload):
        plan=self.instant.pop(payload.get('token'),None)
        if not plan or not 0<=self.clock()-plan['createdAt']<=120:raise ValueError('Проверка запуска истекла. Проверьте файл заново.')
        if payload.get('confirmed') is not True:raise ValueError('Подтвердите свободный стол и запуск печати.')
        if self.active or getattr(getattr(store,'timed_pause',None),'active',False):raise ValueError('Сначала отмените активное расписание или таймер.')
        if self.check(store,plan['filename'],plan['mapping'])['fingerprint']!=plan['fingerprint']:
            raise ValueError('Файл, катушки или параметры изменились. Повторите проверку.')
        if self.file.exists():atomic(self.folder/('before-'+str(uuid.uuid4())+'.json'),self.file.read_bytes())
        self.update(**plan,id=str(uuid.uuid4()),mode='immediate',startAt=self.clock(),state='starting',message='Передаётся один штатный запрос запуска U1.')
        try:
            if self.start is None:raise RuntimeError('Исполнитель запуска не подключён.')
            result=self.start(plan['filename'],plan['options'])
            if not isinstance(result,dict) or result.get('state')!='success':raise RuntimeError('Запуск не подтверждён.')
            self.update(state='started',message='Штатный U1 принял запрос запуска печати.')
        except Exception:
            self.update(state='needs_review',message='Результат запуска не подтверждён. Не повторяйте запуск без проверки принтера.')
        return self.state()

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
