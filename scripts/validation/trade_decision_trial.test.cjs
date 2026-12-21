const assert=require('node:assert/strict');
const {test}=require('node:test');
const {market,receipts}=require('../../assets/log_trade_decision_trial');
const archived=require('../../data/trade_history.json');
const t=Date.UTC(2026,11,21), sides={A:[{id:'6794',name:'Justin Jefferson'}],B:[{id:null,name:'2027 first'}]};
const r=(n,at,year,round,extra=false)=>({transaction_id:String(110000000000+n),completed:at,league_season:'2026',sides:[
 {roster_id:1,received_players:[{player_id:'6794',name:'Justin Jefferson'},...(extra?[{player_id:'1',name:'Other'}]:[])],received_picks:[],received_faab:[]},
 {roster_id:2,received_players:[],received_picks:[{season:String(year),round,original_roster_id:n}],received_faab:[]}]});
test('only recent, strictly prior, distinct exact identity receipts',()=>{
 const same=r(1,t-1,2027,1);
 assert.deepEqual(receipts({trade_comps:[same,same,r(2,t+1,2027,2),r(3,t,2027,2),r(4,t-271*86400000,2027,3)]},'6794',t).map(a=>a.tx),[same.transaction_id]);
 assert.equal(receipts({trade_comps:[same]},'6795',t).length,0);
});
test('range requires multiple clean deals for the same draft year; bundles are visible but not priced',()=>{
 const rows=[r(1,t-4,2027,1),r(2,t-3,2027,2),r(3,t-2,2028,3),r(4,t-1,2027,4,true)];
 const a=market({trade_comps:rows},sides,t).players[0];
 assert.equal(a.count,4); assert.deepEqual(a.range,{low:1,high:2,n:2,year:2027});
 assert.equal(a.rows[0].solo,false);
 assert.equal(market({trade_comps:rows.slice(1)},sides,t).players[0].range,null);
});
test('does not manufacture ranges for an absent archive, custom or pick-only offer',()=>{
 assert.equal(market(null,sides,t).players.length,0);
 assert.equal(market(archived,{A:[{id:null}],B:[{id:null}]},t).players.length,0);
});
test('uses actual archived trades without the trade under test or later deals as evidence',()=>{
 let offers=0,matches=0,ranges=0;
 for(const trade of archived.trade_comps.filter(a=>a.league_season==='2026'&&a.sides.length===2)){
   const asOf=trade.created; if(!Number.isFinite(asOf))continue;
   const assets={A:trade.sides[0].received_players.map(p=>({id:p.player_id,name:p.name})),B:trade.sides[1].received_players.map(p=>({id:p.player_id,name:p.name}))};
   offers++;
   const out=market(archived,assets,asOf);
   if(out.players.some(p=>p.count))matches++;
   if(out.players.some(p=>p.range))ranges++;
   for(const p of out.players)for(const row of p.rows){
     assert.notEqual(row.tx,trade.transaction_id);assert(row.at<asOf);
   }
 }
 assert(offers>0);
 console.log(JSON.stringify({offers,matches,ranges}));
});
