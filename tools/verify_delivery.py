import sys,json,csv,math,zipfile
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pypdf import PdfReader
from core import ROOT,statistics
from exporter import symbols
folder=ROOT/'exports/孔雀-160x90-32色';p=json.loads((folder/'可编辑项目.bead.json').read_text());st=statistics(p);expected=Counter({s['code']:s['count'] for s in st});syms=symbols(st);report={}
for name,bw in [('彩色色号图纸.pdf',False),('黑白符号图纸.pdf',True)]:
 reader=PdfReader(folder/name);assert len(reader.pages)==11
 collected=Counter()
 for page in reader.pages[3:]:
  def visitor(text,cm,tm,font,size):
   x,y=tm[4],tm[5]
   if 25*72/25.4<=x<185*72/25.4 and 69*72/25.4<y<249*72/25.4:
    v=text.strip()
    if v:collected[v]+=1
  page.extract_text(visitor_text=visitor)
 target=Counter({syms[k]:v for k,v in expected.items()}) if bw else expected
 assert collected==target,(name,collected-target,target-collected)
 assert all('\ufffd' not in pg.extract_text() for pg in reader.pages)
 report[name]={'pages':len(reader.pages),'construction_pages':8,'cell_labels_verified':sum(collected.values()),'counts_match':True}
with (folder/'用料清单.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
assert {r['色号']:int(r['准确颗数']) for r in rows}==dict(expected)
assert all(int(r['备料颗数'])==math.ceil(int(r['准确颗数'])*1.05) for r in rows)
with zipfile.ZipFile(folder/'图纸交付包.zip') as z:
 for name in z.namelist():assert z.read(name)==(folder/name).read_bytes()
report.update(beads=sum(expected.values()),colors=len(expected),csv_verified=True,zip_verified=True)
(ROOT/'qa/delivery-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
