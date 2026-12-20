import sys,json,csv,math,zipfile
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pypdf import PdfReader
from core import ROOT,statistics
from exporter import symbols,tiles
reports=[]
for item in json.loads((ROOT/'qa/portrait-delivery.json').read_text()):
 folder=Path(item['output']);p=json.loads((folder/'可编辑项目.bead.json').read_text());st=statistics(p);expected=Counter({s['code']:s['count'] for s in st});syms=symbols(st);start=2+math.ceil(len(st)/32);count=len(tiles(p));pdfs={}
 for filename,bw in [('彩色色号图纸.pdf',False),('黑白符号图纸.pdf',True)]:
  reader=PdfReader(folder/filename);assert len(reader.pages)==start+count;collected=Counter();embedded=False
  for page in reader.pages[start:]:
   def visitor(text,cm,tm,font,size):
    x,y=tm[4],tm[5]
    if 25*72/25.4<=x<185*72/25.4 and 69*72/25.4<y<249*72/25.4:
     v=text.strip()
     if v:collected[v]+=1
   page.extract_text(visitor_text=visitor)
  target=Counter({syms[k]:v for k,v in expected.items()}) if bw else expected
  assert collected==target,(filename,collected-target,target-collected)
  for page in reader.pages:
   assert '\ufffd' not in page.extract_text()
   for f in page['/Resources']['/Font'].values():
    desc=f.get_object().get('/FontDescriptor')
    if desc and desc.get_object().get('/FontFile2'):embedded=True
  assert embedded
  pdfs[filename]={'pages':len(reader.pages),'construction_pages':count,'verified_cell_labels':sum(collected.values()),'embedded_font':embedded}
 with (folder/'用料清单.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
 assert {r['色号']:int(r['准确颗数']) for r in rows}==dict(expected)
 assert all(int(r['备料颗数'])==math.ceil(int(r['准确颗数'])*1.05) for r in rows)
 with zipfile.ZipFile(folder/'图纸交付包.zip') as z:
  for name in z.namelist():assert z.read(name)==(folder/name).read_bytes()
 reports.append({'composition':item['composition'],'pdfs':pdfs,'beads':sum(expected.values()),'colors':len(expected),'empty_cells':p['params']['width']*p['params']['height']-sum(expected.values()),'csv_verified':True,'zip_verified':True})
(ROOT/'qa/portrait-export-report.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2));print(json.dumps(reports,ensure_ascii=False,indent=2))
