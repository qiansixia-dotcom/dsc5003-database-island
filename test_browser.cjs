const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {spawn,execFileSync} = require('node:child_process');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || '/Users/xiaqiansi/.npm/_npx/9535b5cd746e9b1f/node_modules/playwright-core');
const root=__dirname;
const temporary=fs.mkdtempSync(path.join(os.tmpdir(),'5003-island-test-'));
const ready=path.join(temporary,'address.txt');
const artifacts=path.join(root,'artifacts');
const delay=milliseconds=>new Promise(resolve=>setTimeout(resolve,milliseconds));
let server,browser;
async function main(){
  fs.mkdirSync(artifacts,{recursive:true});
  server=spawn('python3',[path.join(root,'server.py'),'--port','0','--ready-file',ready,'--no-persistence'],{cwd:root,stdio:['ignore','pipe','pipe']});
  let logs='';server.stderr.on('data',chunk=>logs+=chunk);
  for(let attempt=0;attempt<100 && !fs.existsSync(ready);attempt++)await delay(100);
  assert.ok(fs.existsSync(ready),`test server started: ${logs}`);
  const address=fs.readFileSync(ready,'utf8').trim();
  browser=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
  const context=await browser.newContext({viewport:{width:1460,height:1050}});
  const page=await context.newPage();const errors=[],external=[];
  page.on('pageerror',error=>errors.push(error.message));
  await context.route('**/*',route=>{if(!route.request().url().startsWith(address) && !route.request().url().startsWith('blob:')){external.push(route.request().url());return route.abort();}return route.continue();});
  await page.goto(address);await page.locator('.landmark').first().waitFor();
  assert.equal(await page.locator('.landmark').count(),12);
  assert.equal(await page.evaluate(()=>COURSE_DATA.questions.length),582);
  assert.equal(await page.evaluate(()=>Object.keys(IslandApp.getState().records).length),0);
  await page.screenshot({path:path.join(artifacts,'home.png'),fullPage:true});
  const counts=await page.evaluate(()=>COURSE_DATA.report.chapters.map(chapter=>({id:chapter.chapter,count:chapter.questions})));
  for(const chapter of counts){
    await page.locator(`.landmark[data-start="${chapter.id}"]`).click();
    assert.equal(await page.locator('.question-index button').count(),chapter.count,'visible chapter count matches advertised');
    await page.locator('nav [data-nav="home"]').click();
  }
  await page.evaluate(()=>{IslandApp.go('practice');});
  assert.ok(await page.locator('.practice-welcome .mascot').isVisible(),'practice has a companion');
  await page.waitForFunction(()=>{const image=document.querySelector('.practice-welcome img.supplied-mascot');return image?.complete && image.naturalWidth>0;});
  assert.ok((await page.locator('.practice-welcome .mascot').getAttribute('alt')).includes('吉伊'),'uses supplied character rather than the old cat');
  assert.ok(await page.locator('.practice-welcome .mascot').evaluate(image=>{const canvas=document.createElement('canvas');canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;const drawing=canvas.getContext('2d');drawing.drawImage(image,0,0);const pixel=drawing.getImageData(Math.floor(canvas.width*.6),Math.floor(canvas.height*.32),1,1).data;return pixel[0]>245 && pixel[1]>245 && pixel[2]>245 && pixel[3]===255;}),'head stays opaque white rather than showing green through it');
  assert.equal(await page.locator('.practice-welcome .mascot').evaluate(image=>{const canvas=document.createElement('canvas');canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;const drawing=canvas.getContext('2d');drawing.drawImage(image,0,0);return drawing.getImageData(0,0,1,1).data[3];}),0,'outside background is transparent, without a white image rectangle');
  assert.equal(await page.locator('.practice-welcome').evaluate(element=>getComputedStyle(element).display),'grid','practice theme stylesheet actually loaded');
  assert.equal(await page.locator('.journey-track').getAttribute('aria-valuenow'),'0','journey uses actual records');
  await page.screenshot({path:path.join(artifacts,'practice-cute-desktop.png'),fullPage:true});
  await page.selectOption('[data-filter="chapter"]','3');
  const first=await page.evaluate(()=>COURSE_DATA.questions.find(question=>question.id==='ra-project'));
  await page.locator(`[data-option="${(first.answer+1)%4}"]`).click();
  await page.locator('#submit-answer').click();
  await page.locator('.feedback.bad').waitFor();
  assert.equal(await page.evaluate(()=>document.activeElement.id),'feedback','submission focuses explanation');
  assert.equal(await page.locator('.explanation-sources .source-chinese').first().textContent(),await page.evaluate(()=>COURSE_DATA.modules[2].pages.find(item=>item.number===12).chinese),'cited Chinese text matches original aligned translation');
  assert.equal(await page.locator('.reason').count(),4);
  assert.equal(await page.locator('.wrong-reason').count(),1);
  assert.equal(await page.locator('#wrong-count').textContent(),'1');
  await page.locator('#bookmark').click();
  await page.fill('#scratchpad','先投影A，再合并重复的1。');
  await page.locator('nav [data-nav="wrong"]').click();await page.locator('[data-open="ra-project"]').click();
  await page.locator('#retry-question').click();
  await page.locator(`[data-option="${first.answer}"]`).click();await page.locator('#submit-answer').click();
  assert.equal(await page.locator('#wrong-count').textContent(),'0');
  assert.equal(await page.locator('#scratchpad').inputValue(),'先投影A，再合并重复的1。');
  await page.locator('[data-source="3:12"]').first().click();
  await page.waitForFunction(()=>{const image=document.querySelector('.source-image');return image?.complete && image.naturalWidth>0;});
  assert.ok((await page.locator('#modal-body').textContent()).includes('SHA256'));
  assert.ok(await page.locator('.source-chinese-primary').isVisible(),'Chinese slide is visible first');
  assert.equal(await page.locator('.source-original').first().getAttribute('open'),null,'original is initially folded');
  await page.locator('#close-modal').click();
  await page.locator('nav [data-nav="sql"]').click();
  assert.equal(await page.locator('.question-index button').count(),26);
  await page.fill('#code-editor',"SELECT R.sid FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE B.color='red'");
  await page.locator('#run-code').click();await page.locator('#run-output table').waitFor();
  await page.locator('#submit-answer').click();await page.locator('.feedback.bad').waitFor();
  assert.ok((await page.locator('#feedback').textContent()).includes('重复'));
  await page.fill('#code-editor',"SELECT DISTINCT R.sid FROM Reserves R JOIN Boats B ON B.bid=R.bid WHERE B.color='red'");
  assert.equal(await page.locator('#submit-answer').isEnabled(),true,'can correct and resubmit code');
  await page.locator('#submit-answer').click();await page.locator('.feedback:not(.bad)').waitFor();
  assert.ok((await page.locator('#feedback').textContent()).includes('17 / 17'));
  await page.screenshot({path:path.join(artifacts,'sql.png'),fullPage:true});
  await page.locator('nav [data-nav="ra"]').click();await page.selectOption('[data-filter="type"]','ra');
  assert.equal(await page.locator('.question-index button').count(),10);
  await page.fill('#code-editor',"intersect(pi[sid](join(Reserves,sigma[color='red'](Boats))),pi[sid](join(Reserves,sigma[color='blue'](Boats))))");
  await page.locator('#run-code').click();await page.locator('.trace-item').first().waitFor();
  assert.ok(await page.locator('.trace-item').count()>5);
  await page.locator('#submit-answer').click();await page.locator('.feedback:not(.bad)').waitFor();
  await page.screenshot({path:path.join(artifacts,'algebra.png'),fullPage:true});
  await page.locator('nav [data-nav="mindmap"]').click();
  for(let chapter=1;chapter<=12;chapter++){
    await page.selectOption('#tree-chapter',String(chapter));
    assert.ok(await page.locator('.tree-card.level4').count()>=5);
    assert.equal(await page.locator('.tree-card.level3').count(),await page.locator('.tree-card.level4').count());
    await page.locator('.tree-card.level4 [data-source]').first().click();
    await page.waitForFunction(()=>{const image=document.querySelector('.source-image');return image?.complete && image.naturalWidth>0;});
    await page.locator('#close-modal').click();
  }
  await page.selectOption('#tree-chapter','3');await page.screenshot({path:path.join(artifacts,'knowledge-tree.png'),fullPage:true});
  await page.locator('nav [data-nav="sources"]').click();assert.equal(await page.locator('.page-row').count(),59);
  await page.selectOption('#source-chapter','1');assert.equal(await page.locator('.page-row').count(),90);
  await page.fill('#source-search','schema');await page.locator('#search-source').click();assert.ok(await page.locator('.page-row').count()>0);
  await page.locator('nav [data-nav="visual"]').click();
  await page.locator('#empty-requirements').click();assert.ok((await page.locator('#workshop').textContent()).includes('所有当前候选'));
  await page.check('#active-domain');await page.locator('[data-pair="3:0"]').click();
  await page.screenshot({path:path.join(artifacts,'division.png'),fullPage:true});
  await page.locator('[data-workshop="sql"]').click();await page.locator('#count-result table').waitFor();
  const before=await page.locator('#count-result tbody tr').last().textContent();assert.ok(before.includes('1'));
  await page.selectOption('#count-kind','C.pid');await page.waitForFunction(()=>document.querySelector('#count-result tbody tr:last-child')?.textContent.endsWith('0'));
  await page.locator('#verify-null').click();await page.locator('#null-result .null').waitFor();
  await page.locator('[data-workshop="fd"]').click();await page.locator('#fd-finish').click();
  assert.ok((await page.locator('#workshop').textContent()).includes('A,B,C,D,E,F'));
  await page.locator('[data-workshop="transaction"]').click();assert.ok((await page.locator('#conflict-view').textContent()).includes('有环'));
  await page.locator('#acyclic-example').click();assert.ok((await page.locator('#conflict-view').textContent()).includes('无环'));
  await page.screenshot({path:path.join(artifacts,'conflict.png'),fullPage:true});
  await page.locator('[data-workshop="io"]').click();assert.ok((await page.locator('#io-result').textContent()).includes('2,001,000'));
  await page.locator('[data-workshop="index"]').click();assert.ok((await page.locator('#index-view').textContent()).includes('命中7个键'));
  await page.locator('[data-workshop="parallel"]').click();assert.ok((await page.locator('#word-view').textContent()).includes('cat → 3'));
  await page.locator('[data-workshop="er"]').click();assert.ok((await page.locator('#er-result').textContent()).includes('缺少必须'));
  await page.locator('[data-er-pair="2:0"]').click();assert.ok(!(await page.locator('#er-result').textContent()).includes('缺少必须'));
  const beforeExam=await page.evaluate(()=>structuredClone(IslandApp.getState()));
  await page.locator('nav [data-nav="exam"]').click();await page.locator('#begin-exam').click();
  await page.waitForSelector('#exam-clock');assert.equal(await page.locator('.question-index button').count(),20);
  const exam=await page.evaluate(()=>IslandApp.getState().exam);
  for(const [index,id] of exam.ids.entries()){
    const question=await page.evaluate(id=>COURSE_DATA.questions.find(question=>question.id===id),id);
    if(question.type==='choice'){
      await page.locator(`[data-exam-jump="${index}"]`).click();
      await page.locator(`[data-exam-option="${question.answer}"]`).click();break;
    }
  }
  assert.equal(await page.locator('.feedback').count(),0);
  await page.reload();await page.locator('#exam-clock').waitFor();
  assert.equal(await page.evaluate(()=>Object.keys(IslandApp.getState().exam.answers).length),1);
  page.once('dialog',dialog=>dialog.accept());await page.locator('#finish-exam').click();
  await page.waitForFunction(()=>IslandApp.getState().exam.finished);
  assert.equal(await page.evaluate(()=>Object.values(IslandApp.getState().exam.results).filter(result=>result.status==='correct').length),1);
  assert.equal(await page.evaluate(()=>Object.values(IslandApp.getState().exam.results).filter(result=>result.status==='blank').length),19);
  await page.locator('nav [data-nav="progress"]').click();
  const downloadPromise=page.waitForEvent('download');await page.locator('#export-progress').click();const download=await downloadPromise;
  await download.saveAs(path.join(temporary,'backup.json'));
  const exported=JSON.parse(fs.readFileSync(path.join(temporary,'backup.json'),'utf8'));
  assert.ok(exported.records['ra-project'].correct);assert.equal(exported.bookmarks.length,1);
  await page.setInputFiles('#import-file',{name:'bad.json',mimeType:'application/json',buffer:Buffer.from('{"version":9}')});
  assert.equal(await page.evaluate(()=>IslandApp.getState().bookmarks.length),1,'invalid import cannot overwrite');
  page.once('dialog',dialog=>dialog.accept());await page.setInputFiles('#import-file',path.join(temporary,'backup.json'));
  assert.equal(await page.evaluate(()=>IslandApp.getState().bookmarks.length),1);
  for(const width of [320,390,768,1024,1460]){
    await page.setViewportSize({width,height:950});
    for(const view of ['home','practice','mindmap','visual','sources']){
      await page.evaluate(view=>IslandApp.go(view),view);await delay(30);
      const dimensions=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth}));
      assert.ok(dimensions.scroll<=dimensions.width+1,`no page-level overflow: ${view} ${width} ${JSON.stringify(dimensions)}`);
    }
    if(width===390){await page.evaluate(()=>IslandApp.go('home'));await page.screenshot({path:path.join(artifacts,'mobile.png'),fullPage:true});}
  }
  const denied=await context.request.post(address+'api/run',{headers:{'Origin':'http://evil.invalid','X-Island-Request':'practice','Content-Type':'application/json'},data:{expression:'SELECT 1'}});assert.equal(denied.status(),403);
  const hidden=await context.request.get(address+'questions.py');assert.equal(hidden.status(),404);
  const cleanContext=await browser.newContext();const clean=await cleanContext.newPage();await clean.goto(address);await clean.waitForFunction(()=>window.IslandApp);
  assert.equal(await clean.evaluate(()=>Object.keys(IslandApp.getState().records).length),0,'fresh context does not inherit synthetic progress');
  const solutions=JSON.parse(execFileSync('python3',['-c','import json,server;print(json.dumps({key:item["solution"] for key,item in server.ALL_TASKS.items()}))'],{cwd:root,encoding:'utf8'}));
  await clean.evaluate(()=>IslandApp.go('exam'));await clean.locator('#begin-exam').click();
  const mixedExam=await clean.evaluate(()=>IslandApp.getState().exam);
  for(const [index,id] of mixedExam.ids.entries()){
    await clean.locator(`[data-exam-jump="${index}"]`).click();
    const question=await clean.evaluate(id=>COURSE_DATA.questions.find(question=>question.id===id),id);
    if(question.type==='choice')await clean.locator(`[data-exam-option="${question.answer}"]`).click();
    else await clean.fill('#exam-editor',solutions[id]);
  }
  await clean.evaluate(()=>{const state=IslandApp.getState();state.exam.end=Date.now()-1000;localStorage.setItem(IslandApp.storageKey,JSON.stringify(state));});
  await clean.reload();await clean.waitForFunction(()=>window.IslandApp?.getState().exam?.finished);
  assert.equal(await clean.evaluate(()=>Object.values(IslandApp.getState().exam.results).filter(result=>result.status==='correct').length),20,'time expiry grades mixed SQL/RA/choice exam');
  assert.equal(await clean.evaluate(()=>Object.values(IslandApp.getState().records).reduce((total,record)=>total+record.attempts,0)),20,'each exam response recorded once');
  await clean.reload();await clean.waitForFunction(()=>window.IslandApp);
  assert.equal(await clean.evaluate(()=>Object.values(IslandApp.getState().records).reduce((total,record)=>total+record.attempts,0)),20,'refresh after grading does not duplicate attempts');
  await clean.evaluate(()=>IslandApp.go('practice'));
  await clean.selectOption('[data-filter="type"]','trace');
  assert.equal(await clean.locator('.question-index button').count(),90);
  const traces=await clean.evaluate(()=>COURSE_DATA.questions.filter(question=>question.stimulus).map(question=>({id:question.id,program:question.stimulus.program,tables:question.stimulus.tables.length})));
  for(const [index,trace] of traces.entries()){
    await clean.locator(`[data-jump="${index}"]`).click();
    assert.equal(await clean.locator('.stimulus-program').textContent(),trace.program);
    assert.equal(await clean.locator('.stimulus-tables table').count(),trace.tables);
    assert.equal(await clean.locator('[data-option]').count(),4);
    const previouslyAnswered=await clean.evaluate(id=>Boolean(IslandApp.getState().records[id]?.feedback),trace.id);
    assert.equal(await clean.locator('.feedback').count(),previouslyAnswered ? 1 : 0,'only previously submitted traces restore their explanations');
  }
  await clean.locator('[data-jump="0"]').click();
  if(await clean.locator('#retry-question').count())await clean.locator('#retry-question').click();
  await clean.screenshot({path:path.join(artifacts,'expanded-trace.png'),fullPage:true});
  const firstTrace=await clean.evaluate(()=>COURSE_DATA.questions.find(question=>question.stimulus));
  await clean.locator(`[data-option="${(firstTrace.answer+1)%4}"]`).click();
  await clean.locator('#submit-answer').click();
  assert.equal(await clean.locator('.reason').count(),4);
  assert.ok((await clean.locator('#feedback').textContent()).includes('为什么不能这样算'));
  for(const width of [320,390,768,1024,1460]){
    await clean.setViewportSize({width,height:950});
    for(const index of [16,44,77,87]){
      await clean.locator(`[data-jump="${index}"]`).click();
      assert.ok(await clean.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),`trace fits viewport ${width}, item ${index}`);
    }
  }
  await clean.fill('#question-search','LEFT JOIN');await clean.locator('#search-questions').click();
  assert.ok(await clean.locator('.question-index button').count()>0,'query program is searchable');
  await clean.evaluate(()=>IslandApp.go('exam'));await clean.locator('#begin-exam').click();
  const traceExam={...await clean.evaluate(()=>IslandApp.getState().exam),ids:traces.slice(0,20).map(trace=>trace.id),index:0,answers:{},end:Date.now()+3600000,finished:false};
  await clean.evaluate(exam=>{const state=IslandApp.getState();state.exam=exam;localStorage.setItem(IslandApp.storageKey,JSON.stringify(state));},traceExam);
  await clean.reload();await clean.locator('.stimulus-program').waitFor();
  assert.equal(await clean.locator('.stimulus-program').textContent(),traces[0].program,'exam includes independent input and query');
  await cleanContext.close();
  const conceptsContext=await browser.newContext({viewport:{width:390,height:844}});
  const concepts=await conceptsContext.newPage();
  await concepts.goto(address+'/#practice');
  await concepts.locator('#question-search').fill('当前表name');
  await concepts.locator('#search-questions').click();
  assert.ok((await concepts.locator('.question-heading').textContent()).includes('候选键'));
  assert.equal(await concepts.locator('.concept-help').count(),0,'concept explanation is not shown before attempting the question');
  assert.equal(await concepts.locator('#feedback').textContent(),'','definitions do not mark an answer before submission');
  assert.equal(await concepts.evaluate(()=>Object.keys(IslandApp.getState().records).length),0,'reading concepts does not create learning records');
  assert.ok(await concepts.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'concepts fit mobile width within pixel rounding');
  await concepts.screenshot({path:path.join(artifacts,'practice-cute-mobile.png'),fullPage:true});
  const conceptAnswer=await concepts.evaluate(()=>COURSE_DATA.questions.find(question=>question.id==='rel-key-instance').answer);
  await concepts.locator(`[data-option="${conceptAnswer}"]`).click();
  await concepts.locator('#submit-answer').click();
  assert.equal(await concepts.evaluate(()=>document.activeElement.id),'feedback');
  assert.ok(await concepts.locator('#feedback .concept-help').isVisible(),'concept explanation follows the reference answer');
  assert.ok((await concepts.locator('.concept-help').textContent()).includes('没有多余列'));
  assert.ok((await concepts.locator('.concept-help').textContent()).includes('合法实例'));
  assert.ok(await concepts.evaluate(()=>Boolean(document.querySelector('#feedback .formula').compareDocumentPosition(document.querySelector('.concept-help')) & Node.DOCUMENT_POSITION_FOLLOWING)),'reasoning comes before glossary');
  await concepts.locator('.concept-help [data-source="1:50"]').click();
  assert.ok((await concepts.locator('.source-chinese-primary').textContent()).includes('最小超键'));
  await concepts.locator('#close-modal').click();
  await concepts.locator('#back-to-question').click();
  assert.equal(await concepts.evaluate(()=>document.activeElement.className),'question-heading');
  await conceptsContext.close();
  assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
  fs.writeFileSync(path.join(artifacts,'browser-audit.json'),JSON.stringify({chapters:12,questions:500,executable:36,cases:17,viewports:[320,390,768,1024,1460],errors,external,isolated:true},null,2));
  console.log('Browser passed: counts, grading, retries, sources, trees, eight workshops, exams, persistence, backup, security and five viewports');
}
main().catch(error=>{console.error(error);process.exitCode=1;}).finally(async()=>{if(browser)await browser.close();if(server)server.kill();});
