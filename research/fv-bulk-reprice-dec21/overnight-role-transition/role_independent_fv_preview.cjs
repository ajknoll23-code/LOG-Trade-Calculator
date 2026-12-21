'use strict';
// Research prototype only. A frozen legacy numeric starting point is deliberately
// labeled a carryforward, never treated as new production or an owner price pin.
const {strict:a}=require('node:assert'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),vm=require('node:vm');
const [root,out]=process.argv.slice(2),at='2026-12-21T06:29:00Z',day=at.slice(0,10);
const assets=['index.html','free-agent-board.html'], rosterPaths=['data/league_rosters.json','data/my_roster.json'];
const buf=Object.fromEntries([...assets,...rosterPaths].map(k=>[k,fs.readFileSync(path.join(root,k))]));
const {replay}=require(path.join(root,'scripts/validation/trade_release_gate/check_quote_release.cjs'));
const base=replay(root,day,at);
const choose=Object.assign(Object.fromEntries(base.static.map(x=>[x.key,x])),Object.fromEntries(base['league-first'].map(x=>[x.key,x])));
const byKey=Object.fromEntries(Object.entries(choose).flatMap(([k,x])=>{
 if(x.anchor!==null)return [];
 const raw=x.raw??null;
 const defaultProd=Number.isFinite(raw)?Math.max(raw,.15):.15;
 const carry=defaultProd!==x.productionMultiplier?x.productionMultiplier:null;
 const youth=x.pos==='RB'&&x.role==='Elite'&&Number.isFinite(raw)&&raw>=.65&&x.age<=25;
 if(carry===null&&!youth)return [];
 return [[k,{id:x.id,pos:x.pos,observedRaw:raw,carry,youth,
   reason:carry!==null?(raw===null?'missing_production_previous_estimate':'historical_production_floor_override'):'historical_young_RB_age_policy'}]];
}));
const anchorPoint='function playerValue(pos, age, role, name, sourceSleeperId=null){';
function unique(s,x){a.equal(s.split(x).length,2,x);}
function synthetic(raw){
 unique(raw,anchorPoint);
 const low=raw.indexOf(anchorPoint),high=raw.indexOf('\n}',low);
 a(high>low);
 const body=raw.slice(low,high);
 const source=`const rm = productionMultiplier(name || '', role);
  const normKey = normalizeName(name || '');
  const rawRm = PROD_MULT.hasOwnProperty(normKey) ? PROD_MULT[normKey] : null;
  const am = effectiveAgeMultiplier(pos, age, role, name, rm, rawRm, null, sourceSleeperId);`;
 const replacement=`const normKey = normalizeName(name || '');
  const rawRm = PROD_MULT.hasOwnProperty(normKey) ? PROD_MULT[normKey] : null;
  const canonicalRow=PLAYER_DB[normKey];
  const canonicalInput=canonicalRow?.pos===pos && canonicalRow.age===age && canonicalRow.role===role;
  const scopeId=String(sourceSleeperId??'');
  const prior=canonicalInput && Object.hasOwn(ROLE_PRIOR_SHADOW,normKey) ? ROLE_PRIOR_SHADOW[normKey] : null;
  const usable=prior && prior.pos===pos && (!scopeId||(prior.id!==null&&String(prior.id)===scopeId));
  const successor=usable && Object.hasOwn(ROLE_PRIOR_SHADOW_SUCCESSORS,normKey) ? ROLE_PRIOR_SHADOW_SUCCESSORS[normKey] : null;
  // A small raw bump must not accidentally lose a larger legacy numeric
  // estimate. A named, independently reviewed successor can retire it.
  const retired=rolePriorShadowSuccessorAllowed(prior,successor,pos,rawRm);
  const measured=Number.isFinite(rawRm)?Math.max(rawRm,.15):.15;
  const rm=canonicalInput
    ? (usable && !retired && prior.carry!==null ? Math.max(measured,prior.carry) : measured)
    : productionMultiplier(name || '',role);
  const curve=canonicalInput ? (usable && !retired && prior.youth ? 'CanonicalCarryforwardRBPolicy' : 'CanonicalRoleNeutralShadow') : role;
  const am = effectiveAgeMultiplier(pos, age, curve, name, rm, rawRm, null, sourceSleeperId);`;
 unique(body,source);
 const priorJson=JSON.stringify(byKey).replace(/</g,'\\u003c');
 const migration=`
const ROLE_PRIOR_SHADOW=Object.freeze(${priorJson});
// No retired prices are approved in this prototype. The object is mutable
// only so the isolated VM can exercise adversarial release-gate fixtures.
const ROLE_PRIOR_SHADOW_SUCCESSORS={};
function rolePriorShadowSuccessorAllowed(prior,proof,pos,raw){
  if(!prior || !proof || !/^\\d{1,12}$/.test(String(prior.id??'')) ||
     String(proof.id)!==String(prior.id) || proof.pos!==pos || prior.pos!==pos ||
     proof.observedRaw!==raw || !Number.isFinite(raw) || raw<.15 || raw>1.55 ||
     typeof proof.reviewedAt!=='string' || !/^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z$/.test(proof.reviewedAt))return false;
  const time=new Date(proof.reviewedAt);
  return Number.isFinite(time.getTime()) && time.toISOString().replace('.000Z','Z')===proof.reviewedAt &&
    time.getTime()>Date.parse("2026-12-21T06:29:00Z") && time.getTime()<=Date.now() &&
    typeof proof.receipt==='string' && /^[0-9a-f]{64}$/.test(proof.receipt);
}
`;
 let s=raw.slice(0,low)+migration+body.replace(source,replacement)+raw.slice(high);
 const ageGuard='row.role !== role || !Number.isInteger(age) ||';
 unique(s,ageGuard);
 s=s.replace(ageGuard,'(row.role !== role && role !== "CanonicalRoleNeutralShadow") || !Number.isInteger(age) ||');
 const young1="if(pos === 'RB' && role === 'Elite' && age <= 25 &&";
 const young2="    role === 'Elite' &&\n    typeof rawProduction === 'number'";
 for(const [old,switchTo] of [[young1,"if(pos === 'RB' && (role === 'Elite' || role === 'CanonicalCarryforwardRBPolicy') && age <= 25 &&"],
                           [young2,"    (role === 'Elite' || role === 'CanonicalCarryforwardRBPolicy') &&\n    typeof rawProduction === 'number'"]]){
   unique(s,old);s=s.replace(old,switchTo);
 }

 return s;
}
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'role-independent-fv-preview-'));
const rt={};
try{
 fs.mkdirSync(path.join(dir,'data'));
 for(const p of rosterPaths)fs.writeFileSync(path.join(dir,p),buf[p]);
 for(const p of assets)fs.writeFileSync(path.join(dir,p),synthetic(buf[p].toString()));
 for(const t of [at,'2026-12-22T06:29:00Z','2026-12-25T06:29:00Z','2027-01-01T06:29:00Z']){
  const d=t.slice(0,10),old=replay(root,d,t),now=replay(dir,d,t);
  a.deepEqual(old.ownerPolicy,now.ownerPolicy);
  rt[t]={};
  for(const order of ['static','league','personal-first','league-first']){
   a.deepEqual(now[order].map(x=>[x.id,x.key,x.pos,x.fv,x.anchor]),old[order].map(x=>[x.id,x.key,x.pos,x.fv,x.anchor]),t+' '+order);
   rt[t][order]=now[order].length;
  }
 }
 const source=fs.readFileSync(path.join(dir,'index.html'),'utf8');
 const inline=[...source.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
 const end=inline.indexOf("\ndocument.getElementById('resetBtn')");a(end>0);
 class Clock extends Date{constructor(...x){super(...(x.length?x:[Date.parse(at)]));}static now(){return this._testNow ?? Date.parse(at);}}
 const doc=new Map();
 const e=vm.runInNewContext(inline.slice(0,end)+`
   render=()=>{};mergeLeagueRosters(roster);mergeLiveRoster(personal);
   (() => {
    let sweeps=0,first=null;
    for(const [k,r] of Object.entries(PLAYER_DB)){
      const old=r.role, initial=playerValueByKey(k);
      for(const tag of Object.keys(ROLE_MULT)){
        r.role=tag;
        if(playerValueByKey(k)!==initial)throw new Error(k+' moved after role label '+tag);
        sweeps++;
      }
      r.role=old;
    }
    const k='emmett johnson', row=PLAYER_DB[k], input='13337';
    const live=playerValueByKey(k);
    const mislabeled=playerValue(row.pos,row.age,row.role,titleCase(k),'9228');
    const had=Object.hasOwn(PROD_MULT,k),raw=PROD_MULT[k];
    let measured,reclass,rawWithoutReceipt,rawWrongId,rawStale,rawWrongNumber,rawFuture,rawSettled;
    try { 
      PROD_MULT[k]=.3; measured=playerValue(row.pos,row.age,row.role,titleCase(k),input);
      row.role='Elite'; reclass=playerValue(row.pos,row.age,row.role,titleCase(k),input);
      PROD_MULT[k]=.16;
      const quote=()=>playerValue(row.pos,row.age,row.role,titleCase(k),input);
      rawWithoutReceipt=quote();
      // A fixture is not authorization for a real reprice.
      const common={id:'13337',pos:'RB',observedRaw:.16,reviewedAt:'2026-12-21T06:29:01Z',receipt:'2'.repeat(64)};
      const good={...common,reviewedAt:'2026-12-21T06:29:00Z'};
      for(const [variant,key] of [[{...common,id:'9228'},'id'],[good,'stale'],[{...common,observedRaw:.17},'mismatch']]){
        ROLE_PRIOR_SHADOW_SUCCESSORS[k]=variant;
        if(key==='id')rawWrongId=quote();
        if(key==='stale')rawStale=quote();
        if(key==='mismatch')rawWrongNumber=quote();
      }
      ROLE_PRIOR_SHADOW_SUCCESSORS[k]=common;
      rawFuture=quote();
      Date._testNow=Date.now()+1000;
      rawSettled=quote();
      delete Date._testNow;
      delete ROLE_PRIOR_SHADOW_SUCCESSORS[k];
    }finally{if(had)PROD_MULT[k]=raw;else delete PROD_MULT[k];}
    const estimated=tradeWhatIfPlayerValue('QB',25,'Depth','Test Hypothetical');
    const whatIfHigh=tradeWhatIfPlayerValue('QB',25,'Elite','Test Hypothetical');
    const sample=[];
    for(const [key,p] of Object.entries(ROLE_PRIOR_SHADOW)){
     if(p.carry===null)continue;
     const after=PLAYER_DB[key], old=PROD_MULT[key], had=Object.hasOwn(PROD_MULT,key);
     let previous=0;
     try {
       for(const v of [.15,.150001,.151,.16,.18,.219999,.22,.30,.65,1.55]){
        PROD_MULT[key]=v;
        const val=playerValueByKey(key);
        if(val<previous)throw new Error('legacy prior reintroduced price cliff for '+key+' at '+v);
        previous=val;
       }
     }finally{if(had)PROD_MULT[key]=old;else delete PROD_MULT[key];}
     sample.push(key);
    }
    return {sweeps,live,mislabeled,measured,reclass,estimated,whatIfHigh,
      rawWithoutReceipt,rawWrongId,rawStale,rawWrongNumber,rawFuture,rawSettled,monotonePriorTests:sample.length*10};
   })()`,{Date:Clock,URLSearchParams,window:{location:{search:''}},
     document:{getElementById:id=>{if(!doc.has(id))doc.set(id,{dataset:{},style:{},setAttribute(){},focus(){}});return doc.get(id);}},
     localStorage:{getItem:()=>null},console:{warn(){},log(){}},
     roster:JSON.parse(buf[rosterPaths[0]]),personal:JSON.parse(buf[rosterPaths[1]])});
 a.equal(e.sweeps,661*7);
 a.equal(e.live,1077);
 a(e.mislabeled<e.live,'wrong exact ID cannot borrow provisional prior');
 a(e.measured!==e.live,'new production supersedes prior');
 a.equal(e.measured,e.reclass,'new input ignores arbitrary role changes');
 a.equal(e.rawWithoutReceipt,e.live);
 a.equal(e.rawWrongId,e.live);
 a.equal(e.rawStale,e.live);
 a.equal(e.rawWrongNumber,e.live);
 a.equal(e.rawFuture,e.live,'future-dated receipt cannot retire a legacy prior');
 a(e.rawSettled<e.live,'exact, settled successor can retire a legacy carryforward in this fixture');
 a(e.monotonePriorTests>700);
 a(e.estimated<e.whatIfHigh,'what-if user assumptions not broken');
 for(const [k,v] of Object.entries(buf))a(fs.readFileSync(path.join(root,k)).equals(v));
 const counts=Object.fromEntries([...new Set(Object.values(byKey).map(r=>r.reason))].map(k=>[k,Object.values(byKey).filter(r=>r.reason===k).length]));
 fs.writeFileSync(out,JSON.stringify({status:'shadow_only_migration_not_production',baseline:at,
   simulated_dates_and_modes:rt,prior_counts:counts,prior_entries:byKey,synthetic_guard_checks:e},null,2)+'\n');
 console.log({rt,counts,e});
}finally{fs.rmSync(dir,{force:true,recursive:true});}
