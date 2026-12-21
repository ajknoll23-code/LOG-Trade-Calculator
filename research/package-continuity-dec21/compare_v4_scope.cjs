'use strict';
// Research-only scope changes limited to the V4 branch. Native assessment elsewhere untouched.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),a=require('node:assert/strict');
const [root,quote,out]=process.argv.slice(2);
const v4=JSON.parse(fs.readFileSync(path.join(root,'research/package-adjustment-v4/package_vote_challenges_v4.json')));
const v6=JSON.parse(fs.readFileSync(path.join(root,'research/package-adjustment-v6/package_vote_challenges_v6_prospective_v1.json')));
const nominal=v4.design.ratio_targets,a0=Math.min(...nominal),b0=Math.max(...nominal), tol=.035;
const lo=a0-tol,hi=b0+tol;
const variants=['legacy','v6_only','v4_hard_window','v4_soft_window','v4_lower_only_soft'];
const skipv4=r=>r.packageAdjustment?.size3Source!=='V4';
function ramp(x){return x<=0?0:x>=1?1:x*x*(3-2*x);}
function weight(v,k){
 if(k==='legacy')return 1;
 if(k==='v6_only')return 0;
 if(k==='v4_hard_window')return +(lo<=v&&v<=hi);
 const w0=ramp((v-(lo-.20))/.20);
 if(k==='v4_lower_only_soft')return w0;
 return w0*ramp(((hi+.20)-v)/.20);
}
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const code=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
const end=code.indexOf("\ndocument.getElementById('resetBtn')");a(end>0);
const h=vm.runInNewContext(code.slice(0,end)+`({
 assess:(A,B)=>packageAdjustmentAssessment({A,B}),
 label:(A,B)=>tradeRobustnessVerdictClass({A,B,packageAdjustment:null}).label
})`,{URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
const mk=(x,value=x.fv)=>({type:'player',id:x.id??x.key,name:x.name??x.key,key:x.key,pos:x.pos,value});
const src=x=>x.packageAdjustment?.size3Source || (x.status==='applied'?x.packageAdjustment.premiumTier:'no_premium:'+x.reason);
const sum=x=>x.reduce((s,p)=>s+p.value,0);
function evalCase(A,B){
 const o=h.assess(A,B), p=o.packageAdjustment, rawA=sum(A),rawB=sum(B);
 const side=p?.targetSide, prem=p?.adjustment??0;
 const v4Ratio=p?p.meaningfulPackageFv/p.targetFv:null;
 let vals={};
 for(const k of variants){
  const bonus=prem*(skipv4(o)?1:weight(v4Ratio,k));
  const aa=rawA+(side==='A'?bonus:0),bb=rawB+(side==='B'?bonus:0);
  vals[k]={A:aa,B:bb,margin:aa-bb,bonus,verdict:h.label(aa,bb)};
 }
 return {source:src(o),raw:[rawA,rawB],meaningful_sum_ratio:v4Ratio,values:vals};
}
const catalog={};
for(const [name,data] of [['V4_original',v4],['V6_prospective',v6]]){
 const counts={},changed=Object.fromEntries(variants.map(x=>[x,0]));
 for(const d of data.challenges){
  const A=[mk(d.target)],B=d.package.map(x=>mk(x));
  const r=evalCase(A,B);counts[r.source]=(counts[r.source]??0)+1;
  for(const [k,v] of Object.entries(r.values))changed[k]+=+(v.A!==r.values.legacy.A||v.B!==r.values.legacy.B);
 }
 catalog[name]={n:data.challenges.length,baseline_branches:counts,adjusted_total_changed:changed};
}
const books=JSON.parse(fs.readFileSync(quote)).verified_player_quotes.map(x=>mk(x));
const names=new Map(books.map(x=>[x.key,x]));
const focalA=[names.get('ashton jeanty')];
const focalB=['coby bryant','jalen pitre','malachi fields'].map(x=>names.get(x));
const evalFields=value=>evalCase(focalA,focalB.map(x=>x.key==='malachi fields'?{...x,value}:x));
const focal=Object.fromEntries([1004,1478,1479,1510,1593,1594].map(x=>[x,evalFields(x)]));
a.equal(focal[1510].source,'V4');a.equal(focal[1478].values.legacy.bonus,0);
a.equal(focal[1510].values.v4_hard_window.bonus,0);
const edgeA=[{...focalA[0]}],edgeStart=[{...focalB[0],value:5297},{...focalB[1],value:4101},focalB[2]];
const edge=x=>evalCase(edgeA,edgeStart.map((p,i)=>i===2?{...p,value:x}:p));
const edgeCases={};
for(let v=2400;v<3001;v++){
 const before=edge(v),after=edge(v+1);
 if(before.source!=='V4'||after.source!=='V4')continue;
 const old=after.values.legacy.margin-before.values.legacy.margin;
 const hard=after.values.v4_hard_window.margin-before.values.v4_hard_window.margin;
 const soft=after.values.v4_soft_window.margin-before.values.v4_soft_window.margin;
 if(!edgeCases.hard_new_cliff&&Math.abs(hard)>100&&Math.abs(old)<=1.1)
  edgeCases.hard_new_cliff={before_value:v,after_value:v+1,old_step:old,hard_step:hard,soft_step:soft,before,after};
 if(!edgeCases.soft_new_wrong_direction&&soft>0.001&&old<0)
  edgeCases.soft_new_wrong_direction={before_value:v,after_value:v+1,old_step:old,hard_step:hard,soft_step:soft,before,after};
}
a(edgeCases.hard_new_cliff);a(edgeCases.soft_new_wrong_direction);

let seed=821582243; const rng=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
const draw=arr=>arr[Math.floor(rng()*arr.length)];
const pool=books.filter(p=>p.pos!=='K');
const totals={};
for(const shape of [2,3])for(const ratio of (shape===2?['.9-1.2','1.2-1.6','1.6-1.95']:['.9-1.2','1.2-1.6','1.6-2.2','2.2-2.6'])){
 const [li,hi0]=ratio.split('-').map(Number);
 const ids=new Set(),c={};
 const stat={cases:0,initial_source_counts:c,by_variant:Object.fromEntries(variants.map(k=>[k,{changed_totals:0,changed_label:0,v6_changed:0,non_v4_changed:0,wrong_direction_one_step:0,max_tiny_margin_jump:0,new_wrong_direction_vs_legacy:0}]))};
 for(let tries=0;tries<1500000&&stat.cases<7000;tries++){
  const A=[draw(pool)], B=Array.from({length:shape},()=>draw(pool));
  if(new Set([...A,...B].map(q=>q.id)).size!==1+shape||B.some(q=>q.value>=A[0].value))continue;
  const rat=sum(B)/A[0].value;
  if(rat<li||rat>=hi0)continue;
  const key=A[0].id+'/'+B.map(q=>q.id).sort().join(',');
  if(ids.has(key))continue;ids.add(key);
  const original=evalCase(A,B),hop=evalCase(A,B.map((p,j)=>j===0?{...p,value:p.value+1}:p));
  const wrong=hop.values.legacy.margin>original.values.legacy.margin+1e-7;
  stat.cases++;c[original.source]=(c[original.source]??0)+1;
  for(const k of variants){
   const v=original.values[k],z=stat.by_variant[k];
   const changed=v.bonus!==original.values.legacy.bonus;
   z.changed_totals+=+changed;z.changed_label+=+(v.verdict!==original.values.legacy.verdict);
   z.v6_changed+=+(changed&&original.source==='V6');z.non_v4_changed+=+(changed&&original.source!=='V4');
   const step=hop.values[k].margin-v.margin;
   z.wrong_direction_one_step+=+(step>1e-7);
   z.max_tiny_margin_jump=Math.max(z.max_tiny_margin_jump,Math.abs(step));
   z.new_wrong_direction_vs_legacy+=+(step>1e-7&&!wrong);
   a(z.v6_changed===0&&z.non_v4_changed===0);
  }
 }
 a(stat.cases>=1000);totals[shape+'/'+ratio]=stat;
}
const result={scope:'V4 fallback only; current V6 and size2 math are untouched. Synthetic coverage not willingness to pay.',
 v4_frozen:{catalog_count:v4.challenges.length,nominal_window:[a0,b0],generator_max_ratio_error:tol,screen_window:[lo,hi],
 actual_window:[Math.min(...v4.challenges.map(r=>r.raw_package_to_target_ratio)),Math.max(...v4.challenges.map(r=>r.raw_package_to_target_ratio))]},
 catalog,focal,edgeCases,seeded:totals};
fs.writeFileSync(out,JSON.stringify(result,null,2)+'\n');
