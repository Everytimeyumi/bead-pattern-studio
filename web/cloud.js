let cloudSubmitting=false;
let cloudBypass=false,cloudAnalysis=null,cloudMeta=null,cloudOriginal='',cloudJob=localStorage.getItem('cloudJob')||'',cloudTimer=null;
const guarded=fn=>async()=>{try{await fn();}catch(e){notice(e.message,true);$('cloudStatus').textContent=e.message;}};
function cloudOptions(){return {analysis:cloudAnalysis,subject:$('cloudSubject').value,style:$('cloudStyle').value,background:$('cloudBackground').value,color:$('cloudColor').value,target:$('cloudTarget').value,custom:$('cloudCustom').value};}
async function makePrompt(){$('cloudPrompt').value=(await api('cloud/prompt',cloudOptions())).prompt;}
$('buildPrompt').onclick=guarded(makePrompt);
for(const id of ['cloudSubject','cloudStyle','cloudBackground','cloudColor','cloudTarget','cloudCustom'])$(id).onchange=()=>{$('cloudPrompt').value='';};
async function submitCloud(role,test=false){
 if(cloudSubmitting)throw Error('正在提交，请勿重复点击。');
 cloudSubmitting=true;
 try{
 if(!test&&!source)throw Error('请先上传图片。');
 if(cloudJob){const old=await api('cloud/jobs/'+cloudJob);if(['queued','running'].includes(old.status))throw Error('请等待当前任务完成或停止等待。');}
 if(role==='image'&&!$('cloudPrompt').value)await makePrompt();
 const j=await api(test?'cloud/test':'cloud/jobs',{role,source:cloudOriginal||source,...cloudOptions(),prompt:test?'将图中红色方块改为蓝色，保留白色背景。':$('cloudPrompt').value});
 cloudJob=j.id;localStorage.setItem('cloudJob',j.id);await pollCloud();
 }finally{cloudSubmitting=false;}
}
async function pollCloud(){
 clearTimeout(cloudTimer);if(!cloudJob)return;
 try{const j=await api('cloud/jobs/'+cloudJob);$('cloudStatus').textContent=({queued:'排队中',running:'处理中',complete:'完成',failed:'失败',timeout:'等待超时，可恢复查询',stopped:'已停止等待，远端任务可能继续执行'})[j.status]+(j.error?'：'+j.error:'');
 if(['queued','running'].includes(j.status)){cloudTimer=setTimeout(pollCloud,2000);return;}
 if(j.analysis){cloudAnalysis=j.analysis;$('cloudSubject').value=j.analysis.subject_type;$('cloudTarget').replaceChildren();for(const text of ['保留全部主体',...j.analysis.subjects]){const o=document.createElement('option');o.textContent=text;$('cloudTarget').append(o);}$('cloudStatus').textContent+=' · '+j.analysis.appearance+'；'+j.analysis.suggestions;$('cloudPrompt').value='';}
 if(j.result)$('cloudStatus').textContent+=' · 请点击查看结果并确认。'+(j.warning||'');
 }catch(e){$('cloudStatus').textContent=e.message;}
}
$('cloudAnalyze').onclick=guarded(()=>submitCloud('vision'));
$('cloudProcess').onclick=guarded(()=>submitCloud('image'));
$('cloudStop').onclick=guarded(async()=>{if(cloudJob)await api('cloud/control',{id:cloudJob,operation:'stop'});await pollCloud();});
$('cloudResume').onclick=guarded(async()=>{await api('cloud/control',{id:cloudJob,operation:'resume'});await pollCloud();});
$('cloudPreview').onclick=guarded(async()=>{const j=await api('cloud/jobs/'+cloudJob);if(!j.result)throw Error('还没有处理结果。');const adopted=await api('cloud/adopt',{id:cloudJob});cloudOriginal=adopted.cloud.original;$('cloudBefore').src=cloudOriginal;$('cloudAfter').src=j.result;$('compareWarning').textContent=j.warning||'请检查五官、轮廓、肤色和背景；生成式处理可能改变细节。';$('cloudCompare').showModal();});
async function switchSource(next,meta){if(!next)throw Error('请先导入图片。');cloudBypass=!meta;if(project){syncMeta();await api('save',project);}cloudMeta=meta;source=next;analysisState=null;manualStrokes=[];legacyMask=null;crop=null;mask='';project=null;undoStack=[];redoStack=[];await showSource(source);sourceSize=[sourceImage.naturalWidth,sourceImage.naturalHeight];$('processing').value='generic';$('background').value='original';$('portrait_protection').checked=false;$('photo_detail').checked=!!meta&&['保留原貌','写实优化'].includes(meta.options?.style||'保留原貌');$('preserve_full').checked=true;$('fit').value='contain';$('composition').value='full';setGridSize(Math.max(Number($('width').value),Number($('height').value)));$('imageGeometry').textContent='当前图片 '+sourceSize.join(' × ')+' 像素；完整适应图纸，不裁切、不拉伸。';await refreshCutout();portraitControls();update();$('cloudCompare').close();notice('已采用图片，请点击一键生成图纸。旧图纸已保存。');}
$('acceptCloud').onclick=guarded(async()=>{const d=await api('cloud/adopt',{id:cloudJob});cloudOriginal=d.cloud.original;await switchSource(d.source,d.cloud);});
$('useOriginal').onclick=guarded(()=>switchSource(cloudOriginal||cloudMeta?.original||source,null));
$('closeCompare').onclick=()=>$('cloudCompare').close();
$('apiSettings').onclick=guarded(async()=>{const c=await api('cloud/config');$('sharedKey').checked=c.shared_key;$('apiFields').replaceChildren();for(const role of ['vision','image']){const h=document.createElement('h3');h.textContent=(role==='vision'?'视觉理解':'图片处理')+(c[role].configured?' · 已配置密钥':' · 未配置密钥');$('apiFields').append(h);for(const [field,label] of [['base_url','base_url · 接口地址（根地址自动补 /v1）'],['model','模型 ID'],['api_key','api_key · 密钥（留空保留）'],['timeout','超时秒数'],['template','补充模板']]){const l=document.createElement('label');l.textContent=label;const input=document.createElement(field==='template'?'textarea':'input');input.id=role+'_'+field;if(field==='api_key'){input.type='password';input.autocomplete='new-password';}input.value=c[role][field]||'';l.append(input);$('apiFields').append(l);}}$('apiDialog').showModal();});
$('saveApi').onclick=guarded(async()=>{const c={shared_key:$('sharedKey').checked};for(const r of ['vision','image']){c[r]={};for(const f of ['base_url','model','api_key','timeout','template'])c[r][f]=$(r+'_'+f).value;}const result=await api('cloud/config',c);for(const r of ['vision','image'])$(r+'_api_key').value='';$('apiMessage').textContent='已保存 · '+result.storage;});
$('closeApi').onclick=()=>$('apiDialog').close();
$('testVision').onclick=guarded(async()=>{await submitCloud('vision',true);$('apiDialog').close();});
$('testImage').onclick=guarded(async()=>{await submitCloud('image',true);$('apiDialog').close();});
setTimeout(pollCloud,1200);

