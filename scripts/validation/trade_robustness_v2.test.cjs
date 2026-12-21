// node --test scripts/validation/trade_robustness_v2.test.cjs
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {test}=require('node:test');
const {Script}=require('node:vm');
const html=fs.readFileSync(process.env.TRADE_RESULT_INDEX||path.resolve(__dirname,'../../index.html'),'utf8');
const segment=(a,b)=>{
  const i=html.indexOf(a),j=html.indexOf(b,i+1);
  assert.ok(i>=0&&j>i,'Missing source anchor '+a);
  return html.slice(i,j);
};
const ranges=new Map();
const state={A:[],B:[]};
let calls=0, explodeAt=0;
let node;
const anchor={insertAdjacentElement(_where,child){node=child;}};
const stubs={state,PICK_SEASONS:['2027','2028'],
  valueUncertaintyForPlayer(name){return ranges.get(name)||null;},
  escapeHtml:String,
  document:{getElementById(id){return id==='tradeRobustnessLine'?node:anchor;},
    createElement(){return {style:{},setAttribute(){}};}},
  countVerdict(){calls++;if(calls===explodeAt)throw Error('Forced verdict failure');}
};
const pricing=segment('const PICK_BASE =','/* Real pick ownership');
const pkg=segment('function sideTotal(side){','function renderPackageAdjustment(')
  .replace('function tradeVerdictTotals(){','function tradeVerdictTotals(){ countVerdict();');
const robustness=segment('function tradeRobustnessVerdictClass(','function syncValueUncertaintyFromGitHub(');
const finalSeason=segment('const DRAFT_SLOT_FINAL_REGULAR_SEASON =','\n');
const api=new Script(pricing+finalSeason+';\n'+pkg+robustness+
  '\nthis.api={tradeRobustnessAssessment,renderTradeRobustness,tradeRobustnessPickEnvelope,pickValue};').runInNewContext(stubs);
const player=(name,value,low,high)=>{
  if(low!==undefined)ranges.set(name,{range_low:low,range_high:high});
  return {name,value,type:'player',pos:'WR'};
};
const pick=(round,slot,year='2027')=>({type:'pick',name:year+' Rd '+round+' ('+slot+')',value:api.pickValue(round,slot,year)});
const set=(a,b)=>{state.A=a;state.B=b;calls=0;explodeAt=0;};

test('false robust consolidation is witnessed as fragile, with honest UI and unchanged assets',()=>{
  const a=[player('witnessA',5000,4500,5500)], b=[
    player('witnessB1',2700,2430,2970),player('witnessB2',2200,1980,2420)];
  set(a,b);
  const r=api.tradeRobustnessAssessment();
  assert.equal(r.centerVerdict.side,'A');
  assert.equal(r.centerTotals.A,8371.169300043479);
  assert.equal(r.outcome,'flipped_direction');
  assert.equal(r.robust,false);
  assert.equal(r.witness.totals.A,4500);
  assert.equal(r.witness.totals.B,4850);
  assert.equal(r.witness.totals.packageAdjustment,null);
  assert.equal(state.A,a);assert.equal(state.B,b);
  assert.deepEqual([...a,...b].map(x=>x.value),[5000,2700,2200]);
  api.renderTradeRobustness();
  assert.match(node.innerHTML,/Sensitivity Fragile/);
  assert.match(node.innerHTML,/scenario favors Side B/);
  assert.match(node.innerHTML,/package adjustment no longer applies/);
});

test('certifies a one-for-one, a narrow guaranteed premium, and supported R1–R4 picks without scanning',()=>{
  for(const [a,b] of [
    [[player('straightA',6000,5400,6600)],[player('straightB',3900,3510,4290)]],
    [[player('tightA',5000,4990,5010)],[player('tightB1',3200,3194,3206),player('tightB2',3100,3094,3106)]],
    [[pick(1,'early')],[pick(3,'mid')]]
  ]){
    set(a,b);const result=api.tradeRobustnessAssessment();
    assert.equal(result.outcome,'robust');assert.equal(calls,1);assert.equal(result.witness,null);
  }
  assert.equal(api.tradeRobustnessAssessment().containsPick,true);
  api.renderTradeRobustness();
  assert.match(node.innerHTML,/full range/);
  assert.match(node.innerHTML,/Includes draft-slot ranges/);
});

