'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const test=require('node:test');
const vm=require('node:vm');

const html=fs.readFileSync(process.argv[2] || 'index.html','utf8');
const app=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)]
  .map(x=>x[1]).find(s=>s.includes('const PLAYER_DB = {'));
const cutoff=app.indexOf("\ndocument.getElementById('resetBtn')");
assert(cutoff>0);
function setup(){
  const ctx=vm.createContext({window:{location:{search:''}},URLSearchParams,Date,
    console:{warn(){},log(){}},localStorage:{getItem(){return null;}},
    document:{getElementById(){return null;}}});
  vm.runInContext(app.slice(0,cutoff)+`
    render=()=>{};
    globalThis.api={TRADE_FV_EVIDENCE_V1,tradeQuoteProductionEvidenceV1,
      tradeQuoteProductionEvidenceHTMLV1,tradePlayerQuoteEvidenceAllowed,
      PLAYER_DB,PROD_MULT,addPlayerAsset,state,playerValueByKey,assetRowHTML};
  `,ctx);
  return ctx.api;
}
function p(e,kind){
  const hit=Object.entries(e.TRADE_FV_EVIDENCE_V1).find(([k,v])=>v[3]===kind);
  assert(hit,`Missing test evidence type ${kind}`);
  const [name,[id,pos,raw]]=hit;
  const row=e.PLAYER_DB[name];assert(row);
  // Model updates may deliberately supersede an existing evidence row; here
  // replay its documented provenance to verify behavior instead of pinning live FV.
  e.PROD_MULT[name]=raw;
  row.fv_age_sleeper_id=id;
  row.pos=pos;
  if(kind==='w15_role'){row.team='ATL';row.role='Depth';}
  assert(e.addPlayerAsset('A',name,pos,row.age,row.role));
  const a=e.state.A[0];
  assert(e.tradePlayerQuoteEvidenceAllowed(a));
  return {row,name,a};
}
test('existing FV is unchanged by adding a reviewed, mobile-readable evidence annotation',()=>{
  const e=setup();const {a,name}=p(e,'w14');
  const prior=e.playerValueByKey(name);
  assert.equal(e.tradeQuoteProductionEvidenceV1(a).label,'W14 evidence');
  assert.match(e.tradeQuoteProductionEvidenceHTMLV1(a),/<summary[^>]*>W14 evidence<\/summary>/);
  assert.match(e.assetRowHTML('A',a),/through Week 14/);
  assert.equal(e.playerValueByKey(name),prior);
  assert.equal(e.state.A[0].value,prior);
});
test('proof withholds dates for stale baskets, wrong IDs, changed inputs and manual what-ifs',()=>{
  const e=setup();const {row,a,name}=p(e,'w14');
  assert.equal(e.tradeQuoteProductionEvidenceV1({...a,value:a.value+1}),null);
  assert.match(e.assetRowHTML('A',{...a,value:a.value+1}),/Saved FV/);
  assert.equal(e.tradeQuoteProductionEvidenceV1({...a,quoteSleeperId:'99999999'}),null);
  assert.equal(e.tradeQuoteProductionEvidenceV1({...a,quoteKind:'what-if'}),null);
  assert.equal(e.tradeQuoteProductionEvidenceV1({...a,quoteSleeperId:null}),null);
  delete row.fv_age_sleeper_id;
  assert.equal(e.tradeQuoteProductionEvidenceV1(a),null);
  row.fv_age_sleeper_id=a.quoteSleeperId;
  e.PROD_MULT[name]+=.01;
  const now=e.playerValueByKey(name);
  assert.equal(e.tradeQuoteProductionEvidenceV1({...a,value:now}),null);
});
test('historical proof stays in the tooltip; a QB role change invalidates its specific annotation',()=>{
   {const e=setup();const {a}=p(e,'w6');
    assert.match(e.tradeQuoteProductionEvidenceV1(a).detail,/Weeks 1–6/);
    assert.equal(e.tradeQuoteProductionEvidenceHTMLV1(a),'');
    assert.match(e.assetRowHTML('A',a),/model-input support:/i);}
   {const e=setup();const {a,row}=p(e,'w15_role');
    assert.match(e.tradeQuoteProductionEvidenceHTMLV1(a),/W15 role check/);
    row.team='CIN';
    assert.equal(e.tradeQuoteProductionEvidenceV1(a),null);}
});
