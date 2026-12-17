// node --test scripts/validation/final_2027_draft_tiers.test.cjs
const assert=require('node:assert/strict');
const {test}=require('node:test');
const {Script}=require('node:vm');
const fs=require('node:fs'), path=require('node:path');
const root=path.resolve(__dirname,'../..');
const read=(env,p)=>fs.readFileSync(process.env[env]||path.join(root,p),'utf8');
const html=read('TRADE_RESULT_INDEX','index.html');
const receipt=JSON.parse(read('DRAFT_TIER_RECEIPT','data/draft_slot_projection.json'));
const ownership=JSON.parse(read('DRAFT_TIER_OWNERSHIP','data/draft_picks.json'));
const rosters=JSON.parse(read('DRAFT_TIER_ROSTERS','data/league_rosters.json'));
const baseline=process.env.TRADE_RESULT_BASELINE?read('TRADE_RESULT_BASELINE','index.html'):null;
function engine(source) {
  const cut=(a,b)=>{
    const l=source.indexOf(a),u=source.indexOf(b,l+1);
    assert.ok(l>=0&&u>l,'Missing '+a);
    return source.slice(l,u);
  };
  const stubs={console, document:{getElementById(){return {value:'2027:1:12',textContent:''};}}};
  const segments=[
    cut('const PICK_BASE =','/* Permanent regression test for the original-owner-vs-current-holder'),
    cut('function addPickAsset(','function removeAsset('),
    cut('function submitExactPick(','/* ---------- Data Integrity Suite'),
    cut('function escapeHtml(','function applyMatch('),
    cut('function titleCase(','/* Team names come straight from Sleeper users'),
    'const state={A:[],B:[]};let LEAGUE_ROSTERS={};function render(){};function uid(){return "fixture";}',
    "this.api={pickValue,pickSlotForSeason,pickSlotLabel,exactPickFormHTML,submitExactPick,addPickAsset,state,setup:(rows,teams)=>{TRADED_PICKS.splice(0,TRADED_PICKS.length,...normalizeLiveTradedPicks(rows));draftPickFeedState='fresh';DRAFT_PICKS_LAST_SYNCED=Date.now()/1000;LEAGUE_ROSTERS=teams;}};"
  ];
  return new Script(segments.join('\n')).runInNewContext(stubs);
}
const after=engine(html),before=baseline?engine(baseline):null;
test('locked 2027 role tiers match finalized 28-decision receipt; farther years stay mid',()=>{
  assert.equal(receipt.final_regular_season_lock.regular_season_decisions_per_roster,28);
  assert.equal(receipt.final_regular_season_lock.source_git_commit,'6f674d88fc1f75c1b3074a227859bdd676f4123e');
  assert.ok(receipt.standings_worst_to_best.every(r=>r.games_played===28));
  for(const [id,tier] of Object.entries(receipt.projection_by_roster_id)){
    assert.equal(after.pickSlotForSeason(Number(id),'2027'),tier);
    assert.equal(after.pickSlotForSeason(Number(id),'2028'),'mid');
    assert.equal(after.pickSlotForSeason(Number(id),'2029'),'mid');
  }
  assert.match(after.pickSlotLabel('2027','mid'),/Final regular-season tier: Mid/);
  assert.doesNotMatch(after.pickSlotLabel('2028','mid'),/Final regular-season/);
});
test('reprices exactly 12 of 216 and leaves the direct hypothetical pricing curve unchanged',{skip:!before},()=>{
  const diffs=[];
  for(const year of ['2027','2028','2029']){
    for(let id=1;id<=12;id++)for(let round=1;round<=6;round++){
      const old=before.pickValue(round,before.pickSlotForSeason(id,year),year);
      const now=after.pickValue(round,after.pickSlotForSeason(id,year),year);
      if(now!==old)diffs.push([year,id,round,now-old]);
    }
    for(let round=1;round<=6;round++)for(const tier of ['early','mid','late']){
      assert.equal(after.pickValue(round,tier,year),before.pickValue(round,tier,year));
    }
  }
  assert.equal(diffs.length,12);
  assert.ok(diffs.every(([year,id])=>year==='2027'&&[3,12].includes(id)));
  assert.deepEqual(diffs.filter(r=>r[2]===1),[['2027',3,1,418],['2027',12,1,-418]]);
});
test('exact pick entry applies current ownership and original-franchise final 2027 tier',()=>{
  const teams=Object.fromEntries(rosters.rosters.map(r=>[r.roster_id,{team_name:r.team_name}]));
  const event=ownership.traded_picks.find(r=>r.season==='2027'&&r.roster_id===12&&r.round===1);
  assert.equal(event.owner_id,8); // Committed reviewed ownership fixture.
  after.setup(ownership.traded_picks,teams);
  const form=after.exactPickFormHTML('A');
  assert.match(form,/value="2027:1:12"[^>]*>[^<]+late final standings tier/);
  assert.equal(after.submitExactPick('A'),true);
  const pick=after.state.A[0];
  assert.deepEqual([pick.originalRosterId,pick.currentOwnerId,pick.value],[12,8,4658]);
  assert.equal(after.addPickAsset('B','2027',1,'mid'),true);
  assert.equal(after.state.B[0].value,5076);
});
