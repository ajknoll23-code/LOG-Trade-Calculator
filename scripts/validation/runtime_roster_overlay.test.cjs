'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');

const all=fs.readFileSync(path.resolve(__dirname,'../team_utility_projection_runtime.js'),'utf8');
const marker=all.indexOf("const MARKER = 'RUNTIME_ONLY_PLAYER_VALUE_GUARD_V1';");
const start=all.lastIndexOf('(function (global) {',marker);
const end=all.indexOf('/* LOG_APP_HEADER_NAV_V1',marker);
assert.ok(start>=0&&end>start);
const guard=all.slice(start,end);
const newer={player_id:'4972',name:'Mason Rudolph',depth_chart_order:2};
const stale={...newer,depth_chart_order:1};

function fixture(modern){
  const p={pos:'QB',role:'Understudy',runtimeSyncedOnly:true,depth_chart_order:2};
  const w={PLAYER_DB:{'mason rudolph':p},PROD_MULT:{'mason rudolph':0.15},
    productionMultiplier:()=>0.15,
    mergeLiveRoster:d=>d.reject ? false : true,
    mergeLeagueRosters:()=>true};
  if(modern) w.rosterValuationRole=()=>({role:'Understudy'});
  w.window=w;
  vm.runInNewContext(guard,w);
  return {w,p};
}
test('modern browser overlay leaves ownership of runtime roles and price with the inline engine',()=>{
  const {w,p}=fixture(true);
  for(const depth_chart_order of [1,true,'1']){
    w.mergeLiveRoster({bench:[{...stale,depth_chart_order}]});
    w.mergeLeagueRosters({rosters:[{bench:[{...stale,depth_chart_order}]}]});
  }
  assert.equal(w.mergeLiveRoster({reject:true,bench:[stale]}),false);
  assert.equal(p.role,'Understudy');
  assert.equal(p.depth_chart_order,2);
  assert.equal(w.productionMultiplier('Mason Rudolph','Understudy'),0.15);
});
test('legacy overlay also respects a rejected receipt and rejects coerced depth numbers',()=>{
  const {w,p}=fixture(false);
  assert.equal(w.mergeLiveRoster({reject:true,bench:[stale]}),false);
  assert.equal(p.role,'Understudy');
  assert.equal(p.depth_chart_order,2);
  for(const d of [true,'1','2',-1,2.5])assert.equal(w.TD_RUNTIME_PLAYER_VALUE_GUARD.runtimeRoleFromDepth('QB',d),'Speculative');
  assert.equal(w.TD_RUNTIME_PLAYER_VALUE_GUARD.runtimeRoleFromDepth('QB',1),'Starter');
});
