import sys,json,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np,cv2
from core import ROOT,read_image,generate,preview,lab,foreground
from portrait import decode_mask,regions,fit_layer,effective_mask
p=json.loads((ROOT/'exports/人像-肩部头像-160x200/可编辑项目.bead.json').read_text());a=p['masks']['automatic'];im=read_image(p['source']);mask=np.array(decode_mask(a['mask'],im.size));old=np.array(foreground(im)[0])
points=[('帽子左侧',.31,.07,True,64),('帽顶',.40,.02,True,64),('帽子右侧',.80,.03,True,200),('左侧长发',.16,.55,True,200),('右侧长发',.69,.60,True,200),('衣服下部',.73,.89,True,200),('衣服右侧',.90,.70,True,200),('窗帘',.08,.19,False,32),('台灯',.09,.40,False,32),('窗户',.96,.28,False,32),('脸部',.55,.35,True,200)]
report=[]
for name,x,y,fg,threshold in points:
 ix=round(x*(im.width-1));iy=round(y*(im.height-1));value=int(mask[iy,ix]);before=int(old[iy,ix]);passed=value>=threshold if fg else value<=threshold
 report.append({'label':name,'source_point':[x,y],'expected':'foreground' if fg else 'background','old_alpha':before,'new_alpha':value,'pass':passed});assert passed,(name,value)
# Keep comparisons on identical source-coordinate geometry and palette.
base={'source':p['source'],'analysis':a,'params':{**p['params'],'cleanup':False}}
protected=generate(base);plain=generate({**base,'params':{**base['params'],'portrait_protection':False}})
clean=generate({**base,'params':{**base['params'],'cleanup':True}})
im.thumbnail((1400,1400));fm,features=regions(im,a['faces'][0]);gridfeatures=np.array(fit_layer(features,(160,200),p['params']['crop'],'cover'))>30;gridfeatures=cv2.dilate(gridfeatures.astype('uint8'),np.ones((3,3),np.uint8))>0
assert np.array_equal(np.array(protected['grid'])[gridfeatures],np.array(clean['grid'])[gridfeatures])
original=fit_layer(im,(160,200),p['params']['crop'],'cover').convert('RGB');truth=lab(np.array(original)[gridfeatures]);result={}
for name,proj in [('protected',protected),('plain',plain)]:
 colors=np.array(preview(proj).convert('RGB'))[gridfeatures];result[name]=float(np.linalg.norm(lab(colors)-truth,axis=1).mean())
result['protected_feature_cells']=int(gridfeatures.sum());result['cleanup_changes_in_features']=0
out={'manual_checkpoints':report,'feature_color_error_Lab76':result,'notes':'低透明度帽子使用64阈值判断保留，身体与五官检查点要求200。只有人工确认的离散检查点，不代表像素级真值。'}
(ROOT/'qa/portrait-quality-report.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(json.dumps(out,ensure_ascii=False,indent=2))
