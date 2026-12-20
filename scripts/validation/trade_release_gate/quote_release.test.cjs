'use strict';
const assert = require('node:assert/strict');
const {test} = require('node:test');
const {compare,marketAudit,birthdayInputAudit} = require('./check_quote_release.cjs');
const day = '2026-12-19';
const row = (i,fv=1000,add={})=>({id:String(i),key:'test '+i,pos:'WR',fv,age:26,role:'Starter',...add});
const boards = rows => ({static:rows,'league-first':rows});
const diff = (from,to,allowed=new Set())=>compare(boards(from),boards(to),[],day,allowed);

test('unchanged absolute prices pass; near-noise moves are reported but not blocked',()=>{
  assert.equal(diff([row(1)],[row(1)]).status,'PASS');
  const report=diff([row(1)],[row(1,1249)]);
  assert.equal(report.status,'PASS');
  assert.equal(report.boards.static.changed,1);
});
test('a large move needs exact review and reports age, role, production and anchor changes',()=>{
  const base=[row(1,1000,{raw:.6,anchor:null})];
  const next=[row(1,1300,{age:27,role:'Elite',raw:.75,anchor:1300})];
  const report=diff(base,next);
  assert.equal(report.status,'REVIEW_REQUIRED');
  assert.deepEqual(report.trouble[0].inputs,
    {age:[26,27],role:['Starter','Elite'],raw:[.6,.75],anchor:[null,1300]});
  const exact=new Set(report.trouble.map(r=>r.signature));
  assert.equal(diff(base,next,exact).status,'PASS');
  assert.equal(diff(base,[row(1,1301)],exact).status,'REVIEW_REQUIRED');
});
test('renames pair by exact unique ID; wrong identity, new collision, and loss cannot pass unseen',()=>{
  assert.equal(diff([row(1)],[row(1,1000,{key:'rename'})]).status,'PASS');
  for(const [to,kind] of [
    [[row(2,1000,{key:'test 1'})],'identity-drift'],
    [[row(1),row(1,1000,{key:'duplicate'})],'new-id-collision'],
    [[], 'missing-static-quote'],
    [[row(1,0)],'invalid-quote']
  ]) assert.ok(diff([row(1)],to).trouble.some(r=>r.kind===kind),kind);
});
test('unmatched additions are reported separately; small or absent feeds are never called agreement',()=>{
  assert.equal(diff([row(1)],[row(1),row(2)]).warnings[0].kind,'new-or-unmatched-quote');
  assert.equal(diff([row(1)],[row(1)]).market.status,'not supplied');
});
const format={teams:12,qbSlots:2,ppr:.5,tePremium:0,dynasty:true,scope:'offense'};
const market=(source,players,options={})=>({source,asOf:day,format,players,...options});
const group=Array.from({length:25},(_,i)=>row(i+1,3000-i*10));
const inverse=group.map(r=>({id:r.id,pos:r.pos,value:5000-r.fv}));
test('market ranks use shared ID/position cohort; a second agreeing source is distinguished',()=>{
  const single=marketAudit(group,[market('one',inverse)],day);
  assert.equal(single.coverage[0].matched,25);
  assert.ok(single.flags.some(r=>r.kind==='one-source-only' && r.id==='1' && r.percentileGap===100));
  const wrongPos=inverse.map(p=>p.id==='2'?{...p,pos:'TE'}:p);
  const two=marketAudit(group,[market('one',inverse), market('two',wrongPos)],day);
  assert.equal(two.coverage[1].matched,24);
  assert.ok(two.flags.some(r=>r.id==='1' && r.kind==='multi-source-agreement'));
  assert.equal(two.flags.find(r=>r.id==='2').kind,'one-source-only');
});
test('market rejects stale, future, duplicated and wrong-format input and skips sparse cohorts',()=>{
  for(const snap of [market('one',inverse,{asOf:'2026-11-01'}),market('one',inverse,{asOf:'2026-12-20'}),
    market('one',inverse,{format:{...format,qbSlots:1}}),market('one',[...inverse,inverse[0]])])
    assert.throws(()=>marketAudit(group,[snap],day));
  assert.throws(()=>marketAudit(group,[market('one',inverse),market('one',inverse)],day));
  const sparse=marketAudit(group,[market('one',inverse.slice(0,14))],day);
  assert.equal(sparse.coverage[0].cohorts.WR.compared,false);
  assert.equal(sparse.flags.length,0);
});


test('unobserved runtime production cannot adopt a roster role estimate, even at an unchanged quote or approved anchor',()=>{
  for(const raw of [null,.15]){
    const bad=row(1,7000,{runtimeOnly:true,raw,productionMultiplier:1,anchor:7000});
    const r=diff([bad],[bad],new Set([JSON.stringify(['static','runtime-floor-provenance-mismatch','1',1,1])]));
    assert.equal(r.status,'REVIEW_REQUIRED');
    assert(r.trouble.every(t=>t.kind==='runtime-floor-provenance-mismatch'));
    assert.equal(diff([bad],[{...bad,productionMultiplier:.15}]).status,'PASS');
  }
  assert.equal(diff([row(1)],[row(1,1000,{runtimeOnly:true,raw:.16,productionMultiplier:.16})]).status,'PASS');
  assert.equal(diff([row(1)],[row(1,1000,{runtimeOnly:false,raw:.15,productionMultiplier:.22})]).status,'PASS');
});


test('birthday audit is advisory and requires exact unique ID, normalized name, eligibility, and a valid relevant DOB',()=>{
  const r={id:'1',key:'kevin example',pos:'DL',age:22};
  const source={full_name:'Kevin Example Jr.',position:'LB',fantasy_positions:['DL','LB'],birth_date:'2003-12-12'};
  const cache={_fetched_at:Date.parse('2026-12-18T01:00:00Z')/1000,players:{'1':source}};
  const h=birthdayInputAudit([r],cache,'2026-12-20');
  assert.equal(h.checked,1);assert.equal(h.flags[0].published,22);assert.equal(h.flags[0].verified,23);
  assert.equal(birthdayInputAudit([{...r,age:23}],cache,'2026-12-20').flags.length,0);
  assert.equal(birthdayInputAudit([r,r],cache,'2026-12-20').checked,0);
  assert.equal(birthdayInputAudit([r],cache,'2026-12-17').status,'no-dated-catalog');
  assert.equal(birthdayInputAudit([r],{...cache,players:{'1':{...source,full_name:'Another Player'}}},'2026-12-20').checked,0);
  assert.equal(birthdayInputAudit([{...r,pos:'WR'}],cache,'2026-12-20').checked,0);
  assert.equal(birthdayInputAudit([r],{...cache,players:{'1':{...source,birth_date:'2003-02-30'}}},'2026-12-20').checked,0);
});
