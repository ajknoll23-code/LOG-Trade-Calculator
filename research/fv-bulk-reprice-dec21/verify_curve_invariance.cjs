'use strict';
// Witness an exact bijection between the baseline and proposed anonymous offer
// universe. Individual offers stay sensitive; this is a conservation proof.
const fs=require('node:fs'), vm=require('node:vm'), path=require('node:path');
const assert=require('node:assert/strict');
const [root,file,mode]=process.argv.slice(2);
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const app=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=app.indexOf("\ndocument.getElementById('resetBtn')");
const fake={getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})};
const {quotePick,defined}=vm.runInNewContext(app.slice(0,end)+`({
 quotePick:pickValue,
 defined:(A,B)=>{
  state.A=A;state.B=B;
  const totals=tradeVerdictTotals();
  const c=tradeRobustnessVerdictClass(totals);
  return JSON.stringify([totals.A,totals.B,c.label,c.side,c.diffPct,
    totals.packageAdjustment?.multiplier??null,packageAdjustmentAssessment().reason]);
 }
})`,{URLSearchParams,window:{location:{search:''}},document:fake,localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
const rows=JSON.parse(fs.readFileSync(file,'utf8')).map(r=>({...r,type:'player'}));
const all=new Map(),byValue=new Map();
for(const r of rows){
 assert(!all.has(r.id)&&Number.isInteger(r.baseline)&&Number.isInteger(r[mode]));
 all.set(r.id,r);
 const k=r.pos+':'+r.baseline;
 if(!byValue.has(k))byValue.set(k,[]);
 byValue.get(k).push(r);
}
const partners=new Map();
for(const r of rows){
 if(r.baseline===r[mode]){partners.set(r.id,r);continue;}
 const candidates=byValue.get(r.pos+':'+r[mode]);
 assert(candidates?.length===1 && candidates[0][mode]===r.baseline);
 partners.set(r.id,candidates[0]);
}
for(const [id,r] of partners){assert.equal(partners.get(r.id).id,id);}
assert.equal(rows.length,partners.size);
const picks=[];
for(let y=2027;y<=2029;y++)for(let r=1;r<=6;r++)for(const s of ['early','mid','late']){
 const id=`p-${y}-${r}-${s}`, value=quotePick(r,s,y);
 assert(Number.isInteger(value)&&value>0);
 picks.push({id,type:'pick',key:id,pos:'',baseline:value,[mode]:value});
}
const build=(r,k)=>({id:r.id,type:r.type,key:r.key,pos:r.pos,value:r[k],name:r.key,playerKey:r.key});
let seed=612813, n=0,mixed=0;
const random=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/2**32;};
const from=a=>a[Math.floor(random()*a.length)];
const swap=r=>r.type==='pick'?r:partners.get(r.id);
for(let i=0;i<27000;i++){
 const big=1+Math.floor(random()*3);
 const a=[from(rows)], b=Array.from({length:big},()=>from(rows));
 if(i%3===0)b[big-1]=from(picks);
 if(new Set([...a,...b].map(r=>r.id)).size!==a.length+b.length)continue;
 const before=defined(a.map(r=>build(r,'baseline')),b.map(r=>build(r,'baseline')));
 const after=defined(a.map(swap).map(r=>build(r,mode)),b.map(swap).map(r=>build(r,mode)));
 assert.equal(before,after);
 n++;mixed+=Number(i%3===0);
}
console.log(JSON.stringify({research_only:true,analytic_invariant:'Each proposed position-price multiset is identical. Map every exact asset to its swap counterpart and keep picks fixed. The old and mapped new anonymous proposals have identical inputs to verdict math. This says nothing about a particular unmapped offer.',mode,paired_players:rows.filter(r=>r[mode]!==r.baseline).length,
  exact_engine_checks:n,pick_inclusive_checks:mixed,distinct_hypothetical_pick_slots:picks.length},null,2));
