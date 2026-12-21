'use strict';
// Copy exactly one numeric production input in memory; never write application files.
const fs=require('fs'),path=require('path'),vm=require('vm'),assert=require('node:assert/strict');
const root=path.resolve(process.argv[2]); const values=process.argv.slice(3).map(Number);
assert(values.length && values.every(x=>Number.isInteger(x)&&x>=3946&&x<=4419));
const {replay}=require(path.join(root,'scripts/validation/trade_release_gate/check_quote_release.cjs'));
const date='2026-12-21',at=date+'T06:29:00Z';
const read=fs.readFileSync, idx=path.join(root,'index.html'), html=read(idx,'utf8');
const hero='bryce young',heroId='9228',base=replay(root,date,at),k='league-first';
const q=base[k].find(a=>a.key===hero);
assert(q.id===heroId&&q.fv===3946&&q.raw===0.5929497931&&q.anchor===null);
assert(base[k].length===661);
const app=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=app.indexOf("\ndocument.getElementById('resetBtn')");assert(end>0);
const mkDoc=()=>{const m=new Map();return {getElementById:(id)=>{
  if(!m.has(id))m.set(id,{value:'',innerText:'',textContent:'',dataset:{},style:{},setAttribute(){},focus(){}});
  return m.get(id);
}}};
const league=JSON.parse(read(path.join(root,'data','league_rosters.json'),'utf8'));
const api=(html,raw)=>{
 const p=html.replace(/('bryce young':)0\.5929497931(,)/g,(_,a,b)=>a+String(raw)+b);
 if(raw!==q.raw)assert.notEqual(p,html);
 return p;
};
const ctx=(script,extra={})=>JSON.parse(vm.runInNewContext(app.slice(0,end)+'\n'+script,
 {Date:class extends Date{constructor(...a){super(...(a.length?a:[Date.parse(at)]));}static now(){return Date.parse(at);}},
 URLSearchParams,window:{location:{search:''}},document:mkDoc(),console:{log(){},warn(){}},localStorage:{getItem:()=>null},
 league,hero,heroId,...extra},{timeout:30000}));
