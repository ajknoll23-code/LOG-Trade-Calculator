'use strict';
// A read-only diagnostic for fixed player-only baskets. Produces witnesses,
// NEVER certifies robustness, changes players, or assigns a new premium.
const assert=require('node:assert/strict');
function thresholds(cfg){
 const v3=cfg.size2CompositionEnvelope,v5=cfg.size2V5CompositionOverlay,v4=cfg.size3CompositionEnvelope;
 const t2=new Set([.5,v3.largestMin,v3.largestMax,v3.smallestMin,v3.smallestMax,
      v5.largestShareMinExclusive,v5.largestShareMaxInclusive,.55]);
 const t3=new Set([v4.largestMin,v4.largestMax,v4.middleMin,v4.middleMax,v4.smallestMin,v4.smallestMax]);
 for(const q of cfg.size3V6Profiles)for(const x of q.shares){
  t3.add(x-cfg.size3V6CompositionTolerance);t3.add(x+cfg.size3V6CompositionTolerance);
 }
 const apex=new Set();
 for(const x of cfg.size3V6ApexLevels){apex.add(x-cfg.size3V6ApexTolerance);apex.add(x+cfg.size3V6ApexTolerance);}
 return {t2:[...t2],t3:[...t3],apex:[...apex]};
}
function axisPoints(cfg,x,box){
 // Vector convention: single target on A; B pieces follow. Center is the
 // old quote. Each result varies one price inside its supplied range.
 if(x.length!==3&&x.length!==4)return [];
 const [t,...p]=x, k=cfg.meaningfulPieceMinTargetShare, {t2,t3,apex}=thresholds(cfg), out=[];
 const seen=new Set();
 function add(dim,r){
  if(!Number.isFinite(r)||r<=0)return;
  // The runtime quote engine uses integer FV. Probe adjacent admitted
  // integers, so continuous tolerances cannot invent an untradeable quote.
  const bounds=box[dim];
  for(const v of [Math.floor(r)-1,Math.floor(r),Math.ceil(r),Math.ceil(r)+1]){
   if(!Number.isSafeInteger(v)||v===x[dim]||v<bounds[0]||v>bounds[1]||v<=0)continue;
   const key=dim+':'+v;
   if(seen.has(key))continue;
   seen.add(key);
   const y=x.slice();y[dim]=v;out.push(y);
  }
 }
 for(const q of p){
  add(0,q);add(0,q/k);
  for(const ap of apex)add(0,q/ap);
 }
 for(let j=0;j<p.length;j++){
  const d=j+1, other=p.filter((_,i)=>i!==j);
  add(d,t);add(d,t*k);
  for(const q of other) add(d,q);
  for(const ap of apex)add(d,t*ap);
  // Enumerate possible meaningful-piece groups for a fixed 2/3 basket.
  // An unsupported group contributes probes only, never creates eligibility.
  for(let mask=1;mask<1<<other.length;mask++){
   const group=other.filter((_,i)=>mask&(1<<i));
   const sum=group.reduce((s,v)=>s+v,0);
   for(const share of (group.length===1?t2:t3)){
    if(share<=0||share>=1)continue;
    add(d,sum*share/(1-share));
    for(const q of group)add(d,q/share-sum);
   }
  }
 }
 // Fill non-boundary gaps without changing max probe count.
 for(const [i,[low,high]] of box.entries())for(const q of [.25,.5,.75])add(i,low+q*(high-low));
 return out.sort((a,b)=>{
  const dist=u=>u.reduce((s,v,i)=>s+Math.abs(v-x[i])/Math.max(x[i],1),0);
  return dist(a)-dist(b)||a.join(',').localeCompare(b.join(','));
 });
}
function corners(bound){
 const n=bound.length;
 return Array.from({length:1<<n},(_,j)=>bound.map((ab,i)=>ab[(j>>i)&1]));
}
const sideDiff=(center,q)=>q.label!=='unavailable' && q.side!==center.side;
function diagnose(engine,centers,bounds,limit=96) {
 const center=engine(centers), N=centers.length;
 assert.equal(bounds.length,N);
 for(let i=0;i<N;i++)assert.ok(bounds[i][0]>0&&bounds[i][0]<=centers[i]&&centers[i]<=bounds[i][1]);
 if(!center.side)return {state:'center_not_favored',probes:0};
 let probes=0;
 for(const a of corners(bounds)){
  const r=engine(a);probes++;
  if(sideDiff(center,r))return {state:'corner',probes,point:a,center,r};
 }
 const axis=axisPoints(engine.config,centers,bounds).slice(0,limit);
 for(const a of axis){
  const r=engine(a);probes++;
  if(sideDiff(center,r))return {state:'interior_evidence',probes,point:a,center,r};
 }
 return {state:'unproven',probes,center};
}
module.exports={thresholds,axisPoints,corners,diagnose};
