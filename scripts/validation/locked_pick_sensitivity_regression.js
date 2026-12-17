'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(process.argv[2] || 'index.html', 'utf8');
const inline = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)]
  .find(m => m[1].includes('function submitExactPick(side)'))?.[1];
const startup = "document.getElementById('resetBtn').addEventListener('click', clearCalculator);";
assert(inline && inline.includes(startup), 'Trade Desk test startup boundary not found');
const elements = new Map();
function getElementById(id) {
  if (!elements.has(id)) elements.set(id,{value:'',innerHTML:'',style:{},setAttribute(){}});
  return elements.get(id);
}
const suite = `
render=()=>{};
const input=id=>document.getElementById(id);
const expect=(x,y)=>assert.strictEqual(x,y);
const reset=()=>{state.A=[];state.B=[];};
const final= DRAFT_SLOT_FINAL_REGULAR_SEASON;
const next=String(Number(final)+1);
// Fixture sets a 12-roster league with two current standings anchors and a
// transferred late pick. Use the same form handlers as Add League Pick and
// Add Hypothetical Pick, not hand-built exact assets.
DRAFT_SLOT_APPLIES_TO_SEASON=final;
PICK_SEASONS.splice(0,PICK_SEASONS.length,final,next);
Object.keys(DRAFT_SLOT_PROJECTION).forEach(id=>delete DRAFT_SLOT_PROJECTION[id]);
Object.assign(DRAFT_SLOT_PROJECTION,{1:'early',2:'early',3:'early',4:'early',
    5:'mid',6:'mid',7:'mid',8:'mid',9:'late',10:'late',11:'late',12:'late'});
LEAGUE_ROSTERS=Object.fromEntries(Array.from({length:12},(_,i)=>[i+1,{team_name:'Team '+(i+1)}]));
TRADED_PICKS=[{season:final,round:1,roster_id:12,owner_id:1}];
DRAFT_PICKS_LAST_SYNCED=Date.now()/1000;
draftPickFeedState='fresh';
function exact(side,year,round,id){
  input('exactPick-'+side).value=exactPickKey(year,round,id);
  expect(submitExactPick(side),true);
  return state[side].at(-1);
}
function fake(side,year,round,slot){
  input('pyyear-'+side).value=year;
  input('pyround-'+side).value=String(round);
  input('pyslot-'+side).value=slot;
  submitPick(side);
  return state[side].at(-1);
}
if (!DRAFT_SLOT_LAST_UPDATED) throw new Error('fixture requires a final standings release date');
const early=exact('A',final,1,1);
const late=exact('B',final,1,12);
expect(early.value,pickValue(1,'early',final));
expect(late.value,pickValue(1,'late',final));
expect(late.currentOwnerId,1);
for(const a of [early,late]){
 const r=tradeRobustnessPickEnvelope(a);
 expect(r.range_low,a.value);
 expect(r.range_high,a.value);
 expect(r.range_semantics,'fixed_final_regular_season_tier');
}
expect(tradeRobustnessAssessment().outcome,'robust');
expect(tradeRobustnessAssessment().fixedPickCount,2);
expect(tradeRobustnessAssessment().witness,null);
renderTradeRobustness();
assert(input('tradeRobustnessLine').innerHTML.includes('Final tiers held fixed'));
assert(!input('tradeRobustnessLine').innerHTML.includes('Includes draft-slot ranges'));
assert(input('tradeRobustnessLine').innerHTML.includes('Not a probability'));
expect(tradeRobustnessPickEnvelope({...late,pickKey:exactPickKey(final,1,1)}),null);
expect(tradeRobustnessPickEnvelope({...late,originalRosterId:99}),null);
expect(tradeRobustnessPickEnvelope({...late,originalRosterId:undefined}),null);
expect(tradeRobustnessPickEnvelope({...late,pickKey:null}),null);
expect(tradeRobustnessPickEnvelope({...late,value:late.value+1}),null);
expect(tradeRobustnessPickEnvelope({...late,name:late.name.replace(final,next),value:pickValue(1,'late',next)}),null);
expect(tradeRobustnessPickEnvelope({...late,name:late.name.replace('late','early'),value:early.value}),null);
reset();
fake('A',final,1,'early');fake('B',final,1,'late');
expect(tradeRobustnessAssessment().outcome,'flipped_direction');
expect(tradeRobustnessAssessment().variablePickCount,2);
renderTradeRobustness();
assert(input('tradeRobustnessLine').innerHTML.includes('Includes draft-slot ranges'));
assert(!input('tradeRobustnessLine').innerHTML.includes('Final tiers held fixed'));
reset();
exact('A',final,1,1);fake('B',final,1,'late');
expect(tradeRobustnessAssessment().fixedPickCount,1);
expect(tradeRobustnessAssessment().variablePickCount,1);
renderTradeRobustness();
assert(input('tradeRobustnessLine').innerHTML.includes('Includes draft-slot ranges · Final tiers held fixed'));
reset();
const future=exact('A',next,1,12);
assert(tradeRobustnessPickEnvelope(future).range_low < future.value);
assert(tradeRobustnessPickEnvelope(future).range_high > future.value);
expect(tradeRobustnessPickEnvelope(exact('A',final,5,1)),null);
reset();
exact('A',final,1,1);
// Synthetic player is identity-backed in this VM; the production
// calculator has no Fixture Player record. A pick-envelope test must not
// rely on a same-price evidence row with no person/position proof.
PLAYER_DB['fixture player']={pos:'WR',age:25,role:'Starter',fv_age_sleeper_id:'99904'};
state.B=[{type:'player',name:'Fixture Player',value:early.value*.8,pos:'WR',quoteSleeperId:'99904'}];
VALUE_UNCERTAINTY={range_semantics:'sensitivity_envelope_v1_not_probability_interval',players:{
  'fixture player':{center_value:state.B[0].value,pos:'WR',sleeper_id:'99904',range_low:early.value*.7,
  range_high:early.value*1.2,relative_half_width:.4}}};
expect(tradeRobustnessAssessment().outcome,'flipped_direction');
expect(tradeRobustnessAssessment().witness.point.A[0],early.value);
expect(tradeRobustnessAssessment().playerCount,1);
console.log('PASS actual pick form handlers: fixed exact final, mixed player/hypothetical/future, invalid claims, R5 exclusion, honest scope');
`;
vm.runInNewContext(inline.split(startup)[0] + suite, {assert,console,document:{getElementById}}, {timeout:10000});
