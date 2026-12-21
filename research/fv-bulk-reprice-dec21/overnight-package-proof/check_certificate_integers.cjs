'use strict';
// Adversarial finite replay of existing robustness certificates and new
// witness probes over small integer FV neighborhoods; no code deployed.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),a=require('node:assert/strict');
const [root,list,out]=process.argv.slice(2);
const v=[...fs.readFileSync(path.join(root,'index.html'),'utf8').matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=v.indexOf("\ndocument.getElementById('resetBtn')");a(end>0);
const doc={getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})};
const app=vm.runInNewContext(v.slice(0,end)+`({
 run:(left,right)=>{
  const mk=a=>a.map(v=>({asset:v[0],low:v[1],high:v[2]}));
  const z={A:mk(left),B:mk(right)};
  const pa=left.map(v=>v[0].value),pb=right.map(v=>v[0].value);
  const c=tradeRobustnessEvaluatePoint(z,{A:pa,B:pb});
  if(!c.verdict.side)return {state:'center_fair'};
  const proof=tradeRobustnessCertificate(z,c.verdict.side);
  const witness=proof.certified?null:tradeRobustnessWitness(z,c.verdict.side);
  let n=0, mismatch=null, verifiedWitness=null;
  if(witness){
   verifiedWitness = tradeRobustnessEvaluatePoint(z,witness.point).verdict.side!==c.verdict.side &&
       witness.point.A.every((x,i)=>z.A[i].low<=x && x<=z.A[i].high) &&
       witness.point.B.every((x,i)=>z.B[i].low<=x && x<=z.B[i].high);
  }
  function collect(i, values){
   const rows=z.A.concat(z.B);
   if(i===rows.length){
    n++;
    const u=tradeRobustnessEvaluatePoint(z,{A:values.slice(0,z.A.length),B:values.slice(z.A.length)});
    if(u.verdict.side!==c.verdict.side)mismatch=values.slice();
    return;
   }
   for(let q=rows[i].low;q<=rows[i].high && !mismatch;q++)collect(i+1,values.concat(q));
  }
  if(proof.certified)collect(0,[]);
  return {state:proof.certified?'certified':witness?'witness':'unproven',n,mismatch,verifiedWitness};
 },
 cfg:PACKAGE_ADJUSTMENT_PRODUCTION_V1
})`,{document:doc,URLSearchParams,window:{location:{search:''}},localStorage:{getItem:()=>null},console:{log(){},warn(){}}});
const rows=JSON.parse(fs.readFileSync(list,'utf8')).filter(x=>x.baseline>200);
let seed=812791;const u=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/2**32;};
const draw=()=>rows[Math.floor(u()*rows.length)];
const next=(i,old)=>({id:i.id,type:'player',pos:i.pos,value:old,name:i.key});
let stats={certified:0,witness:0,center_fair:0,unproven:0,exhaustive_points:0,witness_failures:0,certificate_failures:0,shapes:0};
for(let k=0;k<24000;k++){
 const size=k%4+1, x=Array.from({length:size+1},draw);
 if(new Set(x.map(z=>z.id)).size!==x.length)continue;
 const base=x[0].baseline;
 const y=x.map((z,i)=>{
    let v=z.baseline;
    if(i&&k%3===0) {
      // Near meaningful-piece and apex gates, including one-FV offsets.
      const marks=[1,app.cfg.meaningfulPieceMinTargetShare,...app.cfg.size3V6ApexLevels];
      v=Math.max(1,Math.round(base*marks[Math.floor(u()*marks.length)])+Math.floor(u()*3)-1);
    }
    const w=Math.floor(u()*4);
    return [next(z,v),Math.max(1,v-w),v+w];
 });
 const r=k%2?app.run([y[0]],y.slice(1)):app.run(y.slice(1),[y[0]]);
 stats.shapes++;
 stats[r.state]++;
 if(r.n)stats.exhaustive_points+=r.n;
 if(r.mismatch){stats.certificate_failures++;throw Error(JSON.stringify({r,y}));}
 if(r.verifiedWitness===false){stats.witness_failures++;throw Error(JSON.stringify({r,y}));}
}
const result={status:'finite_research_checks_not_a_general_proof',...stats};
fs.writeFileSync(out,JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result));
