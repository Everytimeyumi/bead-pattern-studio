import tempfile,unittest,json,copy
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import cloud,core
class CloudTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.old=cloud.HOME;cloud.HOME=Path(self.tmp.name)
  self.source=core.image_url(Image.new('RGBA',(20,20),(180,120,100,255)))
 def tearDown(self):cloud.HOME=self.old;self.tmp.cleanup()
 def test_config_never_persists_secret(self):
  c=copy.deepcopy(cloud.DEFAULT);c['vision']['api_key']='test-secret'
  with patch.dict(cloud.SESSION,{},clear=True),patch('keyring.set_password',side_effect=RuntimeError):
   result=cloud.save_config(c)
   self.assertTrue(result['vision']['configured']);self.assertNotIn('test-secret',json.dumps(result));self.assertNotIn('test-secret',(cloud.HOME/'settings.json').read_text())
 def test_analysis_repairs_once(self):
  good={'subject_type':'animal','subject_count':1,'subjects':['猫'],'appearance':'白猫','composition':'正面','lighting':'柔光','background':'白色','suggestions':'保留毛色'}
  def response(x):return {'choices':[{'message':{'content':x}}]}
  with patch('cloud.request',side_effect=[response('bad'),response(json.dumps(good))]) as req:
   self.assertEqual(cloud.analyze(self.source),good);self.assertEqual(req.call_count,2)
  with patch('cloud.request',return_value=response('{}')) as req:
   with self.assertRaises(ValueError):cloud.analyze(self.source)
   self.assertEqual(req.call_count,2)
 def test_stopped_task_resume_does_not_resubmit(self):
  with patch('threading.Thread.start'):
   j=cloud.start({'source':self.source,'role':'image'});j=cloud.load_job(j['id']);j['remote_id']='known';j['status']='timeout';cloud.persist(j)
   cloud.control(j['id'],'resume')
  with patch('cloud.request',return_value={'task_status':'FAILED'}) as req:
   cloud.worker(j['id']);self.assertEqual(req.call_args.args[1],'/tasks/known');self.assertEqual(req.call_count,1)
  self.assertEqual(cloud.load_job(j['id'])['status'],'failed')
 def test_stop_during_submission_keeps_remote_id(self):
  with patch('threading.Thread.start'):j=cloud.start({'source':self.source,'role':'image'})
  def submission(*a,**k):cloud.control(j['id'],'stop');return {'task_id':'retained'}
  with patch('cloud.request',side_effect=submission):cloud.worker(j['id'])
  d=cloud.load_job(j['id']);self.assertEqual(d['status'],'stopped');self.assertEqual(d['remote_id'],'retained')
 def test_v3_counts_alpha_and_secret_rejection(self):
  im=Image.new('RGBA',(16,16),(210,140,120,255));im.paste((0,0,0,0),(0,0,8,16));source=core.image_url(im)
  meta={'original':source,'processed':source,'config':{'vision':{'model':'test'}},'prompt':'test','prompt_version':1,'options':{},'job_id':'test'}
  p=core.generate({'source':source,'cloud':meta,'params':{'width':16,'height':16,'background':'original','max_colors':4}})
  self.assertEqual(p['version'],3);self.assertEqual(sum(c['count'] for c in core.statistics(p)),128)
  self.assertLessEqual(len(core.statistics(p)),4);core.validate_project(json.loads(json.dumps(p)))
  p['cloud']['config']['vision']['api_key']='secret'
  with self.assertRaises(ValueError):core.validate_project(p)
 def test_http_errors_are_redacted(self):
  import urllib.error
  for status in (401,403,429,500):
   with patch('cloud.key',return_value='secret'),patch('urllib.request.urlopen',side_effect=urllib.error.HTTPError('https://example.test',status,'secret upstream body',{},None)):
    with self.assertRaises(ValueError) as e:cloud.request('vision','/chat/completions',{})
    self.assertNotIn('secret',str(e.exception))
 def test_network_failure_never_reposts(self):
  import urllib.error
  with patch('cloud.key',return_value='secret'),patch('urllib.request.urlopen',side_effect=urllib.error.URLError('offline')) as req:
   with self.assertRaises(ValueError):cloud.request('image','/images/generations',{})
   self.assertEqual(req.call_count,1)
 def test_restart_marks_interrupted_task(self):
  with patch('threading.Thread.start'):j=cloud.start({'source':self.source,'role':'image'})
  cloud.recover_interrupted();self.assertEqual(cloud.load_job(j['id'])['status'],'stopped')
 def test_all_subject_templates_preserve_structure(self):
  for subject in ('person','animal','landscape','object','illustration'):
   for style in ('保留原貌','写实优化','动漫','扁平插画','水彩','自定义'):
    text=cloud.prompt({'subject':subject,'style':style,'background':'transparent'})
    self.assertIn(style,text);self.assertIn('RGBA',text);self.assertIn('不绘制网格',text)
 def test_original_resolution_retained(self):
  source=core.image_url(Image.new('RGB',(1800,1700),'white'))
  with patch('threading.Thread.start'):j=cloud.start({'source':source,'role':'image'})
  self.assertEqual(core.read_image(cloud.load_job(j['id'])['source']).size,(1800,1700))
 def test_output_size_preserves_landscape_and_portrait(self):
  for dimensions,expected in [((1600,900),'1280x720'),((1200,1600),'960x1280'),((1000,1000),'1280x1280')]:
   self.assertEqual(cloud.output_size(core.image_url(Image.new('RGB',dimensions,'white'))),expected)
if __name__=='__main__':unittest.main()
