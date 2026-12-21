'use strict';
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),a=require('node:assert/strict');
const {assetTotals,modes}=require('./challengers.cjs');
const [root,out]=process.argv.slice(2);
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const app=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=app.indexOf("\ndocument.getElementById('resetBtn')");a(end>0);
const calc=vm.runInNewContext(app.slice(0,end)+`((A,B)=>{state.A=A;state.B=B;const t=tradeVerdictTotals();return [t.A,t.B]})`,
{URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
const read=(d,f)=>JSON.parse(fs.readFileSync(path.join(root,'research',d,f)));
const v6='package-adjustment-v6',ng='package-adjustment-nextgen-v2';
const suite=[
 ['v6_dev',v6,'package_vote_challenges_v6.json','development_exact_700_frozen_v1.json',730],
 ['v6_prospective_spent',v6,'package_vote_challenges_v6_prospective_v1.json','prospective_exact_1800_frozen_v1.json',1800],
 ['nextgen_prospective_spent',ng,'package_vote_challenges_prospective_v1.json','prospective_exact_900_frozen_v1.json',960],
 ['v3_prospective_spent','package-adjustment-v3-ktc-style','phase3_confirmation_catalog.json','phase3_exact_600_frozen.json',600],
 ['v4_prospective_spent','package-adjustment-v4-elite-fragmentation','phase3b_confirmation_catalog.json','phase3_exact_600_frozen.json',600],
];
const asset=x=>({type:x.kind==='pick'?'pick':'player',id:String(x.player_id??x.key),name:x.name,key:x.key,playerKey:x.key,pos:x.pos,value:x.fv});
const delta=([x,y])=>x-y;
const all={};
for(const [name,dir,cat,ballots,n] of suite){
 const archive=read(dir,ballots),fixtures=new Map(read(dir,cat).challenges.map(x=>[x.id,x]));
 a.equal(archive.ballots.length,n);
 all[name]=archive.ballots.map(q=>{
  const c=fixtures.get(q.challenge_id);a(c);
  const A=(c.side_a?.assets??c.side_a??c.package).map(asset),B=(c.side_b?.assets??c.side_b??[c.target]).map(asset);
  const w=q.frozen_ballot_weight, left=c.side_a?q.canonical_a_displayed_left:q.package_displayed_left;
  const y=c.side_a?q.human_choice==='A':q.package_preferred;
  a(typeof left==='boolean'&&typeof y==='boolean'&&w>0);
  const raw=assetTotals(A,B,'raw'), denom=Math.max(...raw);
  const margin=Object.fromEntries([
   ['live',delta(calc(A,B))/denom],
   ...modes.map(m=>[m,delta(assetTotals(A,B,m))/denom])
  ]);
  return {a:A.map(x=>x.value),b:B.map(x=>x.value),stamp:q.timestamp_utc??null, has_pick:[...A,...B].some(x=>x.type==='pick'),size:[A.length,B.length].map(n=>String(n)).sort().join('v'),challenge:q.challenge_id,cluster:q.voter_cluster,w,left,y,cell:q.research_cell??q.family+'|'+q.cell_id+'|'+q.scale_label,family:q.family??q.topology??'1v3',margin};
 });
}
fs.writeFileSync(out,JSON.stringify(all));
