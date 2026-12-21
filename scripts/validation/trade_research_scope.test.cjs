// node --test scripts/validation/trade_research_scope.test.cjs
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const path=require('node:path');
const {runInNewContext}=require('node:vm');
const {test}=require('node:test');

const source=readFileSync(process.env.TRADE_RESULT_INDEX||path.resolve(__dirname,'../../index.html'),'utf8');
const end=source.indexOf('/* ---------- Position Leaders ----------');
const begin=source.indexOf('function tradeResearchTeams(){');
const start=begin<0 ? source.indexOf('function findBuriedTalent(posFilter, limit){') : begin;
assert.ok(start>0 && end>start);

test('trade research applies a neutral scope until a team is explicitly selected',()=>{
  const n={innerHTML:''};
  const state={targetFilter:'WR',targetScanRun:true,teamConfirmed:false};
  const g={MY_ROSTER_ID:1, state, document:{getElementById:()=>n},
    LEAGUE_ROSTERS:{1:{team_name:'Default Club',players:[{key:'top',slot:'bench'}]},
      2:{team_name:'Selected <Club>',players:[{key:'medium',slot:'taxi'}]},
      3:{team_name:'Third Club',players:[{key:'low',slot:'reserve_ir'}]}},
    LEAGUE_ROSTERS_SOURCE_STAMP:1797606000,
    PLAYER_DB:Object.fromEntries(['top','medium','low'].map(key=>[key,{pos:'WR',age:25,role:'Starter'}])),
    playerValueByKey:key=>({top:4100,medium:3000,low:1250})[key],
    titleCase:v=>v,displayPlayerAge:()=>25,
    tradeObservedUsageHTML:(key,pos)=>'<span data-test-usage>'+key+' '+pos+'</span>',
    escapeHtml:v=>String(v).replace(/</g,'&lt;').replace(/>/g,'&gt;')};
  const api=runInNewContext(source.slice(start,end)+'\n({findBuriedTalent,findWeakestTeams,renderFindTargets})',g);
  const keys=()=>Array.from(api.findBuriedTalent('WR',10),r=>r.key);
  const clubs=()=>Array.from(api.findWeakestTeams('WR'),r=>r.team);

  assert.deepEqual(keys(),['top','medium']);
  assert.equal(clubs().length,3);
  api.renderFindTargets();
  assert.match(n.innerHTML,/All 3 teams/);
  assert.match(n.innerHTML,/roster snapshot:/);
  assert.match(n.innerHTML,/not NFL roles or player availability/);
  assert.match(n.innerHTML,/Lowest top-three FV at WR/);

  g.MY_ROSTER_ID=2;
  state.teamConfirmed=true;
  assert.deepEqual(keys(),['top']);
  assert.deepEqual(clubs(),['Third Club','Default Club']);
  api.renderFindTargets();
  assert.match(n.innerHTML,/2 other teams · excluding Selected &lt;Club&gt;/);
  assert.match(n.innerHTML,/Scan League \(2 teams\)/);
});
