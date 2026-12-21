'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(process.argv[2] || 'index.html', 'utf8');
const script = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)].map(m=>m[1]).find(s=>s.includes('function submitPlayer(side)'));
assert(script, 'Trade Desk inline script not found');
const startup = "document.getElementById('resetBtn').addEventListener('click', clearCalculator);";
assert(script.includes(startup), 'Trade Desk startup boundary not found');
const suite = `
render = () => {}; // Keep the actual model and basket functions, not DOM initialization.
const key='kevin winston', other='trey mcbride';
const add=(side,k,p=PLAYER_DB[k])=>addPlayerAsset(side,titleCase(k),p.pos,p.age,p.role);
const a0=playerValueByKey(key), b0=playerValueByKey(other);
add('A',key);add('B',other);
const a=state.A[0], b=state.B[0];
const originalBasket=JSON.stringify([a,b]), verdict=JSON.stringify(tradeVerdictTotals());
assert.equal(a.quoteKind,'canonical');
assert.equal(a.value,a0);
assert.equal(b.value,b0);
const rows=(callback)=>Object.fromEntries([[key,a0],[other,b0]].map(([k,v])=>[k,{...callback(v),pos:PLAYER_DB[k].pos,sleeper_id:PACKAGE_UI_SLEEPER_IDS[k]}]));
VALUE_UNCERTAINTY={
  range_semantics:'sensitivity_envelope_v1_not_probability_interval',
  players:rows(v=>({center_value:v,range_low:v-30,range_high:v+30,relative_half_width:.02}))
};
MARKET_VALUE_STATUS='ready';
MARKET_VALUE={scale_semantics:'league_rank_quantile_mapped_to_trade_desk_points_v1',
  players:rows(v=>({fundamental_value:v,market_value:v+5}))};
FV_VOTE_ESTIMATE_STATUS='ready';
FV_VOTE_ESTIMATE={display_only:true,semantics:'fv_informed_preference_estimate_not_independent_market_price',
  players:rows(v=>({fundamental_value:v,fv_informed_estimate:v+4,ballot_appearances:4,distinct_voters:2}))};
const evidence=(a)=>[
  valueUncertaintyForPlayer(a.name,a.value,a),
  marketValueForPlayer(a.name,a.value,a),
  fvVoteEstimateRow(a.name,a.value,a),
];
assert(evidence(a).every(Boolean));
for(const [doc,n] of [[VALUE_UNCERTAINTY,0],[MARKET_VALUE,1],[FV_VOTE_ESTIMATE,2]]){
  const published=doc.players[key].pos;
  doc.players[key].pos='QB';
  assert.equal(evidence(a)[n],null,'matching FV cannot mask an unrelated position');
  doc.players[key].pos=published;
}
for(const [doc,n] of [[MARKET_VALUE,1],[FV_VOTE_ESTIMATE,2]]){
  const original=doc.players[key].sleeper_id;
  doc.players[key].sleeper_id='99999999';
  assert.equal(evidence(a)[n],null,'advertised exact evidence ID must match');
  doc.players[key].sleeper_id=original;
}
const originalEvidenceId=VALUE_UNCERTAINTY.players[key].sleeper_id;
VALUE_UNCERTAINTY.players[key].sleeper_id='99999999';
assert.equal(evidence(a)[0],null,'matching FV and position cannot mask the wrong Sleeper ID');
delete VALUE_UNCERTAINTY.players[key].sleeper_id;
assert.equal(evidence(a)[0],null,'unverified uncertainty ID fails closed');
assert.equal(tradeQuoteStaticProofId('josh allen','QB'),'4984');
assert.equal(tradeQuoteStaticProofId('kenneth walker','RB'),'8151');
assert.equal(tradeQuoteStaticProofId('jaylon jones','DB'),'11052');
assert.equal(tradeQuoteStaticProofId('byron murphy','DL'),'11668');
assert.equal(tradeQuoteStaticProofId('byron murphy','DB'),null);
VALUE_UNCERTAINTY.players[key].sleeper_id=originalEvidenceId;
assert(evidence(a).every(Boolean));
assert.equal(tradeRobustnessAssessment().status,'evaluated');
const p=PLAYER_DB[key];
// Fixture passes independently arriving roster metadata through the real merger.
mergeLeagueRosters({synced_at:1797456000,rosters:[{roster_id:1,team_name:'Fixture',
  starters:[{name:a.name,player_id:'12588',position:p.pos,age:23,birth_date:'2003-12-02'}]}]});
assert.equal(PLAYER_DB[key].age,23,'verified age fixture must load the same whole-year age');
assert.equal(PLAYER_DB[key].fv_age_sleeper_id,'12588');
// Change a governed production input in this private VM. The saved-quote
// assertion must not depend on the real player being a birthday behind when
// the fixtures start. No staged app inputs are modified.
assert(PROD_MULT[key]>.15);
PROD_MULT[key]*=1.18;
assert.notEqual(playerValueByKey(key),a0,'fixture production refresh must move the current quote');
assert(savedTradePlayerQuoteIsStale(a));
assert(!savedTradePlayerQuoteIsStale(b));
assert(evidence(a).every(x=>x===null));
assert(evidence(b).every(Boolean));
assert(!tradePlayerQuoteEvidenceAllowed(a));
assert.equal(tradeRobustnessAssessment().reason,'missing_or_stale_player_uncertainty');
assert.equal(packageMarketValueSummary([a],[b]).status,'partial');
assert.match(fvVotePackageLineHTML([a],[b]),/no partial total shown/);
assert.equal(JSON.stringify([a,b]),originalBasket);
assert.equal(JSON.stringify(tradeVerdictTotals()),verdict);
const pending={...a,quoteSleeperId:'99999999',id:'ambiguous'};
assert.equal(refreshableSavedTradePlayer(pending),null);
assert.equal(refreshSavedTradePlayerQuotes(),1);
const refreshed=state.A[0];
assert.equal(refreshed.id,a.id);
assert.equal(refreshed.quoteSleeperId,'12588');
assert.equal(refreshed.value,playerValueByKey(key));
assert.notEqual(refreshed.value,a0);
assert.equal(state.B[0],b);
assert.equal(refreshSavedTradePlayerQuotes(),0);

state.A=[];
add('A',key);const fresh=state.A[0];
assert.equal(fresh.value,playerValueByKey(key));
assert(!savedTradePlayerQuoteIsStale(fresh));
assert(evidence(fresh).every(x=>x===null),'published artifacts do not match the refreshed price');
PLAYER_DB[key].fv_age_sleeper_id='10';
assert(savedTradePlayerQuoteIsStale(fresh),'same-price stable-ID conflict invalidates evidence');
state.A=[];
add('A',key,{...PLAYER_DB[key],age:25});
const manual=state.A[0];
assert.equal(manual.quoteKind,'what-if');
assert(!savedTradePlayerQuoteIsStale(manual));
assert(evidence({...manual,value:a0}).every(x=>x===null),'coincidentally matching price does not make a what-if canonical');
state.A=[];
addPickAsset('A','2027',1,'mid');
assert(!savedTradePlayerQuoteIsStale(state.A[0]));
assert.equal(packageMarketValueSummary(state.A,state.B).status,'not-applicable');
assert.match(marketPackageLineHTML(packageMarketValueSummary(state.A,state.B)),/draft picks/);
console.log('PASS saved FV custody: refresh, artifact guards, unchanged basket/verdict, remove/re-add, stable ID, hypothetical');
`;
vm.runInNewContext(script.slice(0,script.indexOf(startup))+'\n'+suite,{assert,console,document:{getElementById:()=>null}});
