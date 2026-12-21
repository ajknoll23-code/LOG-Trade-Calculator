'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const root=path.resolve(__dirname,'../..');
const getScript=html=>[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(s=>s.includes('function submitPlayer')).split("\ndocument.getElementById('resetBtn')")[0];
const script=getScript(fs.readFileSync(path.join(root,'index.html'),'utf8'));
const league=JSON.parse(fs.readFileSync(path.join(root,'data/league_rosters.json')));
const mine=JSON.parse(fs.readFileSync(path.join(root,'data/my_roster.json')));
const names=['jauan jennings','tyreek hill','tua tagovailoa','aaron rodgers','daniel jones'];
function run(s,asOf,extra=''){
 const now=Date.parse(asOf);
 class D extends Date{constructor(...a){super(...(a.length?a:[now]));} static now(){return now;}}
 return vm.runInNewContext(s+`
 render=()=>{};mergeLeagueRosters(league);mergeLiveRoster(mine);
 for(const k of names){const p=PLAYER_DB[k];addPlayerAsset('A',titleCase(k),p.pos,p.age,p.role);}
 const p=PLAYER_DB['josh allen'];addPlayerAsset('B','Josh Allen',p.pos,p.age,p.role);
 const summary=JSON.stringify({prices:[...state.A,...state.B].map(x=>x.value),verdict:tradeVerdictTotals()});
 `+extra,{Date:D,league,mine,names,console:{warn(){},log(){}},assert,URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>null}});
}
test('actual asset add and rendered quote display all five verified contexts with identical FV and verdict',()=>{
 const results=run(script,'2026-12-20T22:00:00Z',`
 for(const a of state.A){
   assert(a.quoteSleeperId);
   assert.match(assetRowHTML('A',a), /data-trade-availability.+Not an FV adjustment/);
   assert.doesNotMatch(assetRowHTML('A',{...a,quoteKind:'what-if'}),/data-trade-availability/);
   assert.doesNotMatch(assetRowHTML('A',{...a,quoteSleeperId:'1'}),/data-trade-availability/);
 }
 assert.doesNotMatch(assetRowHTML('B',state.B[0]),/data-trade-availability/);
 summary;`);
 if(process.env.TRADE_AVAILABILITY_BASELINE)assert.equal(results,run(getScript(fs.readFileSync(process.env.TRADE_AVAILABILITY_BASELINE,'utf8')),'2026-12-20T22:00:00Z','summary;'));
});
test('newer contradictory signing or starting evidence suppresses, old evidence cannot undo suppression',()=>{
 run(script,'2026-12-21T22:00:00Z',`
 const a=state.A[0], j=state.A[4], t=Date.parse('2026-12-21T21:00:00Z')/1000;
 tradeRecordAvailabilityReceipt({player_id:'7049',team:'NYG'},'jauan jennings','WR',t);
 tradeRecordAvailabilityReceipt({player_id:'7049',team:null},'jauan jennings','WR',t-60);
 tradeRecordAvailabilityReceipt({player_id:'5870',team:'ATL',depth_chart_order:1},'daniel jones','QB',t);
 for(const x of [a,j])assert.doesNotMatch(assetRowHTML('A',x),/data-trade-availability/);`);
});
test('dated notes expire',()=>{
 run(script,'2026-12-28T00:00:00Z',`
 for(const a of state.A)assert.doesNotMatch(assetRowHTML('A',a),/data-trade-availability/);`);
});

test('contradictory same-timestamp receipts fail closed until a newer receipt resolves them',()=>{
 run(script,'2026-12-21T22:00:00Z',`
 const a=state.A[0], t=Date.parse('2026-12-21T21:00:00Z')/1000;
 const check=team=>tradeRecordAvailabilityReceipt({player_id:'7049',team},'jauan jennings','WR',t);
 check(null);check('NYG');check(null);
 assert.doesNotMatch(assetRowHTML('A',a),/data-trade-availability/);
 tradeRecordAvailabilityReceipt({player_id:'7049',team:null},'jauan jennings','WR',t+60);
 assert.match(assetRowHTML('A',a),/data-trade-availability/);`);
});

test('official Week 14–15 role context distinguishes current starter, backup, and IR without repricing',()=>{
 run(script,'2026-12-21T01:00:00Z',`
 const expected=[
  ['kirk cousins','1166',586,/remained ahead of Kyler Murray/],
  ['kyler murray','5849',3966,/returned|dressed|backup/],
  ['fernando mendoza','13269',2341,/Named starter after Las Vegas traded/],
  ['wandale robinson','8126',3902,/ruled him out for the rest of 2026/],
  ['jalen hurts','6904',5637,/Philadelphia put Hurts on IR/],
 ];
 for(const [key,id,fv,phrase] of expected){
  const p=PLAYER_DB[key];
  addPlayerAsset('B',titleCase(key),p.pos,p.age,p.role);
  const asset=state.B.at(-1);
  assert.equal(asset.quoteSleeperId,id);
  assert.equal(asset.value,fv);
  assert.match(assetRowHTML('B',asset),phrase);
 }
 const hurts=state.B.at(-1);
 const stamp=Date.parse('2026-12-21T00:59:00Z')/1000;
 tradeRecordAvailabilityReceipt({player_id:'6904',team:'PHI',injury_status:null},'jalen hurts','QB',stamp);
 assert.doesNotMatch(assetRowHTML('B',hurts),/Philadelphia put Hurts on IR/);
 const cousins=state.B.find(a=>a.quoteSleeperId==='1166');
 tradeRecordAvailabilityReceipt({player_id:'1166',team:'MIN',depth_chart_order:2},'kirk cousins','QB',stamp);
 assert.doesNotMatch(assetRowHTML('B',cousins),/remained ahead of Kyler Murray/);
 `);
});
