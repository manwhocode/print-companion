import json,tempfile,time,unittest,uuid
from unittest.mock import patch
from u1_ai.companion_tools import TOOLS,prepare,execute
from u1_ai.codex_account import parse_plan,plan_schema
from u1_ai.gateway import Gateway,schemas
from u1_ai.storage import Settings
from u1_ai.openai_client import OpenAIError

class Moon:
 def __init__(self):self.calls=[];self.dryer='idle';self.job='job';self.state='calibrating'
 def relay(self,operation,payload,**kwargs):
  self.calls.append((operation,payload))
  if operation.endswith('_prepare'):return {'token':'plan'}
  if operation=='dryer_state':return {'state':self.dryer,'deadline':123}
  if operation=='calibration_run_state':return {'state':self.state,'id':self.job}
  if operation=='night_state':return {'revision':'r','start':'22:00','end':'06:00','zone':'UTC'}
  if operation=='maintenance_state':return {'value':{'revision':'r'}}
  return {'state':'starting'}

class Tests(unittest.TestCase):
 def test_all_new_tools_prepare_without_executing_or_moving(self):
  samples={'heads':[1,4],'saveResults':True,'mode':'chamber','temperature':60,'minutes':60,'limit':60,'chamberTarget':40,'enabled':True}
  for name,props in TOOLS.items():
   with self.subTest(name=name):
    moon=Moon();moon.dryer='paused' if name=='resume_drying' else 'running' if name in ('pause_drying','stop_drying') else 'idle'
    with patch('u1_ai.companion_tools.camera',return_value={}):plan=prepare(moon,name,{k:samples[k] for k in props})
    self.assertTrue(plan['operation']);self.assertTrue(all(op.endswith(('_state','_prepare')) for op,_ in moon.calls))
    if name.startswith('calibrate_'):self.assertEqual(plan['expiresIn'],25)
 def test_calibration_only_executes_after_confirm_and_rejects_expired_token(self):
  with tempfile.TemporaryDirectory() as root:
   st=Settings(root);st.change({'revision':st.get()['revision'],'apiKey':'only-unit-tests-secret','model':'test','enabled':True,'consent':True,'access':'control'},True)
   moon=Moon();now=[1000];gateway=Gateway(st,root,moon,lambda:now[0])
   proposal=gateway.call('calibrate_bed',{},'owner','chat')
   self.assertEqual(moon.calls,[('bed_calibration_prepare',{})]);self.assertFalse(proposal['executed'])
   with self.assertRaises(ValueError):gateway.confirm(proposal['actionId'],'owner',False)
   gateway.confirm(proposal['actionId'],'owner',True)
   self.assertEqual(moon.calls[-1],('bed_calibration_start',{'token':'plan','confirmed':True}))
   with self.assertRaises(ValueError):gateway.confirm(proposal['actionId'],'owner',True)
   proposal=gateway.call('calibrate_bed',{},'owner','chat');now[0]+=26
   with self.assertRaises(ValueError):gateway.confirm(proposal['actionId'],'owner',True)
   self.assertEqual(sum(op=='bed_calibration_start' for op,_ in moon.calls),1)
 def test_filament_heads_and_drying_limits_are_validated(self):
  moon=Moon()
  plan=prepare(moon,'calibrate_filament',{'heads':[1,4],'saveResults':True})
  self.assertEqual(moon.calls[0][1]['heads'],[0,3])
  for heads in ([0],[True],[1,1],[5]):
   with self.assertRaises(ValueError):prepare(moon,'calibrate_filament',{'heads':heads,'saveResults':True})
  for temp in (101,True,float('nan')):
   with self.assertRaises(ValueError):prepare(moon,'start_drying',{'mode':'bed','temperature':temp,'minutes':60,'limit':60,'chamberTarget':40})
 def test_changed_calibration_is_not_stopped_by_old_confirmation(self):
  moon=Moon();plan=prepare(moon,'stop_calibration',{});moon.job='new-job'
  with self.assertRaises(ValueError):execute(moon,{'id':'id',**plan})
  self.assertNotIn('calibration_run_stop',[op for op,_ in moon.calls])
 def test_codex_and_api_both_expose_new_actions_and_typed_parameters(self):
  self.assertTrue(set(TOOLS).issubset(plan_schema(True)['properties']['action']['enum']))
  self.assertTrue(set(TOOLS).issubset({s['name'] for s in schemas('control')}))
  result=parse_plan(json.dumps({'answer':'Ready','action':'calibrate_filament','filename':None,'parameters':{'heads':[1],'saveResults':True}}),True)
  self.assertEqual(result['u1Action']['arguments']['heads'],[1])
  with self.assertRaises(OpenAIError):parse_plan(json.dumps({'answer':'x','action':'calibrate_bed','filename':None,'parameters':{}}),False)

if __name__=='__main__':unittest.main()
