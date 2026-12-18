// node --test scripts/validation/trade_diagnostics_display.test.cjs
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {resolve} = require('node:path');
const {test} = require('node:test');
const {runInNewContext} = require('node:vm');

const src = readFileSync(process.env.TRADE_RESULT_INDEX || resolve(__dirname, '../../index.html'),'utf8');
const extract = (from,to) => {
  const start = src.indexOf(from), end = src.indexOf(to,start+1);
  assert.ok(start >= 0 && end > start);
  return src.slice(start,end);
};

test('raw IDP scenarios distinguish swaps, ties and unchanged direction from either side', () => {
  const wrap = {innerHTML:''};
  const state = {myTeamSide:'A'};
  const api = runInNewContext(
    extract('function sideTotal(side){','/* PACKAGE_ADJUSTMENT_PRODUCTION_V1') +
    extract('function renderSensitivity(){','/* ---------- Keep/Trade/Cut Engine') +
    '\n({ renderSensitivity })',
    {state,document:{getElementById:()=>wrap},POSITION_WEIGHT:{LB:1,DB:1,DL:1}}
  );
  const row = (pos,value) => ({type:'player',pos,value});
  for (const [a,b,note] of [
    [1000,1000,'The side ahead on raw FV changes'],
    [1000,1100,'One scenario ties on raw FV'],
    [1000,900,'One scenario ties on raw FV'],
    [1000,850,null],
    [1000,1150,null]
  ]) {
    state.A=[row('LB',a)]; state.B=[row('QB',b)];
    for (const side of ['A','B']) {
      state.myTeamSide=side;
      api.renderSensitivity();
      assert.match(wrap.innerHTML,/Raw FV only, before any Package Adjustment/);
      if (!note) assert.doesNotMatch(wrap.innerHTML,/⚠/);
      else assert.ok(wrap.innerHTML.includes(note), `Expected "${note}" in ${a}:${b}, viewing as Side ${side}`);
    }
  }
  state.A=[]; api.renderSensitivity();
  assert.equal(wrap.innerHTML,'');
});

test('Roster Strength lists origins for distinct picks and never promotes a timestamp into verified picks', () => {
  const wrap = {innerHTML:''};
  const state = {teamConfirmed:false,rosterStrengthExpanded:'2'};
  const oak = {season:'2027',round:1,slot:'early',origin:'Oak <FC>',value:6132};
  const bay = {...oak,origin:'Bay FC'};
  const teams = [{rosterId:'2',teamName:'Beach FC',total:13500,players:[],picks:[oak,bay]}];
  let groups = [{picks:[oak,bay]}];
  const api = runInNewContext(
    extract('function renderRosterStrength(){','let state = {') + '\n({ renderRosterStrength })',
    {state,LEAGUE_ROSTERS:{2:{}},document:{getElementById:()=>wrap},
      exactPickOwnerGroups:()=>groups,computeRosterStrength:()=>teams,
      draftPickOwnershipVerified:()=>true,MY_ROSTER_ID:null,
      pickSlotLabel:(_,slot)=>slot,escapeHtml:v=>String(v).replace(/</g,'&lt;').replace(/>/g,'&gt;')}
  );
  api.renderRosterStrength();
  assert.match(wrap.innerHTML,/via Oak &lt;FC&gt;/);
  assert.match(wrap.innerHTML,/via Bay FC/);
  assert.match(wrap.innerHTML,/Includes picks/);
  groups=[]; teams[0].picks=[]; state.rosterStrengthExpanded=null;
  api.renderRosterStrength();
  assert.match(wrap.innerHTML,/Pick values are excluded/);
  assert.doesNotMatch(wrap.innerHTML,/Includes picks|0-pick/);
});

test('remove controls expose asset name and side and escape names in the attribute', () => {
  assert.ok(src.includes('aria-label="Remove ${escapeHtml(a.name)} from Side ${escapeHtml(side)}"'));
});
