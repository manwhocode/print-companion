"""Typed adapters for existing Companion workflows, without arbitrary G-code."""
import json,math,urllib.request

TOOLS = {
 'calibrate_bed': {},
 'calibrate_filament': {'heads': {'type':'array','items':{'type':'integer','minimum':1,'maximum':4},'minItems':1,'maxItems':4}, 'saveResults': {'type':'boolean'}},
 'stop_calibration': {},
 'start_drying': {'mode':{'type':'string','enum':['bed','chamber']},'temperature':{'type':'number','minimum':30,'maximum':100},'minutes':{'type':'number','minimum':1,'maximum':480},'limit':{'type':'number','minimum':25,'maximum':60},'chamberTarget':{'type':'number','minimum':25,'maximum':55}},
 'pause_drying': {}, 'resume_drying': {}, 'stop_drying': {},
 'set_night_mode': {'enabled':{'type':'boolean'}},
 'set_light': {'enabled':{'type':'boolean'}}, 'take_photo': {},
 'set_finish_photo': {'enabled':{'type':'boolean'}},
 'record_maintenance': {},
}
LABELS = {'calibrate_bed':'Калибровка стола','calibrate_filament':'Калибровка филамента','stop_calibration':'Остановить очередь',
 'start_drying':'Сушка филамента','pause_drying':'Пауза сушки','resume_drying':'Продолжение сушки','stop_drying':'Остановка сушки',
 'set_night_mode':'Ночной режим','set_light':'Освещение','take_photo':'Сделать фото','set_finish_photo':'Фото в конце печати перед опусканием стола','record_maintenance':'Обслуживание выполнено'}
READ_OPERATIONS={'get_maintenance_state':'maintenance_state','get_calibration_state':'calibration_run_state','get_drying_state':'dryer_state','get_night_state':'night_state','get_saved_models':'models_state'}

def camera(action=None,payload=None):
 with urllib.request.urlopen('http://127.0.0.1:8080/?action=state',timeout=10) as response:state=json.load(response)
 if action is None:return {**{k:state.get(k) for k in ('light','finishPhoto','lastError')},'photos':state.get('photos',[])[:30],'photoCount':len(state.get('photos',[]))}
 if action not in ('light','capture','settings'):raise ValueError('Unsupported camera action')
 request=urllib.request.Request('http://127.0.0.1:8080/?action='+action,data=json.dumps(payload or {}).encode(),headers={'Content-Type':'application/json','X-U1-Camera-Token':state['token']})
 with urllib.request.urlopen(request,timeout=12) as response:return json.load(response)

def prepare(moon,name,args):
 if set(args)!=set(TOOLS[name]):raise ValueError('Неизвестные параметры управления.')
 result={'filename':None,'summary':LABELS[name] + (' · '+json.dumps(args,ensure_ascii=False) if args else '')}
 if name in ('calibrate_bed','calibrate_filament'):
  if name=='calibrate_bed':op='bed_calibration';payload={}
  else:
   heads=args['heads']
   if not isinstance(heads,list) or not heads or len(heads)>4 or any(type(h)!=int or not 1<=h<=4 for h in heads) or len(set(heads))!=len(heads) or type(args['saveResults']) is not bool:raise ValueError('Выберите головки от 1 до 4 без повторений.')
   op='calibration_run';payload={'heads':[h-1 for h in heads],'saveResults':args['saveResults']}
  plan=moon.relay(op+'_prepare',payload)
  result.update(operation=op+'_start',payload={'token':plan['token'],'confirmed':True},expiresIn=25)
 elif name=='stop_calibration':
  state=moon.relay('calibration_run_state',{})
  if state.get('state') not in ('starting','loading','calibrating','saving','finishing') or state.get('kind')=='bed':raise ValueError('Нет активной очереди K-калибровки. Штатную калибровку стола остановите на экране U1.')
  result.update(operation='calibration_run_stop',payload={},guard={'operation':'calibration_run_state','fields':{'id':state.get('id')}})
 elif name.endswith('_drying'):
  state=moon.relay('dryer_state',{})
  command={'start_drying':'start','pause_drying':'pause','resume_drying':'resume','stop_drying':'cancel'}[name]
  allowed={'start':('idle','completed','cancelled','interrupted'),'pause':('heating','running'),'resume':('paused',),'cancel':('heating','running','paused','interrupted')}
  if state.get('state') not in allowed[command]:raise ValueError('Действие недоступно в текущем состоянии сушки.')
  payload={'action':command,'confirmed':True}
  if command=='start':
   from u1_dryer import validate
   if type(args['minutes']) not in (int,float) or not math.isfinite(args['minutes']):raise ValueError('Неверное время сушки.')
   validate(args['temperature'],args['minutes']*60,args['limit'])
   if args['mode'] not in ('bed','chamber') or type(args['chamberTarget']) not in (int,float) or not math.isfinite(args['chamberTarget']) or not 25<=args['chamberTarget']<=55:raise ValueError('Invalid chamber target')
   if args['mode']=='chamber' and args['chamberTarget']>args['limit']-3:raise ValueError('Chamber target must remain below the safety limit by 3 °C')
   payload.update({k:args[k] for k in ('mode','temperature','limit','chamberTarget')},seconds=args['minutes']*60)
  result.update(operation='dryer_action',payload=payload,guard={'operation':'dryer_state','fields':{k:state.get(k) for k in ('state','deadline')}})
 elif name=='set_night_mode':
  if type(args['enabled']) is not bool:raise ValueError('Invalid night mode')
  state=moon.relay('night_state',{})
  result.update(operation='night_configure',payload={**{k:state[k] for k in ('revision','start','end','zone')},'mode':'on' if args['enabled'] else 'off'})
 elif name in ('set_light','take_photo','set_finish_photo'):
  if name!='take_photo' and type(args['enabled']) is not bool:raise ValueError('Invalid camera setting')
  camera()
  result.update(operation='camera_action',payload={'action':{'set_light':'light','take_photo':'capture','set_finish_photo':'settings'}[name],'value':{} if name=='take_photo' else {('finishPhoto' if name=='set_finish_photo' else 'enabled'):args['enabled']}})
 elif name=='record_maintenance':
  state=moon.relay('maintenance_state',{})
  result.update(operation='maintenance_change',payload={'revision':state['value']['revision'],'action':'service','confirmed':True})
 return result

def execute(moon,row):
 guard=row.get('guard')
 if guard:
  current=moon.relay(guard['operation'],{})
  if any(current.get(key)!=value for key,value in guard['fields'].items()):raise ValueError('Состояние изменилось. Запросите действие заново.')
 if row['operation']=='camera_action':return camera(row['payload']['action'],row['payload']['value'])
 return moon.relay(row['operation'],row['payload'],request_id=row['id'],timeout=180)
