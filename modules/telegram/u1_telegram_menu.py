"""Deterministic Telegram menus; no language-model call for menu buttons."""
import json
from b3_workflows import prepare

def dispatch(bot,config,command,argument):
 t=lambda key:bot.text(config,key)
 sections={
  'calibrations':[('ai_calibrate_bed','calibrate_bed',None),('vibration','calibrate_vibration',None),
                  ('flow','calibrate_flow',None),('cal_status','calibration_status',None),('stop_flow','stop_calibration',None),('ai_record_maintenance','record_maintenance',None)],
  'drying':[('drying','module_status','dryer_state'),('dry_profiles','dry_profiles',None),('ai_pause_drying','pause_drying',None),('ai_resume_drying','resume_drying',None),('ai_stop_drying','stop_drying',None)],
  'camera':[('photo','photo',None),('camera','module_status','camera'),('light_on','light_on',None),('light_off','light_off',None),('finish_on','finish_on',None),('finish_off','finish_off',None)],
  'more':[('night_on','night_on',None),('night_off','night_off',None),('ai_restore_print','recover',None),('calibrations','module_status','calibration_run_state'),('ai_record_maintenance','module_status','maintenance_state')],
 }
 def menu(rows,title):bot.menu(config,[(t(label),cmd,arg) for label,cmd,arg in rows]+[(t('back'),'start',None)],title,columns=2)
 if command in sections:menu(sections[command],t({'calibrations':'calibrations','drying':'drying','camera':'camera','more':'more'}[command]));return True
 if command=='calibration_status' or (command=='module_status' and argument=='calibration_run_state'):
  job=bot.relay('calibration_run_state',{})
  kind=job.get('kind')
  state=job.get('state')
  label={'bed':'ai_calibrate_bed','vibration':'vibration'}.get(kind,'flow' if job.get('heads') else 'cal_status')
  phases=('idle','starting','loading','calibrating','saving','finishing','failed','interrupted','completed','stopped')
  lines=[t(label), t('cal_'+state) if state in phases else t('unknown')]
  slot=job.get('activeSlot')
  if type(slot) is int and 0<=slot<4:lines.append(t('head')+' '+str(slot+1))
  for row in job.get('results') or []:
   if type(row.get('slot')) is int and type(row.get('value')) in (int,float):
    lines.append(t('head')+' '+str(row['slot']+1)+' · K '+str(row['value']))
  bot.say(config,'\n'.join(lines))
  return True
 if command=='calibrate_vibration':
  plan=bot.relay('vibration_calibration_prepare',{})
  bot.propose(config,'vibration_calibration_start',{'token':plan['token'],'confirmed':True},t('vibration')+'\n\n'+t('qvibration'),ttl=25)
  return True
 if command=='calibrate_flow' and argument is not None:
  choice=str(argument).strip().lower()
  if choice in ('1','2','3','4','all'):
   command='calibrate_selected'
   argument=[1,2,3,4] if choice=='all' else [int(choice)]
 if command in ('calibrate_heads','calibrate_flow'):
  bot.menu(config,[(t('head')+' '+str(head),'calibrate_selected',[head]) for head in range(1,5)]+[(t('all_heads'),'calibrate_selected',[1,2,3,4]),(t('back'),'calibrations',None)],t('flow'),columns=2);return True
 if command=='module_status':
  if argument=='camera':
   state=bot.gallery.state();bot.say(config,t('camera')+'\n'+t('light')+': '+('✅' if state.get('light') else '❌')+'\n'+t('ai_set_finish_photo')+': '+('✅' if state.get('finishPhoto') else '❌'))
  elif argument in ('dryer_state','maintenance_state'):
   state=bot.relay(argument,{})
   if argument=='maintenance_state':
    value=state.get('value') or {};state={key:value.get(key) for key in ('service','bed')}
   else:state={key:state[key] for key in ('state','kind','activeSlot','remaining','temp','mode','chamber_target','bedTemperature','chamberTemperature') if key in state}
   bot.say(config,json.dumps(state,ensure_ascii=False,indent=2))
  return True
 if command=='dry_profiles':
  entries=bot.relay('dryer_profiles',{}).get('entries',{})
  if not entries:bot.say(config,t('no_profiles'));return True
  library=bot.moon.item('u1_filament_library_v1',{})
  colors={row['id']:row for row in library.get('entries',[])}
  rows=[]
  for key,profile in list(entries.items())[:40]:
   if key.startswith('color:'):
    color=colors.get(key[6:],{});name=' · '.join(str(color[k]) for k in ('name','manufacturer','material') if color.get(k))
    if not name:continue
   else:name=key.removeprefix('material:')
   label=name+' · '+str(profile.get('temperature'))+' °C · '+str(round(profile.get('seconds',0)/3600,1))+' h'
   rows.append((label,'dry_profile',{'key':key,'profile':profile}))
  bot.menu(config,rows+[(t('back'),'drying',None)],t('dry_profiles'));return True
 if command in ('finish_on','finish_off'):
  bot.authorize(config);bot.gallery.change('settings',{'finishPhoto':command=='finish_on'});bot.say(config,t('accepted'));return True
 if command not in ('calibrate_bed','calibrate_selected','stop_calibration','pause_drying','resume_drying','stop_drying','dry_profile','record_maintenance','recover'):return False
 if command=='recover':
  plan=bot.relay('recovery_prepare',{});bot.propose(config,'recovery_resume',{'token':plan['token'],'confirmed':True},t('ai_restore_print')+'\n\n'+t('qrestore'));return True
 tool=command;args={}
 if command=='calibrate_selected':tool='calibrate_filament';args={'heads':argument,'saveResults':True}
 if command=='dry_profile':
  if not isinstance(argument,dict):raise ValueError('Invalid profile')
  current=bot.relay('dryer_profiles',{}).get('entries',{}).get(argument.get('key'))
  if current!=argument.get('profile') or not isinstance(current,dict):raise ValueError('Profile changed')
  tool='start_drying';args={'mode':current.get('mode','bed'),'temperature':current['temperature'],'minutes':current['seconds']/60,'limit':current['limit'],'chamberTarget':current.get('chamberTarget',40)}
 if tool=='stop_calibration':
  job=bot.relay('calibration_run_state',{})
  if job.get('kind') is not None or job.get('state') not in ('starting','loading','calibrating','saving','finishing'):
   bot.say(config,t('no_flow'))
   return True
 plan=prepare(bot.moon,tool,args)
 question=t('ai_'+tool)+(('\n'+json.dumps(args,ensure_ascii=False)) if args else '')
 if tool=='calibrate_filament':
  question=t('flow')+' · '+', '.join(map(str,argument))+'\n'+t('save_k')
 elif tool=='stop_calibration':
  question=t('qstop_flow')
 safety={'calibrate_bed':'qbed','calibrate_filament':'qfilament','start_drying':'qdrying','resume_drying':'qdrying','record_maintenance':'qmaintenance'}.get(tool)
 if safety:question+='\n\n'+t(safety)
 bot.propose(config,plan['operation'],plan['payload'],question,ttl=min(45,plan.get('expiresIn',45)),guard=plan.get('guard'))
 return True