test('a large inconclusive package is unproven with bounded trials and no stale fragile copy',()=>{
  set([player('bigA',9000,8500,9500)],
      Array.from({length:20},(_,i)=>player('bigB'+i,600,540,660)));
  assert.equal(api.tradeRobustnessAssessment().outcome,'unproven');
  assert.ok(calls<=21,'center plus at most 20 large-trade trials');
  api.renderTradeRobustness();
  assert.match(node.innerHTML,/Sensitivity Unproven/);
  assert.doesNotMatch(node.innerHTML,/Sensitivity Robust|Sensitivity Fragile/);
});

test('a losing corner can make the trade fair without reversing it',()=>{
  set([player('softA',5000,4500,5500)],[player('softB',4000,3800,4300)]);
  assert.equal(api.tradeRobustnessAssessment().outcome,'softened_to_fair');
  api.renderTradeRobustness();
  assert.match(node.innerHTML,/scenario makes the trade fair/);
});

test('fair center, unsupported picks and missing ranges retain existing unavailable behavior',()=>{
  set([player('fairA',5000,4900,5100)],[player('fairB',5000,4900,5100)]);
  assert.equal(api.tradeRobustnessAssessment().status,'center_fair');
  set([pick(1,'early')],[pick(5,'mid')]);
  assert.equal(api.tradeRobustnessAssessment().reason,'unsupported_or_stale_pick_sensitivity');
  set([player('missingA',5000)],[player('missingB',1500,1400,1600)]);
  assert.equal(api.tradeRobustnessAssessment().reason,'missing_or_stale_player_uncertainty');
  api.renderTradeRobustness();assert.equal(node.style.display,'none');
});

test('asset state is restored even when a scenario calculation throws',()=>{
  const a=[player('throwA',5000,4500,5500)],b=[player('throwB1',2700,2430,2970),player('throwB2',2200,1980,2420)];
  set(a,b);explodeAt=2;
  assert.throws(()=>api.tradeRobustnessAssessment(),/Forced verdict failure/);
  assert.equal(state.A,a);assert.equal(state.B,b);
  assert.deepEqual([...a,...b].map(x=>x.value),[5000,2700,2200]);
});


test('supported 2029 hypothetical picks have draft-slot bounds, not invented exact ownership',()=>{
  const y=pick(1,'mid','2029'), e=api.tradeRobustnessPickEnvelope(y);
  assert.deepEqual([e.range_low,e.center_value,e.range_high],[3758,4096,4948]);
  assert.equal(api.tradeRobustnessPickEnvelope({...y,pickKey:'2029:1:1',originalRosterId:1}),null);
  assert.equal(api.tradeRobustnessPickEnvelope(pick(5,'mid','2029')),null);
  assert.equal(api.tradeRobustnessPickEnvelope(pick(1,'mid','2030')),null);
  assert.equal(api.tradeRobustnessPickEnvelope(pick(1,'mid','2027')).center_value,5076);
  assert.equal(api.tradeRobustnessPickEnvelope(pick(1,'mid','2028')).center_value,4482);
  set([pick(1,'mid','2027')],[pick(4,'mid','2029')]);assert.equal(api.tradeRobustnessAssessment().status,'evaluated');
});

test('a package can change direction strictly inside verified FV ranges while every corner keeps the center direction',()=>{
  // Exact centers/ranges from the committed uncertainty artifact.
  const a=[player('Justin Herbert',5296,4294,6298)];
  const b=[player('Julian Love',2902,1996,3808),player('Tykee Smith',4003,3276,4730),player('Treydan Stukes',2234,1653,2815)];
  for(const reversed of [false,true]){
    set(reversed?b:a,reversed?a:b);
    const r=api.tradeRobustnessAssessment();
    assert.equal(r.centerVerdict.label,reversed?'strong_a':'strong_b');
    assert.equal(r.outcome,'flipped_direction');
    assert.equal(r.witness.verdict.side,reversed?'B':'A');
    assert.equal(r.robust,false);
    assert.equal(r.centerTotals.packageAdjustment,null);
    assert.ok(r.witness.totals.packageAdjustment);
    const center=[...state.A,...state.B].map(x=>x.value), point=[...r.witness.point.A,...r.witness.point.B];
    assert.equal(point.filter((x,i)=>x!==center[i]).length,1);
    assert(state.A=== (reversed?b:a) && state.B===(reversed?a:b));
    assert.ok(calls<=113);
    api.renderTradeRobustness();
    assert.match(node.innerHTML,/package adjustment applies in this scenario/);
  }
});
