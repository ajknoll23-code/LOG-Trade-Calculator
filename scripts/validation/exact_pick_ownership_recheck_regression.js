'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const html = fs.readFileSync(process.argv[2] || 'index.html', 'utf8');
const code = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)]
  .find(m=>m[1].includes('function submitExactPick(side)'))?.[1];
const start="document.getElementById('resetBtn').addEventListener('click', clearCalculator);";
assert(code?.includes(start));

const inputs = { 'exactPick-A': {value:''}, 'exactPick-B': {value:''} };
const queue = [];
let fetches = 0;
const fetch = async () => {
  fetches++;
  const data = queue.shift();
  if(!data) throw new Error('fixture request failed');
  return {ok:true,json:async()=>data};
};
const suite=`
(async()=>{
  render=()=>{};
  const now=Date.now()/1000;
  const season=PICK_SEASONS[0];
  LEAGUE_ROSTERS=Object.fromEntries(Array.from({length:12},(_,i)=>[i+1,{team_name:i===5?'New & Co.':'Team '+(i+1)}]));
  const create=(stamp,holder)=>({synced_at:stamp,traded_picks:[
    {season,round:1,roster_id:1,owner_id:holder,previous_owner_id:1}
  ]});
  queue.push(create(now-120,3));
  await syncDraftPicksFromGitHub();
  assert(draftPickOwnershipVerified());
  assert(exactPickFormHTML('A').includes('Recheck pick ownership'));
  inputs['exactPick-A'].value=exactPickKey(season,1,1);
  assert(submitExactPick('A'));
  const asset=state.A[0];
  const saved=JSON.stringify(asset);
  assert.equal(asset.currentOwnerId,3);
  assert.equal(savedExactPickNewOwner(asset),null);
  const initialFetchCount=getFetches();
  queue.push(create(now-60,6));
  const pending=syncDraftPicksFromGitHub();
  assert.equal(syncDraftPicksFromGitHub(),pending);
  assert.equal(savedExactPickNewOwner(asset),null,'Never infer owner while refreshing');
  await pending;
  assert.equal(getFetches(),initialFetchCount+1);
  assert.equal(savedExactPickNewOwner(asset),'New & Co.');
  assert.match(assetRowHTML('A',asset),/Pick now held by New &amp; Co\. · saved FV unchanged/);
  assert.match(assetRowHTML('A',asset),/owned by Team 3 at add time/);
  assert.equal(JSON.stringify(asset),saved);
  assert.equal(sideTotal('A'),asset.value);
  assert.equal(exactPickOwnerGroups().find(g=>g.owner==='New & Co.').picks.find(p=>p.pickKey===asset.pickKey).value,asset.value);
  // Same-time contradiction ignored; older, failed and scope-invalid checks
  // must not imply a newly verified holder.
  queue.push(create(now-60,7));
  await syncDraftPicksFromGitHub();
  assert.equal(savedExactPickNewOwner(asset),'New & Co.');
  queue.push(create(now-90,7));
  await syncDraftPicksFromGitHub();
  assert(!draftPickOwnershipVerified());
  assert.equal(savedExactPickNewOwner(asset),null);
  assert(exactPickFormHTML('A').includes('Recheck pick ownership'));
  queue.push(create(now-50,99));
  await syncDraftPicksFromGitHub();
  assert.equal(savedExactPickNewOwner(asset),null);
  queue.push(create(now-40,6));
  await syncDraftPicksFromGitHub();
  assert.equal(savedExactPickNewOwner(asset),'New & Co.');
  await syncDraftPicksFromGitHub();
  assert.equal(savedExactPickNewOwner(asset),null);
  assert.equal(JSON.stringify(asset),saved);
  console.log('PASS exact-pick recheck from actual form: strictly newer owner, immutable saved quote, escaped label, fail-closed fallback');
})()
`;
vm.runInNewContext(code.split(start)[0]+suite,{assert,inputs,queue,getFetches:()=>fetches,fetch,console:{log:console.log,warn(){}},document:{getElementById:id=>inputs[id]}},{timeout:10000})
.catch(err=>{console.error(err);process.exitCode=1;});
