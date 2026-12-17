'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync(process.argv[2]||'index.html','utf8');
const script=[...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)]
  .map(m=>m[1]).find(s=>s.includes('function renderRosterStrength()'));
const startup="document.getElementById('resetBtn').addEventListener('click', clearCalculator);";
assert(script&&script.includes(startup),'Trade Desk test entry not found');
const host={innerHTML:''};
const suite=`
LEAGUE_ROSTERS=Object.fromEntries(Array.from({length:12},(_,i)=>[i+1,{
  team_name:'Fixture '+(i+1), players:i===0?[{key:'abdul carter'}]:[],
}]));
const season=DRAFT_SLOT_FINAL_REGULAR_SEASON;
const transfer={season,round:1,roster_id:12,owner_id:8,previous_owner_id:12};
const validTier=pickSlotForSeason(12,season), validValue=pickValue(1,validTier,season);
DRAFT_PICKS_LAST_SYNCED=Date.now()/1000;
draftPickFeedState='fresh';
const setPicks=(...rows)=>TRADED_PICKS.splice(0,TRADED_PICKS.length,...rows);
const playerSum=t=>t.players.reduce((acc,x)=>acc+x.val,0);
const sumPicks=ts=>ts.reduce((acc,x)=>acc+x.picks.length,0);
setPicks(transfer);
const valid=computeRosterStrength();
assert.equal(valid.length,12);
assert.equal(sumPicks(valid),12*PICK_SEASONS.length*PICK_ROUNDS.length);
assert.equal(valid.find(t=>Number(t.rosterId)===8).picks.find(x=>x.pickKey===season+':1:12').value,validValue);
assert.equal(valid.find(t=>Number(t.rosterId)===12).picks.some(x=>x.pickKey===season+':1:12'),false);
assert(valid.every(t=>t.total===playerSum(t)+t.picksTotal));
renderRosterStrength();
assert.doesNotMatch(host.innerHTML,/Player values only/);
function playerOnly(){
  assert.equal(exactPickOwnerGroups().length,0);
  const teams=computeRosterStrength();
  assert(teams.every(t=>t.picks.length===0&&t.picksTotal===0&&t.total===playerSum(t)),
    'All team totals must exclude picks while exact ownership is invalid');
  renderRosterStrength();
  assert.match(host.innerHTML,/Player values only · pick ownership unverified/);
}
setPicks({...transfer,owner_id:13});
playerOnly(); // Unowned in this league: the old totals silently lost the pick.
setPicks(transfer,{season,round:2,roster_id:13,owner_id:8,previous_owner_id:13});
playerOnly(); // Unknown origin: old totals silently added a nonexistent asset.
setPicks(transfer);
const last=LEAGUE_ROSTERS[12];delete LEAGUE_ROSTERS[12];
playerOnly();
LEAGUE_ROSTERS[12]=last;
draftPickFeedState='stale';
playerOnly();
draftPickFeedState='fresh';
assert.deepEqual(JSON.stringify(computeRosterStrength()),JSON.stringify(valid));
console.log('PASS Roster Strength shares the exact ownership book: valid full coverage; unknown holder/origin, incomplete rosters and stale snapshot fail closed');
`;
vm.runInNewContext(script.slice(0,script.indexOf(startup))+'\n'+suite,
  {assert,console,host,document:{getElementById:id=>id==='rosterStrengthWrap'?host:null}});
