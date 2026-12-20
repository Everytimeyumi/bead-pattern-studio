const assert=require('node:assert/strict');
const fs=require('node:fs');const os=require('node:os');const path=require('node:path');const {spawn}=require('node:child_process');
const {chromium}=require(process.env.PLAYWRIGHT_PATH||'/Users/yumi/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const root=path.resolve(__dirname,'..'),temp=fs.mkdtempSync(path.join(os.tmpdir(),'bead-studio-qa-'));
const child=spawn(path.join(root,'.venv/bin/python'),['server.py','--port','8782'],{cwd:root,env:{...process.env,BEAD_DATA_ROOT:temp},stdio:'pipe'});
let browser;let report=[];const sleep=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{try{
 for(let i=0;i<40;i++){try{if((await fetch('http://127.0.0.1:8782/api/bootstrap')).ok)break;}catch{}await sleep(200);}
 browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
 const page=await browser.newPage({viewport:{width:1500,height:1050},acceptDownloads:true});const errors=[];page.on('pageerror',e=>errors.push(e.message));await page.goto('http://127.0.0.1:8782');
 const settled=()=>page.waitForFunction(()=>!document.body.classList.contains('busy'));
 await settled();await page.locator('#projectFile').setInputFiles(path.join(root,'exports/孔雀-160x90-32色/可编辑项目.bead.json'));
 await page.waitForFunction(()=>document.querySelector('#statBeads').textContent==='14,400');await settled();report.push('通过界面导入孔雀项目，14400 颗 / 32 色');
 const gridBefore=await page.evaluate(()=>JSON.stringify(project.grid));
 async function clickCell(x,y){const box=await page.locator('#canvas').boundingBox();const z=Math.min((box.width-40)/160,(box.height-40)/90);await page.mouse.click(box.x+(box.width-160*z)/2+(x+.5)*z,box.y+(box.height-90*z)/2+(y+.5)*z);}
 await page.locator('[data-tool=erase]').click();await clickCell(1,1);assert.equal(await page.locator('#statBeads').textContent(),'14,399');
 await page.locator('#undo').click();assert.equal(await page.evaluate(()=>JSON.stringify(project.grid)),gridBefore);
 await page.locator('#redo').click();assert.equal(await page.locator('#statBeads').textContent(),'14,399');
 await page.locator('[data-tool=paint]').click();await clickCell(1,1);assert.equal(await page.locator('#statBeads').textContent(),'14,400');await page.locator('#undo').click();await page.locator('#undo').click();
 assert.equal(await page.evaluate(()=>JSON.stringify(project.grid)),gridBefore);report.push('画笔、擦除、撤销、重做及数量同步');
 await page.locator('[data-tool=pick]').click();await clickCell(1,1);assert.match(await page.locator('#selection').textContent(),/H19/);
 await page.locator('#replaceTo').selectOption('C9');await page.locator('#replace').click();assert.equal(await page.evaluate(()=>project.grid.flat().filter(c=>c==='H19').length),0);await page.locator('#undo').click();assert.equal(await page.evaluate(()=>JSON.stringify(project.grid)),gridBefore);report.push('吸色、整色替换及恢复');
 await page.locator('[data-tool=fill]').click();await page.locator('#searchColor').fill('C9');await page.locator('.color-row').first().click();await clickCell(1,1);assert.equal(await page.evaluate(()=>project.grid[1][1]),'C9');await page.locator('#undo').click();assert.equal(await page.evaluate(()=>JSON.stringify(project.grid)),gridBefore);report.push('连通区域填充');await page.locator('#searchColor').fill('');
 await page.locator('#title').fill('验收项目');await page.locator('#save').click();await settled();await page.reload();await settled();assert.equal(await page.locator('#title').inputValue(),'验收项目');assert.equal(await page.evaluate(()=>JSON.stringify(project.grid)),gridBefore);report.push('保存重开逐格一致');
 await page.locator('#maskMode').click();await page.waitForSelector('#maskDialog[open]');await settled();await page.locator('#maskRemove').click();const mb=await page.locator('#maskCanvas').boundingBox();await page.mouse.click(mb.x+mb.width*.1,mb.y+mb.height*.1);await page.locator('#maskUndo').click();await page.locator('#applyMask').click();await settled();assert.match(await page.locator('#notice').textContent(),/未修改人工笔画/);report.push('蒙版画笔、撤销与应用');
 await page.locator('#width').fill('96');await page.locator('#height').fill('54');await page.locator('#background').selectOption('original');await page.locator('#generate').click();await settled();assert.equal(await page.locator('#statSize').textContent(),'96 × 54');assert.equal(await page.evaluate(async()=>(await api('projects')).length),2);report.push('重新生成保留原项目与人工编辑版本');
 const downloadPromise=page.waitForEvent('download');await page.locator('#export').click();const download=await downloadPromise;await settled();await download.saveAs(path.join(root,'qa/ui-export.zip'));assert.ok(fs.statSync(path.join(root,'qa/ui-export.zip')).size>10000);report.push('界面导出 ZIP 实际下载');
 await page.locator('#openProject').click();await page.waitForSelector('#projectsDialog[open]');await settled();await page.getByRole('button',{name:'历史',exact:true}).first().click();await settled();assert.ok(await page.getByRole('button',{name:'恢复选中版本'}).count());await page.getByRole('button',{name:'恢复选中版本'}).click();await settled();report.push('项目库历史版本恢复');
 // Local server rejects foreign origins / unknown host and missing write token.
 const noToken=await fetch('http://127.0.0.1:8782/api/save',{method:'POST',body:'{}'});assert.equal(noToken.status,403);
 const init=await (await fetch('http://127.0.0.1:8782/api/bootstrap')).json();const foreign=await fetch('http://127.0.0.1:8782/api/save',{method:'POST',headers:{'X-Studio-Token':init.token,'Origin':'http://evil.test'},body:'{}'});assert.equal(foreign.status,403);report.push('本机写入令牌与跨站来源检查');
 assert.deepEqual(errors,[]);report.push('浏览器无未捕获脚本错误');
 fs.writeFileSync(path.join(root,'qa/ui-report.json'),JSON.stringify({passed:report,errors},null,2));console.log(JSON.stringify(report,null,2));
 }finally{if(browser)await browser.close();child.kill();}})().catch(e=>{console.error(e);process.exitCode=1;});
