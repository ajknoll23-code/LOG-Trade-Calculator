'use strict';
// Present-day quote stress using archived player-only deal shapes. Not historic prices or a forecast backtest.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const [root,bookPath,namedPath,pairPath,out]=process.argv.slice(2);
const data=JSON.parse(fs.readFileSync(path.join(root,'data/trade_history.json'))).trade_comps;
const rows=JSON.parse(fs.readFileSync(bookPath)).rows;
const named=JSON.parse(fs.readFileSync(namedPath)).numeric;
const pair=JSON.parse(fs.readFileSync(pairPath)).targets;
const byID=new Map(),ambiguous=new Set();
for(const p of rows){
 if(!p.id||p.reason==='identity_not_safe')continue;
 const id=String(p.id);
 if(byID.has(id))ambiguous.add(id);
 byID.set(id,p);
}
for(const id of ambiguous)byID.delete(id);
assert.equal(byID.size,653);
const script=[...fs.readFileSync(path.join(root,'index.html'),'utf8').matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=script.indexOf("\ndocument.getElementById('resetBtn')");assert(end>0);
const h=vm.runInNewContext(script.slice(0,end)+`({read:(A,B)=>{
 state.A=A;state.B=B;
 const raw=sideTotal('A')-sideTotal('B'), t=tradeVerdictTotals(), v=tradeRobustnessVerdictClass(t);
 return {raw,adjust:t.A-t.B-raw,label:v.label,side:v.side||null};
}})`,{URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
const val=(p,mode)=>{
 if(mode==='broad')return p.proposal;
 if(mode==='broad_unbudgeted')return p.unbalanced;
 if(mode==='earlier_ten')return /^(individual|documented)/.test(p.reason)?p.proposal:p.baseline;
 if(mode==='named_excluding_conditional'&&p.key==='jeremiah trotter jr')return p.baseline;
 if(mode.startsWith('named'))return pair[p.key]?.test??named[p.key]?.target??p.baseline;
 return p.baseline;
};
const keys=['broad','broad_unbudgeted','earlier_ten','named_excluding_conditional','named_including_conditional'];
const stats=Object.fromEntries(keys.map(k=>[k,{tested:0,touched:0,verdict_changes:0,raw_leader_changes:0,package_switches:0,package_only_reversals:0,details:[]}]));
const id=p=>String(p.player_id), pkg=n=>Math.abs(n)>1e-7;
const skip={},eligible=[];
for(const t of data){
 const skipWhy=t.sides.length!==2?'not_two_teams':
  t.sides.some(s=>!s.received_players?.length)?'no_players_on_side':
  t.sides.some(s=>s.received_picks?.length||s.received_faab?.length)?'picks_or_faab':
  t.sides.flatMap(s=>s.received_players).some(p=>!byID.has(id(p)))?'no_exact_current_quote':null;
 if(skipWhy){skip[skipWhy]=(skip[skipWhy]||0)+1;continue;}
 const read=mode=>t.sides.map(s=>s.received_players.map(q=>{
  const p=byID.get(id(q));return {id:p.id,type:'player',value:val(p,mode),pos:p.pos,name:p.key,key:p.key,playerKey:p.key};
 }));
 const base=read('base'),current=h.read(...base);
 eligible.push([t.league_season,t.transaction_id,...base.map(s=>s.map(x=>x.key))]);
 for(const key of keys){
  const s=stats[key],arms=read(key),trial=h.read(...arms);
  const touched=arms.some((side,i)=>side.some((x,j)=>x.value!==base[i][j].value));
  s.tested++;s.touched+=+touched;
  s.verdict_changes+=+(current.label!==trial.label);
  const rawMoved=Math.sign(current.raw)!==Math.sign(trial.raw);
  const toggled=pkg(current.adjust)!==pkg(trial.adjust);
  s.raw_leader_changes+=+rawMoved;s.package_switches+=+toggled;
  const reversed=!!(current.side&&trial.side&&current.side!==trial.side&&!rawMoved);
  s.package_only_reversals+=+reversed;
  if(!touched)assert.deepEqual(trial,current);
  if(touched)s.details.push({season:t.league_season,id:t.transaction_id,sides:base.map(xs=>xs.map(x=>[x.key,x.value])),candidate:arms.map(xs=>xs.map(x=>x.value)),current,trial});
 }
}
const receipt={purpose:'replay old player-only offer shapes with today quotes; no transaction or historical value is changed',archive_count:data.length,eligible:eligible.length,skipped_by_first_reason:skip,scenarios:stats};
assert.equal(eligible.length+Object.values(skip).reduce((a,b)=>a+b,0),data.length);
if(out)fs.writeFileSync(out,JSON.stringify(receipt,null,2)+'\n');
for(const [k,v] of Object.entries(stats)){const {details,...x}=v;console.log(k,x)}
console.log('total',data.length,'eligible',eligible.length,'excluded',skip);
