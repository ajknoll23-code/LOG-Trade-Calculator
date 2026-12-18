'use strict';
// Run from repository root: node model/releases/cal36-*/verify_birthday_quotes.cjs BASE_INDEX [CANDIDATE_INDEX]
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const spec=require('./release.json'),targets=spec.scope;
const inputs=Object.fromEntries(['league_rosters','my_roster'].map(k=>[k,JSON.parse(fs.readFileSync('data/'+k+'.json'))]));
const cache=JSON.parse(fs.readFileSync('data/players_cache.json')).players;
const roster=inputs.league_rosters.rosters.flatMap(r=>['starters','bench','taxi','reserve_ir'].flatMap(k=>r[k]||[]));
const [basePath,candidatePath='index.html']=process.argv.slice(2);
assert.ok(basePath,'Pass pinned PR #34 index');
const base=fs.readFileSync(basePath,'utf8'),candidate=fs.readFileSync(candidatePath,'utf8');
for(const [name,v] of Object.entries(targets)){
  const p=roster.filter(x=>String(x.player_id)===v.id);
  assert.equal(p.length,1,name);assert.equal(p[0].birth_date,v.dob,name);assert.equal(cache[v.id]?.birth_date,v.dob,name);
}
const open='const LOG_VERIFIED_NON_RB_DOB = {\n',start=candidate.indexOf(open)+open.length;
assert.ok(start>open.length);const rowsFor = authority => Object.entries(targets).filter(([,v])=>v.authority===authority)
  .map(([k,v])=>'  '+JSON.stringify(k)+': '+JSON.stringify([v.id,v.dob,v.pos])+',\n').join('');
