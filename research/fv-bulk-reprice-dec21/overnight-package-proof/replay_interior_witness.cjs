'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const {app}=require('../smooth_package_shadow.cjs');
const {diagnose}=require('./interior_witness.cjs');
const [root,scenarioFile,out,book]=process.argv.slice(2);
const live=book?JSON.parse(fs.readFileSync(book)):null;
const p=app(root), row=JSON.parse(fs.readFileSync(scenarioFile)).filter(r=>{
 const z=live?.players[r.key];
 return r.pos!=='K'&&r.baseline>200&&(!live||(String(z?.sleeper_id)===r.id&&z.pos===r.pos&&z.center_value===r.baseline&&
  z.range_low>0&&z.range_low<=r.baseline&&z.range_high>=r.baseline));
});
let seed=118991;
const u=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/2**32;};
const draw=()=>row[Math.floor(u()*row.length)];
let report={}, shipped=(live?'published exact-center sensitivity ranges; ':'fixed synthetic widths; ')+'random sample enriched around feasible support and raw gap; not actual offer frequency';
for(const size of [2,3]){
 const q={tested:0,skipped_center:0,corner:0,interior:0,unproven:0,max_tests:0,example:null,interior_opposite:0};
 for(let i=0;i<32000 && q.tested<4800;i++){
  const x=Array.from({length:size+1},draw);
  if(new Set(x.map(r=>r.id)).size!==x.length)continue;
  const target=x[0].baseline, sum=x.slice(1).reduce((s,v)=>s+v.baseline,0);
  if(sum<.55*target||sum>2.35*target)continue;
  const data=x.map(v=>v.baseline);
  const withValue=a=>x.map((z,i)=>({type:'player',id:z.id,name:z.key,pos:z.pos,value:a[i]}));
  function engine(a){
   const v=withValue(a), s=p.engine([v[0]],v.slice(1));
   return {label:s.production.label,side:s.production.side||null,raw:[s.rawA,s.rawB],premium:s.p.packageAdjustment?.adjustment??0};
  }
  engine.config=p.cfg;
  const w=.01+u()*.115; // fixed, reproduced research widths, not player confidence
  const limits=live?x.map(v=>{const d=live.players[v.key];return [d.range_low,d.range_high];}):data.map(z=>[Math.max(1,Math.floor(z*(1-w))),Math.ceil(z*(1+w))]);
  const r=diagnose(engine,data,limits);
  if(r.state==='center_not_favored'){q.skipped_center++;continue;}
  q.tested++;
  q.max_tests=Math.max(q.max_tests,r.probes);assert(q.max_tests<=112);
  if(r.state==='corner')q.corner++;
  if(r.state==='unproven')q.unproven++;
  if(r.state==='interior_evidence'){
   q.interior++;
   assert.notEqual(r.center.side,r.r.side);
   assert(r.point.every((v,i)=>limits[i][0]<=v && v<=limits[i][1]));
   assert.equal(r.point.filter((v,i)=>data[i]!==v).length,1);
   if(r.r.side && r.r.side!==r.center.side)q.interior_opposite++;
   if(!q.example || (r.r.side&&q.example.result.r.side===null))q.example={players:x.map(z=>z.key),values:data,bounds:limits,result:r};
  }
 }
 assert.equal(q.tested,4800);
 assert.equal(q.corner+q.unproven+q.interior,4800);
 report[size]=q;
}
fs.writeFileSync(out,JSON.stringify({status:'research_only',method:shipped,exact_candidate_pool:row.length,results:report},null,2)+'\n');
console.log(JSON.stringify(report,null,2));
