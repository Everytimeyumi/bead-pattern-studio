"""Reproducible, manually reviewed silhouette correction for the sample only."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageDraw
from core import ROOT,generate,image_url,preview,statistics
from server import save
from exporter import export_bundle
p=json.loads((ROOT/'qa/initial-project.json').read_text())
# Trace at the inspected 1280x720 reference size; preserve fan + legs.
mask=Image.new('L',(1280,720),0);d=ImageDraw.Draw(mask)
fan=[(50,597),(37,550),(48,505),(51,453),(69,412),(79,370),(104,327),(139,280),(173,238),(207,202),(250,158),(286,134),(337,100),(382,77),(430,54),(473,40),(522,29),(564,14),(611,16),(652,26),(692,25),(735,35),(787,49),(838,63),(885,89),(924,112),(960,139),(994,168),(1023,201),(1057,237),(1082,278),(1107,321),(1133,365),(1152,411),(1180,463),(1200,510),(1221,556),(1240,610),(1247,661),(1227,666),(1195,646),(1150,648),(1093,639),(1029,626),(960,612),(890,596),(826,579),(782,563),(753,553),(728,572),(702,590),(684,601),(641,607),(612,626),(580,621),(562,618),(520,618),(468,626),(416,632),(367,636),(318,629),(268,628),(222,619),(182,611),(140,610),(96,603)]
d.polygon(fan,fill=255)
# Slender legs and toes would be lost by unsupervised segmentation.
d.polygon([(631,592),(650,594),(644,650),(645,679),(663,688),(643,694),(626,691),(599,694),(599,689),(622,679),(629,648)],fill=255)
d.polygon([(683,578),(700,580),(690,618),(687,651),(682,678),(694,686),(718,685),(728,691),(673,694),(658,691),(667,678),(674,645),(677,611)],fill=255)
p=generate({'source':p['source'],'mask':image_url(mask),'title':'翠羽流光 · 孔雀','params':{'width':160,'height':90,'max_colors':32,'background':'simplify','background_color':'#f4f0e5'}})
p['warnings']=[]
p['notes']='孔雀示例使用人工校正前景蒙版，保留完整开屏、腿部与脚趾。未做实体拼制验证。'
preview(p,8).save(ROOT/'qa/peacock-refined.png')
(ROOT/'qa/refined-project.json').write_text(json.dumps(p,ensure_ascii=False))
print('Refined',len(statistics(p)),sum(s['count'] for s in statistics(p)),flush=True)
