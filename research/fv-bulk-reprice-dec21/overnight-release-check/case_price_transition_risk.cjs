'use strict';
// Research-only case-price test; no actual deals or URL rewrites.
const fs=require('fs'),a=require('node:assert/strict'),path=require('path');
const {app}=require('../smooth_package_shadow.cjs');
const [root,file,out]=process.argv.slice(2);
const p=app(root), rows=JSON.parse(fs.readFileSync(file)), locked=new Set(['9228','11752','13337']);
const cases=rows.filter(x=>locked.has(x.id)), others=rows.filter(x=>!locked.has(x.id)&&x.pos!=='K');
a.equal(cases.length,3);a.equal(rows.length,653);
const types=(x,mode)=>({type:'player',id:x.id,pos:x.pos,name:x.key,key:x.key,value:typeof mode==='function'?mode(x):x[mode]});
const calc=(a,b,mode)=>p.engine(a.map(x=>types(x,mode)),b.map(x=>types(x,mode)));
const magnitude=q=>q.p.packageAdjustment?.adjustment??0;
const favored=q=>q.production.side||null;
const opposite=(l,z)=>Boolean(favored(l)&&favored(z)&&favored(l)!==favored(z));
const modes=['case_lower','case_conditional'];
const tally=()=>({offers:0,labels_changed:0,opposite_favored:0,flipped_package_support:0,
 max_premium_shift:0,same_endpoint_label_but_partial_differs:0,same_endpoint_side_but_partial_opposite:0,
 partial_states_scored:0,max_impact_case:null});
const all=Object.fromEntries(modes.map(k=>[k,tally()]));
const isOdd=(xs)=>xs.some(x=>locked.has(x.id));
function inspect(A,B){
 a(isOdd(A)||isOdd(B));
 const original=calc(A,B,'baseline');
 // Study only offers that are not already enormous mismatches. This
 // deliberately oversamples proposed moves and near-relevant comparisons.
 if(original.production.diffPct>.55)return;
 const assets=[...A,...B],ta=assets.filter(x=>locked.has(x.id));
 for(const mode of modes){
  const candidate=calc(A,B,mode),r=all[mode];
  r.offers++;
  r.labels_changed+=+(original.production.label!==candidate.production.label);
  r.opposite_favored+=+opposite(original,candidate);
  r.flipped_package_support+=+(original.p.status!==candidate.p.status);
  const mag=Math.abs(magnitude(original)-magnitude(candidate));
  if(mag>r.max_premium_shift){
   r.max_premium_shift=mag;
   r.max_impact_case={a:A.map(x=>[x.key,x.baseline,x[mode]]),b:B.map(x=>[x.key,x.baseline,x[mode]]),
    raw_old:[original.rawA,original.rawB],raw_new:[candidate.rawA,candidate.rawB],
    adjusted_old:original.production.label,adjusted_new:candidate.production.label,
    premium_old:magnitude(original),premium_new:magnitude(candidate)};
  }
  const changed=ta.filter(x=>x.baseline!==x[mode]).map(x=>x.id);
  if(changed.length<2)continue;
  const sameLabel=original.production.label===candidate.production.label;
  const sameSide=favored(original)&&favored(original)===favored(candidate);
  let mixedLabel=false,mixedSide=false;
  for(let mask=1;mask<(1<<changed.length)-1;mask++){
   const b=calc(A,B,x=>changed.some((id,i)=>id===x.id&&(mask&(1<<i)))?x[mode]:x.baseline);
   r.partial_states_scored++;
   if(sameLabel && b.production.label!==original.production.label)mixedLabel=true;
   if(sameSide && opposite(original,b))mixedSide=true;
  }
  r.same_endpoint_label_but_partial_differs+=+mixedLabel;
  r.same_endpoint_side_but_partial_opposite+=+mixedSide;
 }
}
// Deterministic all-cases pair scope: one case on one side, one or more
// cases on the other, with at most 3 total package pieces.
for(const x of cases) {
 for(const y of cases)if(x.id!==y.id){
  if(x.id<y.id)inspect([x],[y]);
  for(const r of others)inspect([x],[y,r]);
  const other=cases.find(c=>!([x.id,y.id].includes(c.id)));
  if(y.id<other.id)for(const r of others)inspect([x],[y,other,r]);
 }
 for(let i=0;i<others.length;i++){
  // Reproducible slice of same-position pair for price-risk cases. Never
  // estimate frequency; this is a stress catalogue with an exact sample.
  for(let j=i+1;j<others.length;j++){
   if((i*31+j*13)%11!==0)continue;
   inspect([x],[others[i],others[j]]);
  }
 }
}
// Any non-pricing rule such as pick/position scope must still hold in the
// exact engine when new player prices are substituted.
const case0=cases[0];const qb=types(case0,'case_conditional');
a.equal(p.engine([qb],[{type:'pick',id:'P',pos:'',name:'pick',value:2000},
 types(others[0],'baseline')]).p.reason,'player_only_scope');
fs.writeFileSync(out,JSON.stringify({synthetic_only:true,case_ids:[...locked],results:all},null,2)+'\n');
console.log(JSON.stringify(all));
