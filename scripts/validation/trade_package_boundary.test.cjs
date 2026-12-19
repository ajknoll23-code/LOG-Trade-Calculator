'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const assert=require('node:assert/strict');
const {test}=require('node:test');
const html=fs.readFileSync(path.join(__dirname,'../../index.html'),'utf8');
const segment=(a,b)=>html.slice(html.indexOf(a),html.indexOf(b,html.indexOf(a)+1));
const state={A:[],B:[]}, nodes=new Map();
const document={getElementById(id){
  if(!nodes.has(id)) nodes.set(id,{dataset:{},innerHTML:''});
  return nodes.get(id);
}};
const s=segment('function sideTotal(side){','/* PACKAGE_ADJUSTMENT_V1_6_HEADSHOT_MAP')+
  segment('function packageUiEscape(value){','\n}');
const api=vm.runInNewContext(s+'\n}\n;({packageAdjustmentAssessment, renderPackageAdjustment, tradeVerdictTotals})',{state,document});
const p=(value,name='Player',extra={})=>({type:'player',pos:'WR',value,name,...extra});
const boundary=()=>nodes.get('packageBoundaryStatus').innerHTML;
const update=(a,b)=>{state.A=a;state.B=b;const before=JSON.stringify(state);
  const result=api.tradeVerdictTotals();api.renderPackageAdjustment();
  assert.equal(JSON.stringify(state),before);
  assert.equal(api.tradeVerdictTotals().A,result.A);assert.equal(api.tradeVerdictTotals().B,result.B);
  return result;
};
test('adjacent real cutoff shows both sides of premium jump without changing the offer',()=>{
  const target=[p(5000,'Target')];
  const next=value=>[p(3300),p(3100),p(value,'<Third>')];
  assert.equal(update(target,next(299)).A,7404.438549670887);
  assert.match(boundary(),/Near a package cutoff/);
  assert.match(boundary(),/&lt;Third&gt;/);
  assert.match(boundary(),/fall.*2,404/s);
  assert.equal(update(next(299),target).B,7404.438549670887);
  assert.match(boundary(),/fall.*2,404/s);
  assert.equal(update(target,next(300)).A,5000);
  assert.match(boundary(),/rise.*2,405/s);
  assert.match(nodes.get('packageAdjustmentWrap').innerHTML,/unavailable for this trade shape/);
  update(target,next(301)); assert.equal(boundary(),'');
});
test('normal trades, drafts, kickers and incomplete trades do not get the cutoff disclosure',()=>{
  for(const [a,b] of [
    [[p(5000)],[p(3300),p(3100)]],
    [[p(5000)],[p(3300),p(3100),p(299,'pick',{type:'pick'})]],
    [[p(5000)],[p(3300),p(3100),p(299,'kicker',{pos:'K'})]],
    [[p(5000)],[]]
  ]) {update(a,b);assert.equal(boundary(),'');}
});
