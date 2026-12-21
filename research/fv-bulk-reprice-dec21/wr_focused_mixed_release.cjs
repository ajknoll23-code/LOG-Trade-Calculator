'use strict';
// Exact finite diagnostic for the 4-asset shadow, not a user share or production quote.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {app}=require('./smooth_package_shadow.cjs');
const [root,fixture,mode='pilot_35']=process.argv.slice(2);
const A=app(root);
const q=JSON.parse(fs.readFileSync(fixture,'utf8'));
const changed=q.filter(r=>r[mode]!==r.baseline), stable=q.filter(r=>r[mode]===r.baseline);
assert.equal(changed.length,4,'focused preview accepted only');
assert(changed.every(r=>r.pos==='WR')&&q.every(r=>Number.isSafeInteger(r.baseline)&&r.baseline>0));
assert.equal(new Set(q.map(r=>r.id)).size,q.length);
const R={synthetic_only:true,mode,wire_rows:q.length,n_1for1_with_two_changes:0,n_1for2_with_two_or_more_changes:0,
 offers_with_same_endpoint_label:0,offers_with_same_endpoint_and_changed_middle:0,same_endpoints_and_opposite_middle:0,
 offers_where_endpoints_same_package_but_middle_switches:0,mid_masks_checked:0,first_witness:null,first_opposite:null};
const ret=x=>({id:x.id,player:x.key,old:x.baseline,next:x[mode]});
const mk=(r,value)=>({type:'player',id:r.id,key:r.key,name:r.key,pos:r.pos,value});
function score(a,b,accept){
 const p=(r)=>mk(r,accept.has(r.id)?r[mode]:r.baseline);
 return A.engine(a.map(p),b.map(p));
}
function run(a,b){
 const ids=[...a,...b].filter(r=>r[mode]!==r.baseline).map(r=>r.id);
 assert(ids.length>=2);
 const before=score(a,b,new Set());
 const after=score(a,b,new Set(ids));
 if(b.length===1)R.n_1for1_with_two_changes++;
 else R.n_1for2_with_two_or_more_changes++;
 const same=before.production.label===after.production.label;
 const status=x=>x.p.status==='applied';
 if(same)R.offers_with_same_endpoint_label++;
 let diff=false,opposite=false,gate=false;
 for(let mask=1;mask<2**ids.length-1;mask++){
  R.mid_masks_checked++;
  const accepts=new Set(ids.filter((_,n)=>mask>>n&1));
  const between=score(a,b,accepts);
  if(same&&between.production.label!==after.production.label){
   diff=true;
   const report={a:a.map(ret),b:b.map(ret),switched:[...accepts],before:before.production.label,
     mixed:between.production.label,after:after.production.label,package:[status(before),status(between),status(after)]};
   if(!R.first_witness)R.first_witness=report;
   if(before.production.side&&between.production.side&&before.production.side!==between.production.side){
    opposite=true;if(!R.first_opposite)R.first_opposite=report;
   }
  }
  if(status(before)===status(after)&&status(before)!==status(between))gate=true;
 }
 R.offers_with_same_endpoint_and_changed_middle+=Number(diff);
 R.same_endpoints_and_opposite_middle+=Number(opposite);
 R.offers_where_endpoints_same_package_but_middle_switches+=Number(gate);
}
for(let i=0;i<changed.length;i++)for(let j=i+1;j<changed.length;j++){
 run([changed[i]],[changed[j]]);
 for(const other of stable){
  const x=[changed[i],changed[j],other];
  for(let k=0;k<3;k++)run([x[k]],x.filter((_,l)=>k!==l));
 }
 for(let k=j+1;k<changed.length;k++){
  const x=[changed[i],changed[j],changed[k]];
  for(let n=0;n<3;n++)run([x[n]],x.filter((_,l)=>n!==l));
 }
}
console.log(JSON.stringify(R,null,2));
