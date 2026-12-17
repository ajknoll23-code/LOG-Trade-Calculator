'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(process.argv[2] || 'index.html', 'utf8');
const script = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)].map(m=>m[1]).find(s=>s.includes('function submitPlayer(side)'));
assert(script, 'Trade Desk inline script not found');
const startup = "document.getElementById('resetBtn').addEventListener('click', clearCalculator);";
assert(script.includes(startup), 'Trade Desk startup boundary not found');
const elements = new Map();
function getElementById(id){
  if(!elements.has(id)){
    const value = id.startsWith('ppos-') ? 'RB' : id.startsWith('page-') ? '24' : id.startsWith('prole-') ? 'Starter' : '';
    elements.set(id,{value,dataset:{},style:{},setAttribute(){},focus(){}});
  }
  return elements.get(id);
}
const suite = `
render = () => {}; // CLI never runs the DOM/network startup.
const input = id=>document.getElementById(id);
const expect = (n,v) => assert.strictEqual(n,v);
const type = (side,name) => {
  input('pname-'+side).value=name;
  handleNameInput(side);
};
const reset = () => { state.A=[]; state.B=[]; elements.clear(); };
const canonicalValue = (key,pos=PLAYER_DB[key].pos,age=PLAYER_DB[key].age,role=PLAYER_DB[key].role) =>
  playerValue(pos,age,role,titleCase(key));
expect(TRADE_REVIEWED_PLAYER_ALIASES.size,24);
for(const alias of TRADE_REVIEWED_PLAYER_ALIASES){
  reset();
  const key=ALIASES[alias], p=PLAYER_DB[key];
  type('A',alias);
  expect(input('ppos-A').value,p.pos);
  expect(Number(input('page-A').value),p.age);
  expect(input('prole-A').value,p.role);
  expect(submitPlayer('A'),true);
  expect(state.A[0].name,titleCase(key));
  expect(state.A[0].value,canonicalValue(key));
  expect(state.A[0].dataDriven,Object.hasOwn(PROD_MULT,key));
  type('B',key);
  expect(submitPlayer('B'),false);
  expect(state.B.length,0);
}
reset();
type('A','Carson Schwesinger');
expect(submitPlayer('A'),true);
type('B','C. Schwesinger');
expect(submitPlayer('B'),false);
expect(state.B.length,0);
reset();
input('page-A').value='31';
input('page-A').dataset.tradeEdited='1';
type('A','C. Schwesinger');
input('prole-A').value='Depth';
input('prole-A').dataset.tradeEdited='1';
input('ppos-A').value='DL';
input('ppos-A').dataset.tradeEdited='1';
type('A','C. Schwesinger'); // Focus / repeated input must not reset explicit fields.
expect(submitPlayer('A'),true);
expect(state.A[0].pos,'DL');
expect(state.A[0].age,31);
expect(state.A[0].role,'Depth');
expect(state.A[0].value,canonicalValue('carson schwesinger','DL',31,'Depth'));
reset();
type('A','C. Schwesinger');
type('A','C. Schwesinger Hypothetical');
expect(input('ppos-A').value,'RB');
expect(Number(input('page-A').value),24);
expect(input('prole-A').value,'Starter');
expect(submitPlayer('A'),true);
expect(state.A[0].name,'C. Schwesinger Hypothetical');
expect(state.A[0].value,playerValue('RB',24,'Starter','C. Schwesinger Hypothetical'));
reset();
type('A','T. Stevenson');
expect(submitPlayer('A'),false);
expect(state.A.length,0);
assert(input('suggest-A').innerHTML.includes('Tyrique Stevenson'));
selectAndAddMatch('A','tyrique stevenson');
expect(state.A[0].value,canonicalValue('tyrique stevenson'));
reset();
PLAYER_DB['c schwesinger']={pos:'RB',age:24,role:'Starter'};
type('A','C. Schwesinger');
expect(submitPlayer('A'),true);
expect(state.A[0].name,'C Schwesinger');
expect(state.A[0].value,canonicalValue('c schwesinger'));
expect(tradePlayerAliasKey('c schwesinger'),null);
delete PLAYER_DB['c schwesinger'];
reset();
input('pname-A').value='C. Schwesinger'; // browser-populated submit, no input event.
expect(submitPlayer('A'),true);
expect(state.A[0].value,canonicalValue('carson schwesinger'));
console.log('PASS Trade Desk aliases: all 24 price/metadata and duplicate comparisons; explicit edits, unknown, unverified, collision, direct submit');
`;
vm.runInNewContext(script.slice(0,script.indexOf(startup))+'\n'+suite,{assert,console,document:{getElementById},elements});
