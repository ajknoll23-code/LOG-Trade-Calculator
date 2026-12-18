// node --test scripts/validation/trade_evidence_missing_numbers.test.cjs
const {test}=require('node:test');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const html=fs.readFileSync(process.env.TRADE_RESULT_INDEX||path.resolve(__dirname,'../../index.html'),'utf8');
const anchor="document.getElementById('resetBtn').addEventListener('click', clearCalculator);";
const script=[...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)].map(x=>x[1]).find(x=>x.includes(anchor));
function fixture(){
 return vm.runInNewContext(script.slice(0,script.indexOf(anchor))+`
   const key='josh allen',p=PLAYER_DB[key];
   const val=playerValueByKey(key),id=tradeQuoteStaticProofId(key,p.pos);
   const base={pos:p.pos,sleeper_id:id,fundamental_value:val};
   const use=(mv={},range={},votes={})=>{
     MARKET_VALUE_STATUS='ready';
     MARKET_VALUE={scale_semantics:'league_rank_quantile_mapped_to_trade_desk_points_v1',
       players:{[key]:{...base,market_value:val,market_rank:1,...mv}}};
     VALUE_UNCERTAINTY={range_semantics:'sensitivity_envelope_v1_not_probability_interval',
       players:{[key]:{...base,center_value:val,range_low:val-100,range_high:val+100,relative_half_width:.03,...range}}};
     FV_VOTE_ESTIMATE_STATUS='ready';
     FV_VOTE_ESTIMATE={semantics:'fv_informed_preference_estimate_not_independent_market_price',display_only:true,
       players:{[key]:{...base,fv_informed_estimate:val,ballot_appearances:1,distinct_voters:1,loo_max_abs_pct:1,...votes}}};
     return {market: marketValueForPlayer(key,val),range:valueUncertaintyForPlayer(key,val),votes:fvVoteEstimateRow(key,val),
       mhtml:marketValueHTML(key,val),rhtml:valueUncertaintyRangeHTML(key,val),vhtml:fvVoteEstimateHTML(key,val)};
   };
   this.api={use};
   this.api;`,
   {window:{location:{search:''}},URLSearchParams,localStorage:{getItem:()=>null},console:{warn(){},log(){},error(){}},
    document:{getElementById:()=>({style:{},dataset:{}})}});
}
test('missing values and bounds cannot become a measured numeric zero',()=>{
 const f=fixture();
 assert.ok(f.use().range);
 for(const broken of [null,undefined,'',false,'0',Number.NaN]){
   assert.equal(f.use({market_value:broken}).market,null);
   assert.equal(f.use({}, {range_low:broken}).range,null);
   assert.equal(f.use({}, {relative_half_width:broken}).range,null);
   assert.equal(f.use({}, {}, {fv_informed_estimate:broken}).votes,null);
   assert.equal(f.use({}, {}, {ballot_appearances:broken,distinct_voters:0}).votes,null);
 }
 assert.equal(f.use({}, {range_low:-1}).range,null);
 const genuine=f.use({market_value:0},{range_low:0,relative_half_width:0},{ballot_appearances:0,distinct_voters:0});
 assert.equal(genuine.market.market_value,0);
 assert.equal(genuine.range.range_low,0);
 assert.equal(genuine.votes.ballot_appearances,0);
});
test('optional missing evidence shows unavailable rather than invented percentages or rank',()=>{
 const f=fixture(), raw={provider_disagreement_component:0,history_sampling_component:0,availability_history_component:null};
 const x=f.use({market_rank:null},{signals:raw},{loo_max_abs_pct:null});
 assert.match(x.mhtml,/Market rank: n\/a/);
 assert.match(x.rhtml,/Projection disagreement: 0\.0%/);
 assert.match(x.rhtml,/Availability history: n\/a/);
 assert.match(x.vhtml,/Largest leave-one-voter-out movement: n\/a/);
});
