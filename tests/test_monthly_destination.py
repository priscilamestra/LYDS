import unittest, tempfile, json, subprocess, sys, copy, os
from pathlib import Path
root=Path(__file__).resolve().parents[1]; scripts=root/'agent-skill/lyds-commercial-research/scripts'; sys.path.insert(0,str(scripts)); import lyds_workspace_config as w
class Monthly(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup); self.p=Path(self.t.name)/'workspace.json'; self.c=w.empty_config(); self.c['drive'].update(root_folder_id='SYNTH_ROOT_00001',templates_folder_id='SYNTH_TPLS_00001',central_root_folder_id='SYNTH_CROOT_00001'); self.c['templates'].update(central_spreadsheet_id='SYNTH_TPLC_00001',lista_individual_spreadsheet_id='SYNTH_TPLL_00001'); self.c['drive']['years']['2026']={'folder_id':'SYNTH_YEAR_2026','central_spreadsheet_id':'SYNTH_CENTRAL_2026','months':{}}; self.c['lists']=[{'spreadsheet_id':'SYNTH_EXISTING_00001','title':'Old','year':'2026','month':'Dezembro','folder_id':'SYNTH_YEAR_2026','mode':'enriquecimento','extra':'keep'}]; self.c['private_extra']={'keep':'value'}; self.p.write_text(json.dumps(self.c),encoding='utf8')
 def plan(self,**kwargs): return w.build_plan(self.c,config_path=self.p,exists=True,**kwargs)
 def cli(self,*args):
  p=subprocess.run([sys.executable,str(scripts/'lyds_workspace_config.py'),*args,'--config',str(self.p)],capture_output=True,text=True,encoding='utf8',env={**os.environ, "PYTHONUTF8": "1"}); return p.returncode,json.loads(p.stdout)
 def test_missing_month(self):
  before=copy.deepcopy(self.c); plan,code=self.plan(year='2026',month='Dezembro'); self.assertEqual(code,0); self.assertIsNone(plan['resolved']['target_list_folder_id']); self.assertIn('drive.years.2026.months.Dezembro.folder_id',plan['needs_setup']); self.assertEqual([x['action'] for x in plan['steps'] if x.get('resource')=='month_folder'],['locate_or_create','persist_and_replan']); self.assertFalse(any(x.get('resource')=='new_individual_list' for x in plan['steps'])); self.assertEqual(self.c,before)
 def test_month_and_no_month(self):
  self.c['drive']['years']['2026']['months']['Dezembro']={'folder_id':'SYNTH_MONTH_2026_12'}; p,_=self.plan(year='2026',month='Dezembro'); self.assertEqual(next(x for x in p['steps'] if x.get('resource')=='new_individual_list')['destination_folder_id'],'SYNTH_MONTH_2026_12'); self.assertEqual(p['resolved']['existing_lists_in_month'][0]['folder_id'],'SYNTH_YEAR_2026'); p,_=self.plan(year='2026'); self.assertFalse(any(x.get('resource')=='new_individual_list' for x in p['steps'])); self.assertIsNone(p['resolved']['target_list_folder_id'])
 def test_access_block_and_new_year(self):
  p,code=self.plan(year='2026',month='Dezembro',access_status='access_denied'); self.assertEqual(code,2); self.assertTrue(p['do_not_duplicate']); p,_=self.plan(year='2027',month='Janeiro'); s=p['steps']; self.assertLess(next(i for i,x in enumerate(s) if x.get('resource')=='annual_central'),next(i for i,x in enumerate(s) if x.get('resource')=='month_folder')); self.assertFalse(any(x.get('resource')=='new_individual_list' for x in s))
 def test_set_and_register(self):
  code,_=self.cli('register-list','--spreadsheet-id','SYNTH_NEW_00001','--title','New','--year','2026','--month','Dezembro','--mode','enriquecimento','--folder-id','SYNTH_YEAR_2026'); self.assertNotEqual(code,0)
  code,_=self.cli('set','--year','2026','--month','Dezembro','--month-folder-id','SYNTH_MONTH_2026_12'); self.assertEqual(code,0); data=json.loads(self.p.read_text(encoding='utf8')); self.assertEqual(data['private_extra'],self.c['private_extra']); self.assertEqual(data['lists'],self.c['lists']); self.assertEqual(data['drive']['years']['2026']['folder_id'],'SYNTH_YEAR_2026')
  code,_=self.cli('register-list','--spreadsheet-id','SYNTH_NEW_00001','--title','New','--year','2026','--month','Dezembro','--mode','enriquecimento','--folder-id','SYNTH_YEAR_2026'); self.assertNotEqual(code,0)
  code,_=self.cli('register-list','--spreadsheet-id','SYNTH_NEW_00001','--title','New','--year','2026','--month','Dezembro','--mode','enriquecimento','--folder-id','SYNTH_MONTH_2026_12'); self.assertEqual(code,0)
  code,_=self.cli('register-list','--spreadsheet-id','SYNTH_EXISTING_00001','--title','Old','--year','2026','--month','Dezembro','--mode','enriquecimento'); self.assertEqual(code,0); data=json.loads(self.p.read_text(encoding='utf8')); self.assertEqual(data['lists'][0]['folder_id'],'SYNTH_YEAR_2026'); self.assertEqual(data['lists'][0]['extra'],'keep')
  code,_=self.cli('register-list','--spreadsheet-id','SYNTH_EXISTING_00001','--title','Old','--year','2026','--month','Dezembro','--mode','enriquecimento','--folder-id','SYNTH_MONTH_2026_12'); self.assertNotEqual(code,0)
 def test_annual_folder_cannot_be_month(self):
  self.c['drive']['years']['2026']['months']['Dezembro']={'folder_id':'SYNTH_YEAR_2026'}
  with self.assertRaises(ValueError): self.plan(year='2026',month='Dezembro')
 def test_commercial_refuses_unresolved_destination(self):
  research=Path(self.t.name)/'research.json'; config=Path(self.t.name)/'config.json'; output=Path(self.t.name)/'output.json'
  research.write_text('{}',encoding='utf8'); config.write_text('{}',encoding='utf8')
  args=[sys.executable,str(scripts/'lyds_commercial_view.py'),'--research',str(research),'--config',str(config),'--output',str(output),'--format','sheets','--workspace-config',str(self.p)]
  for extra in ([],['--year','2026','--month','Dezembro']):
   result=subprocess.run(args+extra,capture_output=True,text=True,encoding='utf8',env={**os.environ,'PYTHONUTF8':'1'})
   self.assertNotEqual(result.returncode,0); self.assertFalse(output.exists())
 def test_month_requires_year(self):
  with self.assertRaises(ValueError): self.plan(month='Dezembro')
if __name__ == "__main__":
 unittest.main(verbosity=2)
