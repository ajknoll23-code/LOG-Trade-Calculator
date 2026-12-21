'use strict';
// Research-only continuous taper. Never imported by the published calculator.
const fs=require('node:fs'), vm=require('node:vm'), path=require('node:path');
const assert=require('node:assert/strict');

const DEFAULT=Object.freeze({composition:0.02,apex:0.03,slot:0.015});

const ramp=n=>n<=0?0:n>=1?1:n*n*(3-2*n);
function rectangle(xs,lo,hi){return Math.min(...xs.flatMap((x,i)=>[x-lo[i],hi[i]-x]));}
function smoothPremium(cfg,size2,target,packageInput,band=DEFAULT) {
  const v=[...packageInput].sort((a,b)=>b-a);
  if(!Number.isFinite(target)||target<=0||v.some(q=>!Number.isFinite(q)||q<=0||q>=target))return 0;
  const share=v.map(x=>x/target);
  const commonMargin=Math.min(...share.flatMap(q=>[1-q,Math.abs(q-cfg.meaningfulPieceMinTargetShare)]));
  const global=ramp(commonMargin/band.slot);
  if(!global)return 0;
  const meaningful=v.filter((q,i)=>share[i]>=cfg.meaningfulPieceMinTargetShare);
  if(![2,3].includes(meaningful.length))return 0;
  const sum=meaningful.reduce((a,b)=>a+b,0);
  const shares=meaningful.map(q=>q/sum);
  if(meaningful.length===2) {
    const [p,q]=shares;
    const e=cfg.size2CompositionEnvelope, edit=cfg.size2V5CompositionOverlay;
    // V3 and V5 meet at the same factor=1. The union is contiguous in
    // the largest-player share; use its two exterior boundaries.
    const min=Math.max(e.largestMin,1-e.smallestMax);
    const max=edit.largestShareMaxInclusive;
    const factor=p<=edit.largestShareMinExclusive?1:p<=.55?
      1+(p-edit.largestShareMinExclusive)/(.55-edit.largestShareMinExclusive)*(edit.factor55-1):
      edit.factor55+(p-.55)/(.60-.55)*(edit.factor60-edit.factor55);
    const mass=ramp(Math.min(p-min,max-p)/band.composition)*global;
    return Math.max(0,(size2(target)*factor-1)*target*mass);
  }
  const e=cfg.size3CompositionEnvelope;
  const d4=rectangle(shares,[e.largestMin,e.middleMin,e.smallestMin],[e.largestMax,e.middleMax,e.smallestMax]);
  const w4=ramp(d4/band.composition);
  const q=cfg.size3V6Q;
  const rawV6=Math.max(0,(sum/Math.pow(meaningful.reduce((a,b)=>a+Math.pow(b,q),0),1/q)-1)*target);
  const rawV4=(cfg.size3Multiplier-1)*target;
  if(v.length!==3)return global*w4*rawV4;
  const dShape=cfg.size3V6CompositionTolerance-
    Math.min(...cfg.size3V6Profiles.map(r=>Math.max(...shares.map((s,i)=>Math.abs(s-r.shares[i])))));
  const dApex=cfg.size3V6ApexTolerance-
    Math.min(...cfg.size3V6ApexLevels.map(level=>Math.abs(shares[0]*sum/target-level)));
  const margin6=Math.min(dShape/band.composition,dApex/band.apex);
  const w6=ramp(margin6);
  // Smooth across V4/V6 overlaps without paying more than the live
  // branch at any point. In the V4-only region, return to the unchanged
  // V4 basis away from the V6 seam.
  const floorV4=Math.min(rawV4,rawV6);
  const boundedV4=floorV4+(rawV4-floorV4)*ramp(-margin6);
  return global*(w6*rawV6+(1-w6)*w4*boundedV4);
}

