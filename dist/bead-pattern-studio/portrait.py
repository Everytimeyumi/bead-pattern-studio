"""Versioned analysis, soft alpha masks, and source-coordinate crop utilities."""
from __future__ import annotations
import base64,hashlib,io,json,math,os,platform,shutil,subprocess,threading
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFilter,ImageOps
ROOT=Path(__file__).resolve().parent
ANALYSIS_VERSION=2
_BUILD_LOCK=threading.Lock()

def encode(im):
 b=io.BytesIO();im.save(b,'PNG');return 'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()
def fingerprint(im):return hashlib.sha256(str(im.size).encode()+im.tobytes()).hexdigest()
def capability():
 mac=platform.system()=='Darwin'; compiler=bool(shutil.which('swiftc') or shutil.which('xcrun'))
 return {'available':mac and compiler,'engine':'Apple Vision','message':'本机人像分割可用' if mac and compiler else '人像分割需要 macOS 与 Swift 命令行工具；通用模式仍可用。'}
def helper():
 if not capability()['available']:raise RuntimeError(capability()['message'])
 src=ROOT/'native/PortraitVision.swift';tag=hashlib.sha256(src.read_bytes()+platform.machine().encode()).hexdigest()[:16]
 cache=Path(os.environ.get('BEAD_CACHE_ROOT',str(ROOT/'.cache')));cache.mkdir(parents=True,exist_ok=True);binary=cache/('portrait-vision-'+tag)
 with _BUILD_LOCK:
  if not binary.exists():
   temp=binary.with_suffix('.tmp')
   p=subprocess.run(['xcrun','swiftc','-O',str(src),'-o',str(temp)],capture_output=True,text=True,timeout=120)
   if p.returncode:raise RuntimeError('人像引擎编译失败：'+p.stderr[-500:])
   temp.replace(binary)
 return binary

def vision(im,mode='detect',target_face=None):
 # Analyze bounded, EXIF-normalized pixels. Returned geometry remains normalized.
 work=im.copy();work.thumbnail((1800,1800),Image.Resampling.LANCZOS)
 payload={'image':encode(work).split(',',1)[1],'mode':mode,'target_face':target_face}
 p=subprocess.run([str(helper())],input=json.dumps(payload),capture_output=True,text=True,timeout=60)
 try:r=json.loads(p.stdout)
 except ValueError:raise RuntimeError('人像引擎没有返回有效结果。')
 if p.returncode or r.get('error'):raise RuntimeError(r.get('error','人像分析失败。'))
 if r.get('mask'):
  m=Image.open(io.BytesIO(base64.b64decode(r['mask']))).convert('L').resize(im.size,Image.Resampling.BILINEAR)
  if np.array(m).max()<128:raise RuntimeError('未找到有效人物区域，已保留原图。')
  r['mask']=encode(m)
 return r

def crop_rect(value):
 if value is None:return None
 if not isinstance(value,dict):raise ValueError('裁切框无效。')
 out={}
 for k in ('x','y','width','height'):
  v=value.get(k)
  if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v):raise ValueError('裁切框坐标无效。')
  out[k]=float(v)
 if out['x']<0 or out['y']<0 or out['width']<=0 or out['height']<=0 or out['x']+out['width']>1.000001 or out['y']+out['height']>1.000001:raise ValueError('裁切框超出原图。')
 return out

def suggested_crop(size,face=None):
 w,h=size
 if face:
  b=face['box'];cw=min(w,b['width']*w*1.6,h*.8);ch=cw/.8
  x=max(0,min(w-cw,(b['x']+b['width']/2)*w-cw/2));y=max(0,min(h-ch,b['y']*h-b['height']*h*.55))
 else:
  cw=min(w,h*.8);ch=cw/.8;x=(w-cw)/2;y=0
 return {'x':x/w,'y':y/h,'width':cw/w,'height':ch/h}

def validate_strokes(strokes):
 if not isinstance(strokes,list) or len(strokes)>2000:raise ValueError('人工笔画最多 2000 条。')
 count=0
 for stroke in strokes:
  if not isinstance(stroke,dict) or stroke.get('kind') not in ('keep','remove'):raise ValueError('笔画类型无效。')
  radius=stroke.get('radius')
  if isinstance(radius,bool) or not isinstance(radius,(int,float)) or not math.isfinite(radius) or not 0<radius<=.25:raise ValueError('笔刷大小无效。')
  points=stroke.get('points');count+=len(points) if isinstance(points,list) else 0
  if not isinstance(points,list) or not points or count>100000:raise ValueError('笔画坐标过多或为空。')
  for point in points:
   if not isinstance(point,list) or len(point)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=1 for v in point):raise ValueError('笔画坐标无效。')
 return strokes

def decode_mask(url,size):
 # core.read_image validates bounded data and image dimensions.
 from core import read_image
 return read_image(url).convert('L').resize(size,Image.Resampling.BILINEAR)
def effective_mask(im,analysis=None,strokes=None,legacy=None):
 m=decode_mask(analysis['mask'],im.size) if analysis and analysis.get('mask') else Image.new('L',im.size,255)
 if legacy:m=decode_mask(legacy,im.size)
 d=ImageDraw.Draw(m);w,h=im.size
 for s in validate_strokes(strokes or []):
  pts=[(x*w,y*h) for x,y in s['points']];r=s['radius']*min(w,h);fill=255 if s['kind']=='keep' else 0
  if len(pts)>1:d.line(pts,fill=fill,width=max(1,round(2*r)),joint='curve')
  for x,y in pts:d.ellipse((x-r,y-r,x+r,y+r),fill=fill)
 return Image.fromarray(np.minimum(np.array(m),np.array(im.getchannel('A'))))

def contain_size(source,target):
 scale=min(target[0]/source[0],target[1]/source[1])
 return tuple(max(1,min(target[i],round(source[i]*scale))) for i in range(2))

def fit_layer(im,size,crop=None,fit='contain',resample=Image.Resampling.LANCZOS):
 if crop:
  w,h=im.size;x=crop['x']*w;y=crop['y']*h;im=im.crop((round(x),round(y),round(x+crop['width']*w),round(y+crop['height']*h)))
 if fit=='cover':return ImageOps.fit(im,size,resample)
 inner=im.resize(contain_size(im.size,size),resample);out=Image.new(im.mode,size,0);out.paste(inner,((size[0]-inner.width)//2,(size[1]-inner.height)//2));return out

def regions(im,face):
 size=im.size;face_mask=Image.new('L',size,0);features=Image.new('L',size,0)
 if not face:return face_mask,features
 b=face['box'];w,h=size;d=ImageDraw.Draw(face_mask)
 d.ellipse((b['x']*w,b['y']*h,(b['x']+b['width'])*w,(b['y']+b['height'])*h),fill=255)
 d=ImageDraw.Draw(features)
 for name,points in face.get('landmarks',{}).items():
  if name=='faceContour' or not points:continue
  pts=[(x*w,y*h) for x,y in points]
  if len(pts)>2:d.polygon(pts,fill=255)
  d.line(pts,fill=255,width=max(2,round(min(w,h)*.006)))
 return face_mask,features
