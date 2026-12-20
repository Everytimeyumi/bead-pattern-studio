"""Single source of truth for vector PDF, PNG and bill-of-material exports."""
import csv,io,json,math,zipfile
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from core import ROOT,validate_project,statistics,preview

FONT=ROOT/'fonts/NotoSansSC-Regular.ttf'
PAGE=(210*mm,297*mm)
INK=(.10,.19,.18); TEAL=(.10,.39,.34)
def register_font():
 if 'NotoSC' not in pdfmetrics.getRegisteredFontNames(): pdfmetrics.registerFont(TTFont('NotoSC',str(FONT)))
def text(c,x,y,s,size=10,color=INK):
 c.setFillColorRGB(*color);c.setFont('NotoSC',size);c.drawString(x*mm,y*mm,str(s))
def wrapped(c,x,y,s,width=170,size=8,leading=4):
 line=''
 for ch in str(s):
  if pdfmetrics.stringWidth(line+ch,'NotoSC',size)>width*mm:
   text(c,x,y,line,size);y-=leading;line=ch
  else: line+=ch
 if line:text(c,x,y,line,size);y-=leading
 return y

def tiles(p):
 w,h=p['params']['width'],p['params']['height']; nx=math.ceil(w/40);ny=math.ceil(h/45)
 return [dict(index=ty*nx+tx+1,tx=tx,ty=ty,x=tx*40,y=ty*45,w=min(40,w-tx*40),h=min(45,h-ty*45),nx=nx,ny=ny) for ty in range(ny) for tx in range(nx)]
def symbols(stats):
 return {s['code']:f'{i+1:02d}' for i,s in enumerate(stats)}
def footer(c,page,label):
 c.setStrokeColorRGB(.8,.85,.83);c.setLineWidth(.4);c.line(18*mm,19*mm,192*mm,19*mm)
 text(c,18,12,label,7);text(c,181,12,f'{page:02d}',8)
def header(c,title,subtitle):
 c.setFillColorRGB(*TEAL);c.rect(0,277*mm,210*mm,20*mm,fill=1,stroke=0)
 text(c,18,284,title,13,(1,1,1));text(c,18,268,subtitle,8)
def fit_image(c,im,x,y,maxw,maxh):
 ratio=min(maxw/im.width,maxh/im.height);w=im.width*ratio;h=im.height*ratio
 c.drawImage(ImageReader(im),x*mm,(y-h)*mm,width=w*mm,height=h*mm,mask='auto')
 return w,h

