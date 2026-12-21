'use strict';
// Compute two monotone score shapes only within the admitted V5 interval.
// No new support outside that range; no code imported by the live calculator.
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),a=require('node:assert/strict');
const [root,out]=process.argv.slice(2);
const code=[...fs.readFileSync(path.join(root,'index.html'),'utf8').matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
const end=code.indexOf("\ndocument.getElementById('resetBtn')");a(end>0);
const h=vm.runInNewContext(code.slice(0,end)+`({
 config: PACKAGE_ADJUSTMENT_PRODUCTION_V1,
 factor:packageAdjustmentSize2CompositionFactor,
 target:packageAdjustmentSize2Multiplier
})`,{URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
const f=h.config.size2V5CompositionOverlay,p0=f.largestShareMinExclusive,p1=.55,p2=f.largestShareMaxInclusive;
const d1=p1-p0,d2=p2-p1;
function anchors(t,strict) {
 const g0=1/h.target(t);
 const decrease=Math.min(g0/(1-p0),strict?(1-g0)/p0:Infinity);
 const increase=Math.min(g0/p2,strict?(1-g0)/(1-p2):Infinity);
 const dip=Math.min(d1*decrease,d2*increase);
 return {g0,g1:g0-dip,factor55:g0/(g0-dip),marginalScope:'two package pieces, fixed target within original V5 profile interval'};
}
function score(x,y,t,mode){
 const total=x+y,p=Math.max(x,y)/total;
 if(p<p0-1e-12||p>p2+1e-12||Math.max(x,y)>=t||Math.min(x,y)<.06*t)return null;
 if(mode==='legacy'){const m=h.factor(p,1-p);return m.supported?total/(m.factor*h.target(t)):null;}
 const {g0,g1}=anchors(t,mode==='bounded_marginals');
 const weight=p<=p1?(p-p0)/d1:(p2-p)/d2;
 return total*(g0+(g1-g0)*weight);
}
const targets=[1000,2500,4269.25,5049.5,5558.25,6078.7,7035,10000];
const choices=['legacy','monotone','bounded_marginals'];
const receipt={scope:'tested fixed target, V5 inner 52.303 to60%; not a full replacement or an expansion into untested trades',p0,p1,p2,existing_factor55:f.factor55,
 exact_endpoint_monotonic_factor55_ceiling:(1-p0)/(1-p1),
 no_full_preservation_possible:f.factor55>(1-p0)/(1-p1),
 examples:{},targets:[],catalog:{}};
for(const t of targets)receipt.targets.push({target_fv:t,current_factor55:f.factor55,
 monotone:anchors(t,false),one_point_bounded:anchors(t,true)});
const Y=3200, T=7035;
for(const mode of choices){
 let previous={},bad=0,max=0,witness=null,checked=0;
 for(let x=3200;x<=6000;x++){
  const old=score(x,Y,T,mode),forward=score(x+1,Y,T,mode),other=score(x,Y+1,T,mode);
  if(old===null||forward===null||other===null)continue;
  checked++;
  const ds=[forward-old,other-old];
  bad+=ds.filter(v=>v< -1e-8).length;
  max=Math.max(max,...ds.map(Math.abs));
  if(!witness&&Math.min(...ds)<-1e-8)witness={large:x,small:Y,score:old,score_plus_one_large:forward,score_plus_one_small:other};
  if(mode==='bounded_marginals')a(ds.every(d=>d>=-1e-8&&d<=1.00000001));
  if(mode==='monotone')a(ds.every(d=>d>=-1e-8));
 }
 receipt.examples[mode]={fixed_target:T,smaller_asset:Y,known_forward_or_cross_axis_probes:2*checked,wrong_direction:bad,max_absolute_step:max,witness};
}
let seed=452178;
const rand=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
const count={monotone:0,bounded_marginals:0};
for(let i=0;i<50000;i++){
 const t=1500+Math.floor(rand()*9501),total=t*(.55+rand()*.9),p=p0+.00003+rand()*(p2-p0-.00006);
 const x=Math.round(total*p),y=Math.round(total)-x;
 for(const k of ['monotone','bounded_marginals']){
  const base=score(x,y,t,k), ds=[score(x+1,y,t,k),score(x,y+1,t,k)];
  if(base===null||ds.some(v=>v===null))continue;
  for(const v of ds){a(v-base>=-1e-8);if(k==='bounded_marginals')a(v-base<=1.00000001);count[k]++;}
 }
}
receipt.randomized_valid_finite_steps=count;
const cat=JSON.parse(fs.readFileSync(path.join(root,'research/package-adjustment-v5/package_vote_challenges_v5.json')));
const grouped={};
for(const c of cat.challenges){
 const values=c.package.map(x=>x.fv);
 if(values.length!==2)continue;
 const sums=Object.fromEntries(choices.map(k=>[k,score(...values,c.target_fv,k)]));
 if(sums.legacy===null)continue;
 const key=String(c.component_profile?.label??c.composition_band??'admitted');
 const o=grouped[key]??={matched:0,changed_model_preference:{monotone:0,bounded_marginals:0}};
 o.matched++;
 for(const k of ['monotone','bounded_marginals'])o.changed_model_preference[k]+=+(Math.sign(sums[k]-c.target_fv)!==Math.sign(sums.legacy-c.target_fv));
}
receipt.catalog=grouped;
a(receipt.examples.legacy.wrong_direction>0);
fs.writeFileSync(out,JSON.stringify(receipt,null,2)+'\n');
