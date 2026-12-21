'use strict';
// Enumerate the entire distinct exact-ID player-only 1x2 offer universe.
// This is a finite model audit, not an estimate of accepted trade frequencies.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {app}=require('./smooth_package_shadow.cjs');
const [root,board,mode]=process.argv.slice(2);
const c=app(root), q=JSON.parse(fs.readFileSync(board,'utf8'));
assert(q.every(r=>Number.isInteger(r.baseline)&&Number.isInteger(r[mode])&&r.baseline>0&&r[mode]>0));
const cfg=c.cfg, min=cfg.meaningfulPieceMinTargetShare;
const v3=cfg.size2CompositionEnvelope,v5=cfg.size2V5CompositionOverlay;
const eps=1e-12;
function premium(t,a,b,m){
  if(a>=t||b>=t||a<t*min||b<t*min)return 0;
  const fraction=Math.max(a,b)/(a+b),tail=Math.min(a,b)/(a+b);
  // Magnitude path mirrors production and is independently tested against the
  // full VM app below. Adding costs is not the same as a full runtime replay.
  if(fraction>=v3.largestMin-eps&&fraction<=v3.largestMax+eps&&tail>=v3.smallestMin-eps&&tail<=v3.smallestMax+eps)return t*m-t;
  if(!(fraction>v5.largestShareMinExclusive+eps)||fraction>v5.largestShareMaxInclusive+eps)return 0;
  let f=1;
  if(fraction<=.55){
    f=1+(fraction-v5.largestShareMinExclusive)/(.55-v5.largestShareMinExclusive)*(v5.factor55-1);
  }else{
    f=v5.factor55+(fraction-.55)/(.60-.55)*(v5.factor60-v5.factor55);
  }
  return t*(m*Math.max(1,f))-t;
}
function label(l,r){
  const diff=Math.abs(l-r)/Math.max(l,r);
  if(diff<.07)return 'fair';
  if(diff<.20)return l>r?'slight_a':'slight_b';
  return l>r?'strong_a':'strong_b';
}
const mk=(r,k)=>({type:'player',id:r.id,key:r.key,playerKey:r.key,name:r.key,pos:r.pos,value:r[k]});
let seed=388054;
const rand=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/2**32;};
let audited=0;
for(let i=0;i<50000;i++){
 const [t,a,b]=[0,1,2].map(()=>q[Math.floor(rand()*q.length)]);
 if(new Set([t.id,a.id,b.id]).size!==3)continue;
 for(const mode_ of ['baseline',mode]){
   const v=c.engine([mk(t,mode_)],[mk(a,mode_),mk(b,mode_)]);
   const m=c.size2(t[mode_]);
   const test=premium(t[mode_],a[mode_],b[mode_],m);
   const ref=v.p.packageAdjustment?.adjustment??0;
   assert(Math.abs(ref-test)<1e-8);
   assert.equal(label(t[mode_]+test,a[mode_]+b[mode_]),v.production.label);
   audited++;
 }
}
const get=r=>r.baseline;
const plan=r=>r[mode];
const qq=q.length;
const x=q.map(get), y=q.map(plan);
const counts={universe_size:qq, eligible_fixture_check_count:audited,total_distinct_offers:0,touched:0,
  production_verdict_changed:0, package_applicability_changed:0,
  opposite_favored_side:0, raw_gap_within_25_percent_offers:0, within_25_percent_and_verdict_changed:0,
  packages_premium_shift_at_least_2000:0, most_premium_shift:0, worst_example:null};
for(let t=0;t<qq;t++){
 const a=x[t],aa=y[t],m=c.size2(a), mm=c.size2(aa);
 for(let j=0;j<qq;j++){
  if(t===j)continue;
  const b=x[j],bb=y[j];
  for(let k=j+1;k<qq;k++){
   if(t===k)continue;
   counts.total_distinct_offers++;
   const d=x[k],dd=y[k],p=b+d,pp=bb+dd;
   const rawnear=Math.abs(a-p)/Math.max(a,p)<=.25;
   counts.raw_gap_within_25_percent_offers+=Number(rawnear);
   if(a===aa&&b===bb&&d===dd)continue;
   counts.touched++;
   const z=premium(a,b,d,m), zz=premium(aa,bb,dd,mm);
   const f=label(a+z,p), f2=label(aa+zz,pp);
   counts.production_verdict_changed+=Number(f!==f2);
   counts.within_25_percent_and_verdict_changed+=Number(rawnear&&f!==f2);
   counts.package_applicability_changed+=Number((z>0)!==(zz>0));
   counts.opposite_favored_side+=Number(f!=='fair'&&f2!=='fair'&&f.at(-1)!==f2.at(-1));
   const change=Math.abs(z-zz);
   counts.packages_premium_shift_at_least_2000+=Number(change>=2000);
   if(change>counts.most_premium_shift){
     counts.most_premium_shift=change;
     counts.worst_example={target:q[t].key,pieces:[q[j].key,q[k].key],
       live_raw:[a,p],scenario_raw:[aa,pp],old_bonus:z,new_bonus:zz,before:f,after:f2,
       raw_margin_movement:Math.abs((a-p)-(aa-pp))};
   }
  }
 }
}
assert.equal(counts.total_distinct_offers,qq*(qq-1)*(qq-2)/2);
console.log(JSON.stringify({scope:'all unique exact-ID player-only 1x2 proposals, nonrepresentative of accepted trades',mode,...counts},null,2));
