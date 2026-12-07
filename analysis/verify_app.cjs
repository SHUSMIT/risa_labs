// Browser-free logic checks for the CampusFest Growth Center.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const root=path.resolve(__dirname,'..'),source=fs.readFileSync(path.join(root,'app.js'),'utf8');
const stop=source.lastIndexOf('\nwindow.addEventListener("resize"');assert.ok(stop>0);
const ctx={Intl,Date,Math,Number,String,JSON,setTimeout,clearTimeout,localStorage:{getItem(){return null},setItem(){}}};vm.createContext(ctx);
vm.runInContext(source.slice(0,stop)+`\nglobalThis.api={normalise,presetPlan,campaigns,totals,planModel,betRows,decide,wilson,bindTaskChecks,getState:()=>state};`,ctx);
const data=JSON.parse(fs.readFileSync(path.join(root,'data.json'),'utf8'));ctx.__DATA=data;vm.runInContext('SOURCE=__DATA;state=normalise(null)',ctx);
const api=ctx.api;let t=vm.runInContext('totals()',ctx);
assert.equal(t.identified,3625);assert.equal(t.registrations,2800);assert.equal(t.confirmed,2500);assert.equal(t.attended,2050);assert.equal(t.confirmedAttended,1925);assert.equal(t.walkIns,125);
const actual=vm.runInContext('planModel(presetPlan("actual"))',ctx);assert.ok(Math.abs(actual.attended-2050)<1);assert.equal(actual.spend,274000);
const base=vm.runInContext('planModel(presetPlan("base"))',ctx),stretch=vm.runInContext('planModel(presetPlan("stretch"))',ctx);assert.ok(base.attended>2050&&stretch.attended>base.attended);assert.equal(base.budget,300000);assert.equal(stretch.budget,450000);
assert.equal(vm.runInContext('campaigns().find(c=>c.id==="C04").decision',ctx),'scale');assert.equal(vm.runInContext('campaigns().find(c=>c.id==="C02").decision',ctx),'stop');
vm.runInContext('state.overrides.C01={attended:200,spend:50000};state.goalOverrides={attended:2300}',ctx);t=vm.runInContext('totals()',ctx);assert.equal(t.attended,1860);assert.equal(t.confirmedAttended,1735);assert.equal(vm.runInContext('campaigns().find(c=>c.id==="C01").cpa',ctx),250);assert.equal(vm.runInContext('state.goals.attended',ctx),2300);assert.equal(data.metrics.attended,2050);
const task=api.getState().tasks[0];ctx.save=()=>{};ctx.renderAll=()=>{};ctx.toast=()=>{};let button={dataset:{check:task.id},onclick:null};api.bindTaskChecks({querySelectorAll:()=>[button]});button.onclick();assert.equal(task.status,'Done');button.onclick();assert.equal(task.status,'To do');
console.log('Growth Center code checks passed: source totals, campaign overrides/decisions, actual/base/stretch projections, editable goals, immutable source data, task toggle.');
