// node --test scripts/validation/trade_add_feedback.test.cjs
const {test}=require('node:test');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const html=fs.readFileSync(process.env.TRADE_RESULT_INDEX||path.resolve(__dirname,'../../index.html'),'utf8');
const anchor="document.getElementById('resetBtn').addEventListener('click', clearCalculator);";
const script=[...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)].map(x=>x[1]).find(x=>x.includes(anchor));
test('only committed adds report success to the launcher; preserve the opposite basket and honor keyboard focus scope',()=>{
  const events=[];
  let activeSide='A';
  const active={matches:()=>true,closest:className=>className==='.side-'+activeSide.toLowerCase()};
  const area={contains:e=>e===active,dispatchEvent:e=>events.push([e.type,e.detail.side,e.detail.restoreKeyboardFocus])};
  const nodes={sidesWrap:area};
  const api=vm.runInNewContext(script.slice(0,script.indexOf(anchor))+`
    render=()=>{};
    this.api={state,addPlayerAsset,addPickAsset};
    this.api;`,
    {window:{location:{search:''}},URLSearchParams,localStorage:{getItem:()=>null},
      console:{warn(){},log(){},error(){}},
      document:{activeElement:active,getElementById:id=>nodes[id]??={style:{},dataset:{},setAttribute(){}}},
      CustomEvent:class{constructor(type,options){this.type=type;this.detail=options.detail;}}});
  assert.equal(api.addPlayerAsset('A','Derrick Henry','RB',33,'Elite'),true);
  assert.deepEqual(events,[['trade-asset-added','A',true]]);
  assert.equal(api.addPlayerAsset('B','Derrick Henry','RB',33,'Elite'),false);
  assert.equal(api.addPickAsset('B','2027',9,'mid'),false);
  assert.equal(events.length,1);
  assert.equal(api.addPickAsset('B','2027',1,'mid'),true);
  assert.deepEqual(events[1],['trade-asset-added','B',false]);
  assert.equal(api.state.A.length,1);
  assert.equal(api.state.B.length,1);
  activeSide='B';
  assert.equal(api.addPickAsset('B','2028',2,'late'),true);
  assert.deepEqual(events[2],['trade-asset-added','B',true]);
});
