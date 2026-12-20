"""Produce both requested portrait compositions; preserve the original Photos asset."""
import sys,json,base64,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import analyze,generate,preview,statistics,read_image,foreground,ROOT
from portrait import effective_mask
from PIL import Image,ImageDraw,ImageFont
from server import save
from exporter import export_bundle,FONT
source_path=Path('/Users/yumi/Pictures/Photos Library.photoslibrary/originals/7/720ECD12-22CB-4110-80D5-A5591B47E72F.jpeg')
source='data:image/jpeg;base64,'+base64.b64encode(source_path.read_bytes()).decode()
start=time.perf_counter();a=analyze({'source':source,'processing':'portrait'});assert a['status']=='complete',a.get('messages')
(ROOT/'qa/portrait-analysis.json').write_text(json.dumps(a,ensure_ascii=False))
print('Analysis ready',round(time.perf_counter()-start,2),a['faces'][0]['box'],flush=True)
im=read_image(source);new=im.copy();new.putalpha(effective_mask(im,a));new.save(ROOT/'qa/portrait-cutout.png')
old=im.copy();old.putalpha(foreground(im)[0])
items=[]
for name,picture in [('原图',im),('旧版 GrabCut',old),('新版人像分割',new)]:
 bg=Image.new('RGBA',picture.size,'#e7e5df');bg.alpha_composite(picture);bg=bg.convert('RGB');bg.thumbnail((360,480));items.append((name,bg))
sheet=Image.new('RGB',(1120,530),'#f5f6f1');d=ImageDraw.Draw(sheet);f=ImageFont.truetype(str(FONT),19)
for i,(name,img) in enumerate(items):sheet.paste(img,(10+i*370,45));d.text((10+i*370,10),name,font=f,fill='#254c3c')
sheet.save(ROOT/'qa/portrait-background-comparison.jpg')
prior_path=ROOT/'qa/portrait-delivery.json'
prior={item['composition']:item['id'] for item in json.loads(prior_path.read_text())} if prior_path.exists() else {}
report=[]
for composition,height,title in [('shoulders',200,'人像 · 肩部头像'),('full',213,'人像 · 完整人物')]:
 p=generate({'source':source,'analysis':a,'title':title,'params':{'processing':'portrait','composition':composition,'width':160,'height':height,'max_colors':40,'background':'transparent','fit':'cover' if composition=='shoulders' else 'contain','target_face':0}})
 if composition in prior:p['id']=prior[composition]
 p['notes']='Apple Vision 自动人像分割；未添加人工蒙版笔画或手工五官像素；按原照片比例和明暗配色，无生成式重绘。未做实物拼制验证。'
 save(p);preview(p,5).save(ROOT/'qa'/('portrait-'+composition+'.png'))
 dest=ROOT/'exports'/('人像-'+('肩部头像-160x200' if composition=='shoulders' else '完整人物-160x213'))
 m=export_bundle(p,dest);report.append({'id':p['id'],'composition':composition,'output':str(dest),'beads':m['total_beads'],'colors':m['color_count'],'diagnostics':p['diagnostics']})
 print(report[-1],flush=True)
(ROOT/'qa/portrait-delivery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
