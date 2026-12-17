'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const path=require('node:path');
const base=process.argv[2];
assert(base,'Provide a local copy of release.json base_commit:index.html first');
const target=process.argv[3] || 'index.html';
const p=path.join(__dirname,'release.json');
const fixture='data/league_rosters.json',own='data/my_roster.json';
const manifest=JSON.parse(fs.readFileSync(p));
const docs={rosters:JSON.parse(fs.readFileSync(fixture)),personal:JSON.parse(fs.readFileSync(own))};
const timestamp=Date.parse('2026-12-17T20:00:00Z');
class FixedDate extends Date {constructor(...arg){super(...(arg.length?arg:[timestamp]));} static now(){return timestamp;}}
function run(path,order) {
 const html=fs.readFileSync(path,'utf8');
 const s=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(e=>e[1]).find(x=>x.includes('const PLAYER_DB = {'));
 const stop=s.indexOf("\ndocument.getElementById('resetBtn')");
 const ctx=vm.createContext({window:{location:{search:''}},URLSearchParams,
     localStorage:{getItem(){return null}},console:{warn(){},log(){}},Date:FixedDate,docs,order,
     document:{getElementById(){return null}}});
 vm.runInContext(s.slice(0,stop)+`
    render=()=>{};
    if(order==='league'){mergeLeagueRosters(docs.rosters);mergeLiveRoster(docs.personal);}
    if(order==='own'){mergeLiveRoster(docs.personal);mergeLeagueRosters(docs.rosters);}
    if(order==='repeat'){mergeLiveRoster(docs.personal);mergeLeagueRosters(docs.rosters);mergeLeagueRosters(docs.rosters);}
    globalThis.rows=JSON.stringify(Object.fromEntries(Object.entries(PLAYER_DB).map(([k,p])=>[k,{fv:playerValueByKey(k),a:p.age,id:p.fv_age_sleeper_id||PACKAGE_UI_SLEEPER_IDS[k]||null,role:p.role,pos:p.pos,raw:PROD_MULT[k]??null}])));
    globalThis.picks=JSON.stringify(['early','mid','late'].map(slot=>Array.from({length:6},(_,i)=>pickValue(i+1,slot,2027))));
    globalThis.quoteChecks=(keys)=>{
       const b={};for(const key of keys){
        const row=PLAYER_DB[key], prior={id:'test',type:'player',name:titleCase(key),pos:row.pos,age:row.age,role:row.role,quoteKind:'canonical',quoteSleeperId:row.fv_age_sleeper_id,value:1};
        state.A=[prior];
        const stale=savedTradePlayerQuoteIsStale(prior);const kept=state.A[0].value===1;
        state.A=[];
        const added=addPlayerAsset('A',titleCase(key),row.pos,row.age,row.role);
        b[key]={stale,kept,added,priced:state.A[0].value,kind:state.A[0].quoteKind};
        state.A=[];
       }return JSON.stringify(b);
    };
  `,ctx);
 return {rows:JSON.parse(ctx.rows),picks:JSON.parse(ctx.picks),quotes:JSON.parse(ctx.quoteChecks(Object.keys(manifest.players)))};
}
const keys=Object.keys(manifest.players).sort();
const release={};
for(const mode of ['static','league','own','repeat']){
 const old=run(base,mode), latest=run(target,mode);
 assert.deepEqual(Object.keys(old.rows),Object.keys(latest.rows));
 assert.deepEqual(old.picks,latest.picks);
 assert.deepEqual(Object.keys(latest.rows).filter(k=>old.rows[k].fv!==latest.rows[k].fv).sort(),keys);
 assert.deepEqual(Object.keys(latest.rows).filter(k=>old.rows[k].raw!==latest.rows[k].raw).sort(),keys);
 for(const key of keys){
  const a=old.rows[key],b=latest.rows[key],m=manifest.players[key],q=latest.quotes[key];
  assert.equal(a.raw,m.old_raw);
  assert.equal(b.raw,m.deployed_raw);
  assert.equal(a.role,b.role);
  assert.equal(a.pos,b.pos);assert.equal(b.pos,m.pos);
  assert.equal(a.a,b.a);
  assert.equal(b.id,m.id);
  assert((b.fv-a.fv)*(m.recommendation==='up'?1:-1)>0);
  assert(Math.abs(b.fv/a.fv-1)<=manifest.exact_fixture_fv_limit+1e-10, [key,a.fv,b.fv]);
  assert.equal(a.fv,mode==='static'?m.exact_test_fixture.static_before:m.exact_test_fixture.rostered_before);
  assert.equal(b.fv,mode==='static'?m.exact_test_fixture.static_after:m.exact_test_fixture.rostered_after);
  assert.equal(q.priced,b.fv);
  assert.equal(q.kind,'canonical');
  assert(q.kept&&q.stale&&q.added);
  if(mode==='repeat'){
   release[key]={pre:a.fv,post:b.fv,id:b.id};
  }
 }
 console.log(mode,Object.keys(latest.rows).length,'rows; only approved names change',keys.join(', '));
}
console.log(JSON.stringify(release,null,2));

