import sys,unittest,copy,tempfile,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
from core import *
from exporter import tiles,export_bundle
from pypdf import PdfReader
class PipelineTests(unittest.TestCase):
 def make(self,im=None,**params):return generate({'source':image_url(im or Image.new('RGBA',(32,18),(25,80,170,255))),'params':{'width':16,'height':9,'background':'original',**params}})
 def test_deterministic_and_palette_bound(self):
  p=self.make();q=self.make();self.assertEqual(p['grid'],q['grid']);self.assertEqual(len(statistics(p)),1);self.assertEqual(sum(s['count'] for s in statistics(p)),144)
 def test_alpha_preserved_and_empty_not_counted(self):
  im=Image.new('RGBA',(16,9),(200,60,10,0));im.paste((200,60,10,255),(4,2,12,7));p=self.make(im)
  self.assertEqual(sum(s['count'] for s in statistics(p)),40);self.assertIsNone(p['grid'][0][0])
 def test_fully_transparent(self):
  p=self.make(Image.new('RGBA',(16,9)));self.assertEqual(statistics(p),[])
 def test_filled_background(self):
  p=self.make(Image.new('RGBA',(16,9)),background='simplify');self.assertEqual(sum(s['count'] for s in statistics(p)),144)
 def test_portrait_contain_and_cover(self):
  im=Image.new('RGBA',(10,40),(0,80,255,255));contain=self.make(im);cover=self.make(im,fit='cover');self.assertLess(sum(s['count'] for s in statistics(contain)),144);self.assertEqual(sum(s['count'] for s in statistics(cover)),144)
 def test_max_colors(self):
  rng=np.random.default_rng(1);p=self.make(Image.fromarray(rng.integers(0,256,(90,160,3),dtype=np.uint8)),max_colors=8);self.assertLessEqual(len(statistics(p)),8)
 def test_mask_can_override_auto(self):
  p=generate({'source':image_url(Image.new('RGB',(16,9),'blue')),'mask':image_url(Image.new('L',(16,9),0)),'params':{'width':16,'height':9,'background':'transparent'}});self.assertEqual(statistics(p),[])
 def test_roundtrip_edits_and_stats(self):
  p=self.make();p['grid'][0][0]=None;p['grid'][0][1]='A1';q=json.loads(json.dumps(p));validate_project(q);self.assertEqual(p['grid'],q['grid']);self.assertEqual(sum(s['count'] for s in statistics(q)),143)
 def test_invalid_data(self):
  for bad in ('broken','data:image/png;base64,AAAA'):
   with self.assertRaises(ValueError):read_image(bad)
  for params in ({'width':0},{'height':401},{'width':400,'height':400},{'pitch_mm':float('nan')},{'max_colors':3.5}):
   with self.assertRaises(ValueError):parameters(params)
  p=self.make();p['grid'][0][0]='FAKE'
  with self.assertRaises(ValueError):validate_project(p)
 def test_auto_segmentation_fallback(self):
  mask,messages=foreground(Image.new('RGBA',(80,45),(120,120,120,255)))
  self.assertTrue(messages);self.assertEqual(mask.getextrema(),(255,255))
 def test_palette_validation(self):
  p=palette();self.assertEqual(len(p['colors']),221);p['colors'].append(p['colors'][0])
  with self.assertRaises(ValueError):validate_palette(p)
 def test_large_image(self):
  p=self.make(Image.new('RGB',(5000,3000),'red'),fit='cover');self.assertEqual(sum(s['count'] for s in statistics(p)),144)
 def test_tile_coverage_no_duplicate(self):
  p=self.make(width=160,height=90);seen=set()
  for t in tiles(p):
   for y in range(t['y'],t['y']+t['h']):
    for x in range(t['x'],t['x']+t['w']):self.assertNotIn((x,y),seen);seen.add((x,y))
  self.assertEqual(len(tiles(p)),8);self.assertEqual(len(seen),14400)
 def test_export_consistency_and_embedded_font(self):
  p=self.make();p['title']='孔雀测试';p['grid'][0][0]=None
  with tempfile.TemporaryDirectory() as tmp:
   result=export_bundle(p,tmp);self.assertEqual(result['total_beads'],143)
   import csv,zipfile
   with open(Path(tmp)/'用料清单.csv',encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
   self.assertEqual(sum(int(r['准确颗数']) for r in rows),143)
   reader=PdfReader(Path(tmp)/'彩色色号图纸.pdf');self.assertEqual(len(reader.pages),4)
   self.assertIn('孔雀测试',reader.pages[0].extract_text());self.assertIn('施工块 01',reader.pages[-1].extract_text())
   embedded=False
   for page in reader.pages:
    for ref in page['/Resources']['/Font'].values():
     font=ref.get_object();desc=font.get('/FontDescriptor')
     if desc and desc.get_object().get('/FontFile2'):embedded=True
   self.assertTrue(embedded)
   with zipfile.ZipFile(Path(tmp)/'图纸交付包.zip') as z:self.assertIn('可编辑项目.bead.json',z.namelist())
if __name__=='__main__':unittest.main()
