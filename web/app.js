'use strict';
const $=id=>document.getElementById(id);
let token='',defaultPalette=null,pal=null,project=null,source='',mask='',selected=null,tool='pan',usedOnly=true,busy=false,dirty=false;
let analysisState=null,manualStrokes=[],legacyMask=null,crop=null,sourceSize=null,cutoutImage=null;
let undoStack=[],redoStack=[],zoom=4,ox=0,oy=0,drag=null,sourceImage=null,maskImage=null;
const canvas=$('canvas'),ctx=canvas.getContext('2d'),wrap=$('canvasWrap');
const paramsKeys=['width','height','max_colors','pitch_mm','background','background_color','fit','cleanup','spare_percent','face_colors','skin_tone','photo_detail','preserve_full'];
const clone=x=>JSON.parse(JSON.stringify(x));
function notice(s,error=false){$('notice').textContent=s;$('notice').classList.toggle('error',error);}
async function api(path,body){const r=await fetch('api/'+path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json','X-Studio-Token':token},body:body===undefined?undefined:JSON.stringify(body)});const d=await r.json();if(!r.ok)throw Error(d.error||'操作失败');return d;}
async function action(fn){if(busy)return;busy=true;document.body.classList.add('busy');document.querySelectorAll('button').forEach(b=>b.disabled=true);try{await fn();}catch(e){notice(e.message,true);}finally{busy=false;document.body.classList.remove('busy');document.querySelectorAll('button').forEach(b=>b.disabled=false);portraitControls();}}
function readParams(){const p={};paramsKeys.forEach(k=>p[k]=$(k).type==='checkbox'?$(k).checked:$(k).type==='number'?Number($(k).value):$(k).value);return {...p,processing:$('processing').value,composition:$('processing').value==='portrait'?$('composition').value:'full',crop:crop,target_face:analysisState?.target_face??null,portrait_protection:$('portrait_protection').checked,face_colors:Number($('face_colors').value)};}
function writeParams(p){paramsKeys.forEach(k=>{if(p[k]!==undefined){if($(k).type==='checkbox')$(k).checked=p[k];else $(k).value=p[k];}});}
function markDirty(){dirty=true;$('saveState').textContent='有未保存修改';}
function syncMeta(){if(project){project.title=$('title').value.slice(0,80)||'未命名作品';project.author=$('author').value.slice(0,80);project.params.pitch_mm=Number($('pitch_mm').value);project.params.spare_percent=Number($('spare_percent').value);project.draft={params:readParams(),analysis:analysisState,manual_strokes:manualStrokes,legacy_mask:legacyMask};}}
function loadImage(url){return new Promise((resolve,reject)=>{const i=new Image();i.onload=()=>resolve(i);i.onerror=()=>reject(Error('图片无法显示'));i.src=url;});}
async function showSource(url){sourceImage=await loadImage(url);$('sourceThumb').src=url;$('sourceThumb').style.display='block';$('sourceHint').style.display='none';}
async function adopt(p,preserveJob=false){
 project=p;pal=p.palette;source=p.source;mask='';cloudMeta=p.cloud||null;cloudOriginal=p.cloud?.original||p.source;cloudAnalysis=null;cloudBypass=!p.cloud;if(!preserveJob){cloudJob=p.cloud?.job_id||'';if(cloudJob)localStorage.setItem('cloudJob',cloudJob);else localStorage.removeItem('cloudJob');}
 const draft=p.draft;const params=draft?.params||p.params;writeParams({...params,photo_detail:params.photo_detail??false,preserve_full:params.preserve_full??false});$('face_colors').value=params.face_colors??6;$('skin_tone').value=params.skin_tone||'natural';
 analysisState=draft?.analysis||p.masks?.automatic||null;
 manualStrokes=clone(draft?.manual_strokes||p.masks?.manual_strokes||[]);
 legacyMask=draft?draft.legacy_mask:(p.version===1?p.mask:p.masks?.legacy_mask)||null;
 crop=params.crop||null;$('processing').value=params.processing||'generic';$('composition').value=params.composition||'full';$('portrait_protection').checked=params.portrait_protection!==false;
 $('title').value=p.title;$('author').value=p.author||'';undoStack=[];redoStack=[];dirty=false;$('saveState').textContent='已保存';
 await showSource(source);sourceSize=analysisState?.source_size||[sourceImage.naturalWidth,sourceImage.naturalHeight];
 portraitControls();showAnalysisStatus();await refreshCutout();paletteInfo();selected=stats()[0]?.code||pal.colors[0].code;update();fitView();notice(p.warnings?.join(' ')||'已打开项目。可编辑并导出图纸。');
}
function stats(){if(!project)return [];const counts={};project.grid.flat().forEach(c=>{if(c!==null)counts[c]=(counts[c]||0)+1;});return pal.colors.filter(c=>counts[c.code]).map(c=>({...c,count:counts[c.code]}));}
function paletteInfo(){$('paletteInfo').textContent=pal.brand+' · '+pal.version+'\n'+(pal.note||'用户导入色卡');$('paletteBadge').textContent=pal.brand+' '+pal.colors.length;const sel=$('replaceTo');sel.replaceChildren();pal.colors.forEach(c=>{const o=document.createElement('option');o.value=c.code;o.textContent=c.code;sel.append(o);});}
function update(){const s=stats(),p=project?.params||readParams();$('empty').style.display=project?'none':'flex';$('statSize').textContent=p.width+' × '+p.height;$('statBeads').textContent=project?s.reduce((a,c)=>a+c.count,0).toLocaleString():'—';$('statColors').textContent=project?s.length:'—';$('statCm').textContent=(p.width*p.pitch_mm/10).toFixed(1)+' × '+(p.height*p.pitch_mm/10).toFixed(1)+' cm';renderColors();draw();}
function renderColors(){if(!pal)return;const counts=Object.fromEntries(stats().map(c=>[c.code,c.count]));const query=$('searchColor').value.trim().toUpperCase();$('colorList').replaceChildren();pal.colors.filter(c=>(!usedOnly||counts[c.code])&&c.code.toUpperCase().includes(query)).sort((a,b)=>(counts[b.code]||0)-(counts[a.code]||0)).forEach(c=>{const row=document.createElement('div');row.className='color-row'+(c.code===selected?' selected':'');row.tabIndex=0;row.setAttribute('role','button');row.setAttribute('aria-label',c.code+' '+(counts[c.code]||0)+' 颗');const sw=document.createElement('span');sw.className='swatch';sw.style.background=`rgb(${c.rgb.join(',')})`;const label=document.createElement('b');label.textContent=c.code;const n=document.createElement('small');n.textContent=(counts[c.code]||0).toLocaleString()+' 颗';row.append(sw,label,n);row.onclick=()=>{selected=c.code;renderColors();draw();};row.onkeydown=e=>{if(e.key==='Enter')row.click();};$('colorList').append(row);});$('selection').textContent=selected?'当前颜色 '+selected+' · '+(counts[selected]||0)+' 颗':'选择颜色开始编辑';}
function fitView(){if(!project)return;zoom=Math.min((wrap.clientWidth-40)/project.params.width,(wrap.clientHeight-40)/project.params.height);ox=(wrap.clientWidth-project.params.width*zoom)/2;oy=(wrap.clientHeight-project.params.height*zoom)/2;draw();}
function draw(){const dpr=devicePixelRatio||1,w=wrap.clientWidth,h=wrap.clientHeight;if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);}ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);if(!project)return;const pw=project.params.width,ph=project.params.height;ctx.save();ctx.translate(ox,oy);ctx.scale(zoom,zoom);ctx.fillStyle='#fff';ctx.fillRect(0,0,pw,ph);if(($('showSource').checked&&sourceImage)||($('showCutout').checked&&cutoutImage)){const image=$('showSource').checked?sourceImage:cutoutImage;const cr=project.params.crop||{x:0,y:0,width:1,height:1};const iw=image.width*cr.width,ih=image.height*cr.height;const r=project.params.fit==='cover'?Math.max(pw/iw,ph/ih):Math.min(pw/iw,ph/ih);ctx.beginPath();ctx.rect(0,0,pw,ph);ctx.clip();ctx.drawImage(image,cr.x*image.width,cr.y*image.height,iw,ih,(pw-iw*r)/2,(ph-ih*r)/2,iw*r,ih*r);}else{const colors=Object.fromEntries(pal.colors.map(c=>[c.code,c.rgb]));const showText=$('showCodes').checked&&zoom>=12;ctx.textAlign='center';ctx.textBaseline='middle';for(let y=0;y<ph;y++){if(oy+(y+1)*zoom<0||oy+y*zoom>h)continue;for(let x=0;x<pw;x++){if(ox+(x+1)*zoom<0||ox+x*zoom>w)continue;const code=project.grid[y][x];if(code===null){ctx.fillStyle=(x+y)%2?'#edf0ed':'#fafbfa';ctx.fillRect(x,y,1,1);continue;}const rgb=colors[code];ctx.globalAlpha=$('highlight').checked&&selected!==code?0.16:1;ctx.fillStyle=`rgb(${rgb.join(',')})`;ctx.fillRect(x,y,1.01,1.01);if(showText){ctx.fillStyle=rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722>135?'#111':'#fff';ctx.font=`${Math.min(.36,.85/(code.length*.65))}px sans-serif`;ctx.fillText(code,x+.5,y+.52);}ctx.globalAlpha=1;}}}
if($('showGrid').checked&&zoom>=4){for(let x=0;x<=pw;x++){ctx.strokeStyle=x%10===0?'#273c3988':'#0002';ctx.lineWidth=(x%10===0?1:.4)/zoom;ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,ph);ctx.stroke();}for(let y=0;y<=ph;y++){ctx.strokeStyle=y%10===0?'#273c3988':'#0002';ctx.lineWidth=(y%10===0?1:.4)/zoom;ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(pw,y);ctx.stroke();}}ctx.restore();$('zoomLabel').textContent=Math.round(zoom*10)+'%';}
function history(){if(!project)return;undoStack.push(clone(project.grid));if(undoStack.length>80)undoStack.shift();redoStack=[];}
function setTool(t){tool=t;document.querySelectorAll('[data-tool]').forEach(b=>b.classList.toggle('active',b.dataset.tool===t));canvas.style.cursor=t==='pan'?'grab':'crosshair';}
function cell(e){const r=canvas.getBoundingClientRect();return {x:Math.floor((e.clientX-r.left-ox)/zoom),y:Math.floor((e.clientY-r.top-oy)/zoom)};}
function validCell(c){return project&&c.x>=0&&c.y>=0&&c.x<project.params.width&&c.y<project.params.height;}
function apply(c){if(!validCell(c))return;const g=project.grid,old=g[c.y][c.x];if(tool==='pick'){if(old!==null){selected=old;renderColors();draw();}return;}const next=tool==='erase'?null:selected;if(tool==='fill'){if(old===next)return;const queue=[[c.x,c.y]];g[c.y][c.x]=next;while(queue.length){const [x,y]=queue.pop();for(const [nx,ny] of [[x-1,y],[x+1,y],[x,y-1],[x,y+1]])if(ny>=0&&ny<g.length&&nx>=0&&nx<g[0].length&&g[ny][nx]===old){g[ny][nx]=next;queue.push([nx,ny]);}}}else g[c.y][c.x]=next;markDirty();draw();}
function stroke(a,b){const n=Math.max(Math.abs(a.x-b.x),Math.abs(a.y-b.y));for(let i=0;i<=n;i++)apply({x:Math.round(a.x+(b.x-a.x)*(n?i/n:0)),y:Math.round(a.y+(b.y-a.y)*(n?i/n:0))});}
canvas.onpointerdown=e=>{if(!project||busy)return;if(($('showSource').checked||$('showCutout').checked)&&tool!=='pan'){notice('对照原图模式下不可绘制，请先关闭对照。');return;}canvas.setPointerCapture(e.pointerId);const c=cell(e);if(tool==='pan'){drag={x:e.clientX,y:e.clientY,ox,oy};return;}if(!validCell(c))return;if(tool!=='pick')history();apply(c);if(tool==='paint'||tool==='erase')drag={paint:true,last:c};else update();};
canvas.onpointermove=e=>{const c=cell(e);if(validCell(c))$('position').textContent=`列 ${c.x+1} · 行 ${c.y+1} · ${project.grid[c.y][c.x]||'空白'}`;if(!drag)return;if(drag.paint){stroke(drag.last,c);drag.last=c;}else{ox=drag.ox+e.clientX-drag.x;oy=drag.oy+e.clientY-drag.y;draw();}};
function endDrag(){if(drag?.paint)update();drag=null;}canvas.onpointerup=endDrag;canvas.onpointercancel=endDrag;
function changeZoom(f,x=wrap.clientWidth/2,y=wrap.clientHeight/2){const next=Math.max(.7,Math.min(50,zoom*f));ox=x-(x-ox)*next/zoom;oy=y-(y-oy)*next/zoom;zoom=next;draw();}
canvas.addEventListener('wheel',e=>{e.preventDefault();const r=canvas.getBoundingClientRect();changeZoom(e.deltaY<0?1.12:1/1.12,e.clientX-r.left,e.clientY-r.top);},{passive:false});
$('undo').onclick=()=>{if(!project||!undoStack.length)return;redoStack.push(clone(project.grid));project.grid=undoStack.pop();markDirty();update();};$('redo').onclick=()=>{if(!project||!redoStack.length)return;undoStack.push(clone(project.grid));project.grid=redoStack.pop();markDirty();update();};
$('plus').onclick=()=>changeZoom(1.3);$('minus').onclick=()=>changeZoom(1/1.3);$('fitView').onclick=fitView;
document.querySelectorAll('[data-tool]').forEach(b=>b.onclick=()=>setTool(b.dataset.tool));['showGrid','showCodes','showSource','showCutout','highlight'].forEach(id=>$(id).onchange=draw);
$('searchColor').oninput=renderColors;$('usedOnly').onclick=()=>{usedOnly=true;$('usedOnly').classList.add('active');$('allColors').classList.remove('active');renderColors();};$('allColors').onclick=()=>{usedOnly=false;$('allColors').classList.add('active');$('usedOnly').classList.remove('active');renderColors();};
$('replace').onclick=()=>{if(!project||!selected)return;const to=$('replaceTo').value;if(to===selected)return;history();project.grid=project.grid.map(r=>r.map(c=>c===selected?to:c));selected=to;markDirty();update();};
function fileURL(f){return new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=()=>reject(Error('文件读取失败'));r.readAsDataURL(f);});}
async function upload(f){
 if(!f)return;if(f.size>28_000_000)throw Error('图片最多 28 MB。');
 const imageInfo=await api('cloud/image-info',{source:await fileURL(f)});const nextSource=imageInfo.source;await loadImage(nextSource);
 if(project){syncMeta();await api('save',project);}
 cloudBypass=false;cloudAnalysis=null;$('cloudPrompt').value='';$('cloudStatus').textContent='';$('cloudTarget').replaceChildren(new Option('保留全部主体'));cloudMeta=null;cloudOriginal=nextSource;cloudJob='';localStorage.removeItem('cloudJob');clearTimeout(cloudTimer);source=nextSource;await showSource(source);sourceSize=[sourceImage.naturalWidth,sourceImage.naturalHeight];
 mask='';analysisState=null;manualStrokes=[];legacyMask=null;crop=null;project=null;undoStack=[];redoStack=[];dirty=false;
 $('preserve_full').checked=true;$('fit').value='contain';$('composition').value='full';$('imageGeometry').textContent='原图 '+sourceSize.join(' × ')+' 像素；'+(imageInfo.geometry.padded?'API 将等比留边，完整保留画面。':'API 按原比例适配。');$('title').value=f.name.replace(/\.[^.]+$/,'');$('saveState').textContent='待生成';update();if($('cloudEnabled').checked){setGridSize(240);$('max_colors').value=48;$('photo_detail').checked=true;update();notice('已导入：默认长边 240 格、最多 48 色。点击 API 识别将图片上传至配置的服务。');}else await runAnalysis('auto',false,true);
} 
$('upload').onclick=()=>$('imageFile').click();$('imageFile').onchange=e=>action(()=>upload(e.target.files[0]));$('sourceBox').ondragover=e=>e.preventDefault();$('sourceBox').ondrop=e=>{e.preventDefault();action(()=>upload(e.dataTransfer.files[0]));};
$('generate').onclick=()=>action(async()=>{
 if(!source)throw Error('请先导入图片。');
 if($('cloudEnabled').checked&&!cloudMeta&&!cloudBypass)throw Error('请先确认 API 处理图，或点击使用原图跳过 API。');
 if(analysisState?.status==='needs_selection')throw Error('请选择目标人物。');
 syncMeta();notice('正在匹配色卡并生成网格，上一张图纸会保留…');
 const p=await api('generate',{source,cloud:cloudMeta,analysis:analysisState,masks:{manual_strokes:manualStrokes,legacy_mask:legacyMask},params:readParams(),palette:pal,title:$('title').value,author:$('author').value,previous:project});await adopt(p);
});
$('save').onclick=()=>action(async()=>{if(!project)throw Error('请先生成图纸。');syncMeta();project=await api('save',project);dirty=false;$('saveState').textContent='已保存';notice('已保存项目和新的历史版本。');});
$('export').onclick=()=>action(async()=>{if(!project)throw Error('请先生成图纸。');syncMeta();notice('正在按当前已生成网格导出；待生成的参数与蒙版不会改变本次图纸…');const d=await api('export',project);const a=document.createElement('a');a.href=d.url.replace(/^\//,'');a.download=project.title+'-图纸交付包.zip';a.click();dirty=false;$('saveState').textContent='已保存';notice('图纸包已导出，副本保存在本机 exports 文件夹。A4 请按 100% 打印。');});
['title','author'].forEach(id=>$(id).oninput=()=>{if(project){syncMeta();markDirty();}});['pitch_mm','spare_percent'].forEach(id=>$(id).onchange=()=>{if(project){syncMeta();markDirty();}update();});
document.querySelectorAll('[data-size]').forEach(b=>b.onclick=()=>{[$('width').value,$('height').value]=b.dataset.size.split(',');document.querySelectorAll('[data-size]').forEach(el=>el.classList.toggle('chosen',el===b));if(!project)update();});
$('importProject').onclick=()=>$('projectFile').click();$('projectFile').onchange=e=>action(async()=>{const f=e.target.files[0];if(!f)return;if(f.size>55_000_000)throw Error('项目文件过大。');if(project&&dirty){syncMeta();await api('save',project);}const p=await api('import',JSON.parse(await f.text()));await adopt(p);});
$('importPalette').onclick=()=>$('paletteFile').click();$('paletteFile').onchange=e=>action(async()=>{const f=e.target.files[0];if(!f)return;if(f.size>1_000_000)throw Error('色卡文件过大。');const next=await api('palette',JSON.parse(await f.text()));if(project){syncMeta();await api('save',project);project=null;undoStack=[];redoStack=[];}pal=next;selected=pal.colors[0].code;paletteInfo();update();notice('新色卡已导入，请重新生成图纸。旧项目已保存。');});
$('resetPalette').onclick=()=>action(async()=>{if(project){syncMeta();await api('save',project);project=null;}pal=clone(defaultPalette);paletteInfo();update();notice('已切换到 MARD 221，请重新生成。');});
$('closeProjects').onclick=()=>$('projectsDialog').close();
$('openProject').onclick=()=>action(async()=>{const rows=await api('projects');$('projectList').replaceChildren();for(const row of rows){const d=document.createElement('div');d.className='project-item';const title=document.createElement('div');title.textContent=row.title;const small=document.createElement('small');small.textContent=new Date(row.updated).toLocaleString();title.append(small);const buttons=document.createElement('div');const open=document.createElement('button');open.textContent='打开';open.onclick=()=>action(async()=>{if(project&&dirty){syncMeta();await api('save',project);}await adopt(await api('project/'+row.id));$('projectsDialog').close();});const versions=document.createElement('button');versions.textContent='历史';versions.onclick=()=>action(async()=>{const list=await api('project/'+row.id+'/versions');const select=document.createElement('select');list.forEach(v=>{const o=document.createElement('option');o.value=v;o.textContent=v;select.append(o);});const restore=document.createElement('button');restore.textContent='恢复选中版本';restore.onclick=()=>action(async()=>{if(project&&dirty){syncMeta();await api('save',project);}const p=await api('project/'+row.id+'/version/'+encodeURIComponent(select.value));await adopt(await api('save',p));$('projectsDialog').close();});buttons.append(select,restore);versions.remove();});buttons.append(open,versions);d.append(title,buttons);$('projectList').append(d);}if(!rows.length)$('projectList').textContent='还没有保存的项目。';$('projectsDialog').showModal();});
function portraitControls(){
 const on=$('processing').value==='portrait';$('portraitOptions').hidden=!on;$('editCrop').disabled=!on||$('composition').value!=='shoulders';$('legacyNotice').hidden=!legacyMask;
}
function showAnalysisStatus(){
 const a=analysisState;const status=$('analysisStatus');status.className='analysis-status';$('faceChoice').hidden=true;$('targetFace').replaceChildren();
 if(!a){status.textContent=legacyMask?'旧蒙版 · 来源未知，可重新识别':'尚未自动识别';return;}
 if(a.status==='failed'){status.textContent='识别失败 · '+a.messages.join(' ');status.classList.add('failed');}
 else if(a.status==='needs_selection'){status.textContent='待选择 · 检测到 '+a.faces.length+' 个人物';}
 else status.textContent='识别完成 · '+a.engine+(manualStrokes.length?' · '+manualStrokes.length+' 条人工修正':' · 请检查轮廓');
 $('faceChoice').hidden=!(a.faces?.length>1);$('targetFace').replaceChildren();
 if(a.faces?.length>1){const initial=document.createElement('option');initial.value='';initial.textContent='请选择人物';$('targetFace').append(initial);for(const f of a.faces){const o=document.createElement('option');o.value=f.id;o.textContent='人物 '+(f.id+1)+'（从左到右）';$('targetFace').append(o);}$('targetFace').value=a.target_face??'';}
}
async function runAnalysis(mode=$('processing').value,force=false,defaults=false,target=null){
 if(!source)throw Error('请先导入图片。');$('analysisStatus').className='analysis-status working';$('analysisStatus').textContent='正在识别 · 首次会准备本机引擎';notice('正在本机识别人物与背景…');
 const next=await api('analyze',{source,processing:mode,target_face:target,force});analysisState=next;sourceSize=next.source_size;
 if(next.processing==='portrait'||next.processing==='generic')$('processing').value=next.processing;
 if(force&&next.status==='complete')legacyMask=null;
 if(defaults&&next.processing==='portrait'&&!$('preserve_full').checked){
  $('composition').value='shoulders';$('max_colors').value=40;$('width').value=160;$('height').value=200;$('fit').value='cover';$('background').value='transparent';crop=next.suggested_crop||null;
 }else if(next.processing==='portrait'&&$('composition').value==='shoulders'&&!crop)crop=next.suggested_crop||null;
 if(project)markDirty();portraitControls();showAnalysisStatus();await refreshCutout();
 notice(next.status==='complete'?'识别完成，请检查帽子、头发和衣服轮廓，再生成图纸。':next.messages.join(' '),next.status==='failed');
}
function drawStrokeLayer(cx,strokes,w,h){
 for(const s of strokes){cx.strokeStyle=cx.fillStyle=s.kind==='keep'?'white':'black';const r=s.radius*Math.min(w,h);cx.lineWidth=r*2;cx.lineCap='round';cx.lineJoin='round';cx.beginPath();s.points.forEach((p,i)=>{if(i)cx.lineTo(p[0]*w,p[1]*h);else cx.moveTo(p[0]*w,p[1]*h);});cx.stroke();for(const p of s.points){cx.beginPath();cx.arc(p[0]*w,p[1]*h,r,0,Math.PI*2);cx.fill();}}
}
async function maskCanvasFor(w,h,strokes=manualStrokes){
 const c=document.createElement('canvas');c.width=w;c.height=h;const cx=c.getContext('2d');cx.fillStyle='white';cx.fillRect(0,0,w,h);
 const automatic=legacyMask||analysisState?.mask;if(automatic)cx.drawImage(await loadImage(automatic),0,0,w,h);
 drawStrokeLayer(cx,strokes,w,h);return c;
}
async function refreshCutout(){
 if(!sourceImage)return;const ratio=Math.min(1,1000/sourceImage.width,1000/sourceImage.height);const w=Math.round(sourceImage.width*ratio),h=Math.round(sourceImage.height*ratio);
 const c=document.createElement('canvas');c.width=w;c.height=h;const cx=c.getContext('2d');cx.drawImage(sourceImage,0,0,w,h);
 const m=await maskCanvasFor(w,h);const md=m.getContext('2d').getImageData(0,0,w,h).data,px=cx.getImageData(0,0,w,h);
 for(let i=0;i<px.data.length;i+=4)px.data[i+3]=Math.min(px.data[i+3],md[i]);cx.putImageData(px,0,0);
 cutoutImage=await loadImage(c.toDataURL('image/png'));$('cutoutPreview').src=cutoutImage.src;$('cutoutPreview').style.display='block';$('cutoutHint').style.display='none';$('previewOriginal').textContent='对照原图';draw();
}
$('previewOriginal').onclick=()=>{const original=$('previewOriginal').textContent==='对照原图';$('cutoutPreview').src=original?source:cutoutImage?.src||source;$('previewOriginal').textContent=original?'查看去背景':'对照原图';};
$('reanalyze').onclick=()=>action(()=>runAnalysis($('processing').value,true,false,analysisState?.target_face??null));
$('processing').onchange=()=>action(async()=>{crop=null;const portrait=$('processing').value==='portrait';await runAnalysis($('processing').value,true,portrait);});
$('targetFace').onchange=()=>action(async()=>{if($('targetFace').value==='')return;crop=null;await runAnalysis('portrait',true,false,Number($('targetFace').value));});
$('composition').onchange=()=>{
 if(!sourceSize)return;const shoulders=$('composition').value==='shoulders';$('width').value=160;$('height').value=shoulders?200:Math.round(160*sourceSize[1]/sourceSize[0]);$('fit').value=shoulders?'cover':'contain';crop=shoulders?analysisState?.suggested_crop||defaultCrop():null;portraitControls();if(project)markDirty();notice('已切换构图，点击“一键生成图纸”建立新版本。');
};
$('clearManual').onclick=()=>action(async()=>{if(!manualStrokes.length){notice('没有人工修正笔画。');return;}manualStrokes=[];if(project)markDirty();showAnalysisStatus();await refreshCutout();notice('已清除人工笔画；自动结果保留。重新生成后应用到图纸。');});
$('portrait_protection').onchange=()=>{if(project)markDirty();notice('人像配色设置已更新，重新生成后生效。');};
// Source-coordinate stroke editor. Simply opening/applying does not create overrides.
let maskWorkStrokes=[],maskHistory=[],maskTool='keep',maskDown=false,maskBase=null,maskEditDirty=false;
const mc=$('maskCanvas'),mx=mc.getContext('2d');
function renderMask(){
 if(!maskBase)return;const layer=document.createElement('canvas');layer.width=mc.width;layer.height=mc.height;const lx=layer.getContext('2d');lx.drawImage(maskBase,0,0);drawStrokeLayer(lx,maskWorkStrokes,mc.width,mc.height);
 mx.clearRect(0,0,mc.width,mc.height);mx.drawImage(sourceImage,0,0,mc.width,mc.height);const data=lx.getImageData(0,0,mc.width,mc.height);
 for(let i=0;i<data.data.length;i+=4){const keep=data.data[i]>127;data.data[i]=keep?30:220;data.data[i+1]=keep?190:55;data.data[i+2]=keep?100:45;data.data[i+3]=keep?42:115;}lx.putImageData(data,0,0);mx.drawImage(layer,0,0);
}
$('maskMode').onclick=()=>action(async()=>{
 if(!sourceImage)throw Error('请先导入图片。');const r=Math.min(1,900/sourceImage.width,650/sourceImage.height);mc.width=Math.round(sourceImage.width*r);mc.height=Math.round(sourceImage.height*r);
 maskBase=await maskCanvasFor(mc.width,mc.height,[]);maskWorkStrokes=clone(manualStrokes);maskHistory=[];maskEditDirty=false;renderMask();$('maskDialog').showModal();
});
$('closeMask').onclick=()=>$('maskDialog').close();
$('maskKeep').onclick=()=>{maskTool='keep';$('maskKeep').classList.add('active');$('maskRemove').classList.remove('active');};$('maskRemove').onclick=()=>{maskTool='remove';$('maskRemove').classList.add('active');$('maskKeep').classList.remove('active');};
function maskPoint(e){const r=mc.getBoundingClientRect();return [Math.max(0,Math.min(1,(e.clientX-r.left)/r.width)),Math.max(0,Math.min(1,(e.clientY-r.top)/r.height))];}
mc.onpointerdown=e=>{maskHistory.push(clone(maskWorkStrokes));if(maskHistory.length>30)maskHistory.shift();maskDown=true;mc.setPointerCapture(e.pointerId);maskWorkStrokes.push({kind:maskTool,radius:Number($('maskBrush').value)/2/Math.min(mc.width,mc.height),points:[maskPoint(e)]});maskEditDirty=true;renderMask();};
mc.onpointermove=e=>{if(maskDown){const pts=maskWorkStrokes.at(-1).points;const p=maskPoint(e),last=pts.at(-1);if(Math.hypot(p[0]-last[0],p[1]-last[1])>.002){pts.push(p);renderMask();}}};
mc.onpointerup=mc.onpointercancel=()=>{maskDown=false;};
$('maskUndo').onclick=()=>{if(maskHistory.length){maskWorkStrokes=maskHistory.pop();renderMask();}};
$('maskReset').onclick=()=>{maskHistory.push(clone(maskWorkStrokes));maskWorkStrokes=[];renderMask();};
$('applyMask').onclick=()=>action(async()=>{const changed=JSON.stringify(maskWorkStrokes)!==JSON.stringify(manualStrokes);if(changed){manualStrokes=clone(maskWorkStrokes);if(project)markDirty();}$('maskDialog').close();showAnalysisStatus();await refreshCutout();notice(changed?'人工修正已更新。重新生成后应用；旧图纸保留。':'未修改人工笔画；自动去背景不会被覆盖。');});
// 4:5 crop editor: drag interior to move, drag lower-right handle to resize.
let cropDraft=null,cropDrag=null;const cc=$('cropCanvas'),cx=cc.getContext('2d');
function defaultCrop(){const [w,h]=sourceSize||[4,5];const width=Math.min(w,h*.8),height=width/.8;return{x:(w-width)/2/w,y:0,width:width/w,height:height/h};}
function renderCrop(){if(!cropDraft||!sourceImage)return;cx.clearRect(0,0,cc.width,cc.height);cx.drawImage(sourceImage,0,0,cc.width,cc.height);cx.fillStyle='#102c2a99';cx.fillRect(0,0,cc.width,cc.height);const r=cropDraft,x=r.x*cc.width,y=r.y*cc.height,w=r.width*cc.width,h=r.height*cc.height;cx.save();cx.beginPath();cx.rect(x,y,w,h);cx.clip();cx.drawImage(sourceImage,0,0,cc.width,cc.height);cx.restore();cx.strokeStyle='#f7fff6';cx.lineWidth=2;cx.strokeRect(x,y,w,h);cx.fillStyle='#256b54';cx.beginPath();cx.arc(x+w,y+h,10,0,Math.PI*2);cx.fill();cx.fillStyle='white';cx.font='13px sans-serif';cx.fillText('4 : 5',x+10,y+22);}
$('editCrop').onclick=()=>{if(!sourceImage)return;const r=Math.min(1,550/sourceImage.width,700/sourceImage.height);cc.width=Math.round(sourceImage.width*r);cc.height=Math.round(sourceImage.height*r);cropDraft=clone(crop||analysisState?.suggested_crop||defaultCrop());renderCrop();$('cropDialog').showModal();};
$('closeCrop').onclick=()=>$('cropDialog').close();$('resetCrop').onclick=()=>{cropDraft=clone(analysisState?.suggested_crop||defaultCrop());renderCrop();};
function cropPoint(e){const r=cc.getBoundingClientRect();return{x:(e.clientX-r.left)/r.width,y:(e.clientY-r.top)/r.height};}
cc.onpointerdown=e=>{const p=cropPoint(e),r=cropDraft;const near=Math.hypot((p.x-r.x-r.width)*cc.width,(p.y-r.y-r.height)*cc.height)<25;if(!near&&(p.x<r.x||p.y<r.y||p.x>r.x+r.width||p.y>r.y+r.height))return;cropDrag={start:p,rect:clone(r),resize:near};cc.setPointerCapture(e.pointerId);};
cc.onpointermove=e=>{if(!cropDrag)return;const p=cropPoint(e),d=cropDrag,r=d.rect;if(d.resize){const ratio=.8*sourceSize[1]/sourceSize[0];const maxW=Math.min(1-r.x,(1-r.y)*ratio);const width=Math.max(Math.min(.15,maxW),Math.min(maxW,r.width+p.x-d.start.x));cropDraft={...r,width,height:width/ratio};}else cropDraft={...r,x:Math.max(0,Math.min(1-r.width,r.x+p.x-d.start.x)),y:Math.max(0,Math.min(1-r.height,r.y+p.y-d.start.y))};renderCrop();};
cc.onpointerup=cc.onpointercancel=()=>{cropDrag=null;};$('applyCrop').onclick=()=>{crop=clone(cropDraft);if(project)markDirty();$('cropDialog').close();notice('头像裁切已更新。重新生成后应用；原图与蒙版不变。');};

window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue='';}});window.addEventListener('keydown',e=>{if(/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName))return;if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='z'){e.preventDefault();(e.shiftKey?$('redo'):$('undo')).click();}});new ResizeObserver(draw).observe(wrap);
action(async()=>{const init=await api('bootstrap');token=init.token;defaultPalette=init.palette;pal=clone(defaultPalette);paletteInfo();const projects=await api('projects');if(projects.length)await adopt(await api('project/'+projects[0].id),true);else update();});
$('face_colors').onchange=()=>{if(project)markDirty();notice('脸部肤色上限已更新，点击“一键生成图纸”建立新版本。');};

$('skin_tone').onchange=()=>{if(project)markDirty();notice('肤色色调已更新，重新生成后生效。');};

$('photoQuality').onclick=()=>{ $('photo_detail').checked=true; $('skin_tone').value='natural';$('portrait_protection').checked=true;$('width').value=240;$('height').value=$('composition').value==='shoulders'?300:Math.min(400,Math.round(240*(sourceSize?.[1]||5)/(sourceSize?.[0]||4)));$('max_colors').value=64;if(project)markDirty();notice('已选择精细预设：用豆量增加。点击一键生成建立新项目。');};
