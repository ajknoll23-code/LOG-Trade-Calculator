'use strict';
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict'),{bounds}=require('./dominance.cjs');
const [root,quote,out]=process.argv.slice(2);
const {assetTotals}=require('./challengers.cjs');
const q=JSON.parse(fs.readFileSync(quote)).verified_player_quotes.map(x=>({...x,type:'player',value:x.fv}));
const known=new Map(q.map(x=>[x.key,x]));
const J=known.get('ashton jeanty'), E=known.get('austin ekeler');
function f(v){return ['coby bryant','jalen pitre','malachi fields'].map(k=>({...known.get(k),...(k==='malachi fields'?{value:v}:{})}));}
const focal={};for(const v of [1004,1355,1510]){
 const B=f(v);
 focal[v]={raw_face:bounds([J],B,1),all_ordered:bounds([J],B,0),mild:bounds([J],B,.8)};
}
a.equal(focal[1510].all_ordered.result,'A');
a.equal(focal[1510].all_ordered.min,29);
a.equal(focal[1510].all_ordered.max,3833);
a.deepEqual(focal[1510].mild.possibleVerdicts,['fair','slight_A']);
focal.with_455_extra={all_ordered:bounds([J],[...f(1510),E],0),mild:bounds([J],[...f(1510),E],.8)};
a.equal(focal.with_455_extra.all_ordered.result,'weight_sensitive');
const modes=['raw','rank90','geometric50'];
const accum={},strength={pairs:0,random_rank_tests:0,pure_norm_contradictions_inside_certificate:0,mild_rank_contradictions:0,mirror_mismatch:0};
let seed=4599178; const rand=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
const draw=xs=>xs[Math.floor(rand()*xs.length)];
const eligible=q.filter(x=>x.pos!=='K'),liquid=[1300,2100,3300,4900].map((value,i)=>({id:'p'+i,type:'pick',value,pos:''}));
for(const [x,y,mixed] of [[1,2,false],[1,3,false],[2,2,false],[2,3,false],[3,3,false],[3,4,false],[1,3,true],[2,3,true]]){
 const used=new Set(), r={n:0,robust_direction:0,sensitive:0,mild_robust_direction:0,within_raw_seven_pct:0,close_but_robust:0};
 for(let i=0;r.n<7500&&i<300000;i++){
  const A=Array.from({length:x},()=>draw(eligible)),B=Array.from({length:y},()=>draw(eligible));
  if(mixed)B[y-1]=draw(liquid);
  const ids=[...A,...B].map(v=>v.id);
  if(new Set(ids).size!==ids.length)continue;
  const k=[A.map(q=>q.id).sort().join(','),B.map(q=>q.id).sort().join(',')].join('/');
  if(used.has(k))continue;
  const x0=A.reduce((n,v)=>n+v.value,0),y0=B.reduce((n,v)=>n+v.value,0);
  if(Math.abs(x0-y0)>.20*Math.max(x0,y0))continue;
  used.add(k);r.n++;strength.pairs++;
  const z=bounds(A,B),m=bounds(A,B,.8),other=bounds(B,A);
  a.equal(z.min,-other.max||0);a.equal(z.max,-other.min||0);
  r.robust_direction+=+(z.result==='A'||z.result==='B');r.sensitive+=+(z.result==='weight_sensitive');
  r.mild_robust_direction+=+(m.result==='A'||m.result==='B');
  const close=Math.abs(z.raw_gap)/Math.max(x0,y0)<.07;r.within_raw_seven_pct+=+close;
  r.close_but_robust+=+(close&&(z.result==='A'||z.result==='B'));
  const rank=assetTotals(A,B,'rank90'),rr=rank[0]-rank[1];
  if(rr<m.min-1e-8||rr>m.max+1e-8)strength.mild_rank_contradictions++;
  const ordinal=[1,...Array.from({length:Math.max(x,y)-1},rand).sort((a,b)=>b-a)];
  const randSum=side=>side.filter(a=>a.type==='player').map(a=>a.value).sort((a,b)=>b-a).reduce((s,v,i)=>s+v*ordinal[i],0)+side.filter(a=>a.type!=='player').reduce((s,v)=>s+v.value,0);
  const off=randSum(A)-randSum(B),radio=randSum(A)/randSum(B);
  a(radio>=z.ratioMin-1e-8&&radio<=z.ratioMax+1e-8);
  a(off>=z.min-1e-7&&off<=z.max+1e-7);strength.random_rank_tests++;
  if(!mixed&&(z.result==='A'||z.result==='B'))for(const mode of ['norm3','valueScaleFirst','valueScaleSecond','valueScaleFifth']){
   const x=assetTotals(A,B,mode), d=x[0]-x[1];
   if((z.result==='A'&&d< -1e-8)||(z.result==='B'&&d>1e-8))strength.pure_norm_contradictions_inside_certificate++;
  }
 }
 a.equal(r.n,7500);accum[x+'v'+y+(mixed?' mixed':' pure')]=r;
}
a.equal(strength.pure_norm_contradictions_inside_certificate,0);a.equal(strength.mild_rank_contradictions,0);
fs.writeFileSync(out,JSON.stringify({purpose:'deterministic bounds under all declared rank weights; no empirical fair value or generalized KTC/Dynasty Dealer claim',focal,controls:strength,diagnostics:accum},null,2)+'\n');
