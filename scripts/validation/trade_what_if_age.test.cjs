// node --test scripts/validation/trade_what_if_age.test.cjs
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const src=fs.readFileSync(process.env.TRADE_RESULT_INDEX||path.resolve(__dirname,'../../index.html'),'utf8');
const anchor="document.getElementById('resetBtn').addEventListener('click', clearCalculator);";
const script=[...src.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)].map(x=>x[1]).find(x=>x.includes(anchor));
function fixture(){
  const nodes={};
  const utc=Date.parse('2026-12-18T15:44:00Z');
  const deps={window:{location:{search:''}},URLSearchParams,localStorage:{getItem:()=>null},
    console:{warn(){},log(){},error(){}},Date:class extends Date{
      constructor(...args){super(...(args.length?args:[utc]));} static now(){return utc;}
    },document:{getElementById:id=>nodes[id]??={style:{},dataset:{}}}};
  return vm.runInNewContext(script.slice(0,script.indexOf(anchor))+`
    render=()=>{};
    this.api={state,PLAYER_DB,addPlayerAsset,playerValue,productionMultiplier,
      ageMultiplier,rbContinuousAgeMultiplier,POSITION_WEIGHT,PROD_MULT,
      tradeQuoteProductionEvidenceV1,valueUncertaintyForPlayer,marketValueForPlayer};
    this.api;`,deps);
}
function scenario(e,name,age,pos,role){
  e.state.A=[]; e.state.B=[];
  const r=e.PLAYER_DB[name]||{};
  pos??=r.pos;role??=r.role;
  assert.equal(e.addPlayerAsset('A',name,pos,age,role,true),true);
  const a=e.state.A[0];
  const rm=e.productionMultiplier(name,role),raw=e.PROD_MULT[name]??null;
  const applied=pos==='RB'?e.rbContinuousAgeMultiplier(age,role,rm,raw):e.ageMultiplier(pos,age,role,rm,raw);
  const expected=Math.round(100 * e.POSITION_WEIGHT[pos] * applied * rm * 55);
  assert.equal(a.value,expected,`scenario age and no fixed quote: ${name} ${age}`);
  assert.equal(a.quoteDisplayAge,String(age));
  assert.equal(a.quoteKind,'what-if');
  assert.equal(a.quoteSleeperId,null);
  assert.equal(e.tradeQuoteProductionEvidenceV1(a),null);
  assert.equal(e.valueUncertaintyForPlayer(name,a.value,a),null);
  assert.equal(e.marketValueForPlayer(name,a.value,a),null);
  return a.value;
}
test('named RB simulates entered age instead of replaying the same DOB value',()=>{
  const e=fixture();
  assert.equal(e.playerValue('RB',e.PLAYER_DB['derrick henry'].age,'Elite','derrick henry'),4112);
  assert.ok(scenario(e,'derrick henry',24)>scenario(e,'derrick henry',34));
  assert.ok(scenario(e,'saquon barkley',24)>scenario(e,'saquon barkley',34));
});
test('fixed QB and veteran quotes do not leak into explicitly custom scenarios',()=>{
  const e=fixture();
  for(const [name,price] of [['tyler huntley',1250],['drew lock',1104],['sam howell',1098],['fred warner',5071]]){
    if(!e.PLAYER_DB[name]) e.PLAYER_DB[name]={pos:"QB",age:28,role:"Speculative",runtimeSyncedOnly:true};
    const r=e.PLAYER_DB[name];
    assert.equal(e.playerValue(r.pos,r.age,r.role,name),price);
    assert.ok(scenario(e,name,27)>scenario(e,name,39));
    assert.equal(e.playerValue(r.pos,r.age,r.role,name),price);
  }
});
test('unmatched names still calculate generic scenarios on the same scale',()=>{
  const e=fixture();
  for(const pos of ['QB','RB','WR','TE','DL','LB','DB','K']){
    for(const age of [21,27,35]){
      const name='fictional prospect',role='Starter';
      assert.equal(scenario(e,name,age,pos,role),e.playerValue(pos,age,role,name));
    }
  }
});