$('skipCloud').onclick=guarded(()=>switchSource(cloudOriginal||source,null));

$('cloudDetailPreset').onclick=()=>{if(!sourceSize){notice('请先导入图片。',true);return;}setGridSize(300);$('max_colors').value=64;$('photo_detail').checked=true;if(project)markDirty();update();notice('精细参数已设置，重新生成后应用；更多格子意味着更多用豆。');};

$('apiSettingsTop').onclick=$('apiSettings').onclick;
function setGridSize(longEdge){const size=gridSize(sourceSize[0],sourceSize[1],longEdge);$('width').value=size[0];$('height').value=size[1];}
$('preserve_full').onchange=()=>{if($('preserve_full').checked){crop=null;$('fit').value='contain';$('composition').value='full';if(sourceSize)setGridSize(Math.max(Number($('width').value),Number($('height').value)));}if(project)markDirty();notice($('preserve_full').checked?'完整保留已开启；比例不匹配时留边，不裁切。':'允许手动裁切，请检查主体是否完整。');};
for(const field of ['width','height'])$(field).onchange=()=>{if($('preserve_full').checked&&sourceSize){const n=Number($(field).value);const longEdge=n*Math.max(...sourceSize)/sourceSize[field==='width'?0:1];setGridSize(longEdge);$('fit').value='contain';}if(project)markDirty();update();};
