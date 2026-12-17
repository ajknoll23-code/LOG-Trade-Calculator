// node --test scripts/validation/continuous_age_fv.test.cjs
// Keep a copy of the pinned baseline HTML for full hypothetical/anchor parity.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),crypto=require('node:crypto');
const {test}=require('node:test');
const root=path.resolve(__dirname,'../..');
const candidate=fs.readFileSync(process.env.TRADE_RESULT_INDEX||path.join(root,'index.html'),'utf8');
const baseline=process.env.TRADE_RESULT_BASELINE?fs.readFileSync(process.env.TRADE_RESULT_BASELINE,'utf8'):null;
const rosterBytes=fs.readFileSync(process.env.LOG_AGE_ROSTER||path.join(root,'data/league_rosters.json'));
const roster=JSON.parse(rosterBytes);
const pinnedRosterBlob='de5b0416b1f5a2f444813cc0427259c6d9c51e5b';
function gitBlob(bytes){return crypto.createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex');}
function engine(source){
  function cut(start,end){
    const a=source.indexOf(start), b=source.indexOf(end,a+1);
    assert.ok(a>=0&&b>a,start);return source.slice(a,b);
  }
  const defs=cut('const POSITION_WEIGHT =','/* QF2_AGE_DISPLAY_ONLY')+
    cut('const PLAYER_DB =','const ROSTER_SYNC_URL =')+cut('function normalizeName(s)','function titleCase');
  return vm.runInNewContext(defs+
    '\n({PLAYER_DB,normalizeName,playerValue,ageMultiplier,effectiveAgeMultiplier,productionMultiplier,'+
    'PROD_MULT,POSITION_WEIGHT,CAL26_FV_OWNER_ANCHORS,QA21_OWNER_APPROVED_QB_ROSTER_FV,'+
    'dob:typeof LOG_VERIFIED_NON_RB_DOB!=="undefined"?LOG_VERIFIED_NON_RB_DOB:{},'+
    'vintage:typeof LOG_NON_RB_FV_AS_OF!=="undefined"?LOG_NON_RB_FV_AS_OF:null});');
}
const live=engine(candidate),old=baseline?engine(baseline):null;
const corpus=roster.rosters.flatMap(r=>['starters','bench','taxi','reserve_ir'].flatMap(k=>r[k]||[]));
const dobRows=new Map(corpus.map(p=>[String(p.player_id),p]));
const gate=(cfg,key,input={})=>{
  const r=cfg.PLAYER_DB[key];return cfg.playerValue(r.pos,r.age,r.role,key,input.sourceId);
};
function setSynced(cfg,key,p){Object.assign(cfg.PLAYER_DB[key],{age:p.age,birth_date:p.birth_date,fv_age_sleeper_id:String(p.player_id)});}

test('explicit dated cohort retains 331 unique reviewed identities and date/position integrity',()=>{
  if(gitBlob(rosterBytes)!==pinnedRosterBlob) return; // Regular refresh can advance roster outside this release fixture.
  assert.equal(live.vintage,'2026-12-17');
  assert.equal(Object.keys(live.dob).length,331);
  assert.equal(new Set(Object.values(live.dob).map(d=>d[0])).size,331);
  for(const [name,[id,dob,pos]] of Object.entries(live.dob)){
    const original=dobRows.get(id);
    assert.equal(live.normalizeName(original.name),name);
    assert.equal(original.birth_date,dob);
    assert.equal(live.PLAYER_DB[name].pos,pos);
    assert.equal(new Date(dob+'T00:00:00Z').toISOString().slice(0,10),dob);
  }
});

test('Baun price moves smoothly over a birthday even if the integer roster age lags',()=>{
  const key='zack baun', dob=live.dob[key], p=dobRows.get(dob[0]), saved={...live.PLAYER_DB[key]};
  try{
    setSynced(live,key,p);
    const row=live.PLAYER_DB[key], rm=live.productionMultiplier(key,row.role), raw=live.PROD_MULT[key];
    const prior=live.ageMultiplier('LB',29,row.role,rm,raw);
    const next=live.ageMultiplier('LB',30,row.role,rm,raw);
    const value=am=>Math.round(100*live.POSITION_WEIGHT.LB*am*rm*55);
    const simulate=date=>value(live.effectiveAgeMultiplier('LB',row.age,row.role,key,rm,raw,date));
    assert.equal(gate(live,key),4320);
    assert.equal(Math.abs(value(prior)-value(next)),1055);
    assert.ok(Math.abs(simulate('2026-12-29')-simulate('2026-12-30'))<=4);
    const onDay=simulate('2026-12-30');
    row.age+=1;
    assert.equal(simulate('2026-12-30'),onDay);
  }finally{live.PLAYER_DB[key]=saved;}
});

test('manual age, position and role edits and wrong/missing identity keep legacy math',{skip:!old},()=>{
  const key='zack baun', id=live.dob[key][0], p=dobRows.get(id), save={...live.PLAYER_DB[key]}, saveOld={...old.PLAYER_DB[key]};
  try{
    setSynced(live,key,p);setSynced(old,key,p);
    const r=live.PLAYER_DB[key];
    for(const args of [[r.pos,r.age+1,r.role,key],[r.pos,r.age,'Depth',key],['DL',r.age,r.role,key],['DL',r.age,r.role,'unknown sample']]){
      assert.equal(live.playerValue(...args),old.playerValue(...args));
    }
    assert.equal(live.playerValue(r.pos,r.age,r.role,key,'wrong-sleeper-id'),gate(old,key));
    r.fv_age_sleeper_id='wrong-sleeper-id';
    assert.equal(gate(live,key),gate(old,key));
    r.fv_age_sleeper_id=id;r.birth_date='1996-02-30';
    assert.equal(gate(live,key),gate(old,key));
    for(const key of ['saquon barkley','breece hall','fred warner','josh allen']){
      if(live.PLAYER_DB[key]&&old.PLAYER_DB[key])assert.equal(gate(live,key),gate(old,key));
    }
    for(const [key,value] of Object.entries(live.QA21_OWNER_APPROVED_QB_ROSTER_FV)){
      assert.equal(live.playerValue('QB',27,'Depth',key),value);
    }
  }finally{live.PLAYER_DB[key]=save;old.PLAYER_DB[key]=saveOld;}
});

test('release candidate exactly matches the reviewed hydrated cohort',{skip:!old||gitBlob(rosterBytes)!==pinnedRosterBlob},()=>{
  const changes=[], examples={};
  for(const [key,[id,,pos]] of Object.entries(live.dob)){
    const p=dobRows.get(id);setSynced(live,key,p);setSynced(old,key,p);
    const a=gate(old,key),b=gate(live,key);
    changes.push(b-a);examples[key]=[a,b];
    const r=live.PLAYER_DB[key], raw=live.PROD_MULT[key]??null, rm=live.productionMultiplier(key,r.role);
    assert.equal(r.pos,pos);
    assert.equal(rm,old.productionMultiplier(key,r.role));
    assert.equal(raw,old.PROD_MULT[key]??null);
    if(Object.hasOwn(live.CAL26_FV_OWNER_ANCHORS,key))assert.equal(a,b);
  }
  assert.deepEqual(examples['zack baun'],[4810,4320]);
  assert.deepEqual(examples['myles garrett'],[5494,5283]);
  assert.deepEqual(examples['malik nabers'],[4083,4042]);
  assert.deepEqual(examples['dak prescott'],[5489,5489]);
  assert.equal(changes.filter(v=>v!==0).length,156);
  assert.equal(changes.filter(v=>Math.abs(v)>=250).length,2);
  assert.equal(Math.max(...changes.map(Math.abs)),490);
  console.log('331 hydrated reviewed rows, 156 repriced, 2 moved at least 250 FV. Approved anchors unchanged.');
});
