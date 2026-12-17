'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const test=require('node:test');
const html=fs.readFileSync(process.argv[2]||'index.html','utf8');
const script=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const stop=script.indexOf("\ndocument.getElementById('resetBtn')");
assert(stop>0);
function engine(){
  const context=vm.createContext({window:{location:{search:''}},URLSearchParams,
    localStorage:{getItem:()=>null,setItem:()=>{}},console:{warn(){},log(){}},
    Date,document:{getElementById:()=>null}});
  vm.runInContext(script.slice(0,stop)+`
    render=()=>{};
    globalThis.testApi={PLAYER_DB,PROD_MULT,state,mergeLiveRoster,mergeLeagueRosters,playerValueByKey,
      tradePlayerAliasKey,addPlayerAsset,normalizeName,resolveExistingKey,tradePlayerIdentity,
      savedTradePlayerQuoteIsStale,tradePendingVerifiedRosterShadow};
  `,context);
  context.testApi.installExternalGuard=()=>{
    const code=fs.readFileSync('scripts/team_utility_projection_runtime.js','utf8');
    const marker=code.indexOf("const MARKER = 'RUNTIME_ONLY_PLAYER_VALUE_GUARD_V1'");
    const cut=code.indexOf('/* LOG_APP_HEADER_NAV_V1',marker);
    const begin=code.lastIndexOf('(function (global) {',marker);
    assert(begin>=0&&cut>begin);
    vm.runInContext("globalThis.window=globalThis; window.location={search:''};\n"+code.slice(begin,cut),context);
  };
  return context.testApi;
}
const at=1797531046;
function p(id,name,position,fantasyPositions,age=25){
  return {player_id:id,name,position,fantasy_positions:fantasyPositions,age,birth_date:null,team:'PHI',status:'Active'};
}
function personal(who,slot){return {[slot]:[who],synced_at:at,roster_id:1};}
function full(who,slot){return {synced_at:at,rosters:[{...personal(who,slot),team_name:'Fixture',owner_username:'',roster_id:1}]};}
const nolan=p('10873','Nolan Smith Jr.','LB',['DL','LB']);
const holland=p('7666','Jevón Holland','DB',['DB'],26);
const murphyDb=p('5864','Byron Murphy Jr.','CB',['DB'],28);
const murphyDl=p('11668','Byron Murphy II','DL',['DL'],24);

test('unmodeled canonical quotes are independent of fantasy placement and response order',()=>{
  const newcomer=p('990004','Roster-only Test','LB',['LB'],24);
  const fv=[];
  for(const slot of ['starters','bench','taxi','reserve_ir']){
    for(const reverse of [false,true]){
      const e=engine();
      if(reverse){e.mergeLeagueRosters(full(newcomer,slot));e.mergeLiveRoster(personal(newcomer,'starters'));}
      else{e.mergeLiveRoster(personal(newcomer,'bench'));e.mergeLeagueRosters(full(newcomer,slot));}
      const row=e.PLAYER_DB['rosteronly test'];
      assert.equal(row.provisionalRosterFV,true);assert.equal(row.role,'Speculative');
      fv.push(e.playerValueByKey('rosteronly test'));
    }
    const e=engine();e.mergeLeagueRosters(full(newcomer,slot));
    fv.push(e.playerValueByKey('rosteronly test'));
  }
  assert.equal(new Set(fv).size,1);
  assert.equal(fv[0],924);
});
test('fantasy roster sync reconnects only the two proven name variants, not other IDs or the Byron Murphy collision',()=>{
 const e=engine();
 const starters=[nolan,holland,murphyDb,murphyDl];
 e.mergeLeagueRosters({synced_at:at,rosters:[{roster_id:1,starters}]});
 assert.equal(e.PLAYER_DB['nolan smith'].fv_age_sleeper_id,'10873');
 assert.equal(e.PLAYER_DB['nolan smith'].pos,'DL');
 assert.equal(e.PROD_MULT['nolan smith'],.445165220118);
 assert.equal(e.tradePlayerAliasKey('nolan smith jr'),'nolan smith');
 assert(!Object.hasOwn(e.PLAYER_DB,'nolan smith jr'));
 assert.equal(e.PLAYER_DB['jevon holland'].fv_age_sleeper_id,'7666');
 assert.equal(e.PROD_MULT['jevon holland'],.4206);
 assert.equal(e.tradePlayerAliasKey('jevón holland'),'jevon holland');
 assert.equal(e.playerValueByKey('jevon holland'),2013);
 assert.equal(e.PLAYER_DB['byron murphy'].fv_age_sleeper_id,'11668');
 assert.equal(e.PLAYER_DB['byron murphy'].pos,'DL');
 assert.equal(e.PLAYER_DB['byron murphy jr'].fv_age_sleeper_id,'5864');
 assert.equal(e.PLAYER_DB['byron murphy jr'].pos,'DB');
 assert.equal(e.PROD_MULT['byron murphy jr'],undefined);
 assert.equal(e.PLAYER_DB['byron murphy jr'].provisionalRosterFV,true);
 assert.equal(e.resolveExistingKey('jevón holland','990999','DB'),'jevón holland');
 const wrongPos=engine();
 assert.equal(wrongPos.resolveExistingKey('jevón holland','7666','WR'),'jevón holland');
 assert.equal(wrongPos.resolveExistingKey('jevón other','7666','DB'),'jevón other');
});
test('app marks a provisional roster quote, keeps edited scenarios separate, and does not change approved price anchors',()=>{
 const e=engine();
 const names=[p('12718','Konata Mumpfield','WR',['WR'],24),p('5041','Fred Warner','LB',['LB'],29)];
 e.mergeLeagueRosters({synced_at:at,rosters:[{roster_id:1,starters:names}]});
 assert.equal(e.playerValueByKey('fred warner'),5071);
 assert.notEqual(e.PLAYER_DB['fred warner'].provisionalRosterFV,true);
 assert.equal(e.addPlayerAsset('A','Konata Mumpfield','WR',24,'Speculative'),true);
 assert.equal(e.state.A[0].quoteKind,'canonical');
 assert.equal(e.state.A[0].provisionalRosterFV,true);
 assert.equal(e.state.A[0].value,825);
 e.state.A.length=0;
 assert.equal(e.addPlayerAsset('A','Konata Mumpfield','WR',24,'Starter'),true);
 assert.equal(e.state.A[0].quoteKind,'what-if');
 assert.equal(e.state.A[0].provisionalRosterFV,false);
 assert.equal(e.state.A[0].value,825,'Runtime-only disconnected mode matches the existing browser valuation guard');
 assert.equal(e.addPlayerAsset('B','Manual Prospect','WR',24,'Starter'),true);
 assert.equal(e.state.B[0].value,5500,'Unrelated hypothetical edits still quote as before');
});


