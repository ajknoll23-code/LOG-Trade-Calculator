#!/usr/bin/env node
'use strict';
// Run offline: node trade_robustness_certificate.cjs path/to/unchanged/index.html
// No network, no writes, no frozen evaluation inputs, no changes to FV or verdict.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const source=fs.readFileSync(process.argv[2]||'index.html','utf8');
const productionSha='df84a748d62dbac605e8e32b24f44a023a216781';
const productionIndexHash='b2bc566e25280e6796426fb9bce7a825419737edc0ee5c72d1222731f9ff6868';
assert.equal(require('node:crypto').createHash('sha256').update(source).digest('hex'),
  productionIndexHash,'Index does not match pinned production '+productionSha+'; use that revision.');
const segment=(start,end)=>{
  const a=source.indexOf(start),b=source.indexOf(end,a+1);
  assert.ok(a>=0&&b>a,'Missing production anchor '+start);
  return source.slice(a,b);
};
const prod=new Function('const state={A:[],B:[]};'+
  segment('function sideTotal(side){','function renderPackageAdjustment(')+
  segment('function tradeRobustnessVerdictClass(','function tradeRobustnessPickEnvelope(')+
  'return {cfg:PACKAGE_ADJUSTMENT_PRODUCTION_V1,ratio:packageAdjustmentSize2Multiplier,'+
  'evaluate:(assets)=>{state.A=assets.A;state.B=assets.B;const v=tradeVerdictTotals();'+
  'return {side:tradeRobustnessVerdictClass(v).side,totals:[v.A,v.B],applied:!!v.packageAdjustment};}}')();

const cfg=prod.cfg;
const opposite=s=>s==='A'?'B':'A';
const sides=['A','B'];
function runPoint(box,vals){
  return prod.evaluate(Object.fromEntries(sides.map(side=>[side,
    box[side].map(({type,pos},i)=>({type,pos,value:vals[side][i]}))])));
}
function select(box,setting){
  return Object.fromEntries(sides.map(side=>[side,box[side].map(r=>r[setting[side]])]));
}
function sum(rows,endpoint){return rows.reduce((x,r)=>x+r[endpoint],0);}
function cap2(){
  // Ratios are interpolated inside the convex hull of these points.
  const ratio=Math.max(...cfg.size2ReferencePoints.map(p=>p.ratio));
  const overlay=Math.max(1,cfg.size2V5CompositionOverlay.factor55,cfg.size2V5CompositionOverlay.factor60);
  return ratio*overlay;
}
function possibleTarget(box){
  if(!cfg.enabled||Object.values(box).flat().some(r=>r.type!=='player'||!cfg.supportedPlayerPositions.includes(String(r.pos||'').toUpperCase()))) return null;
  if(box.A.length===1&&box.B.length>=2)return 'A';
  if(box.B.length===1&&box.A.length>=2)return 'B';
  return null;
}
function minTargetMultiplier(target, packageRows){
  // Tighten only if every point in the two-piece box is eligible. Otherwise
  // the target could receive no premium, so the guaranteed multiplier is 1.
  if(packageRows.length!==2)return 1;
  const [x,y]=packageRows;
  if(packageRows.some(r=>r.high>=target.low||r.low<target.high*cfg.meaningfulPieceMinTargetShare))return 1;
  const s0=x.low/(x.low+y.high), s1=x.high/(x.high+y.low);
  const lo=s0<=.5&&s1>=.5?.5:Math.min(Math.max(s0,1-s0),Math.max(s1,1-s1));
  const hi=Math.max(s1,1-s0);
  const v3=cfg.size2CompositionEnvelope,v5=cfg.size2V5CompositionOverlay;
  const eps=1e-10; // Stay away from boundaries; never assert support on a borderline.
  const inV3=lo>=Math.max(v3.largestMin,1-v3.smallestMax)+eps&&
    hi<=Math.min(v3.largestMax,1-v3.smallestMin)-eps;
  const inV5=lo>v5.largestShareMinExclusive+eps&&hi<v5.largestShareMaxInclusive-eps;
  if(!inV3&&!inV5)return 1;
  // The V5 composition factor is clamped to >=1; use the lower endpoint over
  // all active portions of the exact target-ratio curve, not a refit.
  const internal=cfg.size2ReferencePoints.filter(p=>target.low<=p.targetFv&&p.targetFv<=target.high).map(p=>p.ratio);
  return Math.min(prod.ratio(target.low),prod.ratio(target.high),...internal);
}
function certifiedBounds(box,winner){
  let lower=sum(box[winner],'low'), upper=sum(box[opposite(winner)],'high');
  const target=possibleTarget(box);
  if(target===winner){
    lower*=minTargetMultiplier(box[target][0],box[opposite(target)]);
  }else if(target){
    // Hölder for positive q>1: sum(v)/norm_q(v) <= 3^(1-1/q).
    // Fixed V4 multiplier and the attainable V3/V5 cap both fit this bound.
    const cap3=Math.max(cap2(),cfg.size3Multiplier,Math.pow(3,1-1/cfg.size3V6Q));
    upper*=box[winner].length===2?cap2():cap3;
  }
  const slack=lower*.93-upper;
  return {lower,upper,slack,certified:slack>1e-9*Math.max(lower,upper,1)};
}
function* points(box,fractions){
  const rows=[...box.A,...box.B];
  const vals=Array(rows.length);
  function* rec(i){
    if(i===rows.length){yield {A:vals.slice(0,box.A.length),B:vals.slice(box.A.length)};return;}
    const row=rows[i];
    for(const f of fractions){vals[i]=row.low+(row.high-row.low)*f;yield* rec(i+1);}
  }
  yield* rec(0);
}
function assess(box){
  assert.ok(sides.every(side=>Array.isArray(box[side])&&box[side].length>0&&box[side].every(r=>
    [r.low,r.center,r.high].every(v=>Number.isFinite(v)&&v>0)&&r.low<=r.center&&r.center<=r.high)),
    'Expected ordered, finite, positive input ranges on both sides');
  const center=runPoint(box,select(box,{A:'center',B:'center'}));
  if(!center.side)return {status:'not_directional',center};
  const winner=center.side,other=opposite(winner);
  const adverseInputs=select(box,{[winner]:'low',[other]:'high'});
  const adverse=runPoint(box,adverseInputs);
  const oldRobust=adverse.side===winner;
  // Corners only find weaknesses; they never serve as a robustness proof.
  for(const point of points(box,[0,1])){
    const result=runPoint(box,point);
    if(result.side!==winner)return {status:'witnessed_fragile',center,adverse,oldRobust,witness:{point,result}};
  }
  const proof=certifiedBounds(box,winner);
  return {status:proof.certified?'certified':'unproven',center,adverse,oldRobust,proof};
}
const fixed=(value,p=.10,type='player',pos='WR')=>({
  low:Math.round(value*(1-p)),center:value,high:Math.round(value*(1+p)),type,pos
});
const counterexample={A:[fixed(5000)],B:[fixed(2700),fixed(2200)]};
const c=assess(counterexample);
assert.equal(c.oldRobust,true);
assert.equal(c.witness.result.side,'B');
assert.deepEqual(c.witness.point,{A:[4500],B:[2430,2420]});
const definite=assess({A:[fixed(6000)],B:[fixed(3900)]});
assert.equal(definite.status,'certified');
const narrowPremium=assess({A:[fixed(5000,.002)],B:[fixed(3200,.002),fixed(3100,.002)]});
assert.equal(narrowPremium.status,'certified'); // Does not simply drop all premium.
const picks=assess({A:[fixed(6132,.04,'pick')],B:[fixed(3817,.08,'pick')]});
assert.equal(picks.status,'certified'); // Player-only adjustment cannot activate.

