'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const manifest=require('./release.json');
const t=Date.parse('2026-12-17T21:30:00Z');
class D extends Date{constructor(...a){super(...(a.length?a:[t]));}static now(){return t;}}
const docs=Object.fromEntries(['my_roster','league_rosters'].map(k=>[k,JSON.parse(fs.readFileSync('data/'+k+'.json'))]));
const cache=JSON.parse(fs.readFileSync('data/players_cache.json')).players;
const scopedCache=Object.fromEntries(Object.values(manifest.modelled_players).map(x=>[x.id,cache[x.id]]));
const jobs=manifest.modelled_players;
const keys=Object.keys(jobs).sort();
function evaluate(file,order,verifyNew){
 const h=fs.readFileSync(file,'utf8');
 const chunk=[...h.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
 const stop=chunk.indexOf("\ndocument.getElementById('resetBtn')");
 assert.ok(stop>0);
 const r=vm.runInNewContext(chunk.slice(0,stop)+`
   render=()=>{};
   if(verifyNew){
    for(const key of Object.keys(jobs)){
     const job=jobs[key],model=PLAYER_DB[key];const expected=job.calendar_age;
     const rosterRecord=docs.league_rosters.rosters.flatMap(r=>['starters','bench','taxi','reserve_ir'].flatMap(s=>r[s]||[])).find(p=>String(p.player_id)===job.id);
     const c=scopedCache[job.id];
     const consistent=rosterRecord || (c && {...c,name:c.full_name||[c.first_name,c.last_name].filter(Boolean).join(' ')});

     if(!consistent)throw Error('Exact origin record absent in fixture: '+key);
     const stale={...consistent,age:job.model_age};
     const sync=Date.parse('2026-12-17T13:00:00Z')/1000;
     function check(p,time,age,reason){
      const value=resolveSyncedRosterAge(p,key,model,time);
      if(value!==age)throw Error(key+' age custody '+reason+' got '+value);
     }
     check(stale,sync,expected,'match');
     check({...stale,player_id:'999999999'},sync,job.model_age,'wrong id');
     check({...stale,birth_date:'2000-01-01'},sync,job.model_age,'wrong date');
     check({...stale,position:'RB'},sync,job.model_age,'wrong position');
     check(stale,sync*1000,job.model_age,'bad units/date');
     check(stale,Date.parse('2027-03-01T00:00:00Z')/1000,job.model_age,'future timestamp');
    }
   }
   for(const f of order)if(f==='L'){mergeLeagueRosters(docs.league_rosters);}else{mergeLiveRoster(docs.my_roster);}
   const rows={};const picks=[];
   for(const [k,p] of Object.entries(PLAYER_DB)){
     rows[k]={age:p.age,pos:p.pos,role:p.role,team:p.team,raw:PROD_MULT[k]??null,
               id:p.fv_age_sleeper_id||PACKAGE_UI_SLEEPER_IDS[k]||null,fv:playerValueByKey(k)};
     if(verifyNew && Object.hasOwn(jobs,k)){
       state.A=[];
       if(!addPlayerAsset('A',titleCase(k),p.pos,p.age,p.role))throw Error('Expected actual adding control for '+k);
       const q=state.A[0];
       if(q.value!==rows[k].fv || q.quoteKind!=='canonical')throw Error('Incorrect trade-entry quote '+k);
     }
   }
   for(const y of PICK_SEASONS)for(let r=1;r<=6;r++)for(const tier of ['early','mid','late'])picks.push(pickValue(r,tier,y));
   JSON.stringify({rows,picks});
 `,{Date:D,docs,order,jobs,scopedCache,verifyNew,URLSearchParams,window:{location:{search:''}},localStorage:{getItem:()=>null},document:{getElementById:()=>null},console:{log(){},warn(){}}});
 return JSON.parse(r);
}
const results={};
for(const order of ['', 'L','M','LM','ML','MLM','LML']){
 const a=evaluate(process.argv[2],order,false),b=evaluate(process.argv[3]||'index.html',order,true);
 assert.deepEqual(a.picks,b.picks);
 assert.deepEqual(Object.keys(a.rows).sort(),Object.keys(b.rows).sort());
 assert.deepEqual(Object.keys(a.rows).filter(k=>a.rows[k].fv!==b.rows[k].fv).sort(),keys);
 const data={};
 for(const k of Object.keys(a.rows)){
  const old=a.rows[k],now=b.rows[k];
  if(!keys.includes(k)){assert.deepEqual(old,now);continue;}
  const p=jobs[k];
  for(const prop of ['role','team','raw','id','pos'])assert.equal(old[prop],now[prop],k+' '+prop);
  assert.equal(now.id,p.id);assert.equal(now.age,p.calendar_age);
  assert.equal(old.fv,p.current_fv);assert.equal(now.fv,p.simulation_existing_curve);
  assert.ok(Math.abs((now.fv-old.fv)/old.fv)<=manifest.absolute_fv_relative_cap);
  data[k]={before:old.fv,after:now.fv};
 }
 results[order||'static']={rows:Object.keys(a.rows).length,unchanged_pick_tiers:a.picks.length,changes:data};
}
console.log(JSON.stringify(results,null,2));
