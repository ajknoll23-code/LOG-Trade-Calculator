'use strict';
const assert=require('node:assert/strict');
const {test}=require('node:test');
const {lastSnap}=require('../../assets/log_trade_last_snaps.js');
const d=require('../../data/trade_last_snaps_2026.json');
const t=Date.parse(d.through_game);
test('qualified real game receipt for exact Sleeper ID; no inference from absence',()=>{
 const d1={...d,rows:{...d.rows,'42':[d.latest_week,'KC',0,0,9]}};
 assert.equal(lastSnap(d1,'42',t).special,9);
 assert.equal(lastSnap(d1,'041',t),null);
 assert.equal(lastSnap(d1,'__proto__',t),null);
 assert.equal(lastSnap(d1,'42',t-1),null);
 assert.equal(lastSnap(d1,'42',t+11*86400000),null);
});
test('reject wrong seasons, false coverage, corrupted counts, dates, and empty appearances',()=>{
 assert.equal(lastSnap({...d,season:2025},'4984',t),null);
 assert.equal(lastSnap({...d,full_week:d.latest_week-2},'4984',t),null);
 assert.equal(lastSnap({...d,through_game:'2026-02-30T00:00:00Z'},'4984',t),null);
 for(const row of [[1,'KC',1,0,-1],[1,'<KC',1,0,0],[19,'KC',1,0,0],[1,'KC',0,0,0]])
   assert.equal(lastSnap({...d,rows:{'42':row}},'42',t),null);
});

test('qualified newer offensive box score does not pretend to supply exact snaps',()=>{
 const d1={...d,full_week:14,latest_week:15,latest_games:3,expected_latest_games:16,
  rows:{'42':[14,'KC',8,0,0]},box_actions:{'42':[15,'KC']}};
 const out=lastSnap(d1,'42',t);
 assert.deepEqual(out.newer,{week:15,team:'KC'});
 assert.equal(out.week,14);
 assert.equal(lastSnap({...d1,box_actions:{'42':[16,'KC']}},'42',t).newer,null);
});
