'use strict';
// Preview-only exact single-axis sensitivity, no import in the live calculator.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
function calc(root){
 const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
 const code=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
 const end=code.indexOf("\ndocument.getElementById('resetBtn')");assert(end>0);
 return vm.runInNewContext(code.slice(0,end)+`Object.assign(((A,B)=>{
  state.A=A;state.B=B;const d=tradeVerdictTotals(),raw=sideTotal('A')-sideTotal('B');
  const v=tradeRobustnessVerdictClass(d);
  return {raw,adjusted:d.A-d.B,premium:d.A-d.B-raw,label:v.label,favored:v.side||null};
 }), {pick:pickValue})`,{URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
}
function scan(A,B,evaluate,radius=100){
 assert(Number.isSafeInteger(radius)&&radius>=1&&radius<=250);
 const sides=[A,B],singleton=(A.length===1&&[2,3].includes(B.length))?0:
                    (B.length===1&&[2,3].includes(A.length))?1:null;
 if(singleton===null ||
    sides.flat().some(x=>x.type!=='player'||!['QB','RB','WR','TE','DL','LB','DB'].includes(x.pos)||
      !Number.isSafeInteger(x.value)||x.value<=0)){
  return {status:'unsupported',probes:0,nearest:null};
 }
 const target=sides[singleton][0], original=evaluate(A,B);
 const minimum=Math.max(100,.02*target.value);
 let count=1, closest=null, largest=null;
 for(const [i,side] of sides.entries())for(const [j,asset] of side.entries()){
  let prev=null;
  for(let v=Math.max(1,asset.value-radius);v<=asset.value+radius;v++){
   const terms=sides.map((xs,k)=>k===i?xs.map((x,q)=>q===j?{...x,value:v}:x):xs);
   const now=v===asset.value?original:evaluate(...terms);count+=+(v!==asset.value);
   if(prev){
    const step=now.premium-prev.premium;
    if(Math.abs(step)>=minimum){
     const w={side:i?'B':'A',name:asset.name||asset.key,center:asset.value,before_value:v-1,after_value:v,
      distance:Math.min(Math.abs(v-1-asset.value),Math.abs(v-asset.value)),premium_step:step,before:prev,after:now};
     if(!closest||w.distance<closest.distance||w.distance===closest.distance&&Math.abs(w.premium_step)>Math.abs(closest.premium_step))closest=w;
     if(!largest||Math.abs(w.premium_step)>Math.abs(largest.premium_step))largest=w;
    }
   }
   prev=now;
  }
 }
 return {status:closest?'witness':'no_single_axis_witness',radius,probes:count,minimum,nearest:closest,largest};
}
function main(root,book,out){
 const evaluate=calc(root),rows=JSON.parse(fs.readFileSync(book)).verified_player_quotes.map(
   q=>({...q,type:'player',name:q.key,value:q.fv}));const k=new Map(rows.map(x=>[x.key,x]));
 const j=k.get('ashton jeanty'), parts=['coby bryant','jalen pitre','malachi fields'].map(n=>k.get(n));assert.equal(j.value,7035);
 const scenario=parts.map(p=>p.key==='malachi fields'?{...p,value:1510}:p);
 const one=scan([j],scenario,evaluate), reversed=scan(scenario,[j],evaluate);
 assert(one.nearest&&one.largest&&one.probes===801);
 assert.equal(reversed.nearest.distance,one.nearest.distance);
 assert(Math.abs(reversed.nearest.premium_step+one.nearest.premium_step)<1e-8);
 assert.equal(scan([j],[scenario[0]],evaluate).probes,0);
 assert.equal(scan([j],scenario.map((p,i)=>i===2?{...p,type:'pick'}:p),evaluate).probes,0);
 assert.equal(scan([j],scenario.map((p,i)=>i===2?{...p,value:0}:p),evaluate).probes,0);
 // Repeatable local timing, synthetic cases. No mobile figures claimed.
 let seed=90124; const draw=()=>rows[(seed=(Math.imul(seed,1664525)+1013904223)>>>0)%rows.length];
 let count=0,max=0,observed=0,perf=[];
 for(let i=0;i<1000&&count<500;i++){
  const A=[draw()],B=Array.from({length:2+(i%2)},draw);
  if(new Set([...A,...B].map(p=>p.id)).size!==A.length+B.length)continue;
  if([...A,...B].some(x=>x.pos==='K'))continue;
  const t=performance.now(),o=scan(A,B,evaluate);perf.push(performance.now()-t);
  observed+=+(o.status==='witness');max=Math.max(max,o.probes);count++;
 }
 assert.equal(count,500);perf.sort((a,b)=>a-b);
 fs.writeFileSync(out,JSON.stringify({purpose:'exact single-axis warning research; absence is not a guarantee across simultaneous price moves',
  scenario:one,flip_sides_control:reversed.nearest,
  seeded_synthetic_cases:count,witness_cases:observed,maximum_probes:max,
  cloud_ms_one_run:{median:perf[249],p95:perf[474],max:perf.at(-1)}},null,2)+'\n');
}
module.exports={calc,scan};
if(require.main===module)main(...process.argv.slice(2));
