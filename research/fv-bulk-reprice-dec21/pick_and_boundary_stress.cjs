'use strict';
// Verifies the actual price math and exposes the worst finite canary cases.
// Every output is a hypothetical test, not an accepted trade or a recommendation.
const fs=require('node:fs'), vm=require('node:vm'), path=require('node:path');
const assert=require('node:assert/strict');
const [root,data,...policies]=process.argv.slice(2);
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const app=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=app.indexOf("\ndocument.getElementById('resetBtn')");
assert(end>0);
const mock={getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})};
const {run,pick}=vm.runInNewContext(app.slice(0,end)+`
  ({
    pick:pickValue,
    run:(A,B)=>{
      state.A=A;state.B=B;
      const v=tradeVerdictTotals(), p=packageAdjustmentAssessment();
      const rawA=sideTotal('A'), rawB=sideTotal('B');
      return {...tradeRobustnessVerdictClass(v), rawA, rawB, adjustedA:v.A, adjustedB:v.B,
        signedPremium:(v.A-v.B)-(rawA-rawB), reason:p.reason, package:Boolean(v.packageAdjustment)};
    }
  })
`,{URLSearchParams,window:{location:{search:''}},document:mock,localStorage:{getItem:()=>null},console:{warn(){},log(){}}},{timeout:15000});
const players=JSON.parse(fs.readFileSync(data,'utf8')).map(x=>({...x,type:'player'}));
assert(new Set(players.map(x=>x.id)).size===players.length);
for(const x of players) for(const k of ['baseline',...policies])assert(Number.isInteger(x[k])&&x[k]>0);
const picks=[];
for(let y=2027;y<=2029;y++) for(let r=1;r<=6;r++)for(const s of ['early','mid','late']){
  const id=`p-${y}-${r}-${s}`, value=pick(r,s,y);
  assert(Number.isInteger(value)&&value>0);
  picks.push({id,type:'pick',key:`${y} R${r} (${s})`,pos:'',baseline:value,...Object.fromEntries(policies.map(m=>[m,value]))});
}
assert.equal(picks.length,54);
let seed=478241; const rnd=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/2**32;};
const choose=p=>p[Math.floor(rnd()*p.length)];
const asset = (a,k)=>({type:a.type,id:a.id,name:a.key,key:a.key,playerKey:a.key,value:a[k],pos:a.pos});
const calc=(a,b,k)=>run(a.map(x=>asset(x,k)),b.map(x=>asset(x,k)));
const summarize=()=>({n:0,changed:0,touched:0,wrong_way_flip:0,fair_enters:0,fair_leaves:0,package_toggles:0,max_raw_gap_change:0,max_premium_change:0,worst_premium_witness:null});
const modeNames=['mixed_away_from_verdict_boundary','mixed_near_verdict_boundary','players_near_verdict_boundary'];
const results=Object.fromEntries(modeNames.map(x=>[x,Object.fromEntries(policies.map(k=>[k,summarize()]))]));
for(const name of modeNames){
  const mixed=name.startsWith('mixed'), near=!name.includes('away_from');
  const seen=new Set();
  let count=0;
  for(let iter=0;iter<390000&&count<6000;iter++){
    const a=[choose(players)],size=1+Math.floor(rnd()*3);
    const b=Array.from({length:size},()=>choose(players));
    if(mixed)b[0]=choose(picks);
    const ids=[...a,...b].map(x=>x.id);
    if(new Set(ids).size!==ids.length)continue;
    const key=a[0].id+':'+b.map(x=>x.id).sort().join('/');
    if(seen.has(key))continue;
    const baseline=calc(a,b,'baseline');
    const boundary=Math.min(Math.abs(baseline.diffPct-.07),Math.abs(baseline.diffPct-.20))<.02;
    if(boundary!==near||baseline.diffPct>.60)continue;
    seen.add(key);count++;
    if(count%101===0){
      const o=calc(b,a,'baseline');
      assert(Math.abs(o.adjustedA-baseline.adjustedB)<1e-8&&Math.abs(o.adjustedB-baseline.adjustedA)<1e-8);
    }
    if(mixed)assert.equal(baseline.reason,'player_only_scope');
    for(const k of policies){
      const trial=calc(a,b,k),r=results[name][k];
      const touched=[...a,...b].some(x=>x.baseline!==x[k]);
      r.n++;r.touched+=Number(touched);
      r.changed+=Number(trial.label!==baseline.label);
      assert(touched||trial.label===baseline.label);
      r.wrong_way_flip+=Number(Boolean(trial.side&&baseline.side&&trial.side!==baseline.side));
      r.fair_enters+=Number(baseline.label!=='fair'&&trial.label==='fair');
      r.fair_leaves+=Number(baseline.label==='fair'&&trial.label!=='fair');
      r.package_toggles+=Number(trial.package!==baseline.package);
      const raw=Math.abs((trial.rawA-trial.rawB)-(baseline.rawA-baseline.rawB));
      r.max_raw_gap_change=Math.max(r.max_raw_gap_change,raw);
      const delta=Math.abs(trial.signedPremium-baseline.signedPremium);
      if(mixed) assert(trial.reason==='player_only_scope'&&delta===0);
      if(delta>r.max_premium_change){
        r.max_premium_change=delta;
        r.worst_premium_witness={
          a:a.map(x=>({id:x.id,name:x.key,old:x.baseline,scenario:x[k]})),
          b:b.map(x=>({id:x.id,name:x.key,old:x.baseline,scenario:x[k]})),
          baseline:baseline.label, scenario:trial.label,
          premium_before:baseline.signedPremium,premium_after:trial.signedPremium,
          before_reason:baseline.reason,after_reason:trial.reason,raw_margin_movement:raw
        };
      }
    }
  }
  assert.equal(count,6000);
}
console.log(JSON.stringify({scenario:'synthetic_only',n:18000,pick_values:54,seed:478241,results},null,2));
