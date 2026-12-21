'use strict';
// Research diagnostic: isolate price changes from package eligibility changes.
// The bridge is not a recommendation to use yesterday's premium in production.
const fs=require('node:fs'), vm=require('node:vm'), path=require('node:path');
const assert=require('node:assert/strict');
const [root,fixture,...modes]=process.argv.slice(2);
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const app=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=app.indexOf("\ndocument.getElementById('resetBtn')");
assert(end>0);
const doc={getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})};
const {evaluate,classify}=vm.runInNewContext(app.slice(0,end)+`({
 evaluate:(A,B)=>{
  state.A=A;state.B=B;
  const rawA=sideTotal('A'),rawB=sideTotal('B');
  const v=tradeVerdictTotals();
  return {rawA,rawB,A:v.A,B:v.B,label:tradeRobustnessVerdictClass(v).label,
    diffPct:tradeRobustnessVerdictClass(v).diffPct,adjA:v.A-rawA,adjB:v.B-rawB,
    gate:packageAdjustmentAssessment().status};
 },
 classify:(a,b)=>tradeRobustnessVerdictClass({A:a,B:b,packageAdjustment:null}).label
})`,{URLSearchParams,window:{location:{search:''}},document:doc,localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
const rows=JSON.parse(fs.readFileSync(fixture,'utf8'));
const mk=(x,name)=>({id:x.id,type:'player',value:x[name],pos:x.pos,name:x.key,key:x.key,playerKey:x.key});
const trial=(a,b,mode)=>evaluate(a.map(x=>mk(x,mode)),b.map(x=>mk(x,mode)));
let seed=234722;
const rng=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/2**32;};
const draw=()=>rows[Math.floor(rng()*rows.length)];
const out=Object.fromEntries(modes.map(m=>[m,{all:0,touched:0,production_changed:0,baseline_premium_bridge_changed:0,
  interaction_changes_label:0,both_change_to_same_label:0,only_production_changes_label:0,only_bridge_changes_label:0,
  package_eligibility_switches:0}]));
const unique=new Set();
const witness={};
for(let size=1;size<=3;size++){
 let count=0;
 for(let tries=0;tries<250000&&count<12000;tries++){
  const a=[draw()],b=Array.from({length:size},draw),ids=[...a,...b].map(x=>x.id);
  if(new Set(ids).size!==ids.length || a[0].baseline<200 || b.some(x=>x.baseline<100))continue;
  const rawB=b.reduce((v,x)=>v+x.baseline,0);
  if(a[0].baseline/Math.max(rawB,1)>1.65||rawB/a[0].baseline>2.6)continue;
  const key=[size,a[0].id,b.map(x=>x.id).sort().join(',')].join(':');
  if(unique.has(key))continue;
  unique.add(key);
  const before=trial(a,b,'baseline');
  if(before.diffPct>.55)continue;
  assert.equal(classify(before.rawA+before.adjA,before.rawB+before.adjB),before.label);
  count++;
  for(const m of modes){
    const after=trial(a,b,m);
    const bridge=classify(after.rawA+before.adjA,after.rawB+before.adjB);
    const o=out[m];
    o.all++;
    const touch=[...a,...b].some(x=>x.baseline!==x[m]);
    o.touched+=Number(touch);
    o.production_changed+=Number(before.label!==after.label);
    o.baseline_premium_bridge_changed+=Number(before.label!==bridge);
    o.interaction_changes_label+=Number(bridge!==after.label);
    o.both_change_to_same_label+=Number(before.label!==bridge&&before.label!==after.label&&bridge===after.label);
    o.only_production_changes_label+=Number(before.label===bridge&&before.label!==after.label);
    o.only_bridge_changes_label+=Number(before.label!==bridge&&before.label===after.label);
    o.package_eligibility_switches+=Number((before.gate==='applied')!==(after.gate==='applied'));
    const d0=before.rawA-before.rawB,d1=after.rawA-after.rawB;
    const adj0=before.A-before.B,adj1=after.A-after.B;
    const unchangedRaw=Math.sign(d0)===Math.sign(d1) && d0!==0;
    const packageCliff=(before.gate==='applied')!==(after.gate==='applied');
    const flipsSides=Math.sign(adj0)!==Math.sign(adj1)&&adj0!==0&&adj1!==0;
    if(unchangedRaw&&packageCliff&&flipsSides&&Math.abs(d1-d0)<=250){
      const amp=Math.abs((adj1-d1)-(adj0-d0)), rawChange=Math.abs(d1-d0);
      const key2=m+(a.concat(b).some(x=>x.id==='6794')?'/with_jefferson':'/any');
      const old=witness[key2];
      if(!old || rawChange<old.rawChange || rawChange===old.rawChange&&amp>old.amp){
        witness[key2]={sideA:a,sideB:b,before,after,rawChange,amp};
      }
    }
    if(!touch)assert(before.label===bridge&&before.label===after.label);
    if(size===1)assert.equal(after.label,bridge);
  }
 }
 assert.equal(count,12000);
}
console.log(JSON.stringify({status:'research_diagnostic_only',results:out,synthetic_cliff_witnesses:witness},null,2));
