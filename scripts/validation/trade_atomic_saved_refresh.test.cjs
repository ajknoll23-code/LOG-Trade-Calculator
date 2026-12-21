'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'../..');
const page=fs.readFileSync(path.join(root,'index.html'),'utf8');
const app=[...page.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)].map(m=>m[1]).find(s=>s.includes('function submitPlayer(side)'));
const end=app?.indexOf("document.getElementById('resetBtn').addEventListener('click', clearCalculator);");
assert(end>0);
const harness=`
 render=()=>{};
 const A='kevin winston',B='trey mcbride';
 const make=k=>{
   const {pos,age,role}=PLAYER_DB[k];
   addPlayerAsset('A',titleCase(k),pos,age,role);
   return state.A.pop();
 };
 const first=make(A),second=make(B);
 assert(first.quoteSleeperId&&second.quoteSleeperId);
 const stale=x=>({...x,value:x.value-250});
 const notice=document.getElementById('savedQuoteActionStatus');
 const put=(a,b)=>{state.A=a;state.B=b;notice.textContent='';};
`;
function run(s){
 const status={textContent:'',focused:false,focus(){this.focused=true;}};
 vm.runInNewContext(app.slice(0,end)+'\n'+harness+'\n'+s,{
   assert,console,document:{getElementById:k=>k==='savedQuoteActionStatus'?status:null}
 });
 return status;
}
test('a refresh does not update a single quote when any saved identity is blocked',()=>{
 const status=run(`
  const a0=stale(first);
  const b0={...stale(second),quoteSleeperId:'99999999'};
  const oldA=[a0],oldB=[b0];
  put(oldA,oldB);
  const savedVerdict=JSON.stringify(tradeVerdictTotals());
  assert(savedTradePlayerQuoteIsStale(a0)&&savedTradePlayerQuoteIsStale(b0));
  assert(refreshableSavedTradePlayer(a0)&&!refreshableSavedTradePlayer(b0));
  assert.equal(refreshSavedTradePlayerQuotes(),0);
  assert.equal(state.A,oldA);
  assert.equal(state.B,oldB);
  assert.equal(state.A[0],a0);
  assert.equal(state.B[0],b0);
  assert.equal(JSON.stringify(tradeVerdictTotals()),savedVerdict);
  assert.match(notice.textContent,/No values were updated/);
 `);
 assert(status.focused);
});
test('all verified old canonical values refresh together, keeping what-if and picks unchanged',()=>{
 run(`
  const guess={...second,id:'custom',quoteKind:'what-if',value:994};
  const pick={id:'pick',type:'pick',value:3000,name:'2027 Rd 2 (mid)'};
  const staleFirst=stale(first),staleSecond=stale(second);
  put([staleFirst,guess],[staleSecond,pick]);
  assert.equal(refreshSavedTradePlayerQuotes(),2);
  assert.equal(state.A[0].value,first.value);
  assert.equal(state.B[0].value,second.value);
  assert.equal(state.A[0].id,first.id);
  assert.equal(state.B[0].id,second.id);
  assert.equal(state.A[1],guess);
  assert.equal(state.B[1],pick);
  assert.match(notice.textContent,/Updated 2 saved player values together/);
  const stableA=state.A,stableB=state.B;
  assert.equal(refreshSavedTradePlayerQuotes(),0);
  assert.equal(state.A,stableA);
  assert.equal(state.B,stableB);
 `);
});
test('legacy canonical stored quote without an exact ID also blocks a partial update',()=>{
 run(`
  const a0=stale(first),b0={...stale(second),quoteSleeperId:null};
  put([a0],[b0]);
  assert.equal(refreshSavedTradePlayerQuotes(),0);
  assert.equal(state.A[0],a0);
  assert.equal(state.B[0],b0);
  assert.match(notice.textContent,/Remove and re-add/);
 `);
});
