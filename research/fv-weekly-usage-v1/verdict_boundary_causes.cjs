'use strict';
// Run the actual production math on a local read-only clone. No application writes.
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const assert=require('node:assert/strict');
const [root,data,...extraModes]=process.argv.slice(2);
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const source=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
const end=source.indexOf("\ndocument.getElementById('resetBtn')");
const fakeDoc={getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})};
const mk=x=>({id:x.id, type:'player', value:x.v, pos:x.pos, name:x.key, key:x.key, playerKey:x.key});
const calc=vm.runInNewContext(source.slice(0,end)+`
  (A,B)=>{
 state.A=A;
 state.B=B;
const v=tradeVerdictTotals();
const pa=packageAdjustmentAssessment();
return {...tradeRobustnessVerdictClass(v), A:v.A,B:v.B,
 adjusted:Boolean(v.packageAdjustment),reason:pa.reason,rawA:sideTotal("A"),rawB:sideTotal("B")};
}
` ,{URLSearchParams,window:{location:{search:''}},document:fakeDoc,localStorage:{getItem:()=>null},console:{warn(){},log(){}}},{timeout:15000});
const rows=JSON.parse(fs.readFileSync(data,'utf8'));
let seed=234722;
const rnd=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0; return seed/2**32;};
const pull=()=>rows[Math.floor(rnd()*rows.length)];
const evaluate=(a,b,v)=>calc(a.map(x=>mk({...x,v:x[v]})),b.map(x=>mk({...x,v:x[v]})));
const equalish=(a,b)=>Math.abs(a-b)<1e-8;
const modes=extraModes.length?extraModes:['uncapped','guarded'];
for(const name of modes)assert(rows.every(r=>Number.isFinite(r[name])));
const by={};
const swingCauses={};
const bin=v=>{
  const b=Math.min(Math.abs(v-.07),Math.abs(v-.2));
  return b<.02?'within_2pp_of_boundary':'other';
};
function register(key,model,base,next,touched){
 const k=[key,model,bin(base.diffPct)].join('/');
 const r=by[k]??=( {n:0,touched:0,verdict_changes:0,fair_leaves:0,fair_enters:0,flipped_favor:0,adjustment_switches:0,
  over_250_package_amplification:0,largest_package_amplification:0} );
 r.n++;
 r.touched+=Number(touched);
 assert(touched||base.label===next.label);
 r.verdict_changes+=Number(base.label!==next.label);
 r.fair_leaves+=Number(base.label==='fair'&&next.label!=='fair');
 r.fair_enters+=Number(base.label!=='fair'&&next.label==='fair');
 r.flipped_favor+=Number(Boolean(base.side&&next.side&&base.side!==next.side));
 r.adjustment_switches+=Number(base.adjusted!==next.adjusted);
 if(base.adjusted!==next.adjusted){
   const absent=base.adjusted?next:base;
   const causeKey=[keyPrefix(),model,key,absent.reason||'unknown',base.adjusted?'turned_off':'turned_on'].join('/');
   swingCauses[causeKey]=(swingCauses[causeKey]||0)+1;
 }
 function keyPrefix(){return 'package_gate';}
 const adj1=(base.A-base.B)-(base.rawA-base.rawB), adj2=(next.A-next.B)-(next.rawA-next.rawB);
 const amp=Math.abs(adj2-adj1);
 r.over_250_package_amplification+=Number(amp>=250);
 r.largest_package_amplification=Math.max(r.largest_package_amplification,amp);
}
let valid=0;
const used=new Set();
for(let type=1;type<=3;type++){
 let found=0;
 for(let trials=0;trials<250000&&found<12000;trials++){
  const a=[pull()], b=Array.from({length:type},pull);
  const ids=[...a,...b].map(x=>x.id);
  if(new Set(ids).size!==ids.length)continue;
  if(a[0].baseline<200||b.some(x=>x.baseline<100))continue;
  const rawB=b.reduce((s,x)=>s+x.baseline,0);
  if(a[0].baseline/Math.max(rawB,1)>.1+1.55||rawB/a[0].baseline>2.6)continue;
  // Exact same candidate and orientation only once.
  const sid=[type,a[0].id,[...b].map(x=>x.id).sort().join(',')].join(':');
  if(used.has(sid))continue;
  used.add(sid);
  const base=evaluate(a,b,'baseline');
  if(base.diffPct>.55)continue;
  if(found%350===0){
    const opposite=evaluate(b,a,'baseline');
    assert(equalish(opposite.A,base.B)&&equalish(opposite.B,base.A)&&equalish(opposite.diffPct,base.diffPct));
  }
  for(const m of modes)register('1x'+type,m,base,evaluate(a,b,m),[...a,...b].some(r=>r[m]!==r.baseline));
  found++;valid++;
 }
 assert(found===12000, 'Sparse scenario sampling: '+type+' '+found);
}
console.log(JSON.stringify({n:valid,seed:234722,case_universe:rows.length,results:by,swingCauses},null,2));