def pdf(p,path,bw=False):
 register_font(); stats=statistics(p); syms=symbols(stats); pal={s['code']:s for s in p['palette']['colors']}; ts=tiles(p)
 c=canvas.Canvas(str(path),pagesize=PAGE,pageCompression=1);c.setTitle(p['title']+(' 黑白符号图纸' if bw else ' 彩色色号图纸'));c.setAuthor(p.get('author',''))
 label='黑白符号施工图' if bw else '彩色色号施工图';page=1
 header(c,'拼豆作品 · 制作图纸',label)
 y=wrapped(c,18,250,p['title'],174,22,10)
 if p.get('author'):y=wrapped(c,18,y-3,'设计 / '+p['author'],174,10,5)
 im=preview(p,4);_,ih=fit_image(c,im,18,y-7,174,116);y=y-ih-18
 total=sum(s['count'] for s in stats);pa=p['params']
 for s in [f"{pa['width']} × {pa['height']} 格   |   {total:,} 颗   |   {len(stats)} 色",f"色卡：{p['palette']['brand']} · {p['palette']['version']}",f"针距估算：{pa['pitch_mm']:g} mm → {pa['width']*pa['pitch_mm']/10:g} × {pa['height']*pa['pitch_mm']/10:g} cm",'打印格尺寸 4 mm；这是阅读尺寸，不代表豆板实际尺寸。','打印请选择 A4、实际大小 / 100%，不要选择适合页面。','按全局坐标拼接；浅色背景也是用豆区域，空白格不放豆。']:
  y=wrapped(c,18,y,s,174,9,5)-2
 wrapped(c,18,y-3,p['palette'].get('note','自定义色卡，请核对实体颜色。'),174,8,4)
 footer(c,page,label);c.showPage();page+=1
 # Shopping list, bounded pagination and stable symbol mapping.
 for off in range(0,len(stats),32):
  header(c,'用料清单',f"准确用量与备料量分列 · 备料增加 {pa['spare_percent']:g}% 后逐色向上取整")
  for x,s in [(18,'色块'),(36,'色号'),(65,'符号'),(91,'RGB'),(139,'颗数'),(164,'备料')]:text(c,x,256,s,9)
  for i,s in enumerate(stats[off:off+32]):
   y=248-i*6.2
   c.setFillColorRGB(*[v/255 for v in s['rgb']]);c.rect(18*mm,(y-1)*mm,10*mm,4*mm,fill=1,stroke=0)
   for x,v in [(36,s['code']),(65,syms[s['code']]),(91,','.join(map(str,s['rgb']))),(139,str(s['count'])),(164,str(s['spare']))]:text(c,x,y,v,8)
  footer(c,page,f"总计 {total:,} 颗 · {len(stats)} 色 · 空白格不计入");c.showPage();page+=1
 header(c,'全图定位与分页索引',f"施工页按从左到右、从上到下排列 · 共 {len(ts)} 块")
 iw,ih=fit_image(c,im,18,251,174,150)
 sx=iw/pa['width'];sy=ih/pa['height']
 for t in ts:
  x=18+t['x']*sx;y=251-t['y']*sy;ww=t['w']*sx;hh=t['h']*sy
  c.setStrokeColorRGB(.1,.1,.1);c.setLineWidth(1);c.rect(x*mm,(y-hh)*mm,ww*mm,hh*mm,stroke=1,fill=0)
  c.setFillColorRGB(1,1,1);c.rect((x+1)*mm,(y-7)*mm,17*mm,6*mm,fill=1,stroke=0)
  text(c,x+2,y-5,f"块 {t['index']:02d}",9)
 y=251-ih-12
 wrapped(c,18,y,'坐标从左上角开始，列从左到右、行从上到下，均从 1 编号。分页不重复也不省略边缘格。',174,9,5)
 text(c,18,53,'色卡数据来源（随项目快照保存）',9)
 wrapped(c,18,46,p['palette'].get('source','用户导入'),174,6.5,3.5)
 footer(c,page,label);c.showPage();page+=1
 for t in ts:
  ix=t['index'];header(c,f"施工块 {ix:02d} / {len(ts):02d}",f"列 {t['x']+1}–{t['x']+t['w']}   行 {t['y']+1}–{t['y']+t['h']}   ·   {label}")
  x0=25;y0=249;cell=4
  for yy in range(t['h']):
   for xx in range(t['w']):
    code=p['grid'][t['y']+yy][t['x']+xx];x=x0+xx*cell;y=y0-(yy+1)*cell
    if code is not None:
     rgb=pal[code]['rgb'];fill=(1,1,1) if bw else tuple(v/255 for v in rgb)
     c.setFillColorRGB(*fill);c.rect(x*mm,y*mm,cell*mm,cell*mm,fill=1,stroke=0)
     s=syms[code] if bw else code;sz=min(5.8,3.5*mm/max(pdfmetrics.stringWidth(s,'NotoSC',1),1))
     lum=.2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]
     c.setFillColorRGB(*((0,0,0) if bw or lum>135 else (1,1,1)));c.setFont('NotoSC',sz)
     c.drawCentredString((x+2)*mm,(y+1.25)*mm,s)
    else:
     c.setStrokeColorRGB(.72,.72,.72);c.setLineWidth(.25);c.line((x+1)*mm,(y+1)*mm,(x+3)*mm,(y+3)*mm)
  for xx in range(t['w']+1):
   bold=(t['x']+xx)%10==0 or xx in (0,t['w']);c.setStrokeColorRGB(*((.16,)*3 if bold else (.6,)*3));c.setLineWidth(.65 if bold else .18);x=(x0+xx*cell)*mm;c.line(x,y0*mm,x,(y0-t['h']*cell)*mm)
  for yy in range(t['h']+1):
   bold=(t['y']+yy)%10==0 or yy in (0,t['h']);c.setStrokeColorRGB(*((.16,)*3 if bold else (.6,)*3));c.setLineWidth(.65 if bold else .18);y=(y0-yy*cell)*mm;c.line(x0*mm,y,(x0+t['w']*cell)*mm,y)
  c.setFillColorRGB(*INK);c.setFont('NotoSC',5)
  for xx in range(t['w']):c.drawCentredString((x0+(xx+.5)*cell)*mm,(y0+2)*mm,str(t['x']+xx+1))
  for yy in range(t['h']):c.drawRightString((x0-2)*mm,(y0-(yy+.7)*cell)*mm,str(t['y']+yy+1))
  neighbors=[]
  for name,valid,n in [('左',t['tx']>0,ix-1),('右',t['tx']<t['nx']-1,ix+1),('上',t['ty']>0,ix-t['nx']),('下',t['ty']<t['ny']-1,ix+t['nx'])]:neighbors.append(name+(' '+str(n).zfill(2) if valid else ' 边界'))
  text(c,25,55,'相邻块：'+'   /   '.join(neighbors),9)
  c.setStrokeColorRGB(*INK);c.setLineWidth(.7);c.line(25*mm,39*mm,75*mm,39*mm)
  for x in (25,75):c.line(x*mm,37*mm,x*mm,41*mm)
  text(c,80,38,'50 mm 校准线 · 按 100% 打印',8)
  footer(c,page,f"块 {ix:02d} · 每 10 格粗线 · 斜线空格不放豆");c.showPage();page+=1
 c.save()

