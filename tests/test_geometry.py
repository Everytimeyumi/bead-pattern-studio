import unittest,io,base64,tempfile,copy
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
import cloud,core
from portrait import fit_layer,contain_size
class GeometryTests(unittest.TestCase):
 def test_canvas_preserves_all_four_edges(self):
  for size in [(1800,90),(90,1800),(100,100),(1,40000),(40000,1),(3,5),(1701,961)]:
   im=Image.new('RGBA',size,'red');source=core.image_url(im)
   encoded,g=cloud.prepare_image(source);canvas=core.read_image(encoded)
   x,y,w,h=g['content_box'];self.assertGreaterEqual(w,1);self.assertGreaterEqual(h,1)
   self.assertEqual(canvas.getchannel('A').getbbox(),(x,y,x+w,y+h))
   self.assertEqual(canvas.size,tuple(g['canvas_size']))
   self.assertEqual(canvas.getpixel((x,y)),(255,0,0,255));self.assertEqual(canvas.getpixel((x+w-1,y+h-1)),(255,0,0,255))
   self.assertEqual((w,h),contain_size(size,canvas.size))
 def test_full_mode_overrides_stale_crop_and_cover(self):
  im=Image.new('RGBA',(80,20),'red');ImageDraw.Draw(im).rectangle((40,0,79,19),fill='blue')
  p=core.generate({'source':core.image_url(im),'params':{'width':24,'height':24,'background':'original','fit':'cover','composition':'shoulders','crop':{'x':.5,'y':0,'width':.5,'height':1},'preserve_full':True}})
  self.assertEqual(p['params']['fit'],'contain');self.assertIsNone(p['params']['crop']);self.assertEqual(p['params']['composition'],'full')
  self.assertEqual(sum(s['count'] for s in core.statistics(p)),24*6)
  pixels=core.preview(p);left=pixels.getpixel((0,12));right=pixels.getpixel((23,12))
  self.assertGreater(left[0],left[2]);self.assertGreater(right[2],right[0])
 def test_exif_orientation_normalized(self):
  im=Image.new('RGB',(40,20),'red');exif=im.getexif();exif[274]=6;buf=io.BytesIO();im.save(buf,format='JPEG',exif=exif)
  result=cloud.image_info('data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode())
  self.assertEqual(result['size'],[20,40]);self.assertEqual(core.read_image(result['source']).size,(20,40))
 def test_configurable_root_and_versioned_addresses(self):
  with tempfile.TemporaryDirectory() as d,patch.object(cloud,'HOME',Path(d)):
   c=copy.deepcopy(cloud.DEFAULT);c['vision']['base_url']='https://example.test/';c['image']['base_url']='https://another.test/custom/v1/'
   r=cloud.save_config(c);self.assertEqual(r['vision']['base_url'],'https://example.test/v1');self.assertEqual(r['image']['base_url'],'https://another.test/custom/v1')
   self.assertEqual(cloud.config()['vision']['base_url'],r['vision']['base_url'])
 def test_single_pixel_panorama_does_not_crash(self):
  for size in [(40000,1),(1,40000)]:
   out=fit_layer(Image.new('RGBA',size,'red'),(240,240));self.assertIsNotNone(out.getbbox())
