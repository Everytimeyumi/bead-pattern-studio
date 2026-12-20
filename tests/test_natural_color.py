import unittest
import numpy as np
from natural_color import refine_palette,mix_photo
class NaturalColorTests(unittest.TestCase):
 def test_refinement_reduces_source_error(self):
  values=np.array([[20,3,2],[21,4,2],[65,10,12],[66,11,12]],np.float32)
  palette=np.array([[0,0,0],[100,0,0],[20,3,2],[65,10,12]],np.float32)
  old=np.array([0,1]);new=refine_palette(values,palette,old,np.ones(4))
  loss=lambda ids:np.min(((values[:,None]-palette[ids])**2).sum(2),axis=1).sum()
  self.assertLess(loss(new),loss(old));self.assertLessEqual(len(new),2)
 def test_mix_preserves_alpha_details_and_palette_for_varied_tones(self):
  palette=np.array([[0,0,0],[70,45,30],[140,100,75],[210,175,140],[255,255,255]])
  for tone in [(60,40,25),(150,100,70),(225,190,165)]:
   rgb=np.full((15,20,3),tone,np.uint8);active=np.ones((15,20),bool);active[:,0]=False
   details=np.zeros_like(active);details[4:7,6:11]=True
   base=np.full(active.shape,2);base[~active]=-1
   result=mix_photo(rgb,active,palette,np.arange(5),base,details)
   self.assertTrue(np.array_equal(result[details],base[details]));self.assertTrue(np.all(result[~active]==-1))
   self.assertTrue(set(result[active]).issubset(set(range(5))))
   self.assertTrue(np.array_equal(result,mix_photo(rgb,active,palette,np.arange(5),base,details)))

class GenericPhotoTests(unittest.TestCase):
 def test_generic_photo_mode_uses_refinement_without_vision(self):
  from unittest.mock import patch
  import core
  from PIL import Image
  rgb=np.zeros((24,24,4),dtype=np.uint8)
  rgb[:,:,:3]=np.linspace(70,210,24).astype(np.uint8)[None,:,None];rgb[:,:,3]=255;rgb[:,:3,3]=0
  source=core.image_url(Image.fromarray(rgb))
  with patch('core.analyze',side_effect=AssertionError('must not use platform vision')),patch('core.refine_palette',wraps=core.refine_palette) as refine,patch('core.mix_photo',wraps=core.mix_photo) as mix:
   p=core.generate({'source':source,'params':{'width':24,'height':24,'max_colors':8,'processing':'generic','background':'original','photo_detail':True}})
   self.assertTrue(refine.called);self.assertTrue(mix.called)
   self.assertLessEqual(len(core.statistics(p)),8);self.assertEqual(sum(s['count'] for s in core.statistics(p)),21*24)
   self.assertTrue(p['diagnostics']['photo_detail'])
 def test_legacy_generic_output_is_unchanged(self):
  import core
  from PIL import Image
  source=core.image_url(Image.new('RGB',(24,24),(180,130,110)))
  params={'width':24,'height':24,'background':'original'}
  a=core.generate({'source':source,'params':params});b=core.generate({'source':source,'params':{**params,'photo_detail':False}})
  self.assertEqual(a['grid'],b['grid'])