def chart_png(p,path):
 cell=32;pad=64;w,h=p['params']['width'],p['params']['height']
 im=Image.new('RGB',(w*cell+pad*2,h*cell+pad*2),'white');d=ImageDraw.Draw(im);font=ImageFont.truetype(str(FONT),11);axis=ImageFont.truetype(str(FONT),13)
 colors={c['code']:tuple(c['rgb']) for c in p['palette']['colors']}
 for y,row in enumerate(p['grid']):
  for x,v in enumerate(row):
   xx=pad+x*cell;yy=pad+y*cell
   if v is not None:
    rgb=colors[v];d.rectangle((xx,yy,xx+cell,yy+cell),fill=rgb)
    lum=sum(a*b for a,b in zip(rgb,(.2126,.7152,.0722)))
    f=font if len(v)<=4 else ImageFont.truetype(str(FONT),max(5,int(42/len(v))))
    d.text((xx+cell/2,yy+cell/2),v,font=f,anchor='mm',fill='black' if lum>135 else 'white')
   else:d.line((xx+8,yy+24,xx+24,yy+8),fill='#aaa')
 for x in range(w+1):d.line((pad+x*cell,pad,pad+x*cell,pad+h*cell),fill='#33413c' if x%10==0 else '#a5aaa6',width=2 if x%10==0 else 1)
 for y in range(h+1):d.line((pad,pad+y*cell,pad+w*cell,pad+y*cell),fill='#33413c' if y%10==0 else '#a5aaa6',width=2 if y%10==0 else 1)
 for x in range(w):d.text((pad+(x+.5)*cell,pad-18),str(x+1),font=axis,anchor='mm',fill='black')
 for y in range(h):d.text((pad-10,pad+(y+.5)*cell),str(y+1),font=axis,anchor='rm',fill='black')
 im.save(path,dpi=(300,300))

def export_bundle(p,dest):
 validate_project(p);dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
 pdf(p,dest/'彩色色号图纸.pdf');pdf(p,dest/'黑白符号图纸.pdf',True)
 preview(p,16).save(dest/'成品预览.png',dpi=(300,300));chart_png(p,dest/'完整色号图纸.png')
 stats=statistics(p);syms=symbols(stats)
 with (dest/'用料清单.csv').open('w',encoding='utf-8-sig',newline='') as f:
  wr=csv.writer(f);wr.writerow(['品牌','版本','色号','符号','RGB','准确颗数','备料颗数'])
  def csv_text(v):
   v=str(v);return "'"+v if v.startswith(('=','+','-','@','\t','\r')) else v
  for s in stats:wr.writerow([csv_text(p['palette']['brand']),csv_text(p['palette']['version']),csv_text(s['code']),syms[s['code']],','.join(map(str,s['rgb'])),s['count'],s['spare']])
 (dest/'可编辑项目.bead.json').write_text(json.dumps(p,ensure_ascii=False),encoding='utf-8')
 manifest={'project_id':p['id'],'title':p['title'],'width':p['params']['width'],'height':p['params']['height'],'total_beads':sum(s['count'] for s in stats),'color_count':len(stats),'tiles':tiles(p),'palette':{k:v for k,v in p['palette'].items() if k!='colors'}}
 (dest/'图纸说明.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
 (dest/'打印说明.txt').write_text('打印：A4 / 实际大小 / 100%。每格 4 mm 是图纸阅读尺寸，不是实物针距。\n校准线应长 50 mm。按全局行列坐标和分页索引拼接，空格不放豆。\n彩色图格内为真实色号；黑白图格内为符号，按用料表查色号。\n备料数量按逐色增加指定百分比并向上取整。\n色卡 RGB 为屏幕近似值，请与实体豆色卡核对。\n'+p['palette'].get('source','用户导入'),encoding='utf-8')
 notice='色卡来源：'+p['palette'].get('source','用户导入')+'\n色卡许可：'+p['palette'].get('license','用户提供，请保留其许可说明')+'\n\n'
 if 'github.com/maxcleme/beadcolors/' in p['palette'].get('source',''):notice+=(ROOT/'licenses/beadcolors-MIT.txt').read_text()+'\n\n'
 notice+='嵌入字体 Noto Sans SC：\n'+(ROOT/'licenses/NotoSansSC-OFL.txt').read_text()
 (dest/'色卡与字体许可.txt').write_text(notice,encoding='utf-8')
 with zipfile.ZipFile(dest/'图纸交付包.zip','w',zipfile.ZIP_DEFLATED) as z:
  for path in sorted(dest.iterdir()):
   if path.is_file() and path.suffix!='.zip':z.write(path,path.name)
 return manifest