let seed=70133223;
function draw(){seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/2**32;}
const counts={total:0,oldRobust:0,certified:0,witnessed_fragile:0,unproven:0,not_directional:0,
  oldFalseByCorner:0,oldFalseByOppositeCorner:0,oldFalseByInteriorOrCorner:0,
  certifiedFailuresFound:0,gridPointsChecked:0};
let notProvenInteriorExample=null;
for(let n=0;n<1600;n++){
  const kind=n%4,pool=[],size=kind===0?1:kind===3?3:2;
  const target=Math.floor(3300+draw()*4300);
  const box={A:[fixed(target,.01+draw()*.16,kind===0&&n%5===0?'pick':'player')],B:pool};
  for(let j=0;j<size;j++){
    const v=Math.floor(target*(.30+draw()*.68));
    pool.push(fixed(v,.01+draw()*.16,kind===0&&n%7===0?'pick':'player'));
  }
  const input=n%2===0?box:{A:box.B,B:box.A};
  const pred=assess(input);counts.total++;counts[pred.status]++;
  if(pred.oldRobust)counts.oldRobust++;
  if(pred.oldRobust&&pred.witness){
    counts.oldFalseByCorner++;
    if(pred.witness.result.side)counts.oldFalseByOppositeCorner++;
  }
  if(!pred.center.side)continue;
  let contradicted=false;
  for(const point of points(input,[0,.25,.5,.75,1])){
    counts.gridPointsChecked++;
    const result=runPoint(input,point);
    if(result.side!==pred.center.side){
      contradicted=true;
      if(pred.status==='unproven'&&!notProvenInteriorExample)notProvenInteriorExample={input,point,result};
    }
  }
  if(pred.oldRobust&&contradicted)counts.oldFalseByInteriorOrCorner++;
  if(pred.status==='certified'&&contradicted)counts.certifiedFailuresFound++;
}
assert.equal(counts.certifiedFailuresFound,0);
console.log(JSON.stringify({productionSha,productionIndexHash,counterexample:c,positiveControls:{oneForOne:definite.proof,twoPiecePremium:narrowPremium.proof,
  pickOnly:picks.proof},counts,notProvenInteriorExample},null,2));
