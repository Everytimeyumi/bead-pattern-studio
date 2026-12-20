"""Deterministic local image-to-bead pipeline and versioned project format."""
from __future__ import annotations
import base64, io, json, math, re, uuid, warnings, hashlib, os, subprocess
from portrait import (ANALYSIS_VERSION, fingerprint, vision, capability, suggested_crop, crop_rect, validate_strokes, effective_mask, fit_layer, regions)
from collections import Counter
from natural_color import refine_palette, mix_photo
from datetime import datetime, timezone
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageOps, ImageDraw, UnidentifiedImageError

ROOT=Path(__file__).resolve().parent
Image.MAX_IMAGE_PIXELS=40_000_000
DEFAULTS=dict(width=160,height=90,max_colors=32,pitch_mm=2.6,background='simplify',background_color='#f4f0e5',fit='contain',cleanup=True,spare_percent=5,processing='generic',composition='full',crop=None,target_face=None,portrait_protection=True,face_colors=6,skin_tone="natural",photo_detail=False,preserve_full=False)

def now(): return datetime.now(timezone.utc).isoformat()
def image_url(image):
 b=io.BytesIO(); image.save(b,format='PNG'); return 'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()
def read_image(data):
 if not isinstance(data,str) or len(data)>38_000_000: raise ValueError('图片不能为空或超过 28 MB。')
 try:
  raw=base64.b64decode(data.split(',',1)[-1],validate=True)
  with warnings.catch_warnings():
   warnings.simplefilter('error',Image.DecompressionBombWarning)
   im=Image.open(io.BytesIO(raw)); im.load(); im=ImageOps.exif_transpose(im).convert('RGBA')
  if im.width*im.height>40_000_000: raise ValueError('图片最多 4000 万像素。')
  return im
 except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError,Image.DecompressionBombWarning) as e:
  raise ValueError('无法读取图片，支持 PNG、JPEG、WebP；最多 4000 万像素。') from e

def validate_palette(p):
 if not isinstance(p,dict): raise ValueError('色卡需要 JSON 对象。')
 for field in ('brand','version'):
  if not isinstance(p.get(field),str) or not 1<=len(p[field])<=120: raise ValueError('色卡需要品牌 brand 和版本 version。')
 cs=p.get('colors',[])
 if not isinstance(cs,list) or not 1<=len(cs)<=512: raise ValueError('色卡需包含 1–512 个颜色。')
 codes=set()
 for c in cs:
  if not isinstance(c,dict) or not re.fullmatch(r'[A-Za-z0-9_-]{1,4}',str(c.get('code',''))): raise ValueError('色号须为 1–4 位字母、数字、横线或下划线。')
  if c['code'] in codes: raise ValueError('色号不可重复。')
  codes.add(c['code']); rgb=c.get('rgb')
  if not isinstance(rgb,list) or len(rgb)!=3 or any(type(v) is not int or v<0 or v>255 for v in rgb): raise ValueError('rgb 必须是三个 0–255 整数。')
 return p

def palette(): return validate_palette(json.loads((ROOT/'palettes/mard221.json').read_text()))
def parameters(raw):
 p={**DEFAULTS,**(raw or {})}
 for k,lo,hi in [('width',8,400),('height',8,400),('max_colors',1,128),('face_colors',0,12)]:
  v=p[k]
  if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or int(v)!=v or not lo<=v<=hi: raise ValueError(f'{k} 必须为 {lo}–{hi} 整数。')
  p[k]=int(v)
 if p['width']*p['height']>100_000: raise ValueError('图纸最多 100,000 格。')
 for k,lo,hi in [('pitch_mm',1,10),('spare_percent',0,100)]:
  try: p[k]=float(p[k])
  except (ValueError,TypeError): raise ValueError(f'{k} 数值无效。')
  if not math.isfinite(p[k]) or not lo<=p[k]<=hi: raise ValueError(f'{k} 超出范围。')
 if p['background'] not in ('simplify','original','transparent') or p['fit'] not in ('contain','cover'): raise ValueError('图片处理模式无效。')
 if not re.fullmatch('#[0-9a-fA-F]{6}',p['background_color']): raise ValueError('背景颜色无效。')
 if p['processing'] not in ('generic','portrait') or p['composition'] not in ('full','shoulders'):raise ValueError('处理模式或构图模式无效。')
 if p['skin_tone'] not in ('pink','source','uniform','natural'):raise ValueError('肤色色调无效。')
 if type(p['photo_detail']) is not bool:raise ValueError('photo_detail 必须为布尔值。')
 if type(p['preserve_full']) is not bool:raise ValueError('preserve_full 必须为布尔值。')
 if p['preserve_full']:p.update(fit='contain',composition='full',crop=None)
 p['crop']=crop_rect(p.get('crop'))
 if p.get('target_face') is not None and (type(p['target_face']) is not int or not 0<=p['target_face']<=99):raise ValueError('目标人物编号无效。')
 return p

