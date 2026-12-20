"""Opt-in live API acceptance; uses credentials already configured by the user."""
import sys,time,json,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cloud,core,server
from exporter import export_bundle
from PIL import Image
out=core.ROOT/'qa/cloud-acceptance';out.mkdir(exist_ok=True)
report=[]
for name,path in [('成人','assets/generated-beauty/美女原图.png'),('儿童','assets/generated-boy/小男孩原图.png')]:
 source=core.image_url(Image.open(core.ROOT/path))
 analysis=cloud.analyze(source)
 j=cloud.start({'role':'image','source':source,'subject':'person','style':'保留原貌','background':'transparent'})
 print(name,j['id'],flush=True)
 while True:
  d=cloud.load_job(j['id'])
  if d['status'] not in ('queued','running'):break
  time.sleep(3)
 row={'name':name,'analysis':analysis,'job_id':j['id'],'status':d['status'],'warning':d.get('warning'),'error':d.get('error')}
 if d['status']=='complete':
  result=cloud.adopt_job(j['id']);core.read_image(result['source']).save(out/(name+'-处理图.png'))
  p=core.generate({**result,'title':name+' · 云 API 验证','params':{'width':96,'height':120,'max_colors':40,'background':'original','processing':'generic','portrait_protection':False}})
  server.save(p);folder=out/name;m=export_bundle(p,folder)
  with (folder/'用料清单.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
  assert sum(int(x['准确颗数']) for x in rows)==sum(x['count'] for x in core.statistics(p))==m['total_beads']
  assert {x['色号']:int(x['准确颗数']) for x in rows}=={x['code']:x['count'] for x in core.statistics(p)}
  core.validate_project(json.loads((folder/'可编辑项目.bead.json').read_text()))
  row.update(total_beads=m['total_beads'],colors=m['color_count'],project_id=p['id'],export=str(folder/'图纸交付包.zip'))
 report.append(row);(out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(name,row['status'],flush=True)
