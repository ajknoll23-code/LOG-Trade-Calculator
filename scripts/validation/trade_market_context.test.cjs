'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const root=path.resolve(__dirname,'../..');
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const logic=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(s=>s.includes('function submitPlayer')).split("\ndocument.getElementById('resetBtn')")[0];
const league=JSON.parse(fs.readFileSync(path.join(root,'data/league_rosters.json')));
const mine=JSON.parse(fs.readFileSync(path.join(root,'data/my_roster.json')));
const finding=require(path.join(root,'assets/log_trade_market_context.js'));
const date='2026-12-21T01:00:00Z';
// Exact Dec 20 reviewed receipts are immutable historical evidence. A later
// roster/role/price refresh must not be forced back to those obsolete quotes.
// Emulate only the canonical quote lookup in the test VM; production prices,
// receipt rows, and the stale-quote gate remain untouched.
const receiptPrices={'tyreek hill':2329,'kirk cousins':586,'justin jefferson':3663,'joe burrow':4648,'brock purdy':4902};
function run(extra,asOf=date,active=true,replay=true){
 const now=Date.parse(asOf);
 class D extends Date{constructor(...a){super(...(a.length?a:[now]));} static now(){return now;}}
 return vm.runInNewContext(logic+`
 render=()=>{};mergeLeagueRosters(league);mergeLiveRoster(mine);
 for(const key of ['tyreek hill','kirk cousins','josh allen']){
   const p=PLAYER_DB[key];addPlayerAsset(key==='josh allen'?'B':'A',titleCase(key),p.pos,p.age,p.role);
 }
 const [hill,cousins]=state.A,allen=state.B[0];
 const livePrice=playerValueByKey;
 if(replay){
   playerValueByKey=(key)=>Object.hasOwn(receiptPrices,key)?receiptPrices[key]:livePrice(key);
   for(const a of [hill,cousins])a.value=receiptPrices[normalizeName(a.name)];
 }
 `+extra,{Date:D,league,mine,replay,receiptPrices,console:{warn(){},log(){}},assert,URLSearchParams,
  window:{location:{search:''},...(active?{logTradeMarketFinding:finding}:{})},document:{getElementById:()=>null}});
}
test('actual saved assets display both directions only where the two outside boards agree',()=>{
 run(`
 assert.match(assetRowHTML('A',hill),/Outside market ranks lower/);
 assert.match(assetRowHTML('A',cousins),/Outside market ranks higher/);
 assert.match(assetRowHTML('A',hill),/FantasyCalc/);
 assert.match(assetRowHTML('A',hill),/StatChasers/);
 assert.match(assetRowHTML('A',hill),/Dec 20 snapshot · no FV change/);
 assert.doesNotMatch(assetRowHTML('B',allen),/data-trade-market-check/);`);
});
test('no note on changed/saved prices, what-if asset, wrong ID or role, or unresolved canonical quote',()=>{
 run(`
 for(const diff of [{value:hill.value+1},{quoteKind:'what-if'},{quoteSleeperId:'1'},{pos:'RB'},
    {provisionalRosterFV:true},{name:'Tyreek Smith'}]){
   assert.doesNotMatch(assetRowHTML('A',{...hill,...diff}),/data-trade-market-check/);
 }`);
});
test('receipt cannot be used before capture or at/after expiry',()=>{
 for(const d of ['2026-12-21T00:48:29Z','2026-12-25T07:00:00Z'])run(`
  assert.doesNotMatch(assetRowHTML('A',hill),/data-trade-market-check/);
 `,d);
});
test('removing the advisory leaves FV and package verdict figures identical',()=>{
 const get=`
 for(const a of [...state.A,...state.B])assetRowHTML('A',a);
 JSON.stringify({A:state.A.map(a=>a.value),B:state.B.map(a=>a.value),verdict:tradeVerdictTotals()});`;
 assert.equal(run(get),run(get,date,false));
});

test('a genuine elite-tier disagreement can appear even without a 25-percentile gap',()=>{
 const one=`
 for(const [name,expected] of [['Justin Jefferson',3663],['Joe Burrow',4648],['Brock Purdy',4902]]){
  const key=normalizeName(name),p=PLAYER_DB[key];
  addPlayerAsset('A',name,p.pos,p.age,p.role);
  const a=state.A.at(-1);
  a.value=expected;
  assert.equal(a.value,playerValueByKey(key));
  assert.equal(savedTradePlayerQuoteIsStale(a),false);
  assert.match(assetRowHTML('A',a),/Outside market ranks higher \\(tier gap\\)/);
 }
 `;
 run(one,'2026-12-21T01:45:00Z');
 run(`
 const p=PLAYER_DB['justin jefferson'];
 addPlayerAsset('B','Justin Jefferson',p.pos,p.age,p.role);
 const a=state.B.at(-1);
 a.value=receiptPrices['justin jefferson'];
 assert.doesNotMatch(assetRowHTML('B',a),/data-trade-market-check/);`,'2026-12-21T00:59:00Z');
});

test('historical receipt never overrides current canonical quote or expires into a present-day claim',()=>{
 run(`
  const past={...hill,value:receiptPrices['tyreek hill']};
  if(hill.value!==past.value){
    assert.equal(savedTradePlayerQuoteIsStale(past),true);
    assert.doesNotMatch(assetRowHTML('A',past),/data-trade-market-check/);
    assert.doesNotMatch(assetRowHTML('A',hill),/data-trade-market-check/);
  }
  assert.doesNotMatch(assetRowHTML('A',cousins),/data-trade-market-check/);
 `, '2026-12-29T12:00:00Z',true,false);
});
