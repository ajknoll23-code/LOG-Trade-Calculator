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
// Exact official full names for reviewed birthday records use the same
// asset even if the public league roster has not hydrated yet.
for(const [alias,key,id] of [
  ['Anthony Hill Jr.','anthony hill','13365'],
  ['Deebo Samuel Sr.','deebo samuel','5872'],
]){
  reset();
  expect(tradePlayerAliasKey(normalizeName(alias)),key);
  type('A',alias);
  expect(submitPlayer('A'),true);
  expect(state.A[0].quoteKind,'canonical');
  expect(state.A[0].name,titleCase(key));
  expect(state.A[0].quoteSleeperId || tradeQuoteStaticProofId(key,PLAYER_DB[key].pos),id);
  expect(state.A[0].value,canonicalValue(key));
  type('B',key);
  expect(submitPlayer('B'),false);
  expect(state.B.length,0);
  const saved={...PLAYER_DB[key]};
  PLAYER_DB[key].fv_age_sleeper_id='999999901';
  expect(tradePlayerAliasKey(normalizeName(alias)),null);
  PLAYER_DB[key]=saved;
  PLAYER_DB[normalizeName(alias)]={pos:'QB',age:24,role:'Starter'};
  expect(tradePlayerAliasKey(normalizeName(alias)),null);
  delete PLAYER_DB[normalizeName(alias)];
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
expect(submitPlayer('A'),false);
expect(submitWhatIfPlayer('A'),true);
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
expect(submitPlayer('A'),false);
expect(submitWhatIfPlayer('A'),true);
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
// A position edit is a what-if on one real asset, not a second asset.
const setPosition=(side,pos)=>{
  input('ppos-'+side).value=pos;
  input('ppos-'+side).dataset.tradeEdited='1';
};
reset();
const carter='abdul carter', carterPos=PLAYER_DB[carter].pos;
const otherCarterPos=carterPos==='DL'?'LB':'DL';
type('A','Abdul Carter');
setPosition('A',otherCarterPos);
expect(submitPlayer('A'),false);
expect(submitWhatIfPlayer('A'),true);
expect(state.A[0].pos,otherCarterPos);
expect(state.A[0].value,canonicalValue(carter,otherCarterPos));
expect(state.A[0].quoteKind,'what-if');
const savedTrade=JSON.stringify(tradeVerdictTotals());
type('B','Abdul Carter');
expect(input('ppos-B').value,carterPos);
expect(submitPlayer('B'),false);
expect(state.B.length,0);
type('A','Abdul Carter');
expect(submitPlayer('A'),false);
expect(state.A.length,1);
expect(JSON.stringify(tradeVerdictTotals()),savedTrade);
type('B','Brian Burns');
expect(submitPlayer('B'),true);
expect(state.B[0].value,canonicalValue('brian burns'));
reset();
type('A','Carson Schwesinger');
expect(submitPlayer('A'),true);
type('B','C. Schwesinger');
setPosition('B','DL');
expect(submitPlayer('B'),false);
expect(state.B.length,0);
reset();
type('A','My Hypothetical Example');
setPosition('A','DL');
expect(submitPlayer('A'),false);
expect(submitWhatIfPlayer('A'),true);
type('B','My Hypothetical Example');
setPosition('B','LB');
expect(submitPlayer('B'),false);
expect(submitWhatIfPlayer('B'),true);
type('A','My Hypothetical Example');
setPosition('A','LB');
expect(submitWhatIfPlayer('A'),false);
expect(state.A.length,1);
expect(state.B.length,1);
reset();
type('A','Chris Godwn Jr.');
assert(input('suggest-A').innerHTML.includes('Chris Godwin'));
expect(submitPlayer('A'),false);
expect(state.A.length,0);
assert(input('matchTag-A').textContent.includes('No exact match'));
expect(selectAndAddMatch('A','chris godwin'),true);
expect(state.A[0].value,canonicalValue('chris godwin'));
expect(state.A[0].quoteKind,'canonical');
reset();
type('B','Chris Godwn Jr.');
expect(submitPlayer('B'),false);
expect(submitWhatIfPlayer('B'),true);
expect(state.B[0].value,4895);
expect(state.B[0].quoteKind,'what-if');
reset();
expect(submitPlayer('A'),false);
expect(submitWhatIfPlayer('A'),true);
expect(state.A[0].quoteKind,'what-if');
reset();
type('A','Chris Godwin Jr.');
expect(submitWhatIfPlayer('A'),true);
expect(state.A[0].quoteKind,'what-if');
expect(state.A[0].value,canonicalValue('chris godwin'));
reset();
type('A','Abdul Carter');
input('ppos-A').value='LB';
input('ppos-A').dataset.tradeEdited='1';
input('page-A').value=31;
input('page-A').dataset.tradeEdited='1';
input('prole-A').value='Depth';
input('prole-A').dataset.tradeEdited='1';
handleNameInput('A',true);
expect(input('ppos-A').value,'LB');
expect(input('page-A').value,31);
expect(input('prole-A').value,'Depth');
expect(input('page-A').dataset.tradeEdited,'1');
type('A','Brian Burns');
expect(input('page-A').value,PLAYER_DB['brian burns'].age);
expect(input('page-A').dataset.tradeEdited,undefined);
type('A','Brian Burn');
expect(input('suggest-A').style.display,'block');
input('suggest-A').style.display='none';
handleNameInput('A',true);
expect(input('suggest-A').style.display,'block');
console.log('PASS Trade Desk aliases: 24 existing aliases plus two exact official suffix aliases; explicit edits, unknown, unverified, collision, direct submit, cross-position custody, hypothetical control');
`;
vm.runInNewContext(script.slice(0,script.indexOf(startup))+'\n'+suite,{assert,console,document:{getElementById},elements});

