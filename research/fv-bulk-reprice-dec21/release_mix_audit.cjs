'use strict';
// Offline preview: no market action, layer, publication, app write or price mutation.
// Tests a deployment failure mode: exact old and new boards may agree while a
// saved quote and a refreshed quote from two different stages do not.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {app}=require('./smooth_package_shadow.cjs');
const [root,board,mode]=process.argv.slice(2);
const calc=app(root);
const rows=JSON.parse(fs.readFileSync(board,'utf8'));
const pairs=new Map();
const newY=new Map(rows.map(r=>[r.id,r]));
for(const x of rows){
 if(x.baseline===x[mode])continue;
 const peers=rows.filter(y=>y.pos===x.pos&&y.baseline===x[mode]&&y[mode]===x.baseline);
 assert.equal(peers.length,1);
 assert.notEqual(peers[0].id,x.id);
 pairs.set(x.id,[x.id,peers[0].id].sort().join('+'));
}
const mk=(r,v)=>({type:'player',id:r.id,key:r.key,name:r.key,pos:r.pos,value:r[v]});
const simulated=(sideA,sideB,policy) => calc.engine(
  sideA.map(x=>mk(x,policy(x))),sideB.map(x=>mk(x,policy(x)))
);
let seed=234722;
const rng=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/2**32;};
const draw=()=>rows[Math.floor(rng()*rows.length)];
const seen=new Set(); const report = {
 synthetic_only:true,policy:mode,no_assumption_of_live_mixed_snapshots:true,
 n:0,offers_with_multiple_changed_pairs:0,same_verdict_in_whole_old_and_new:0,
 same_whole_boards_but_mixed_verdict_changes:0,same_whole_boards_but_mixed_favors_opposite:0,
 package_eligibility_hidden_by_whole_board_check:0,exact_mask_checks:0,first_opposite_witness:null
};
const favored=x=>x.production.side;
for(let pieces=1;pieces<=3;pieces++){
 let got=0;
 for(let tries=0;tries<250000&&got<12000;tries++){
  const a=[draw()],b=Array.from({length:pieces},draw);
  const ids=[...a,...b].map(x=>x.id);
  if(new Set(ids).size!==ids.length||a[0].baseline<200||b.some(x=>x.baseline<100))continue;
  const rawB=b.reduce((s,x)=>s+x.baseline,0);
  if(a[0].baseline/Math.max(rawB,1)>1.65||rawB/a[0].baseline>2.6)continue;
  const key=[pieces,a[0].id,b.map(x=>x.id).sort().join(',')].join(':');
  if(seen.has(key))continue;
  seen.add(key);
  const base=simulated(a,b,()=> 'baseline');
  if(base.production.diffPct>.55)continue;
  got++;report.n++;
  const full=simulated(a,b,()=>mode);
  if(full.production.label===base.production.label)report.same_verdict_in_whole_old_and_new++;
  const keys=[...new Set(ids.map(i=>pairs.get(i)).filter(Boolean))];
  if(keys.length<2||keys.length>8)continue;
  report.offers_with_multiple_changed_pairs++;
  let any=false, opp=false, gate=false;
  for(let m=1;m<2**keys.length-1;m++){
    const active=new Set(keys.filter((_,j)=>m>>j&1));
    // Both sides of the same pair always move together, even within a basket.
    const current=simulated(a,b,x=>active.has(pairs.get(x.id))?mode:'baseline');
    report.exact_mask_checks++;
    const newDiff=current.production.label!==base.production.label;
    if(newDiff&&current.production.label!==full.production.label)any=true;
    if(favored(base)&&favored(base)===favored(full)&&favored(current)&&favored(base)!==favored(current)){
      opp=true;
      if(!report.first_opposite_witness) {
       const ret=r=>({id:r.id,player:r.key,old:r.baseline,new:r[mode],in_between:active.has(pairs.get(r.id))?r[mode]:r.baseline});
       report.first_opposite_witness={A:a.map(ret),B:b.map(ret),old:base.production.label,mixed:current.production.label,new:full.production.label};
      }
    }
    if(current.p.status!==base.p.status&&base.p.status===full.p.status)gate=true;
  }
  if(full.production.label===base.production.label&&any)report.same_whole_boards_but_mixed_verdict_changes++;
  if(full.production.label===base.production.label&&opp)report.same_whole_boards_but_mixed_favors_opposite++;
  if(gate)report.package_eligibility_hidden_by_whole_board_check++;
 }
 assert.equal(got,12000);
}
console.log(JSON.stringify(report,null,2));
