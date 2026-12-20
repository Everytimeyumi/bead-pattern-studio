import unittest,json,copy,base64,hashlib
from unittest.mock import patch
from pathlib import Path
from PIL import Image
import numpy as np
from core import ROOT,generate,image_url,validate_project,analyze,read_image,parameters
from portrait import fingerprint,effective_mask,crop_rect,validate_strokes,ANALYSIS_VERSION,fit_layer,regions

class MaskStateTests(unittest.TestCase):
 def setUp(self):
  self.im=Image.new('RGBA',(32,40),(150,120,110,255));self.source=image_url(self.im)
  self.mask=Image.new('L',self.im.size,0);self.mask.paste(255,(8,0,24,40))
  self.auto={'version':ANALYSIS_VERSION,'source_fingerprint':fingerprint(self.im),'processing':'generic','status':'complete','engine':'fixture','target_face':None,'faces':[],'mask':image_url(self.mask),'messages':[]}
 def make(self,**data):
  return generate({'source':self.source,'params':{'width':16,'height':20,'background':'transparent'},**data})
 def test_original_then_remove_does_not_reuse_white_mask(self):
  original=self.make(params={'width':16,'height':20,'background':'original'})
  self.assertIsNone(original['masks']['automatic'])
  with patch('core.analyze',return_value=self.auto) as run:
   removed=self.make(masks=original['masks'])
   run.assert_called_once();self.assertIsNone(removed['grid'][0][0]);self.assertIsNotNone(removed['grid'][0][8])
 def test_unchanged_editor_empty_strokes_does_not_override_auto(self):
  p=self.make(analysis=self.auto,masks={'manual_strokes':[]});self.assertIsNone(p['grid'][0][0]);self.assertEqual(p['masks']['manual_strokes'],[])
 def test_switch_background_reuses_analysis_and_preserves_strokes(self):
  strokes=[{'kind':'remove','radius':.07,'points':[[.5,.5]]}]
  with patch('core.analyze') as run:
   filled=self.make(analysis=self.auto,masks={'manual_strokes':strokes},params={'width':16,'height':20,'background':'simplify'})
   removed=self.make(masks=filled['masks'])
   run.assert_not_called();self.assertEqual(removed['masks']['manual_strokes'],strokes);self.assertIsNone(removed['grid'][10][8])
 def test_reanalysis_keeps_manual_strokes(self):
  strokes=[{'kind':'remove','radius':.08,'points':[[.5,.5]]},{'kind':'keep','radius':.05,'points':[[.1,.1]]}]
  a=copy.deepcopy(self.auto);a['mask']=image_url(Image.new('L',self.im.size,255))
  result=np.array(effective_mask(self.im,a,strokes));self.assertEqual(result[20,16],0);self.assertEqual(result[4,3],255)
 def test_source_change_invalidates_analysis(self):
  new=Image.new('RGBA',self.im.size,'blue');a=copy.deepcopy(self.auto);a['source_fingerprint']=fingerprint(new)
  with patch('core.analyze',return_value=a) as run:
   p=self.make(source=image_url(new),analysis=self.auto);run.assert_called_once();self.assertEqual(p['source_fingerprint'],fingerprint(new))
 def test_engine_switch_recomputes(self):
  a={**self.auto,'processing':'portrait','target_face':0,'faces':[{'id':0,'box':{'x':.25,'y':.1,'width':.5,'height':.5},'landmarks':{}}]}
  with patch('core.analyze',return_value=a) as run:
   self.make(analysis=self.auto,params={'width':16,'height':20,'background':'transparent','processing':'portrait'});run.assert_called_once()
 def test_failure_does_not_generate_fake_success(self):
  with patch('core.analyze',return_value={'status':'failed','messages':['识别失败']}):
   with self.assertRaisesRegex(ValueError,'上一张图纸已保留'):self.make()
 def test_multi_person_requires_selection(self):
  with patch('core.analyze',return_value={'status':'needs_selection','messages':['请选择目标人物']}):
   with self.assertRaisesRegex(ValueError,'请选择目标人物'):self.make()
 def test_v1_kept_unchanged_and_legacy_preserved_on_generation(self):
  p=self.make(analysis=self.auto);p['version']=1;p['mask']=image_url(self.mask);p.pop('masks');p.pop('source_fingerprint');before=copy.deepcopy(p)
  validate_project(p);self.assertEqual(p,before)
  new=self.make(mask=p['mask']);self.assertEqual(new['version'],2);self.assertEqual(new['masks']['legacy_origin'],'unknown');self.assertEqual(new['grid'],p['grid'])
 def test_grid_changes_do_not_recompute_segmentation(self):
  with patch('core.analyze') as run:
   p=self.make(analysis=self.auto,params={'width':24,'height':30,'max_colors':8,'background':'transparent'});run.assert_not_called();self.assertEqual(p['masks']['automatic']['mask'],self.auto['mask'])
 def test_crop_does_not_move_source_coordinate_strokes(self):
  strokes=[{'kind':'remove','radius':.10,'points':[[.5,.5]]}];m=effective_mask(self.im,self.auto,strokes)
  c={'x':.25,'y':.25,'width':.5,'height':.5};small=fit_layer(m,(16,20),c,'cover',Image.Resampling.NEAREST)
  self.assertEqual(small.getpixel((8,10)),0);self.assertGreater(small.getpixel((8,0)),128)
 def test_original_alpha_cannot_be_recovered_by_keep_strokes(self):
  transparent=Image.new('RGBA',(32,40),(255,0,0,0));m=effective_mask(transparent,self.auto,[{'kind':'keep','radius':.25,'points':[[.5,.5]]}]);self.assertEqual(m.getextrema(),(0,0))
 def test_validations(self):
  for c in ({'x':0,'y':0,'width':float('nan'),'height':1},{'x':.8,'y':0,'width':.5,'height':1}):
   with self.assertRaises(ValueError):crop_rect(c)
  with self.assertRaises(ValueError):validate_strokes([{'kind':'remove','radius':.1,'points':[[2,0]]}])
  p=self.make(analysis=self.auto);p['source_fingerprint']='wrong'
  with self.assertRaises(ValueError):validate_project(p)
 def test_feature_regions_include_eyes_not_whole_photo(self):
  face={'box':{'x':.2,'y':.2,'width':.6,'height':.5},'landmarks':{'leftEye':[[.3,.35],[.4,.35],[.35,.4]],'rightEye':[[.6,.35],[.7,.35],[.65,.4]]}}
  f,features=regions(self.im,face);self.assertGreater(np.array(features).sum(),0);self.assertEqual(features.getpixel((0,0)),0);self.assertGreater(f.getpixel((16,20)),0)

if __name__=='__main__':unittest.main()
