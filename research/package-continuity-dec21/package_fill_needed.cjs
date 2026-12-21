'use strict';
// Invert a research package score to explain dollar-band vs parity differences.
const a=require('node:assert/strict');
const q=2.9897594788655337;
const T0=[{name:'Jeanty/Bryant/Pitre/Fields',T:7035,items:[2294,3202,1510]},
 {name:'Gibbs/Young/Jefferson/Freiermuth',T:9497,items:[4259,3663,2161]}];
const modes=[['raw',1,null],['exact_V6',0,0],['bridge_90_93',.9,.93],['bridge_90_95',.9,.95],['bridge_90_100',.9,1]];
const sum=xs=>xs.reduce((s,v)=>s+v,0);
const norm=xs=>sum(xs.map(x=>x**q))**(1/q);
const evaluate=(T,xs,[name,f,c])=>name==='raw'?sum(xs):Math.max(norm(xs),Math.min(f*sum(xs),c*T));
function solve(T,xs,fraction,[name,f,c]){
 const h=fraction*T;
 if(name==='raw')return Math.max(0,h-sum(xs));
 const exact=Math.max(0,h**q-sum(xs.map(v=>v**q)))**(1/q);
 const floor=f>0&&h<=c*T?Math.max(0,h/f-sum(xs)):Infinity;
 return Math.min(exact,floor);
}
const frac=[.93,.931,1];
let s=8916;
const rng=()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296;};
const nChecks=[...Array(1000)].flatMap(()=>{
 const T=300+Math.floor(rng()*9500);
 return frac.flatMap(h=>modes.map(m=>{
  const xs=[...Array(2+Math.floor(rng()*3))].map(()=>200+Math.round(rng()*T));
  const x=solve(T,xs,h,m),cap=T*h;
  a(x>=0);
  a(evaluate(T,[...xs,x],m)>=cap-1e-7);
  if(x>1e-4)a(evaluate(T,[...xs,x-.0001],m)<cap);
  return x;
 }));
}).length;
const rows=Object.fromEntries(T0.map(({name,T,items})=>[name,{target:T,raw:sum(items),models:Object.fromEntries(modes.map(m=>[m[0],{
 effective:evaluate(T,items,m), to_93pct:solve(T,items,.93,m), to_93_1pct:solve(T,items,.931,m),to_parity:solve(T,items,1,m)
}]))}]));
console.log(JSON.stringify({scope:'No suggested real player or offer. Hypothetical extra FV in a monotone score; mathematical sensitivity only.',nChecks,rows},null,2));
