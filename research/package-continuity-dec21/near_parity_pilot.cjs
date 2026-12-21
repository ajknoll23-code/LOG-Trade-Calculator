'use strict';
// Outcome-free feasibility. Does not send, collect or publish ballots.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const {calc}=require('./boundary_preview.cjs');
const [root,quote,out]=process.argv.slice(2);
const raw=fs.readFileSync(quote),q=JSON.parse(raw),evaluate=calc(root);
const assets=q.verified_player_quotes.map(x=>({...x,type:'player',name:x.key,value:x.fv}));
const roles=new Map(assets.map(x=>[x.id,x]));
const O=new Set(['QB','RB','WR','TE']),D=new Set(['DL','LB','DB']);
const roster=JSON.parse(fs.readFileSync(path.join(root,'data/league_rosters.json'),'utf8'))
 .rosters.map(r=>[...r.starters,...r.bench].map(x=>roles.get(String(x.player_id))).filter(x=>x&&(O.has(x.pos)||D.has(x.pos))));
const q6=2.9897594788655337; // exact archived value, checked by exact_v6_extension.cjs.
const seed=719163721;let s=seed;
function rng(){s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296;}
const draw=x=>x[Math.floor(rng()*x.length)];
function tag(A,B){const positions=[A,...B].map(x=>x.pos);
 return positions.every(x=>O.has(x))?'offense':positions.every(x=>D.has(x))?'idp':'mixed';}
function grade(t,b){const diff=Math.abs(t-b)/Math.max(t,b,1);
 return diff<.07?'fair':(diff<.20?'slight':'strong')+(t>b?'_single':'_package');}
const cases=[], key=[], exposures=[];
const used=new Map(), signatures=new Set(), roots=new Set();
const proof={status:'feasibility only, never present this fixed demo as prospective evidence',
 source_quote_sha256:require('node:crypto').createHash('sha256').update(raw).digest('hex'),
 source_commit:q.pinned_git_source,seed,groups:{},voters:12,panel_size:0,ballots_per_voter:0,ballots_collected:0,weights_tuned:false};
for(const n of [2,3]) for(const type of ['offense','idp','mixed']) for(const mode of ['agreement','disagreement']){
 const group=[n,type,mode].join(':');let eligible=0,tries=0;
 for(;tries<300000&&eligible<2;tries++){
  const i=Math.floor(rng()*roster.length);
  const j=(i+1+Math.floor(rng()*(roster.length-1)))%roster.length;
  const A=draw(roster[i]),B=Array.from({length:n},()=>draw(roster[j]));
  const ids=[A,...B].map(x=>x.id);
  if(roots.has(A.id)||new Set(ids).size!==ids.length||ids.some(k=>(used.get(k)||0)>=2))continue;
  const signature=A.id+'|'+B.map(x=>x.id).sort().join(',');
  if(signatures.has(signature)||tag(A,B)!==type||B.some(x=>x.value>=A.value))continue;
  const S=B.reduce((r,x)=>r+x.value,0),T=A.value;
  const ratio=S/T;
  if(ratio<.86||ratio>1.14)continue;
  const G=B.reduce((r,x)=>r+x.value**q6,0)**(1/q6);
  const Q=Math.max(G,Math.min(.90*S,.93*T));
  const r=evaluate([A],B);
  a.ok(Number.isFinite(r.premium)&&r.premium>=-1e-8);
  const legacyA=T+Math.max(0,r.premium);
  const main=grade(legacyA,S),soft=grade(T,Q),base=grade(T,S);
  a.equal(main,r.label.replace(/_a$/,'_single').replace(/_b$/,'_package'));
  if((main===soft)!==(mode==='agreement'))continue;
  roots.add(A.id);signatures.add(signature);ids.forEach(k=>used.set(k,(used.get(k)||0)+1));
  const caseId='N'+String(cases.length+1).padStart(2,'0');
  const player=x=>({name:x.name,pos:x.pos});
  cases.push({caseId,single:[player(A)],package:B.map(player)});
  key.push({caseId,n,type,mode,raw:T===S?0:T-S,rawPrices:[T,S],legacyA,exactV6:G,bridge:Q,models:{raw:base,legacy:main,bridge:soft}});
  eligible++;
 }
 proof.groups[group]={eligible,tries};
 a.equal(eligible,2,group);
}
a.equal(cases.length,24);
const dir=(v,c)=>((Math.floor((v+3*c)/2)%2)===0?'singleton_left':'singleton_right');
for(let v=0;v<12;v++){
 const assigned=[];
 for(let c=0;c<12;c++){
  const row=cases[2*c+(v+c)%2], direction=dir(v,c);
  assigned.push({caseId:row.caseId,direction,
    left:direction==='singleton_left'?row.single:row.package,right:direction==='singleton_left'?row.package:row.single});
 }
 const shuffled=assigned.map(x=>[rng(),x]).sort((a,b)=>a[0]-b[0]).map(r=>r[1]);
 a.equal(shuffled.length,12);exposures.push({slot:v+1,offers:shuffled});
}
for(const row of cases){
 const linked=exposures.flatMap(e=>e.offers).filter(o=>o.caseId===row.caseId);
 a.equal(linked.length,6);
 a.equal(linked.filter(x=>x.direction==='singleton_left').length,3);
}
proof.panel_size=cases.length;proof.ballots_per_voter=12;
proof.evaluations_planned=144;proof.distinct_targets=roots.size;
proof.live_offers_created=0;
fs.mkdirSync(out,{recursive:true});
fs.writeFileSync(path.join(out,'PILOT_ASSIGNMENTS_PRIVATE.json'),JSON.stringify(exposures,null,2)+'\n');
fs.writeFileSync(path.join(out,'PILOT_MODEL_KEY_PRIVATE.json'),JSON.stringify(key,null,2)+'\n');
console.log(JSON.stringify(proof,null,2));
