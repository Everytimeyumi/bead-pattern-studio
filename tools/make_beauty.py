import sys,json,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import generate,analyze,ROOT,preview
from server import save
from exporter import export_bundle
path=ROOT/'assets/generated-beauty/美女原图.png'
source='data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()
a=analyze({'source':source,'processing':'portrait'})
assert a['status']=='complete',a['messages']
p=generate({'source':source,'analysis':a,'title':'清风 · 写实美女','params':{'processing':'portrait','composition':'full','width':240,'height':300,'max_colors':64,'skin_tone':'natural','background':'transparent','fit':'contain','target_face':a['target_face']}})
p['notes']='原图由内置imagegen生成的虚构成年女性。本机转换，未手工修格；数字图纸，未实体铺豆或实物校色。'
save(p)
dest=ROOT/'exports/清风美女-240x300'
report=export_bundle(p,dest)
preview(p,3).save(ROOT/'qa/beauty-preview.png')
(ROOT/'qa/beauty-delivery.json').write_text(json.dumps([{'composition':'beauty','output':str(dest),'id':p['id'],'export':report}],ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))
