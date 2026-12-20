import sys,json,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import generate,analyze,ROOT,preview
from server import save
from exporter import export_bundle
path=ROOT/'assets/generated-boy/小男孩原图.png'
source='data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()
a=analyze({'source':source,'processing':'portrait'})
assert a['status']=='complete',a['messages']
p=generate({'source':source,'analysis':a,'title':'晴天 · 小男孩','params':{'processing':'portrait','composition':'full','width':240,'height':300,'max_colors':64,'skin_tone':'natural','background':'transparent','fit':'contain','target_face':a['target_face']}})
p['notes']='原图由内置imagegen生成的虚构小男孩。本机转换，未手工修格；数字图纸，未实体铺豆或实物校色。'
save(p)
dest=ROOT/'exports/晴天小男孩-240x300'
report=export_bundle(p,dest)
preview(p,3).save(ROOT/'qa/boy-preview.png')
(ROOT/'qa/boy-delivery.json').write_text(json.dumps([{'composition':'boy','output':str(dest),'id':p['id'],'export':report}],ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))
