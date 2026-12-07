// Real frontend E2E checks in headless Edge against an isolated Growth Center server.
const assert=require('node:assert/strict');
const pause=ms=>new Promise(r=>setTimeout(r,ms));
async function main(){
 const port=process.env.FIELDNOTE_E2E_PORT;const targets=await(await fetch('http://127.0.0.1:9229/json')).json();
 const page=targets.find(x=>x.type==='page'&&x.url.startsWith(`http://127.0.0.1:${port}/`));assert.ok(page,'Growth Center UI booted');
 const ws=new WebSocket(page.webSocketDebuggerUrl);await new Promise((r,j)=>{ws.addEventListener('open',r,{once:true});ws.addEventListener('error',j,{once:true})});
 let id=0;const pending=new Map();ws.addEventListener('message',e=>{const d=JSON.parse(e.data);if(d.id&&pending.has(d.id)){const p=pending.get(d.id);pending.delete(d.id);d.error?p.reject(Error(d.error.message)):p.resolve(d.result)}});
 const cdp=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}))});
 const ev=async expression=>{const r=await cdp('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result.value};
 const until=expression=>ev(`new Promise((resolve,reject)=>{const end=Date.now()+90000;const f=()=>{try{const x=(()=>${expression})();if(x){resolve(x);return}}catch(_){}if(Date.now()>end){reject(Error('Timed out waiting for: '+${JSON.stringify(expression)}));return}setTimeout(f,100)};f()})`);
 try{
  await cdp('Runtime.enable');await until(`document.getElementById('kpis').innerText.includes('2,050')`);
  assert.match(await ev(`document.getElementById('funnel').innerText`),/3,625/);assert.match(await ev(`document.getElementById('plan-table').innerText`),/2,050/);
  assert.equal(await ev(`document.querySelectorAll('#campaign-table tbody tr').length`),7);
  // Header export and all sidebar navigation.
  await ev(`(()=>{window.__download=null;HTMLAnchorElement.prototype.click=function(){window.__download=this.download};document.getElementById('export-button').click()})()`);
  assert.equal(await ev('window.__download'),'campusfest-campaigns.csv');
  for(const p of ['campaigns','plan','work','data','overview']){await ev(`document.querySelector('.nav-item[data-page="${p}"]').click()`);assert.equal(await ev(`document.getElementById('page-${p}').classList.contains('active')`),true)}
  // Editable goals refresh overview and goal gap.
  await ev(`document.getElementById('edit-goals').click()`);await until(`!!document.querySelector('.modal form')`);
  await ev(`(()=>{const f=document.querySelector('.modal form');f.elements.attended.value='2300';f.requestSubmit()})()`);
  assert.match(await ev(`document.getElementById('kpis').innerText`),/2,300/);assert.equal(await ev('state.goals.attended'),2300);
  await ev(`(()=>{for(const [k,v] of [['target','2300'],['rate','50']]){const x=document.querySelector('#gap [data-gap="'+k+'"]');x.value=v;x.dispatchEvent(new Event('change',{bubbles:true}))}})()`);
  assert.match(await ev(`document.getElementById('gap').innerText`),/500 more confirmations/);
  await ev(`(()=>{for(const [k,v] of [['target','2200'],['rate','77']]){const x=document.querySelector('#gap [data-gap="'+k+'"]');x.value=v;x.dispatchEvent(new Event('change',{bubbles:true}))}})()`);
  // Campaign data updates totals/rates/decision then reset restores workbook values.
  await ev(`document.querySelector('.nav-item[data-page="campaigns"]').click()`);
  await ev(`(()=>{const x=document.querySelector('#campaign-table [data-id="C01"][data-k="attended"]');x.value='200';x.dispatchEvent(new Event('change',{bubbles:true}))})()`);
  assert.match(await ev(`document.getElementById('kpis').innerText`),/1,860/);assert.match(await ev(`document.getElementById('campaign-table').innerText`),/1,860/);
  await ev(`window.confirm=()=>true;document.getElementById('reset-overrides').click()`);assert.match(await ev(`document.getElementById('kpis').innerText`),/2,050/);
  await ev(`(()=>{const x=document.querySelector('#thresholds [data-t="scaleCpa"]');x.value='300';x.dispatchEvent(new Event('change',{bubbles:true}))})()`);assert.equal(await ev('state.thresholds.scaleCpa'),300);
  await ev(`(()=>{const x=document.querySelector('#thresholds [data-t="scaleCpa"]');x.value='110';x.dispatchEvent(new Event('change',{bubbles:true}))})()`);
  // All plan presets and editable inputs update model outputs.
  await ev(`document.querySelector('.nav-item[data-page="plan"]').click();document.querySelector('#plan-presets [data-preset="stretch"]').click()`);
  assert.match(await ev(`document.getElementById('plan-kpis').innerText`),/4\.50L/);
  await ev(`(()=>{for(const [k,v] of Object.entries({budget:310000,lift:5,beta:0.7,capacity:2400,dayShare:75})){const x=document.querySelector('#plan-inputs [data-in="'+k+'"]');x.value=String(v);x.dispatchEvent(new Event('change',{bubbles:true}))}})()`);
  assert.equal(await ev('state.plan.budget'),310000);assert.equal(await ev('state.plan.beta'),0.7);
  await ev(`document.querySelector('#plan-presets [data-preset="base"]').click()`);assert.equal(await ev(`document.querySelector('#plan-presets [data-preset="base"]').classList.contains('on')`),true);
  // Planned campaign create, edit, display and delete.
  await ev(`document.querySelector('.nav-item[data-page="campaigns"]').click();document.getElementById('add-campaign').click()`);await until(`!!document.querySelector('.modal form')`);
  await ev(`(()=>{const f=document.querySelector('.modal form');f.elements.name.value='E2E Campus Test';f.elements.channel.value='student clubs';f.elements.owner.value='Test Owner';f.elements.budget.value='12000';f.elements.expected.value='80';f.requestSubmit()})()`);
  assert.match(await ev(`document.getElementById('planned-list').innerText`),/E2E Campus Test/);
  await ev(`document.querySelector('#planned-list [data-edit]').click();(()=>{const f=document.querySelector('.modal form');f.elements.expected.value='95';f.requestSubmit()})()`);assert.match(await ev(`document.getElementById('planned-list').innerText`),/95/);
  await ev(`window.confirm=()=>true;document.querySelector('#planned-list [data-del]').click()`);assert.doesNotMatch(await ev(`document.getElementById('planned-list').innerText`),/E2E Campus Test/);
  // Checkbox tick, status undo/retick, task create/edit/delete, filters and owner selector.
  const taskCount=await ev('state.tasks.length');await ev(`document.querySelector('#next-tasks [data-check]').click()`);assert.equal(await ev(`state.tasks.filter(t=>t.status==='Done').length`),1);
  const checked=await ev(`state.tasks.find(t=>t.status==='Done').id`);await ev(`document.querySelector('.nav-item[data-page="work"]').click();document.querySelector('#task-filter [data-filter="done"]').click()`);
  await ev(`(()=>{const s=document.querySelector('#task-table [data-status="${checked}"]');s.value='To do';s.dispatchEvent(new Event('change',{bubbles:true}))})()`);assert.equal(await ev(`state.tasks.filter(t=>t.status==='Done').length`),0);
  await ev(`document.querySelector('#task-filter [data-filter="open"]').click();document.querySelector('.nav-item[data-page="overview"]').click();document.querySelector('#next-tasks [data-check]').click()`);assert.equal(await ev(`state.tasks.filter(t=>t.status==='Done').length`),1);
  await ev(`document.querySelector('.nav-item[data-page="work"]').click();document.querySelector('#task-filter [data-filter="all"]').click();document.getElementById('add-task').click()`);await until(`!!document.querySelector('.modal form')`);
  await ev(`(()=>{const f=document.querySelector('.modal form');f.elements.title.value='E2E task';f.elements.owner.value='Test Owner';f.requestSubmit()})()`);assert.match(await ev(`document.getElementById('task-table').innerText`),/E2E task/);assert.equal(await ev('state.tasks.length'),taskCount+1);
  await ev(`document.getElementById('task-owner-filter').value='Test Owner';document.getElementById('task-owner-filter').dispatchEvent(new Event('change',{bubbles:true}));document.querySelector('#task-table [data-edit]').click()`);await until(`!!document.querySelector('.modal form')`);
  await ev(`(()=>{const f=document.querySelector('.modal form');f.elements.namedItem('title').value='E2E task edited';f.requestSubmit()})()`);assert.match(await ev(`document.getElementById('task-table').innerText`),/E2E task edited/);
  await ev(`(()=>{const s=document.querySelector('#task-table [data-status]');s.value='In progress';s.dispatchEvent(new Event('change',{bubbles:true}))})()`);assert.equal(await ev(`state.tasks.filter(t=>t.status==='In progress').length`),1);
  assert.match(await ev(`document.getElementById('task-table').innerText`),/E2E task edited/);
  await ev(`document.querySelector('#task-table [data-del]').click()`);assert.equal(await ev('state.tasks.length'),taskCount);
  await ev(`document.getElementById('task-owner-filter').value='';document.getElementById('task-owner-filter').dispatchEvent(new Event('change',{bubbles:true}))`);
  // Real Groq answer must use edited dashboard context and render Markdown as HTML (no literal markers).
  await ev(`document.querySelector('.nav-item[data-page="analyst"]').click();document.querySelector('#chips [data-q="Where are we against our goals?"]').click()`);
  await until(`document.querySelector('#chat-messages .msg.assistant .md')?.innerText.includes('250')&&!document.querySelector('#chat-messages .msg.assistant .cursor')`);
  const display=await ev(`({text:document.querySelector('#chat-messages .msg.assistant .md').textContent,strong:!!document.querySelector('#chat-messages .msg.assistant .md strong')})`);
  assert.match(display.text,/250/);assert.doesNotMatch(display.text,/\*\*|__/);assert.equal(display.strong,true);
  // Have Groq propose a task; it is absent until confirmed, then visible and persistent.
  await ev(`(()=>{const i=document.getElementById('chat-input');i.value='Create one task: title "E2E Groq task", description "Verify the live analyst task proposal flow", owner "Test Owner", priority High. Propose it for user confirmation.';document.getElementById('chat-form').requestSubmit()})()`);
  await until(`document.querySelector('#chat-messages [data-accept]')`);assert.equal(await ev('state.tasks.length'),taskCount);
  await ev(`document.querySelector('#chat-messages [data-accept]').click()`);assert.equal(await ev('state.tasks.length'),taskCount+1);
  assert.match(await ev(`document.getElementById('task-table').innerText`),/E2E Groq task/);
  await pause(700);const synced=await(await fetch(`http://127.0.0.1:${port}/api/state`)).json();assert.equal(synced.state.goalOverrides.attended,2300);assert.equal(synced.state.tasks.length,taskCount+1);
  await cdp('Page.enable');await cdp('Page.reload');await until(`document.getElementById('kpis').innerText.includes('2,050')`);
  assert.equal(await ev('state.goals.attended'),2300);assert.equal(await ev('state.tasks.length'),taskCount+1);assert.match(await ev(`document.getElementById('planned-list').innerText`),/No planned campaigns yet/);
  console.log('Growth Center frontend E2E passed: dashboard/navigation/export, goals/gap, campaigns/thresholds, all plan inputs/presets, planned campaigns, task add/edit/delete/tick/status/filter/owner, live Groq formatting/task confirmation, server sync/reload.');
 }finally{ws.close()}
}
main().catch(e=>{console.error(e.stack||e);process.exitCode=1});
