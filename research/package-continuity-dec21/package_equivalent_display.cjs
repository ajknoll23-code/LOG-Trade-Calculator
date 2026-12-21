'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),a=require('node:assert/strict');
const [root,quote,out]=process.argv.slice(2);
const code=[...fs.readFileSync(path.join(root,'index.html'),'utf8').matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
const end=code.indexOf("\ndocument.getElementById('resetBtn')");
const h=vm.runInNewContext(code.slice(0,end)+`({
 read:(A,B)=>{state.A=A;state.B=B; const t=tradeVerdictTotals(),p=packageAdjustmentAssessment(),w=tradeRobustnessVerdictClass(t);
  return {quoteA:sideTotal('A'),quoteB:sideTotal('B'),direct:[t.A,t.B],branch:p.packageAdjustment?.size3Source??p.packageAdjustment?.premiumTier??p.reason,
    M:p.packageAdjustment?.multiplier??1, target:p.packageAdjustment?.targetSide??null,verdict:w};},
 verdict:(A,B)=>tradeRobustnessVerdictClass({A,B})
})`,{URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
const rows=JSON.parse(fs.readFileSync(quote)).verified_player_quotes.map(x=>({...x,name:x.key,type:'player',value:x.fv}));
function compare(A,B){
 const r=h.read(A,B);
 const eq=r.direct.map(v=>v/r.M);
 const v=h.verdict(...eq);
 return {...r,reported_comparison:eq,comparison_verdict:v,relative_gap_error:Math.abs(r.verdict.diffPct-v.diffPct)};
}
let seed=12012;
const pick=()=>rows[(seed=(Math.imul(seed,1664525)+1013904223)>>>0)%rows.length];
const s={total:0,applied:0,old_and_normalized_different:0,max_relative_gap_error:0,branches:{}};
const tested=new Set();
for(let tries=0;s.total<60000&&tries<250000;tries++){
 const A=[pick()],B=Array.from({length:[2,3,4,1][tries%4]},pick),ids=[...A,...B].map(x=>x.id);
 if(new Set(ids).size!==ids.length)continue;
 const k=A[0].id+'/'+B.map(x=>x.id).sort().join(',');
 if(tested.has(k))continue;tested.add(k);
 const z=compare(A,B);s.total++;
 s.applied+=+(z.M>1);s.old_and_normalized_different+=+(z.verdict.label!==z.comparison_verdict.label);
 s.max_relative_gap_error=Math.max(s.max_relative_gap_error,z.relative_gap_error);
 s.branches[z.branch]=(s.branches[z.branch]||0)+1;
 if(z.target==='A')a(Math.abs(z.reported_comparison[0]-z.quoteA)<1e-8);
 if(z.target==='B')a(Math.abs(z.reported_comparison[1]-z.quoteB)<1e-8);
}
a.equal(s.total,60000);a.equal(s.old_and_normalized_different,0);a(s.applied>1000);
const m=new Map(rows.map(y=>[y.key,y]));
const q=compare([m.get('ashton jeanty')],['coby bryant','jalen pitre','malachi fields'].map(k=>({...m.get(k),value:k==='malachi fields'?1510:m.get(k).value})));
a(q.M>2);a.equal(q.verdict.label,'strong_a');
fs.writeFileSync(out,JSON.stringify({purpose:'equivalent display only, raw prices and verdict unchanged, not a fix to the legacy penalty',counts:s,focal:q},null,2)+'\n');