const jsQuoteRaw="render=()=>{}; mergeLeagueRosters(league); let sl=.592,sh=.74;const calc=x=>{PROD_MULT[hero]=x;return playerValueByKey(hero);};for(let i=0;i<55;i++){const mid=(sl+sh)/2;if(calc(mid)<v)sl=mid;else sh=mid;}const raw=+(sh+.00001).toFixed(12);JSON.stringify({raw,fv:calc(raw)});";
function trade(before,after,label) {
 return ctx("\n  render=()=>{}; mergeLeagueRosters(league);\n  const p=PLAYER_DB[hero];\n  const exact=(key,v)=>({\n    type:'player',id:tradeQuoteStaticProofId(key,PLAYER_DB[key].pos),key,playerKey:key,name:key,pos:PLAYER_DB[key].pos,value:v});\n  const pack=(A,B)=>{\n    state.A=A;state.B=B;\n    const v=tradeVerdictTotals();\n    return {a:v.A,b:v.B,label:tradeRobustnessVerdictClass(v).label,\n      package_status:packageAdjustmentAssessment().status};\n  };\n  const prices=Object.fromEntries(['cj stroud','tyler shough','sam darnold','cam ward','matthew stafford','justin fields',\n     'geno smith','michael penix jr','bo nix','justin herbert'].map(key=>[key,playerValueByKey(key)]));\n  const recs=[];\n  for(const [key,price] of Object.entries(prices).slice(0,4)){\n    const a=[exact(hero,before)], b=[exact(key,price)];\n    recs.push({peer:key,peer_FV:price,before:pack(a,b),after:pack([exact(hero,after)],b)});\n  }\n  const picks=[];\n  for(const y of ['2027','2028','2029'])for(let round=1;round<=6;round++)for(const tier of ['early','mid','late']){\n    picks.push({year:y,round,tier,value:pickValue(round,tier,y)});\n  }\n  const pair={seen:0,cliffs:0,verdict_changes:0,first_cliff:null};\n  const comps=Object.entries(PLAYER_DB).filter(([key,p])=>key!==hero&&tradeQuoteStaticProofId(key,p.pos)).map(([k])=>[k,playerValueByKey(k)]).filter(([,v])=>v>=750);\n  for(let i=0;i<comps.length;i++){\n   for(let j=i+1;j<comps.length;j++){\n    const [ka,va]=comps[i],[kb,vb]=comps[j];\n    if((i*101+j*131)%11!==0||va+vb<before*.65||va+vb>before*2.30)continue;\n    const side=[exact(ka,va),exact(kb,vb)];\n    const v=pack([exact(hero,before)],side),u=pack([exact(hero,after)],side);\n    pair.seen++;\n    pair.verdict_changes+=Number(v.label!==u.label);\n    if((v.package_status==='applied')!==(u.package_status==='applied')){\n      pair.cliffs++;\n      if(!pair.first_cliff)pair.first_cliff={ka,kb,va,vb,before:v,after:u};\n    }\n   }\n  }\n  JSON.stringify({recs,picks,pair})\n",{before,after,label});
}
const entry=(candidate,loaded)=>ctx("\n    render=()=>{};\n    if (loaded) mergeLeagueRosters(league);\n    const p=PLAYER_DB[hero];\n    if(candidate!==null) PROD_MULT[hero]=candidate;\n    const input=document.getElementById('pname-A');\n    input.value='Bryce Young';\n    const status=submitTradePlayerQuote('A',false);\n    JSON.stringify({ok:status===true,asset:state.A[0],role:p.role});\n",{candidate,loaded});
const response=[];
for(const v of values){
 const {raw,fv}=ctx(jsQuoteRaw,{v});assert.equal(fv,v);
 let board;
 try{
  fs.readFileSync=function(f,...args){return f===idx?api(html,raw):read(f,...args);};
  board=replay(root,date,at);
 } finally {fs.readFileSync=read;}
 const counts={};
 for(const mode of Object.keys(base)){
  assert.equal(board[mode].length,base[mode].length);counts[mode]=0;
  for(let i=0;i<board[mode].length;i++){
   const x=base[mode][i],y=board[mode][i];
   if(x.id===heroId&&x.key===hero){assert.equal(y.fv,v);counts[mode]++;}
   else assert.deepEqual(x,y);
  }
 }
 assert.deepEqual(board.ownerPolicy,base.ownerPolicy);
 const forms=[];
 for(const loaded of [false,true]){
  const m=entry(null,loaded),n=entry(raw,loaded);
  assert.equal(m.asset.value,q.fv);assert.equal(n.asset.value,v);
  assert.equal(n.asset.quoteSleeperId,heroId);assert.equal(n.asset.quoteKind,'canonical');
  assert.equal(m.role,n.role);assert.equal(m.asset.playerKey,n.asset.playerKey);
  forms.push({loaded,kind:n.asset.quoteKind,id:n.asset.quoteSleeperId,baseline:m.asset.value,shadow:n.asset.value,unchanged_role:n.role});
 }
 const t=trade(q.fv,v,'hypothetical_only');
 const localRank=1+board[k].filter(a=>a.pos==='QB'&&a.fv>v).length;
 assert.deepEqual(t.picks,response[0]?.picks||t.picks);
 response.push({target:v,exact_raw_shadow:raw,counts,other_values_same:true,owner_pins_same:true,runtime_QB_rank:localRank,forms,...t});
}
const fixed_picks=response[0].picks;for(const row of response)delete row.picks;
console.log(JSON.stringify({status:'not_deployed',fixed_pick_count:fixed_picks.length,reference_pick_tiers:fixed_picks.filter(r=>(r.year==='2027'&&r.round<=2)||(r.year==='2028'&&r.round===1)),response},null,2));
