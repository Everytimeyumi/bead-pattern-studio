import sys,json,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import analyze,generate,preview,ROOT
from server import save
from PIL import Image,ImageDraw,ImageFont
from exporter import FONT
folder=ROOT/'assets/ai-comparison';report=[]
font=ImageFont.truetype(str(FONT),19)
for person in [1,2]:
 originals=folder/('person1-crop.png' if person==1 else 'person2-original.png')
 files=[originals,folder/f'person{person}-ai.png'];patterns=[]
 for mode,path in zip(['直接转换','AI预处理'],files):
  source='data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()
  a=analyze({'source':source,'processing':'portrait'})
  assert a['status']=='complete',a['messages']
  p=generate({'source':source,'analysis':a,'title':f'AI对照人物{person} · {mode}','params':{'processing':'portrait','composition':'full','width':240,'height':300,'max_colors':64,'skin_tone':'natural','background':'transparent','fit':'contain','target_face':a['target_face']}})
  save(p);out=folder/f'person{person}-{mode}-拼豆.png';preview(p,3).save(out);patterns.append(out)
  (folder/f'person{person}-{mode}.bead.json').write_text(json.dumps(p,ensure_ascii=False))
  report.append({'person':person,'mode':mode,'id':p['id'],'colors':len({c for r in p['grid'] for c in r if c}),'beads':sum(c is not None for r in p['grid'] for c in r)})
 sheet=Image.new('RGB',(1440,510),'#f4f3ee');d=ImageDraw.Draw(sheet)
 for j,(title,path) in enumerate(zip(['原图','AI预处理图','原图直接转拼豆','AI处理后转拼豆'],[files[0],files[1],patterns[0],patterns[1]])):
  im=Image.open(path).convert('RGBA');im.thumbnail((350,450),Image.Resampling.LANCZOS);sheet.paste(im,(j*360+(350-im.width)//2,45),im);d.text((j*360+12,10),title,font=font,fill='#183a32')
 sheet.save(folder/f'人物{person}-四栏对照.jpg')
(folder/'对照记录.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(report)
