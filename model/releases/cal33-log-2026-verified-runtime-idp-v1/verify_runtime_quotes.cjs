'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const spec=require('./release.json');
const files=['league_rosters','my_roster'];
const fixtures=Object.fromEntries(files.map(k=>[k,JSON.parse(fs.readFileSync('data/'+k+'.json'))]));
const keys=Object.keys(spec.players).sort();
const stamp=Date.parse('2026-12-17T21:30:00Z');
class D extends Date{constructor(...a){super(...(a.length?a:[stamp]));} static now(){return stamp;}}
function read(path,order){
 const h=fs.readFileSync(path,'utf8');
 const app=[...h.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
 const stop=app.indexOf("\ndocument.getElementById('resetBtn')");
 assert.ok(stop>0);
 const ctx={D,Date:D,fixtures,keys,order,URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>null},localStorage:{getItem:()=>null},console:{log(){},warn(){}}};
 return JSON.parse(vm.runInNewContext(app.slice(0,stop)+`
  render=()=>{};
  for(const i of order)if(i==='L'){mergeLeagueRosters(fixtures.league_rosters);}else{mergeLiveRoster(fixtures.my_roster);}
  const rows={},picks=[],quotes={};
  for(const [key,p] of Object.entries(PLAYER_DB)){
    rows[key]={fv:playerValueByKey(key),raw:PROD_MULT[key]??null,id:p.fv_age_sleeper_id||null,
      age:p.age,pos:p.pos,role:p.role,team:p.team,only:p.runtimeSyncedOnly||false};
    if(keys.includes(key)){
      state.A=[];
      if(!addPlayerAsset('A',titleCase(key),p.pos,p.age,p.role))throw new Error('Player not added');
      const asset=state.A[0];
      const oldScenario={...asset,value:asset.value-1};
      state.A=[oldScenario];
      quotes[key]={fv:asset.value,id:asset.quoteSleeperId,kind:asset.quoteKind,staysStored:state.A[0].value!==asset.value,
                    flaggedStale:savedTradePlayerQuoteIsStale(oldScenario)};
      state.A=[];
    }
  }
  for(const y of PICK_SEASONS)for(let round=1;round<=6;round++)for(const tier of ['early','mid','late'])picks.push(pickValue(round,tier,y));
  JSON.stringify({rows,picks,quotes});`,ctx));
}
assert.ok(process.argv[2],'Pass manifest base index path');
const summary={};
for(const order of ['', 'M','L','LM','ML','LML','MLM']){
 const before=read(process.argv[2],order),after=read(process.argv[3]||'index.html',order);
 assert.deepEqual(Object.keys(before.rows).sort(),Object.keys(after.rows).sort());
 assert.deepEqual(before.picks,after.picks);
 const present=keys.filter(k=>Object.hasOwn(after.rows,k));
 if(!order)assert.deepEqual(present,[]);
 if(order.includes('L'))assert.deepEqual(present,keys);
 summary[order||'static']={rows:Object.keys(after.rows).length,unchanged_pick_tiers:after.picks.length,revised:{}};
 for(const k of Object.keys(before.rows)){
  if(!present.includes(k)){assert.deepEqual(before.rows[k],after.rows[k]);continue;}
  const a=before.rows[k],b=after.rows[k],p=spec.players[k],q=after.quotes[k];
  for(const name of ['age','pos','id','role','team','only'])assert.equal(a[name],b[name],k+name);
  assert.ok(b.only);assert.equal(b.pos,p.pos);assert.equal(b.id,p.id);assert.equal(b.team,p.team);
  assert.equal(b.age,p.age);assert.equal(b.role,p.role);
  assert.equal(a.raw,p.incumbent_raw);assert.equal(b.raw,p.proposed_raw);
  assert.equal(a.fv,p.baseline_trade_quote);assert.equal(b.fv,p.proposed_trade_quote);
  assert.equal(q.fv,b.fv);assert.equal(q.id,b.id);assert.equal(q.kind,'canonical');
  assert.ok(q.staysStored&&q.flaggedStale);
  assert.ok(Math.abs(b.fv/a.fv-1)<=spec.maximum_exact_quote_delta);
  summary[order||'static'].revised[k]=[a.fv,b.fv];
 }
}
console.log(JSON.stringify(summary,null,2));
