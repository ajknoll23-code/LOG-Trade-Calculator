'use strict';
const assert = require('node:assert/strict');
const {test} = require('node:test');
const {compare,marketAudit,birthdayInputAudit,quoteAuditClock,replay} = require('./check_quote_release.cjs');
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

test('exact UTC quote capture is strict; date-only drafts remain reproducible',()=>{
  const day='2026-12-20';
  assert.equal(quoteAuditClock(day).toISOString(),'2026-12-20T00:00:00.000Z');
  assert.equal(quoteAuditClock(day,'2026-12-20T21:35:00Z').toISOString(),'2026-12-20T21:35:00.000Z');
  for(const invalid of ['2026-12-21T00:00:00Z','2026-12-20T24:00:00Z','2026-12-20T12:00:00','2026-12-20T21:35:00+00:00'])
    assert.throws(()=>quoteAuditClock(day,invalid));
  const p={full_name:'Eli Example',position:'WR',birth_date:'2000-12-20'};
  const row={id:'1',key:'eli example',pos:'WR',age:25};
  const cache={_fetched_at:Date.parse('2026-12-20T17:00:00Z')/1000,players:{'1':p}};
  assert.equal(birthdayInputAudit([row],cache,day,'2026-12-20T16:59:59Z').status,'no-dated-catalog');
  assert.equal(birthdayInputAudit([row],cache,day,'2026-12-20T17:00:00Z').flags[0].verified,26);
});
test('exact replay reproduces the browser age guard with a valid post-sync clock',()=>{
  const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
  const root=path.resolve(__dirname,'../../..'), tmp=fs.mkdtempSync(path.join(os.tmpdir(),'log-quote-clock-'));
  try {
    fs.mkdirSync(path.join(tmp,'data'));fs.copyFileSync(path.join(root,'index.html'),path.join(tmp,'index.html'));
    const league=JSON.parse(fs.readFileSync(path.join(root,'data/league_rosters.json'),'utf8'));
    const mine={roster_id:1,starters:[],bench:[],taxi:[],reserve_ir:[]};
    const day='2026-12-20', at=day+'T21:35:00Z';
    for(const roster of league.rosters)for(const key of ['starters','bench','taxi','reserve_ir']) roster[key]=roster[key].filter(p=>String(p.player_id)!=='3321');
    league.rosters[0].bench.push({player_id:'3321', name:'Tyreek Hill',position:'WR',fantasy_positions:['WR'],age:31,birth_date:'1994-03-01'});
    league.synced_at=mine.synced_at=Date.parse(day+'T17:34:53Z')/1000;
    fs.writeFileSync(path.join(tmp,'data/league_rosters.json'),JSON.stringify(league));
    fs.writeFileSync(path.join(tmp,'data/my_roster.json'),JSON.stringify(mine));
    assert.throws(()=>replay(tmp,day,day+'T17:34:52Z'),/future league/);
    const quote=(doc,board)=>doc[board].find(p=>p.id==='3321');
    const legacy=replay(tmp,day), timed=replay(tmp,day,at);
    assert.equal(quote(legacy,'league-first').age,31);
    for(const board of ['league','league-first','personal-first']){
      assert.equal(quote(timed,board).age,32);
      assert.equal(quote(timed,board).fv,quote(timed,'static').fv);
    }
  } finally {fs.rmSync(tmp,{recursive:true,force:true});}
});

test('changes to owner-pinned values, even dormant or one point, require exact review',()=>{
  const policy=(c,q={})=>Object.assign(boards([row(1)]),{ownerPolicy:{canonical:c,quarterback:q}});
  const base=policy({dormant:1100},{'backup qb':1250});
  const next=policy({dormant:1101},{});
  const r=compare(base,next,[],day,new Set());
  assert.equal(r.ownerPolicy.before,2);assert.equal(r.ownerPolicy.after,1);
  assert.equal(r.trouble.length,2);
  assert(r.trouble.every(f=>f.kind==='owner-price-anchor-change'&&f.board==='owner-policy'));
  assert.equal(compare(base,next,[],day,new Set(r.trouble.map(f=>f.signature))).status,'PASS');
  const again=compare(base,policy({dormant:1102},{}),[],day,new Set(r.trouble.map(f=>f.signature)));
  assert.equal(again.status,'REVIEW_REQUIRED');
  assert(again.trouble.some(f=>f.key==='dormant'));
});
test('false, negative, and unapplied owner pins fail closed',()=>{
  const a=Object.assign(boards([row(1)]),{ownerPolicy:{canonical:{},quarterback:{}}});
  for(const value of [null,false,-1]){
    const b=Object.assign(boards([row(1)]),{ownerPolicy:{canonical:{dormant:value},quarterback:{}}});
    assert(compare(a,b,[],day,new Set()).trouble.some(f=>f.kind==='invalid-owner-price-anchor'));
  }
  const current=[row(1,1100,{anchor:1101})];
  assert(diff(current,current).trouble.every(f=>f.kind==='owner-price-anchor-not-applied'));
  assert.equal(diff(current,current).status,'REVIEW_REQUIRED');
  assert.equal(diff([row(1,1101,{anchor:1101})],[row(1,1101,{anchor:1101})]).status,'PASS');
});

test('a settled exact review clock works without backdating existing exception receipts',()=>{
  const {parseDatedReview}=require('./check_quote_release.cjs');
  const stamp='2026-12-21T14:00:26Z',day='2026-12-21',now=new Date('2026-12-21T14:01:00Z');
  const legacy=[{signature:'old',reason:'historic receipt'}];
  const fresh={schema_version:2,replay_at:stamp,records:legacy};
  assert.deepEqual(parseDatedReview(legacy,day,undefined,now),{rows:legacy,at:undefined});
  assert.deepEqual(parseDatedReview(fresh,day,undefined,now),{rows:legacy,at:stamp});
  assert.throws(()=>parseDatedReview(fresh,day,'2026-12-21T13:57:00Z',now),/Conflicting/);
  assert.throws(()=>parseDatedReview(fresh,'2026-12-22',undefined,now),/audit day/);
  assert.throws(()=>parseDatedReview(fresh,day,undefined,new Date('2026-12-21T14:00:20Z')),/future-dated/);
});
