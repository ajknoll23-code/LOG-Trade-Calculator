'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(process.argv[2] || 'index.html', 'utf8');
const start = html.indexOf('const TRADE_REVIEWED_PLAYER_ALIASES');
const end = html.indexOf('function submitExactPick', start);
assert(start >= 0 && end > start);
const prices = {'byron young':4919,'devonta smith':4587,'jaylon jones':1636,'justin jefferson':3663};
const db = {
  'byron young':{pos:'DL',age:28,role:'Elite',team:'PHI'},
  'devonta smith':{pos:'WR',age:28,role:'Elite',team:'PHI'},
  'jaylon jones':{pos:'DB',age:24,role:'Depth',team:'IND'},
  'justin jefferson':{pos:'WR',age:27,role:'Rotational',team:'MIN'},
  'nico collins':{pos:'WR',age:27,role:'Elite',team:'HOU'},
  'tyrique stevenson':{pos:'DB',age:26,role:'Depth',team:'CHI'},
};
const elements={};
const element=(field,side='A')=>elements[`${field}-${side}`] ||= {
  value:'', textContent:'',innerHTML:'',style:{},dataset:{},setAttribute(k,v){this[k]=v},
  focus(){this.focused=true;},
};
const quotes=[];
const normalizeName=s=>String(s).trim().toLowerCase().replace(/[.'’\-]/g,'').replace(/\s+/g,' ');
const titleCase=s=>s.replace(/\b\w/g,c=>c.toUpperCase());
const scope = {
 PLAYER_DB:db, ALIASES:{'t stevenson':'tyrique stevenson'},
 normalizeName,titleCase,escapeHtml:s=>String(s).replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;'),
 displayPlayerAge:(pos,age)=>age, injuryBadge:()=>'', document:{getElementById(id){const i=id.lastIndexOf('-');return element(id.slice(0,i),id.slice(i+1));}},
 addPlayerAsset:(side,name,pos,age,role)=>{quotes.push({side,key:normalizeName(name),pos,age,role,value:prices[normalizeName(name)]});return true;},
};
vm.createContext(scope);
vm.runInContext(html.slice(start,end),scope);
const enter=(name,side='A')=>{element('pname',side).value=name;scope.handleNameInput(side);};
for(const [name,team,other,pos] of [
 ['byron young','LAR','PHI DL','DL'],['jaylon jones','TEN','JAX DB','DB'],
 ['devonta smith','PHI','CAR DB','WR'],['justin jefferson','MIN','CLE LB','WR'],
]){
 const before=quotes.length;
 element('ppos').value='QB';
 enter(name);
 assert.equal(element('ppos').value,'QB','exact typing must not apply canonical fields');
 assert.equal(scope.submitPlayer('A'),false,'plain Add must not admit a shared name');
 assert.equal(quotes.length,before);
 assert.match(element('matchTag').textContent,new RegExp(other));
 assert.match(element('suggest').innerHTML,new RegExp('Add '+titleCase(name)));
 assert.match(element('suggest').innerHTML,new RegExp(team+' '+pos));
 assert.equal(scope.selectAndAddMatch('A',name),true);
 assert.equal(quotes.at(-1).value,prices[name]);
 assert.equal(quotes.at(-1).pos,pos);
 assert.equal(quotes.length,before+1);
 assert.equal(scope.submitPlayer('A'),false,'explicit confirmation cannot be reused');
}
enter('jaylon');
assert.match(element('suggest').innerHTML,/TEN DB/);
assert.doesNotMatch(element('suggest').innerHTML,/IND DB/);
db['byron young'].fv_age_sleeper_id='10925';
enter('Byron Young');
assert.equal(element('suggest').style.display,'none');
assert.match(element('matchTag').textContent,/No verified match/);
assert.equal(scope.selectAndAddMatch('A','byron young'),false);
assert.equal(scope.submitPlayer('A'),false);
db['byron young'].fv_age_sleeper_id='10917';
db['byron young'].team='CHI';
enter('Byron Young','B');
assert.match(element('suggest','B').innerHTML,/CHI DL/,'team may update only for proven stable id');
assert.equal(scope.submitPlayer('A'),false,'explicit match isolation across trade sides');
enter('Nico Collins');
assert.equal(element('ppos').value,'WR');
assert.equal(scope.submitPlayer('A'),true);
enter('T. Stevenson');
assert.equal(scope.submitPlayer('A'),false);
enter('Byron Young hypothetical');
assert.equal(scope.submitPlayer('A'),false);
assert.equal(scope.submitWhatIfPlayer('A'),true);
assert.equal(quotes.at(-1).key,'byron young hypothetical');
assert.equal(quotes.at(-1).value,undefined);
console.log('PASS: all four shared names require an explicit, ID-linked modeled selection; exact, partial, drift, both sides and what-if routes verified.');

const full = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)].map(m=>m[1])
  .find(s=>s.includes('function submitPlayer(side)'));
assert(full);
const startup = "document.getElementById('resetBtn').addEventListener('click', clearCalculator);";
assert(full.includes(startup));
const runtime = `
render = () => {}; // Do not start browser network requests in the offline test.
for(const [name, expected] of Object.entries(expectedPositions)){
  state.A=[]; state.B=[];
  const input=document.getElementById('pname-A');
  input.value=name;
  handleNameInput('A');
  assert.equal(submitPlayer('A'),false);
  assert.equal(state.A.length,0);
  assert.equal(selectAndAddMatch('A',name),true);
  assert.equal(state.A.length,1);
  const p=PLAYER_DB[name], quote=state.A[0];
  assert.equal(quote.pos,expected);
  assert.equal(quote.value,playerValue(expected,p.age,p.role,name));
  assert.equal(quote.quoteKind,'canonical');
}
console.log('PASS: full Trade Desk runtime admits only the selected canonical quote at the unchanged formula.');
`;
vm.runInNewContext(full.slice(0,full.indexOf(startup))+'\n'+runtime,{
 assert,console,document:scope.document,
 expectedPositions:{'byron young':'DL','devonta smith':'WR','jaylon jones':'DB','justin jefferson':'WR'}
});
