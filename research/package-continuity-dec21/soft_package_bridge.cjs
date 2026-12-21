'use strict';
// Strictly increasing, continuous near-parity floor for an experimental package score.
const assert=require('node:assert/strict');
const P=2.9897594788655337;
const pure=xs=>Math.pow(xs.reduce((s,x)=>s+x**P,0),1/P);
const raw=xs=>xs.reduce((s,x)=>s+x,0);
function softMin(u,v,k){
 if(u<=0||v<=0)return 0;
 const low=Math.min(u,v),hi=Math.max(u,v);
 return low/Math.pow(1+Math.pow(low/hi,k),1/k);
}
function score(target,pack,{f=.90,c=.95,k=16}={}){
 return Math.max(pure(pack),softMin(f*raw(pack),c*target,k));
}
function minimumExtra(target,pack,h,{f=.90,c=.95,k=16}={}){
 const p0=Math.pow(Math.max(0,h**P-pack.reduce((s,x)=>s+x**P,0)),1/P);
 if(!(h<c*target))return p0;
 const threshold=h/Math.pow(1-(h/(c*target))**k,1/k);
 return Math.min(p0,Math.max(0,threshold/f-raw(pack)));
}
if(require.main===module){
 const fixtures=[{name:'Jeanty',target:7035,pack:[2294,3202,1510]},
  {name:'Gibbs',target:9497,pack:[4259,3663,2161]}];
 const shapes=[{f:.9,c:.95,k:16},{f:.9,c:.95,k:32},{f:.9,c:.97,k:16},{f:.9,c:1,k:16}];
 const records=[];
 let seed=122116;const rand=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
 for(const policy of shapes){
  let maxSideMove=0,maxTargetChange=0,largestChecks=0;
  for(let i=0;i<6000;i++){
   const T=200+Math.round(rand()*9500),v=Array.from({length:2+Math.floor(rand()*3)},()=>100+Math.round(rand()*9000)),
    j=Math.floor(rand()*v.length),w=v.map((x,k)=>x+(k===j?1:0));
   const z=score(T,v,policy),dp=score(T,w,policy)-z,dt=score(T+1,v,policy)-z;
   assert(dp>=-1e-7&&dp<=1+1e-7);
   assert(dt>=-1e-7&&dt<=policy.c+1e-7);
   assert(Math.sign(T-z)===Math.sign(T-pure(v)),'favored side cannot change');
   assert(score(T,[...v,455],policy)>=z-1e-7);
   maxSideMove=Math.max(maxSideMove,dp);maxTargetChange=Math.max(maxTargetChange,dt);
   for(const f of [.93,.931,1]){
    const h=f*T,extra=minimumExtra(T,v,h,policy);
    assert(score(T,[...v,extra],policy)>=h-1e-7);
    if(extra>1e-3)assert(score(T,[...v,extra-.001],policy)<h);
    largestChecks++;
   }
  }
  records.push({policy,checkedBasketChanges:6000,checkedInverse:largestChecks,maxSideMove,maxTargetChange,
   cases:Object.fromEntries(fixtures.map(x=>[x.name,{score:score(x.target,x.pack,policy),raw:raw(x.pack),
     extra93:minimumExtra(x.target,x.pack,.93*x.target,policy),extra931:minimumExtra(x.target,x.pack,.931*x.target,policy),
     extraEqual:minimumExtra(x.target,x.pack,x.target,policy)}]))});
 }
 console.log(JSON.stringify({scope:'Experimental normalized package score; no production or fair-value claims.',records},null,2));
}
module.exports={softMin,score,minimumExtra};
