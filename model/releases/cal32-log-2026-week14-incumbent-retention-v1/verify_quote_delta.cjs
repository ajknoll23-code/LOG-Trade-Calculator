'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const manifest=require('./release.json');
const before=process.argv[2];
const candidate=process.argv[3]||'index.html';
assert.ok(before,'Pass the file containing the base SHA index.html.');
const docs=Object.fromEntries(['my_roster','league_rosters'].map(k=>[k,JSON.parse(fs.readFileSync('data/'+k+'.json'))]));
const keys=Object.keys(manifest.players).sort();
const t=Date.parse('2026-12-17T21:30:00Z');
class D extends Date{constructor(...a){super(...(a.length?a:[t]));}static now(){return t;}}
function collect(path,order){
 const h=fs.readFileSync(path,'utf8');
 const code=[...h.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
 assert.ok(code);
 const stop=code.indexOf("\ndocument.getElementById('resetBtn')");
 assert.ok(stop>0);
 const ctx={window:{location:{search:''}},localStorage:{getItem:()=>null},document:{getElementById:()=>null},
  console:{warn(){},log(){}},URLSearchParams,Date:D,docs,order,keys};
 return JSON.parse(vm.runInNewContext(code.slice(0,stop)+`
  render=()=>{};
  for(const k of order)if(k==='M'){mergeLiveRoster(docs.my_roster);}else{mergeLeagueRosters(docs.league_rosters);}
  const rows={},picks=[],checks={};
  for(const [k,p] of Object.entries(PLAYER_DB)) rows[k]={fv:playerValueByKey(k),raw:PROD_MULT[k]??null,
    id:p.fv_age_sleeper_id||PACKAGE_UI_SLEEPER_IDS[k]||null,age:p.age,pos:p.pos,role:p.role,team:p.team};
  for(const year of PICK_SEASONS)for(let round=1;round<=6;round++)for(const tier of ['early','mid','late'])picks.push(pickValue(round,tier,year));
  for(const k of keys){
    const p=PLAYER_DB[k];state.A=[];
    const ok=addPlayerAsset('A',titleCase(k),p.pos,p.age,p.role);
    const a=state.A[0];
    if(!ok || !a)throw new Error('Quote did not enter: '+k);
    const prior={...a,value:a.value-1};
    checks[k]={quoted:a.value,kind:a.quoteKind,proof:tradeQuoteProductionEvidenceV1(a)?.label||null,
      staleRejected:savedTradePlayerQuoteIsStale(prior),proofForStale:tradeQuoteProductionEvidenceV1(prior)===null};
  }
  JSON.stringify({rows,picks,checks});`,ctx));
}
const summary={};
for(const order of ['', 'M','L','LM','ML','LML','MLM']){
 const old=collect(before,order),fresh=collect(candidate,order);
 assert.deepEqual(old.picks,fresh.picks);
 assert.deepEqual(Object.keys(old.rows).sort(),Object.keys(fresh.rows).sort());
 assert.deepEqual(Object.keys(old.rows).filter(k=>old.rows[k].fv!==fresh.rows[k].fv).sort(),keys);
 assert.deepEqual(Object.keys(old.rows).filter(k=>old.rows[k].raw!==fresh.rows[k].raw).sort(),keys);
 const seen={};
 for(const k of keys){
  const a=old.rows[k], b=fresh.rows[k], p=manifest.players[k], q=fresh.checks[k];
  for(const label of ['id','age','pos','role','team'])assert.equal(a[label],b[label],k+' '+label);
  assert.equal(b.id,p.id);
  assert.equal(b.pos,p.pos);
  assert.equal(a.raw,p.old_raw);
  assert.equal(b.raw,p.deployed_raw);
  const fallback=order===''?'static':'rostered';
  assert.equal(a.fv,p.exact_test_fixture[fallback+'_before']);
  assert.equal(b.fv,p.exact_test_fixture[fallback+'_after']);
  assert.equal(b.fv,q.quoted);assert.equal(q.kind,'canonical');
  assert.ok(q.proofForStale&&q.staleRejected);
  if(order.includes('L'))assert.equal(q.proof,p.mode==='availability'?'W15 role check':'W14 evidence',k+' proof');
  assert.ok(Math.abs((b.fv-a.fv)/a.fv)<=manifest.exact_fixture_fv_limit);
  seen[k]=[a.fv,b.fv];
 }
 for(const k of Object.keys(old.rows))if(!keys.includes(k))assert.deepEqual(old.rows[k],fresh.rows[k]);
 summary[order||'static']={rows:Object.keys(fresh.rows).length,unchanged_pick_tiers:fresh.picks.length,revised:seen};
}
console.log(JSON.stringify(summary,null,2));