const appendix=rowsFor('static');
assert.equal(candidate.slice(start,start+appendix.length),appendix);
const runtimeMap='const LOG_VERIFIED_RUNTIME_NON_RB_DOB = {\n'+rowsFor('verified_runtime')+'};';
assert.ok(candidate.includes(runtimeMap));
const runtimeRegion=/\/\/ Roster-only DOB proofs are deliberately excluded[^]*?\n\};\n\n(?=function effectiveAgeMultiplier\()/;
const changedA=candidate.indexOf('    if(!Object.prototype.hasOwnProperty.call(PLAYER_DB,key)) return baseline;',candidate.indexOf('function effectiveAgeMultiplier('));
const changedB=candidate.indexOf('    // Use a reviewed DOB only for canonical player value inputs.',changedA);
assert.ok(changedA>0&&changedB>changedA);
const runtimeGuard=candidate.slice(changedA,changedB);
assert.ok(runtimeGuard.includes('row.runtimeSyncedOnly')&&runtimeGuard.includes('row.fv_age_sleeper_id !== id')&&runtimeGuard.includes('row.birth_date !== dob'));
const previousBlock=`    if(!Object.prototype.hasOwnProperty.call(LOG_VERIFIED_NON_RB_DOB,key) ||
       !Object.prototype.hasOwnProperty.call(PLAYER_DB,key)) return baseline;
    const row = PLAYER_DB[key];
    const [id, dob, canonicalPosition] = LOG_VERIFIED_NON_RB_DOB[key];
`;
const aliasPatch=[
 "  const exactRosterAlias = key==='nolan smith jr' ? '10873' :",
 "    key==='jevón holland' ? '7666' :",
 "    key==='anthony hill jr' ? '13365' :",
 "    key==='deebo samuel sr' ? '5872' : null;"
].join('\n');
const priorAlias="  const exactRosterAlias = key==='nolan smith jr' ? '10873' : key==='jevón holland' ? '7666' : null;";
// The separate full-name lookup work changes no valuation input. Strip the
// reviewed UI-only regions so this scope assertion still pins every FV byte.
const fullNameStart=candidate.indexOf('// Existing independently-checked A-ID02 mappings only.');
const fullNameEnd=candidate.indexOf('function tradePlayerAliasKey(key){',fullNameStart);
assert.ok(fullNameStart>0&&fullNameEnd>fullNameStart);
const switchLine='  if(own(TRADE_VERIFIED_FULL_NAME_ALLOWLIST,key)) return tradeApprovedFullNameAlias(key);';
const priorExactBlock=aliasPatch+[
 '',
 '  if(exactRosterAlias){',
 '    const proof=A_ID02_VERIFIED_SLEEPER_IDENTITIES[exactRosterAlias];',
 '    const hit=PLAYER_DB[proof.curated];',
 '    const verifiedId=hit?.fv_age_sleeper_id ?? PACKAGE_UI_SLEEPER_IDS[proof.curated];',
 '    return hit?.pos===proof.pos && String(verifiedId)===exactRosterAlias ? proof.curated : null;',
 '  }',
].join('\n');
const newSubmitGuard=[
 '  if(tradeKnownFullNameQuotePending(key)){',
 '    input.focus();',
 '    const tag=document.getElementById(`matchTag-${side}`);',
 "    if(tag){tag.textContent=tradeRosterShadowUnavailableText();tag.setAttribute('role','status');}",
 '    return false;',
 '  }',
 '',
].join('\n');
const fullNameRegions=candidate.slice(fullNameStart,fullNameEnd);
assert.ok(fullNameRegions.includes('proof.synced!==key')&&fullNameRegions.includes('String(verifiedId)===id'));
assert.ok(candidate.includes(switchLine)&&candidate.includes(newSubmitGuard));
const unchangedAgeBasis=(candidate.slice(0,fullNameStart)+candidate.slice(fullNameEnd))
 .replace(switchLine,priorExactBlock)
 .replace('if(tradePendingVerifiedRosterShadow(key) || tradeKnownFullNameQuotePending(key)){',
          'if(tradePendingVerifiedRosterShadow(key)){')
 .replace(newSubmitGuard,'');
const reconstructed=(unchangedAgeBasis.slice(0,start)+unchangedAgeBasis.slice(start+appendix.length))
 .replace(runtimeGuard,previousBlock).replace(runtimeRegion,'').replace(aliasPatch,priorAlias);
assert.ok(reconstructed===base,'Unexpected source changes outside the two static proofs, runtime age gate, and two exact suffix aliases');
const orders=['','L','M','LM','ML','MLM','LML'],dayMillis=86400000;
const stamp=Date.parse(spec.as_of+'T21:30:00Z');
class FixedDate extends Date{constructor(...a){super(...(a.length?a:[stamp]));}static now(){return stamp;}}
function read(source,order){
  const h=[...source.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
  const stop=h.indexOf("\ndocument.getElementById('resetBtn')");assert.ok(stop>0);
  return JSON.parse(vm.runInNewContext(h.slice(0,stop)+`
    render=()=>{};
    for(const s of order)if(s==='L'){mergeLeagueRosters(inputs.league_rosters);}else{mergeLiveRoster(inputs.my_roster);}
    const rows={},picks=[],tests={};let entries=0,dupGuards=0;
    for(const [key,p] of Object.entries(PLAYER_DB)){
      const val=playerValueByKey(key);
      rows[key]={value:val,raw:PROD_MULT[key]??null,pos:p.pos,age:p.age,t:p.team,role:p.role,id:p.fv_age_sleeper_id||PACKAGE_UI_SLEEPER_IDS[key]||null};
      if(!Object.hasOwn(POSITION_WEIGHT,p.pos))continue;
      const canonical=tradeVerifiedRosterShadowAlias(key)||key,actual=PLAYER_DB[canonical];
      state.A=[];state.B=[];
      if(!addPlayerAsset('A',titleCase(key),actual.pos,actual.age,actual.role)){
        if(!tradePendingVerifiedRosterShadow(key))throw Error(key+' unexpectedly not addable');
        continue;
      }
      if(state.A[0].value!==playerValueByKey(canonical)||state.A[0].quoteKind!=='canonical')throw Error('quote/model mismatch '+key);
      entries++;
      if(addPlayerAsset('B',titleCase(key),actual.pos,actual.age,actual.role)||state.B.length)throw Error('duplicate escaped '+key);
      dupGuards++;
      if(!Object.hasOwn(targets,key))continue;
      const job=targets[key],birth=job.dob,original={...p};
      if(rows[key].id!==job.id||p.pos!==job.pos)throw Error('Wrong captured player '+key);
      const birthYear=+birth.slice(0,4);
      const asDate=iso=>new Date(iso+'T00:00:00Z');
      const dateOf=t=>new Date(t).toISOString().slice(0,10);
      const nextYear=String(2026+(birth.slice(5)<=asOf.slice(5)?1:0));
      const birthday=asDate(nextYear+birth.slice(4)),later=birthday.getUTCFullYear()-birthYear;
      const days=[dateOf(birthday.getTime()-dayMillis),dateOf(birthday.getTime()),dateOf(birthday.getTime()+dayMillis)];
      const calc=(age,asOfDate,sourceId)=>{const n=normalAge(age);return round(n,asOfDate,sourceId);};
      function normalAge(a){p.age=a;return p.age;}
      const rm=productionMultiplier(key,p.role),raw=PROD_MULT[key];
      const round=(age,d,sid)=>Math.round(100*POSITION_WEIGHT[p.pos]*rm*55*effectiveAgeMultiplier(p.pos,age,p.role,key,rm,raw,d,sid));
      if(round(p.age,asOf,job.id)!==rows[key].value)throw Error('Fixture is not actual canonical math '+key);
      const curve=days.map((d,i)=>calc(later-(i===0?1:0),d,job.id)),
            stale=days.map(d=>calc(later-1,d,job.id)),
            fresh=days.map(d=>calc(later,d,job.id));
      const vintages=[later-1,later].map(a=>calc(a,asOf,job.id));
      const wrongId=calc(later,days[1],'999999900');
      p.birth_date='2000-02-30';const wrongDob=calc(later,days[1],job.id);
      Object.assign(p,original);p.fv_age_sleeper_id='999999901';const wrongRosterId=calc(later,days[1],job.id);
      Object.assign(p,original);p.birth_date=null;const missingDOB=calc(later,days[1],job.id);
      Object.assign(p,original);p.runtimeSyncedOnly=false;const missingRuntimeOrigin=calc(later,days[1],job.id);
      Object.assign(p,original);
      delete p.fv_age_sleeper_id;if(original.fv_age_sleeper_id)p.fv_age_sleeper_id=original.fv_age_sleeper_id;
      if(!Object.hasOwn(original,'birth_date'))delete p.birth_date;
      if(!Object.hasOwn(original,'runtimeSyncedOnly'))delete p.runtimeSyncedOnly;
      tests[key]={days,curve,stale,fresh,vintages,wrongId,wrongDob,wrongRosterId,missingDOB,missingRuntimeOrigin};
    }
    for(const y of PICK_SEASONS)for(let r=1;r<=6;r++)for(const tier of ['early','mid','late'])picks.push(pickValue(r,tier,y));
    JSON.stringify({rows,picks,tests,entries,dupGuards});
  `,{Date:FixedDate,dayMillis,asOf:spec.as_of,inputs,order,targets,URLSearchParams,window:{location:{search:''}},localStorage:{getItem:()=>null},document:{getElementById:()=>null},console:{warn(){},log(){}}}));
}
const summary={},calendar={};let exhaustive=0;
for(const order of orders){
 const a=read(base,order),b=read(candidate,order);
 assert.deepEqual(a.picks,b.picks);
 assert.equal(a.entries,b.entries);assert.equal(b.entries,b.dupGuards);
 assert.deepEqual(Object.keys(a.rows).sort(),Object.keys(b.rows).sort());exhaustive+=b.entries;
 const changes={};for(const k of Object.keys(a.rows)){
   const {value:old,...oldMeta}=a.rows[k];
   const {value:newVal,...newMeta}=b.rows[k];
   assert.deepEqual(oldMeta,newMeta,k);
   if(!Object.hasOwn(targets,k)){assert.equal(old,newVal,k);continue;}
   if(old!==newVal)changes[k]={before:old,after:newVal};
   assert.ok(Math.abs(old-newVal)<=.12*old,k+' entry price cap');
   const x=a.tests[k],y=b.tests[k];
   assert.deepEqual(y.curve,y.stale,k+' stale age');assert.deepEqual(y.curve,y.fresh,k+' refreshed age');
   assert.equal(y.vintages[0],y.vintages[1],k+' fixed as-of age independence');
   assert.equal(y.wrongId,x.curve[1],k+' explicit wrong ID rejected');
   assert.equal(y.wrongDob,x.curve[1],k+' wrong DOB rejected');
   assert.equal(y.wrongRosterId,x.curve[1],k+' wrong loaded ID rejected');
   if(targets[k].authority==='verified_runtime'){
     assert.equal(y.missingDOB,x.curve[1],k+' a missing runtime DOB must not inherit a known quote');
     assert.equal(y.missingRuntimeOrigin,x.curve[1],k+' an unverified/static origin must not inherit a runtime quote');
   }
   const rawGap=Math.abs(x.curve[1]-x.curve[0]),smoothGap=Math.abs(y.curve[1]-y.curve[0]);
   assert.ok(smoothGap<=3&&smoothGap<rawGap,k+' boundary smoothing');
   if(order==='L')calendar[k]={date:y.days[1],old:x.curve.slice(0,2),smooth:y.curve.slice(0,2),
     fixed_vintage:y.vintages[0],observed_before:old,observed_after:newVal,raw_step:rawGap,smooth_step:smoothGap};
 }
 if(order.includes('L'))assert.equal(Object.keys(b.tests).length,7);
 summary[order||'static']={totalRows:Object.keys(a.rows).length,entryChecks:b.entries,duplicateChecks:b.dupGuards,unchangedPickTiers:a.picks.length,changes};
}
console.log(JSON.stringify({exhaustive,summary,calendar},null,2));
