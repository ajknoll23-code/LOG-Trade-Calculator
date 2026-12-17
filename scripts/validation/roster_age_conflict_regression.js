'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(process.argv[2] || 'index.html', 'utf8');
const inline = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)]
  .find(m=>m[1].includes('function mergeLiveRoster(data)'))?.[1];
const startup = "document.getElementById('resetBtn').addEventListener('click', clearCalculator);";
assert(inline && inline.includes(startup), 'Trade Desk test startup boundary not found');
const suite=`
const expect=(have,want)=>assert.strictEqual(have,want);
const key='tyreek hill', canon={...PLAYER_DB[key]};
const real={name:'Tyreek Hill',position:'WR',fantasy_positions:['WR'],team:null,age:31,birth_date:'1994-03-01',status:'Active',injury_status:'Sus',player_id:'3321'};
const time=Date.parse('2026-12-16T21:28:57.950Z')/1000;
const clock=Date.now;
Date.now=()=>Date.parse('2026-12-17T13:50:00Z');
const roster=(p)=>({roster_id:11,team_name:'Demo',starters:[],bench:[p],taxi:[],reserve_ir:[]});
const merge=(scope,p,syncedAt)=>{
  PLAYER_DB[key]={...canon};
  const data=roster(p);data.synced_at=syncedAt;
  if(scope==='personal') mergeLiveRoster(data);
  else mergeLeagueRosters({rosters:[data],synced_at:syncedAt});
  return PLAYER_DB[key];
};
for(const scope of ['personal','league']){
  expect(canon.age,32);
  const result=merge(scope,real,time);
  expect(result.age,32);
  expect(result.birth_date,'1994-03-01');
  expect(result.fv_age_sleeper_id,'3321');
  expect(result.injury,'Sus');
  // This test checks age custody, not an immutable production input. Exact
  // price changes are checked separately by the scoped release allowlist.
  const age32Quote=playerValue('WR',32,canon.role,key,'3321');
  const age31Quote=playerValue('WR',31,canon.role,key,'3321');
  const age31WhatIf=playerValue('WR',31,canon.role,key);
  assert.ok(age31Quote>age32Quote,'Test ages must yield distinct quotes');
  expect(playerValueByKey(key),age32Quote);
  expect(age31WhatIf,age31Quote);
  expect(merge(scope,{...real,age:32},time).age,32);
  expect(merge(scope,real,Date.parse('2026-02-28T23:59:59.999Z')/1000).age,31); // Before birthday.
  expect(playerValueByKey(key),age31Quote);
  expect(merge(scope,real,Date.parse('2026-03-01T00:00:00.000Z')/1000).age,32); // UTC birthday.
  expect(merge(scope,real,undefined).age,31);
  expect(merge(scope,real,time*1000).age,31); // Milliseconds misrepresented as seconds.
  expect(merge(scope,real,Date.parse('2027-12-16')/1000).age,31); // Future timestamp.
  expect(merge(scope,{...real,player_id:'99999'},time).age,31);
  expect(merge(scope,{...real,birth_date:'1994-02-30'},time).age,31);
  expect(merge(scope,{...real,birth_date:'1995-03-01'},time).age,31);
  expect(merge(scope,{...real,position:'RB'},time).age,31);
  const other={...real,name:'Fixture Other',player_id:'99999'};
  merge(scope,other,time);
  expect(PLAYER_DB['fixture other'].age,31); // Never a blanket date-derived age policy.
}
Date.now=clock;
console.log('PASS personal and league roster merges: reviewed age conflict only, dated UTC evidence, unrelated and what-if ages unchanged');
`;
vm.runInNewContext(inline.split(startup)[0]+suite,{assert,console},{timeout:10000});
