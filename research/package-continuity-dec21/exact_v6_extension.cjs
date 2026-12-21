'use strict';
// Re-express the approved V6 formula without applying its unvalidated gate elsewhere in prod.
const a=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const [root,quote0,quote1]=process.argv.slice(2);
const read=f=>JSON.parse(fs.readFileSync(f,'utf8'));
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const app=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(s=>s[1]).find(x=>x.includes('const PLAYER_DB = {'));
const end=app.indexOf("\ndocument.getElementById('resetBtn')");a(end>0);
const h=vm.runInNewContext(app.slice(0,end)+`({
 q:PACKAGE_ADJUSTMENT_PRODUCTION_V1.size3V6Q,
 prob:(A,B)=>packageAdjustmentAssessment({A,B}).packageAdjustment,
 label:(A,B)=>tradeRobustnessVerdictClass({A,B})
})`,{URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
const exact=xs=>xs.length===1?xs[0]:Math.pow(xs.reduce((s,v)=>s+v**h.q,0),1/h.q);
const bridges=[[.85,.90],[.90,.93],[.90,.95]];
const bridge=(T,S,G,f,c)=>Math.max(G,Math.min(f*S,c*T));
const archivedBridge=Object.fromEntries(bridges.map(k=>[k.join('/'),{changedDirections:0,changedBands:0,fair:0,slight:0,strong:0}]));
const runtimeBridge=Object.fromEntries(bridges.map(k=>[k.join('/'),{fair:0,slight:0,strong:0,wrongWay:0,maxPerOneFv:0}]));
function tag(r){return r.includes('_')?r.split('_')[0]:r;}
const valid=new Set(['QB','RB','WR','TE','DL','LB','DB']);
const id=x=>String(x.id??x.key);
const asset=x=>({key:x.key,name:x.name??x.key,type:'player',id:id(x),pos:x.pos,value:x.fv});
const deepFixture=read(path.join(root,'research/package-adjustment-v6/package_vote_challenges_v6_prospective_v1.json'));
const cold={appliedV6:0,notAppliedV6:0,labelsDifferAtNorm:0,oldWorstPercentageDiff:0,maxPreservedBonusDifference:0};
let extreme=[];
for(const c of deepFixture.challenges){
 const A=[asset(c.target)],B=c.package.map(asset);
 const p=h.prob(A,B);
 if(p?.size3Source!=='V6'){cold.notAppliedV6++;continue}
 cold.appliedV6++;
 const adjustedT=A[0].value+p.adjustment, rawB=B.reduce((s,x)=>s+x.value,0), ag=exact(B.map(x=>x.value));
 const v1=h.label(adjustedT,rawB),v2=h.label(A[0].value,ag);
 const er=Math.abs(v1.diffPct-v2.diffPct);
 cold.labelsDifferAtNorm+=+(v1.label!==v2.label);
 for(const [f,c] of bridges){
  const record=archivedBridge[[f,c].join('/')];
  const b=bridge(A[0].value,rawB,ag,f,c);
  const r=h.label(A[0].value,b);
  record.changedDirections+=+(Math.sign(A[0].value-ag)!==Math.sign(A[0].value-b));
  record.changedBands+=+(r.label!==v2.label);
  record[tag(r.label)]++;
 }
 cold.oldWorstPercentageDiff=Math.max(cold.oldWorstPercentageDiff,er);
 cold.maxPreservedBonusDifference=Math.max(cold.maxPreservedBonusDifference,Math.abs(p.v6PackageScore-ag));
}
a.equal(cold.notAppliedV6,0);
a.equal(cold.labelsDifferAtNorm,0);
a(cold.oldWorstPercentageDiff<1e-11);
const p0=new Map(read(quote0).verified_player_quotes.filter(x=>valid.has(x.pos)).map(x=>[x.id,x]));
const p1=new Map(read(quote1).verified_player_quotes.filter(x=>valid.has(x.pos)).map(x=>[x.id,x]));
const tuples=new Set(), changes=new Set([...p0.keys()].filter(k=>p0.get(k).fv!==p1.get(k)?.fv));
const own=read(path.join(root,'data/league_rosters.json')).rosters.map(r=>[...r.starters,...r.bench].map(x=>String(x.player_id)).filter(x=>p0.has(x)&&p1.has(x)));
const numbers={nearRawRatio:0,singleMoved:0,multiMoved:0,classicWrongWay:0,V6ExtensionWrongWay:0,
 largestAbsoluteClassicDelta:0,largestAbsoluteExtensionDelta:0,maxPerOneFv:0,
 afterFairClassic:0,afterFairExtension:0,afterFairRaw:0};
const sum=l=>l.reduce((s,x)=>s+x,0);
function comp(l,n,f,i=0,q=[]){if(!n)return f(q);for(;i<=l.length-n;i++)comp(l,n-1,f,i+1,[...q,l[i]]);}
function evalCase(target,packageIds){
 const id=target+'/'+packageIds.slice().sort().join(',');
 if(tuples.has(id))return;tuples.add(id);
 const x=p0.get(target).fv,z=p1.get(target).fv;
 const v=packageIds.map(i=>p0.get(i).fv),w=packageIds.map(i=>p1.get(i).fv);
 const rb=sum(v),cb=sum(w);
 if(![rb/x,cb/z].some(x=>x>=.85&&x<=1.15))return;
 numbers.nearRawRatio++;
 const m=packageIds.filter(i=>changes.has(i)).length+(changes.has(target)?1:0);
 const v0=h.prob([asset(p0.get(target))],packageIds.map(i=>asset(p0.get(i))));
 const v1=h.prob([asset(p1.get(target))],packageIds.map(i=>asset(p1.get(i))));
 const rawDelta=(z-cb)-(x-rb),classicDelta=rawDelta+(v1?.adjustment||0)-(v0?.adjustment||0);
 const g0=exact(v),g1=exact(w),extensionDelta=(z-g1)-(x-g0);
 numbers.afterFairRaw+=+(h.label(z,cb).label==='fair');
 numbers.afterFairClassic+=+(h.label(z+(v1?.adjustment??0),cb).label==='fair');
 numbers.afterFairExtension+=+(h.label(z,g1).label==='fair');
 for(const [f,c] of bridges){
  const b0=bridge(x,rb,g0,f,c),b1=bridge(z,cb,g1,f,c);
  const delta=(z-b1)-(x-b0), record=runtimeBridge[[f,c].join('/')];
  record[tag(h.label(z,b1).label)]++;
  if(m===1){
   record.wrongWay+=+(rawDelta*delta< -1e-7);
   record.maxPerOneFv=Math.max(record.maxPerOneFv,Math.abs(delta/rawDelta));
   a(Math.abs(delta)<=Math.abs(rawDelta)+1e-7);
  }
 }
 if(m===1){
   numbers.singleMoved++;
   numbers.classicWrongWay+=+(rawDelta*classicDelta< -1e-7);
   numbers.V6ExtensionWrongWay+=+(rawDelta*extensionDelta< -1e-7);
   numbers.maxPerOneFv=Math.max(numbers.maxPerOneFv,Math.abs(extensionDelta/rawDelta));
   a(Math.abs(extensionDelta)<=Math.abs(rawDelta)+1e-7);
   numbers.largestAbsoluteClassicDelta=Math.max(numbers.largestAbsoluteClassicDelta,Math.abs(classicDelta));
   numbers.largestAbsoluteExtensionDelta=Math.max(numbers.largestAbsoluteExtensionDelta,Math.abs(extensionDelta));
 }else numbers.multiMoved++;
 if(extreme.length<3||Math.abs(classicDelta)>Math.abs(extreme.at(-1).classicDelta)){
  extreme.push({target:p0.get(target).key,package:packageIds.map(i=>p0.get(i).key),quotes:[x,rb,z,cb],
                adjusted:[x,g0,z,g1],classicDelta,extensionDelta,from:v0?.size3Source??v0?.premiumTier??null,to:v1?.size3Source??v1?.premiumTier??null});
  extreme.sort((a,b)=>Math.abs(b.classicDelta)-Math.abs(a.classicDelta));if(extreme.length>3)extreme.pop();
 }
}
for(let i=0;i<own.length;i++)for(const pid of own[i].filter(id=>changes.has(id))){
 for(let j=0;j<own.length;j++){
  if(i===j)continue;
  for(const n of [2,3]){
   comp(own[j],n,B=>evalCase(pid,B));
   comp(own[i].filter(k=>k!==pid),n-1,extra=>{const B=[pid,...extra];for(const t of own[j])evalCase(t,B);});
  }
 }
}
a.equal(numbers.V6ExtensionWrongWay,0);
for(const key of Object.keys(runtimeBridge)){
 a.equal(runtimeBridge[key].wrongWay,0);
 a.equal(archivedBridge[key].changedDirections,0);
}
const P=[2294,3202,1510];
const result={scope:'Research-only exact V6 kernel extension. Applied V6 comparison preserved. New contexts not validated.',
 q:h.q,frozenCatalog:cold,archivedBridge,runtimeBridge,numbers,extreme,
 illustrative:{Jeanty:[7035,exact(P),exact([...P,455])],Gibbs:[9497,exact([4259,3663,2161])]}};
console.log(JSON.stringify(result,null,2));