def foreground(im):
 """GrabCut with conservative failure detection. Edits use an explicit mask."""
 original_alpha=np.array(im.getchannel('A'))
 if (original_alpha<128).any(): return im.getchannel('A'),[]
 analysis=im.copy();analysis.thumbnail((700,700),Image.Resampling.LANCZOS)
 a=np.array(analysis); h,w=a.shape[:2]
 mask=np.zeros((h,w),np.uint8)
 try:
  cv2.setRNGSeed(7)
  cv2.grabCut(a[:,:,:3].copy(),mask,(max(1,w//40),max(1,h//40),w-max(2,w//20),h-max(2,h//20)),np.zeros((1,65)),np.zeros((1,65)),4,cv2.GC_INIT_WITH_RECT)
  binary=np.where((mask==1)|(mask==3),255,0).astype('uint8')
  ratio=np.mean(binary>0)
  if ratio<.03 or ratio>.98: raise ValueError('分割置信度不足')
  return Image.fromarray(binary).resize(im.size,Image.Resampling.NEAREST),['自动前景需检查：可用保留/移除画笔修正羽毛边缘。']
 except (cv2.error,ValueError): return Image.new('L',im.size,255),['未能可靠分离背景，已保留原图。请用蒙版画笔修正。']

def lab(rgb):
 return cv2.cvtColor(np.asarray(rgb,dtype=np.float32).reshape(1,-1,3)/255.,cv2.COLOR_RGB2LAB).reshape(-1,3)
def nearest(values,choices):
 out=[]
 for offset in range(0,len(values),2048):
  d=((values[offset:offset+2048,None,:]-choices[None,:,:])**2).sum(2)
  out.append(d.argmin(1))
 return np.concatenate(out) if out else np.array([],int)

def analyze(data):
 original=read_image(data.get('source'));sig=fingerprint(original)
 mode=data.get('processing','auto');target=data.get('target_face')
 if mode not in ('auto','portrait','generic'):raise ValueError('分析模式无效。')
 if target is not None and (type(target) is not int or not 0<=target<=99):raise ValueError('目标人物无效。')
 key=hashlib.sha256(f'{sig}:{mode}:{target}:{ANALYSIS_VERSION}'.encode()).hexdigest()
 folder=Path(os.environ.get('BEAD_CACHE_ROOT',str(ROOT/'.cache')))/'analysis';folder.mkdir(parents=True,exist_ok=True);cache=folder/(key+'.json')
 if cache.exists() and not data.get('force'):
  try:return json.loads(cache.read_text())
  except (ValueError,OSError):pass
 im=original.copy();im.thumbnail((1400,1400),Image.Resampling.LANCZOS)
 result={'version':ANALYSIS_VERSION,'source_fingerprint':sig,'source_size':list(original.size),'requested_mode':mode,'processing':mode,'target_face':target,'status':'complete','engine':'','faces':[],'mask':None,'messages':[]}
 try:
  if mode=='auto':
   if capability()['available']:
    detection=vision(im,'detect');result['faces']=detection.get('faces',[])
    mode='portrait' if result['faces'] else 'generic'
   else:
    mode='generic';result['messages'].append(capability()['message'])
  result['processing']=mode
  if mode=='portrait':
   native=vision(im,'person',target);result['faces']=native.get('faces',[]);result['engine']='Apple Vision / accurate'
   if native.get('status')=='needs_selection':
    result['status']='needs_selection';result['messages']=['检测到多个人物，请先选择目标人物。']
   else:
    result['mask']=native['mask'];result['target_face']=native['target_face']
  else:
   m,messages=foreground(im);result['engine']='GrabCut / 通用';result['mask']=image_url(m);result['messages']+=messages
   if any('未能可靠' in v for v in messages):result['status']='failed';result['mask']=None
  face=next((f for f in result['faces'] if f['id']==result['target_face']),None)
  result['suggested_crop']=suggested_crop(original.size,face)
 except (RuntimeError,OSError,subprocess.TimeoutExpired) as e:
  result['status']='failed';result['engine']='Apple Vision' if mode=='portrait' else 'GrabCut';result['messages']=[str(e) or '分割失败，已保留原图。']
 mask=effective_mask(im,result if result.get('mask') else None)
 cutout=im.copy();cutout.putalpha(mask);cutout.thumbnail((700,700),Image.Resampling.LANCZOS)
 result['preview']=image_url(cutout)
 display=im.copy();display.thumbnail((1000,1000));result['source_preview']=image_url(display)
 if result['status']=='complete':
  temp=folder/(key+'.tmp');temp.write_text(json.dumps(result,ensure_ascii=False));temp.replace(cache)
 return result

def valid_analysis(a,sig,p):
 return (isinstance(a,dict) and a.get('version')==ANALYSIS_VERSION and a.get('source_fingerprint')==sig and a.get('processing')==p['processing'] and a.get('status')=='complete' and (p.get('target_face') is None or a.get('target_face')==p['target_face']))

def generate(data):
 p=parameters(data.get('params'));pal=validate_palette(data.get('palette') or palette())
 source=data.get('source');original=read_image(source);sig=fingerprint(original)
 im=original.copy();im.thumbnail((1400,1400),Image.Resampling.LANCZOS)
 layers=data.get('masks') or {};strokes=validate_strokes(layers.get('manual_strokes',[]))
 # Explicit legacy masks remain separate; v1 masks are never inferred to be manual.
 legacy=layers.get('legacy_mask') or data.get('mask')
 automatic=data.get('analysis') or layers.get('automatic');messages=[]
 if not valid_analysis(automatic,sig,p):automatic=None
 if (p['background']!='original' and not legacy) or p['processing']=='portrait':
  if automatic is None:automatic=analyze({'source':source,'processing':p['processing'],'target_face':p.get('target_face')})
  if automatic['status']!='complete':raise ValueError('；'.join(automatic['messages'])+' 上一张图纸已保留。')
 if automatic:
  messages=automatic.get('messages',[]);p['target_face']=automatic.get('target_face')
 face=next((f for f in (automatic or {}).get('faces',[]) if f['id']==p.get('target_face')),None)
 if p['composition']=='shoulders' and p['crop'] is None:p['crop']=suggested_crop(original.size,face)
 if p['composition']=='full':p['crop']=None
 mask=effective_mask(im,automatic,strokes,legacy)
 work=im.copy()
 if p['background']!='original':work.putalpha(mask)
 face_mask,feature_mask=regions(im,face)
 if p['processing']=='portrait' and p.get('portrait_protection') and p['skin_tone']!='natural':
  # Mild edge-preserving smoothing outside the face only; no geometric edits.
  pixels=np.array(work);smooth=cv2.bilateralFilter(pixels[:,:,:3].copy(),5,18,3)
  outside=np.array(face_mask)==0;pixels[outside,:3]=smooth[outside];work=Image.fromarray(pixels)
 size=(p['width'],p['height']);small=fit_layer(work,size,p['crop'],p['fit'])
 face_small=np.array(fit_layer(face_mask,size,p['crop'],p['fit']))>100
 feature_small=np.array(fit_layer(feature_mask,size,p['crop'],p['fit']))>30
 feature_small=cv2.dilate(feature_small.astype('uint8'),np.ones((3,3),np.uint8))>0
 if p['background']=='simplify':
  bg=Image.new('RGBA',size,p['background_color']);bg.alpha_composite(small);small=bg
 pixels=np.array(small);alpha_cutoff=64 if p['processing']=='portrait' else 128;active=pixels[:,:,3]>=alpha_cutoff;rgb=pixels[:,:,:3];chosen=np.full(active.shape,-1,dtype=int)
 protected=p['processing']=='portrait' and p.get('portrait_protection')
 photo_render=p['photo_detail'] or (protected and p['skin_tone']=='natural')
 if active.any():
  vals=rgb[active];palrgb=np.array([c['rgb'] for c in pal['colors']]);pallab=lab(palrgb);pixel_lab=lab(vals)
  weights_per_pixel=np.where(feature_small[active],6,np.where(face_small[active],2,1)) if protected else np.ones(len(vals))
  def distances_to(values,choices,skin):
   d=((values[:,None,:]-choices[None,:,:])**2).sum(2)
   if protected and p['skin_tone']!='natural' and np.any(skin):
    # Penalize strong chromatic direction changes relative to the source pixel,
    # not to a hard-coded skin tone; neutral/highlight pixels keep Lab matching.
    chroma=np.linalg.norm(values[:,1:],axis=1);pchroma=np.linalg.norm(choices[:,1:],axis=1)
    cosine=(values[:,1:]@choices[:,1:].T)/np.maximum(chroma[:,None]*pchroma[None,:],1)
    penalty=np.maximum(0,.75-cosine)*chroma[:,None]*20
    d+=penalty*(skin[:,None] & (chroma[:,None]>8) & (pchroma[None,:]>8))
   return d
  skin=face_small[active]&~feature_small[active] if protected else np.zeros(len(vals),bool)
  full=[]
  for off in range(0,len(vals),2048):full.extend(distances_to(pixel_lab[off:off+2048],pallab,skin[off:off+2048]).argmin(1))
  full=np.array(full);weights=np.bincount(full,weights=weights_per_pixel,minlength=len(palrgb));candidates=np.flatnonzero(weights)
  distances=((pallab[:,None,:]-pallab[None,:,:])**2).sum(2)
  subset=[int(weights.argmax())];best=distances[:,subset[0]]
  for _ in range(min(p['max_colors'],len(candidates))-1):
   scores=(np.minimum(best[:,None],distances[:,candidates])*weights[:,None]).sum(0)
   for j,candidate in enumerate(candidates):
    if candidate in subset:scores[j]=np.inf
   choice=int(candidates[scores.argmin()]);subset.append(choice);best=np.minimum(best,distances[:,choice])
  subset=np.array(subset)
  if photo_render:subset=refine_palette(pixel_lab,pallab,subset,weights_per_pixel)
  assigned=[]
  for off in range(0,len(vals),2048):assigned.extend(subset[distances_to(pixel_lab[off:off+2048],pallab[subset],skin[off:off+2048]).argmin(1)])
  chosen[active]=assigned
  if p.get('cleanup'):
   cleaned=chosen.copy()
   for y in range(1,size[1]-1):
    for x in range(1,size[0]-1):
     v=chosen[y,x]
     if v<0 or (protected and feature_small[y,x]):continue
     n=chosen[y-1:y+2,x-1:x+2].ravel();ns=n[n>=0]
     if (ns==v).sum()!=1 or len(ns)<8:continue
     winner,freq=Counter(ns.tolist()).most_common(1)[0]
     if freq>=6 and np.linalg.norm(pallab[v]-pallab[winner])<14:cleaned[y,x]=winner
   chosen=cleaned
 # Restrict only non-feature face midtones to a compact subset of the already
 # selected palette. This never adds colors or changes eyes, lips or alpha.
 body_skin=np.zeros(active.shape,bool)
 face_region=np.zeros(active.shape,bool)
 if protected and p['skin_tone']!='natural' and p['face_colors'] and active.any():
  skin_features=feature_small
  if p['skin_tone'] in ('pink','uniform') and face:
   # Nose midtones join the cheek palette; eyes/lips and dark nostrils stay intact.
   skin_face={**face,'landmarks':{k:v for k,v in face.get('landmarks',{}).items() if 'nose' not in k.lower()}}
   _,skin_protected=regions(im,skin_face)
   skin_features=np.array(fit_layer(skin_protected,size,p['crop'],p['fit']))>30
   skin_features=cv2.dilate(skin_features.astype('uint8'),np.ones((3,3),np.uint8))>0
  face_region=face_small & ~skin_features & active & (lab(rgb.reshape(-1,3))[:,0].reshape(active.shape)>40)
  if face_region.any():
   # Normalize local skin chroma instead of selecting unrelated pink/grey
   # patches. Preserve luminance shading and all protected feature cells.
   source_lab=lab(rgb.reshape(-1,3)).reshape((*active.shape,3)).astype(np.float32)
   weights=face_region.astype(np.float32)
   mass=cv2.GaussianBlur(weights,(0,0),2.2)
   smooth=np.stack([cv2.GaussianBlur(source_lab[:,:,c]*weights,(0,0),2.2)/np.maximum(mass,.001) for c in range(3)],axis=2)
   values=source_lab[face_region].copy()
   center=np.median(values[:,1:],axis=0)
   if p['skin_tone'] in ('pink','uniform'):center=np.array([max(12,min(20,center[0]+4)),max(4,min(10,center[1]*.4))])
   values[:,0]=.65*values[:,0]+.35*smooth[face_region,0]
   values[:,1:]=center+.18*(smooth[face_region,1:]-center)
   available=np.array(subset)
   # Prefer a coherent light-to-dark skin ramp rather than distant hues.
   d=((values[:,None,:]-pallab[available][None,:,:])**2*np.array([1,5,5])).sum(2)
   picked=[int(d.sum(0).argmin())];best=d[:,picked[0]]
   for _ in range(min(p['face_colors'],len(available))-1):
    scores=np.minimum(best[:,None],d).sum(0);scores[picked]=np.inf
    j=int(scores.argmin());picked.append(j);best=np.minimum(best,d[:,j])
   chosen[face_region]=available[np.array(picked)[d[:,picked].argmin(1)]]
   if p['skin_tone']=='uniform':
    # Use the dominant light skin shade (under-eye/cheek midtone) across
    # the face interior; keep a narrow boundary shadow and dark features.
    ids,counts=np.unique(chosen[face_region],return_counts=True)
    light=ids[pallab[ids,0]>=np.percentile(pallab[chosen[face_region],0],60)]
    main=int(max(light,key=lambda i:float(pallab[i,0])))
    edge=cv2.distanceTransform(face_small.astype('uint8'),cv2.DIST_L2,5)
    unify=face_region & (edge>2)
    if face:
     nose_face={**face,'landmarks':{k:v for k,v in face.get('landmarks',{}).items() if 'nose' in k.lower()}}
     _,nose_layer=regions(im,nose_face)
     nose_cells=np.array(fit_layer(nose_layer,size,p['crop'],p['fit']))>30
     unify &= ~(nose_cells & (source_lab[:,:,0]<55))
    chosen[unify]=main

 if photo_render and active.any():
  # Preserve photographed luminance/chroma. Restricted error diffusion gives
  # intermediate perceived tones using existing bead colors, without repainting.
  detail_mask=feature_small
  if face:
   detail_face={**face,'landmarks':{k:v for k,v in face.get('landmarks',{}).items() if 'nose' not in k.lower()}}
   _,detail=regions(im,detail_face)
   detail_mask=np.array(fit_layer(detail,size,p['crop'],p['fit']))>30
   detail_mask=cv2.dilate(detail_mask.astype('uint8'),np.ones((3,3),np.uint8))>0
  # Process the entire subject without classifying skin by fixed hue/lightness.
  # This keeps hair, clothing, neck and different skin tones on one photo path.
  chosen=mix_photo(rgb,active,palrgb,subset,chosen,detail_mask)
  face_region=face_small & active & ~detail_mask
 grid=[[None if v<0 else pal['colors'][v]['code'] for v in row] for row in chosen]
 snapshot={k:v for k,v in automatic.items() if k not in ('preview','source_preview')} if automatic else None
 project={'format':'bead-studio','version':2,'id':str(uuid.uuid4()),'title':str(data.get('title') or '未命名作品')[:80],'author':str(data.get('author') or '')[:80],'created':now(),'updated':now(),'source':source,'source_fingerprint':sig,'masks':{'source_alpha':image_url(im.getchannel('A')),'automatic':snapshot,'manual_strokes':strokes,'legacy_mask':legacy,'legacy_origin':'unknown' if legacy else None},'params':p,'palette':pal,'grid':grid,'warnings':messages,'diagnostics':{'photo_detail':photo_render,'body_skin_cells':int(body_skin.sum()),'simplified_face_colors':len(np.unique(chosen[face_region])) if face_region.any() else 0,'protected_feature_cells':int(feature_small.sum()) if protected else 0,'face_cells':int(face_small.sum()) if protected else 0,'manual_strokes':len(strokes),'alpha_cutoff':alpha_cutoff,'segmentation_status':(automatic or {}).get('status','legacy' if legacy else 'not_requested')}}
 if data.get('cloud'):
  project['version']=3;project['cloud']=data['cloud']
 return validate_project(project)

def validate_project(p):
 if not isinstance(p,dict) or p.get('format')!='bead-studio' or p.get('version') not in (1,2,3): raise ValueError('不支持的项目格式或版本。')
 try: uuid.UUID(p['id'])
 except (ValueError,KeyError,TypeError,AttributeError): raise ValueError('项目编号无效。')
 params=parameters(p.get('params')); pal=validate_palette(p.get('palette')); codes={c['code'] for c in pal['colors']}
 grid=p.get('grid'); w,h=params['width'],params['height']
 if not isinstance(grid,list) or len(grid)!=h or any(not isinstance(r,list) or len(r)!=w for r in grid): raise ValueError('网格尺寸与参数不一致。')
 if any(v is not None and (not isinstance(v,str) or v not in codes) for r in grid for v in r): raise ValueError('网格包含色卡外色号。')
 for k in ('title','author'):
  if not isinstance(p.get(k,''),str) or len(p.get(k,''))>80: raise ValueError('作品名/作者最多 80 字。')
 if p['version']==3:
  c=p.get('cloud',{})
  if set(c)-{'original','processed','prompt','prompt_version','options','config','job_id'}:raise ValueError('云处理元数据无效。')
  read_image(c.get('original'));read_image(c.get('processed'))
  if c['processed']!=p['source']:raise ValueError('处理图片与项目原图不一致。')
  for settings in c.get('config',{}).values():
   if set(settings)-{'base_url','model','timeout'}:raise ValueError('项目不能包含 API 密钥。')
 read_image(p.get('source'))
 if p.get('mask'): read_image(p['mask'])
 if p['version']>=2:
  layers=p.get('masks')
  if not isinstance(layers,dict):raise ValueError('项目缺少蒙版分层信息。')
  validate_strokes(layers.get('manual_strokes',[]))
  original=read_image(p['source'])
  if p.get('source_fingerprint')!=fingerprint(original):raise ValueError('原图指纹与项目不一致。')
  for value in (layers.get('source_alpha'),layers.get('legacy_mask'),(layers.get('automatic') or {}).get('mask')):
   if value:read_image(value)
  a=layers.get('automatic')
  if a and a.get('source_fingerprint')!=p['source_fingerprint']:raise ValueError('自动蒙版不属于此原图。')
  p['params']=params
 return p

def statistics(p):
 counts=Counter(c for row in p['grid'] for c in row if c is not None)
 return [dict(c,count=counts[c['code']],spare=math.ceil(counts[c['code']]*(1+p['params']['spare_percent']/100))) for c in p['palette']['colors'] if counts[c['code']]]

def preview(p,scale=1):
 colors={c['code']:tuple(c['rgb'])+(255,) for c in p['palette']['colors']}
 arr=np.array([[colors.get(v,(255,255,255,0)) for v in row] for row in p['grid']],dtype=np.uint8)
 im=Image.fromarray(arr);return im.resize((im.width*scale,im.height*scale),Image.Resampling.NEAREST)