test('normal, late and missing optional pricing script agree after repeated personal and league sync',()=>{
 const candidates=[
  p('12718','Konata Mumpfield','WR',['WR'],24),
  {...p('11648','Kedon Slovis','QB',['QB'],25),depth_chart_order:1},
  p('13482','Kendal Daniels','LB',['LB'],24),
 ];
 for(const [why,before,after] of [['early',true,false],['late',false,true],['missing',false,false]]){
  const e=engine();
  if(before)e.installExternalGuard();
  for(const who of candidates)e.mergeLiveRoster(personal(who,'starters'));
  if(after)e.installExternalGuard();
  e.mergeLeagueRosters({synced_at:at,rosters:[{roster_id:1,bench:candidates}]});
  e.mergeLeagueRosters({synced_at:at,rosters:[{roster_id:1,taxi:candidates}]});
  const values=['konata mumpfield','kedon slovis','kendal daniels'].map(key=>e.playerValueByKey(key));
  assert.deepEqual(values,[825,976,924],why);
  for(const key of ['konata mumpfield','kedon slovis','kendal daniels'])
    assert.equal(e.PLAYER_DB[key].runtimeSyncedOnly,true,why+' lost inferred-role provenance');
 }
});


test('verified alternate names cannot quote or add the same player twice; pending names fail closed',()=>{
  const e=engine();
  const players=[
    {...p('13338','Kevin Coleman Jr.','WR',['WR'],23),team:'MIA',birth_date:'2003-09-10'},
    {...p('8122','Zonovan Knight','RB',['RB'],25),team:'ARI'},
  ];
  const aliases=[['Kevin Coleman','kevin coleman jr'],['Bam Knight','zonovan knight']];
  for(const [name,real] of aliases){
    assert.equal(e.tradePendingVerifiedRosterShadow(e.normalizeName(name)),true);
    assert.equal(e.addPlayerAsset('A',name,'WR',23,'Starter'),false);
    assert.equal(e.addPlayerAsset('A',real,'WR',23,'Starter'),false);
  }
  e.mergeLeagueRosters({synced_at:at,rosters:[{roster_id:1,bench:players}]});
  for(const [name,key] of aliases){
    const row=e.PLAYER_DB[key];
    assert.equal(e.tradePlayerAliasKey(e.normalizeName(name)),key);
    assert.equal(e.tradePlayerIdentity(name,row.pos),e.tradePlayerIdentity(key,row.pos));
    const current=e.playerValueByKey(key);
    assert.equal(e.addPlayerAsset('A',name,row.pos,row.age,row.role),true);
    assert.equal(e.state.A[0].value,current);
    assert.equal(e.addPlayerAsset('B',key,row.pos,row.age,row.role),false);
    assert.equal(e.savedTradePlayerQuoteIsStale({...e.state.A[0],name,value:current+1}),true);
    assert.equal(e.state.A[0].value,current);
    e.state.A.length=0;e.state.B.length=0;
  }
  e.PLAYER_DB['kevin coleman jr'].fv_age_sleeper_id='99999';
  e.PLAYER_DB['zonovan knight'].pos='WR';
  assert.equal(e.tradePlayerAliasKey('kevin coleman'),null);
  assert.equal(e.tradePlayerAliasKey('bam knight'),null);
  assert.equal(e.addPlayerAsset('A','Kevin Coleman','WR',23,'Starter'),false);
  assert.equal(e.addPlayerAsset('A','Bam Knight','RB',25,'Depth'),false);
});
