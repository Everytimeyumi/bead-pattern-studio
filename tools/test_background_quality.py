"""Explicit live API comparison; never run as part of unit tests."""
import sys,json,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cloud,core,server
from PIL import Image,ImageDraw,ImageFont
root=core.ROOT/'qa/background-quality-sized';root.mkdir(exist_ok=True)
cases=[('室内人像',core.image_url(Image.open('/Users/yumi/Pictures/Photos Library.photoslibrary/originals/7/720ECD12-22CB-4110-80D5-A5591B47E72F.jpeg')),'person'),('车内人像',core.image_url(Image.open(core.ROOT/'assets/ai-comparison/person1-original.png')),'person'),('孔雀',json.loads((core.ROOT/'projects/55f074f2-a288-4f3b-ad8b-f951442941ba/latest.json').read_text())['source'],'animal')]
jobs=[]
for name,source,kind in cases:
 j=cloud.start({'role':'image','source':source,'subject':kind,'style':'保留原貌','background':'transparent','custom':'只去掉背景和截图装饰边框，完整保留原图中实际可见的主体，不补画被画框截断的部位。主体位置与大小保持不变。'})
 jobs.append((name,source,j['id']));print(name,j['id'],flush=True)
(root/'jobs.json').write_text(json.dumps([{'name':a,'id':c} for a,b,c in jobs],ensure_ascii=False,indent=2))
report=[]
for name,source,jid in jobs:
 while True:
  j=cloud.load_job(jid)
  if j['status'] not in ('queued','running'):break
  time.sleep(3)
 if j['status']!='complete':report.append({'name':name,'status':j['status'],'error':j.get('error')});continue
 result=cloud.adopt_job(jid);im=core.read_image(result['source']);im.save(root/(name+'-API.png'))
 scale=300/max(im.size);w,h=[max(8,round(x*scale)) for x in im.size]
 params={'width':w,'height':h,'max_colors':64,'background':'original','processing':'generic','portrait_protection':False,'cleanup':True}
 old=core.generate({**result,'title':name+'-修复前同规格','params':params})
 new=core.generate({**result,'title':name+'-精细修复','params':{**params,'photo_detail':True}});server.save(new)
 direct=core.generate({'source':source,'title':name+'-原图直转','params':{**params,'photo_detail':True}})
 for label,p in [('旧配色',old),('新配色',new),('原图直转',direct)]:
  core.preview(p,3).save(root/(name+'-'+label+'.png'));(root/(name+'-'+label+'.bead.json')).write_text(json.dumps(p,ensure_ascii=False))
 images=[core.read_image(source),im,core.preview(old,3),core.preview(new,3)]
 sheet=Image.new('RGB',(1600,680),'#eeeeee');draw=ImageDraw.Draw(sheet);font=ImageFont.truetype(str(core.ROOT/'fonts/NotoSansSC-Regular.ttf'),19)
 for i,(picture,label) in enumerate(zip(images,['有背景原图','API 去背景','旧配色 · 同网格色数','写实细致配色 · 同网格色数'])):
  picture=picture.copy();picture.thumbnail((390,620));bg=Image.new('RGBA',picture.size,'white');bg.alpha_composite(picture.convert('RGBA'));sheet.paste(bg.convert('RGB'),(i*400+(400-picture.width)//2,45));draw.text((i*400+12,10),label,font=font,fill='black')
 sheet.save(root/(name+'-对照.jpg'))
 report.append({'name':name,'status':'complete','job_id':jid,'width':w,'height':h,'old_colors':len(core.statistics(old)),'new_colors':len(core.statistics(new)),'beads':sum(x['count'] for x in core.statistics(new)),'warning':j.get('warning'),'project_id':new['id']})
 (root/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(name,'comparison ready',flush=True)
