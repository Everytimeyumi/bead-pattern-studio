import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import ROOT,preview,statistics
from server import save
from exporter import export_bundle
p=json.loads((ROOT/'qa/refined-project.json').read_text())
# Manual bead-scale touch-up of eye patch, dark pupil, beak and crown.
# Uses only colors already in the 32-color palette.
for x,y,code in [(93,33,'H19'),(94,33,'H19'),(93,34,'H19'),(94,34,'H7'),(95,34,'H19'),(94,35,'H19'),(95,35,'C18'),(96,35,'H19'),(97,36,'H19'),(90,29,'C18'),(91,28,'C18'),(92,28,'C18'),(93,28,'C18'),(94,28,'C18')]:p['grid'][y][x]=code
p['notes']+=' 在 160×90 格尺度人工修整眼睛、喙和羽冠，使用原有色卡颜色。'
save(p);preview(p,8).save(ROOT/'qa/peacock-final.png')
dest=ROOT/'exports/孔雀-160x90-32色'
m=export_bundle(p,dest)
print(json.dumps({'project_id':p['id'],'output':str(dest),'colors':m['color_count'],'beads':m['total_beads']},ensure_ascii=False))
