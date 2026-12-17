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
    globalThis.rows=JSON.stringify(Object.fromEntries(Object.entries(PLAYER_DB).map(([k,p])=>[k,{fv:playerValueByKey(k),a:p.age,id:p.fv_age_sleeper_id||PACKAGE_UI_SLEEPER_IDS[k]||null,role:p.role,team:p.team,pos:p.pos,raw:PROD_MULT[k]??null}])));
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
 return {rows:JSON.parse(ctx.rows),picks:JSON.parse(ctx.picks),quotes:JSON.parse(ctx.quoteChecks(['daniel jones','joe burrow']))};
}

const down='daniel jones', keep='joe burrow';
assert.equal(manifest.cases[down].id,'5870');
assert.equal(manifest.cases[keep].id,'6770');
for(const mode of ['static','league','own','repeat']){
 const old=run(base,mode), latest=run(target,mode);
 assert.deepEqual(old.picks,latest.picks);
 assert.deepEqual(Object.keys(old.rows),Object.keys(latest.rows));
 const delta=Object.keys(old.rows).filter(k=>old.rows[k].fv!==latest.rows[k].fv);
 assert.deepEqual(delta,[down]);
 const a=old.rows[down], b=latest.rows[down], u=latest.rows[keep];
 assert.equal(a.id,b.id);assert.equal(b.id,'5870');assert.equal(u.id,'6770');
 assert.equal(a.raw,manifest.cases[down].published_raw);
 assert.equal(b.raw,manifest.cases[down].recommended_raw);
 assert.equal(a.role,'Starter');assert.equal(b.role,'Depth');
 assert.equal(b.team,'ATL');assert.equal(a.pos,'QB');assert.equal(b.pos,'QB');
 assert.equal(a.a,b.a);assert(a.fv>old.rows[keep].fv);assert(b.fv<u.fv);
 assert(b.fv/a.fv>=.70 && b.fv/a.fv<=.9);
 assert.deepEqual(u,old.rows[keep]);
 assert.deepEqual(Object.keys(old.rows).filter(k=>old.rows[k].raw!==latest.rows[k].raw),[down]);
 for(const key of [down,keep]){
   assert(latest.quotes[key].stale&&latest.quotes[key].kept&&latest.quotes[key].added);
   assert.equal(latest.quotes[key].priced,latest.rows[key].fv);
   assert.equal(latest.quotes[key].kind,'canonical');
 }
 console.log(mode,{jones_before:a.fv,jones_after:b.fv,burrow_unchanged:u.fv});
}