function app(root){
  const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
  const s=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
  const end=s.indexOf("\ndocument.getElementById('resetBtn')");
  const doc={getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})};
  return vm.runInNewContext(s.slice(0,end)+`({
    cfg:PACKAGE_ADJUSTMENT_PRODUCTION_V1,
    size2:packageAdjustmentSize2Multiplier,
    engine:(A,B)=>{
      state.A=A;state.B=B;
      const p=packageAdjustmentAssessment(), o=tradeVerdictTotals();
      return {p, production:tradeRobustnessVerdictClass(o),rawA:sideTotal('A'),rawB:sideTotal('B')};
    },
    classify:(A,B)=>tradeRobustnessVerdictClass({A,B,packageAdjustment:null})
  })`,{URLSearchParams,window:{location:{search:''}},document:doc,localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
}

const line=()=>({n:0,applied_base:0,production_verdict_flipped_on_reprice:0,
  smooth_verdict_flipped_on_reprice:0,sole_smoothing_changed_base:0,combined_changed_base:0,
  max_production_premium_shift:0,max_smooth_premium_shift:0,
  produced_nonzero_outside_support:0,narrowed_more_than_250_at_baseline:0});
function run(a,b,k,calculator,band) {
  const mk=x=>({id:x.id,type:x.type||'player',name:x.key,key:x.key,pos:x.pos,value:x[k]});
  const x=a.map(mk), y=b.map(mk);
  const p=calculator.engine(x,y);
  const before=p.p.packageAdjustment?.adjustment??0;
  let basis=0,awardSide=null;
  if(p.p.status==='applied') {
    awardSide=p.p.packageAdjustment.targetSide;
    const target=p.p.packageAdjustment.targetFv;
    const terms=(awardSide==='A'?y:x).map(t=>t.value);
    basis=smoothPremium(calculator.cfg,calculator.size2,target,terms,band);
    assert(basis>=0&&basis<=before+1e-8,[basis,before,target,...terms]);
  }
  const smooth=calculator.classify(p.rawA+(awardSide==='A'?basis:0),p.rawB+(awardSide==='B'?basis:0));
  return {before,basis,smooth,original:p.production,reason:p.p.reason};
}
function record(r,l,z){
  r.n++;r.applied_base+=Number(l.before>0);
  r.production_verdict_flipped_on_reprice+=Number(l.original.label!==z.original.label);
  r.smooth_verdict_flipped_on_reprice+=Number(l.smooth.label!==z.smooth.label);
  r.sole_smoothing_changed_base+=Number(l.original.label!==l.smooth.label);
  r.combined_changed_base+=Number(l.original.label!==z.smooth.label);
  r.max_production_premium_shift=Math.max(r.max_production_premium_shift,Math.abs(l.before-z.before));
  r.max_smooth_premium_shift=Math.max(r.max_smooth_premium_shift,Math.abs(l.basis-z.basis));
  r.produced_nonzero_outside_support+=Number((l.basis>0&&l.before<=0)||(z.basis>0&&z.before<=0));
  r.narrowed_more_than_250_at_baseline+=Number(l.before-l.basis>250);
}
function main(root,file,risk) {
  const c=app(root);
  const rows=JSON.parse(fs.readFileSync(file,'utf8'));
  const all=JSON.parse(fs.readFileSync(risk,'utf8'));
  const modes={tight:{composition:.008,apex:.012,slot:.005}, moderate:DEFAULT,
               wide:{composition:.033,apex:.047,slot:.020}};
  const policy='swap_guarded_strict_current';
  let seed=234722;
  const rnd=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/2**32;};
  const draw=()=>rows[Math.floor(rnd()*rows.length)];
  const seen=new Set(), results=Object.fromEntries(Object.keys(modes).map(k=>[k,line()]));
  for(let size=1;size<=3;size++) {
    let n=0;
    for(let iter=0;iter<250000&&n<12000;iter++) {
      const a=[draw()],b=Array.from({length:size},draw);
      if(new Set([...a,...b].map(r=>r.id)).size!==size+1 || a[0].baseline<200 || b.some(x=>x.baseline<100))continue;
      const rawB=b.reduce((s,v)=>s+v.baseline,0);
      if(a[0].baseline/Math.max(rawB,1)>1.65||rawB/a[0].baseline>2.6)continue;
      const id=[size,a[0].id,b.map(r=>r.id).sort().join(',')].join(':');
      if(seen.has(id))continue;
      seen.add(id);
      const f=run(a,b,'baseline',c,DEFAULT);
      if(f.original.diffPct>.55)continue;
      n++;
      for(const [name,band] of Object.entries(modes))record(results[name],run(a,b,'baseline',c,band),run(a,b,policy,c,band));
    }
    assert.equal(n,12000);
  }
  const worst=all.results.players_near_verdict_boundary[policy].worst_premium_witness;
  const lock=new Map(rows.map(r=>[r.id,r]));
  const warm=[];
  for(const [name,band] of Object.entries(modes)){
    const a=worst.a.map(x=>lock.get(x.id)),b=worst.b.map(x=>lock.get(x.id));
    const before=run(a,b,'baseline',c,band),after=run(a,b,policy,c,band);
    warm.push({mode:name, before_original:before.original.label,after_original:after.original.label,
      before_smooth:before.smooth.label,after_smooth:after.smooth.label,
      before_existing_premium:before.before,after_existing_premium:after.before,
      before_smooth_premium:before.basis,after_smooth_premium:after.basis});
  }
  console.log(JSON.stringify({status:'research_only_not_a_production_rule',policy,modes,results,
    large_change_from_actual_package_engine:warm},null,2));
}
if(require.main===module)main(...process.argv.slice(2));
module.exports={app,smoothPremium,ramp};
