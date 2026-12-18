'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
function model(file){
const h=fs.readFileSync(file,'utf8'),s=[...h.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
const i=s.indexOf("\ndocument.getElementById('resetBtn')");assert(i>0);
const ctx=vm.createContext({URLSearchParams,window:{location:{search:''}},localStorage:{getItem:()=>null},document:{getElementById:()=>null},console:{warn(){},log(){}}});
vm.runInContext(s.slice(0,i)+`
globalThis.assess=(v,parts)=>{
state.A=[{name:'Target',value:v,type:'player',pos:'LB'}];
state.B=parts.map(value=>({name:'Fixture',value,type:'player',pos:'LB'}));
const p=packageAdjustmentAssessment(),t=tradeVerdictTotals();
return {status:p.status,reason:p.reason,total:t.A,other:t.B};
};
globalThis.cert=(t,a,b)=>tradeRobustnessGuaranteedTwoPieceMultiplier({low:t,high:t},[a,b].map(x=>({low:x,high:x})));
`,ctx);
return ctx;
}
const old=model(process.argv[2]||'index.base.html'),next=model(process.argv[3]||'index.html');
const witness=[803,804,805,852,924].map(t=>[t,old.assess(t,[803,586]).total,next.assess(t,[803,586]).total]);
assert(Math.abs(witness[1][1]-1191.948)<.001);assert(witness[1][2]<810);
let n=0,changed=0,unsupported=0,cliffs=0,worstOld=0,worstNew=0;
for(const top of [803,1300,1850,2500,3200,4800,6000])
for(const b of [.40,.50,.60,.72,.84,.92])
for(const third of [0,.37,.55]){
 const parts=[top,Math.round(b*top),...(third?[Math.round(third*top)]:[])];
 for(const t of [top-1,top,top+1,Math.round(top/.95),Math.ceil(top/.9)+1,Math.ceil(top/.7)]){
  const x=old.assess(t,parts),y=next.assess(t,parts);n++;
  assert.equal(x.status,y.status);assert.equal(x.reason,y.reason);assert.equal(x.other,y.other);
  if(x.status!=='applied'||t-top>=.1*t)assert.equal(x.total,y.total);
  else {assert(y.total>=t&&y.total<=x.total);if(y.total!==x.total)changed++;}
 }
 const x=old.assess(top+1,parts),y=next.assess(top+1,parts);
 if(x.status!=='applied'){unsupported++;continue;}
 cliffs++;worstOld=Math.max(worstOld,x.total-top);worstNew=Math.max(worstNew,y.total-top);
}
assert.equal(next.cert(804,803,586),1);
assert(next.cert(1500,803,586)>1);
console.log(JSON.stringify({witness,n,changed,unsupported,cliffs,worstOld,worstNew},null,2));
