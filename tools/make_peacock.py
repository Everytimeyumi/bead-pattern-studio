import sys,json,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import generate,preview,ROOT,image_url,read_image
from server import save
src=Path('/Users/yumi/.codex/generated_images/01a0fb65-d682-7063-b280-a6787632740c/exec-c2835fa6-5054-4d7b-86df-4edc6b5ed247.png')
data='data:image/png;base64,'+base64.b64encode(src.read_bytes()).decode()
p=generate({'source':data,'title':'翠羽流光 · 孔雀','params':{'width':160,'height':90,'max_colors':32}})
preview(p,8).save(ROOT/'qa/peacock-initial.png')
read_image(p['mask']).save(ROOT/'qa/peacock-mask.png')
(ROOT/'qa/initial-project.json').write_text(json.dumps(p,ensure_ascii=False))
print('Initial ready',p['warnings'])
