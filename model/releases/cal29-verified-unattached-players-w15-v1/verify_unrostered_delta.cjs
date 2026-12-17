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
    if(order==='future-club'){
       mergeLeagueRosters({synced_at:1797534126,rosters:[{roster_id:1,bench:[
         {player_id:'7049',name:'Jauan Jennings',position:'WR',fantasy_positions:['WR'],age:29,team:'DEN',status:'Active'},
         {player_id:'6768',name:'Tua Tagovailoa',position:'QB',fantasy_positions:['QB'],age:28,team:'LV',status:'Active'}
       ]}]});
    }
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
 return {rows:JSON.parse(ctx.rows),picks:JSON.parse(ctx.picks),quotes:JSON.parse(ctx.quoteChecks(['jauan jennings','tua tagovailoa']))};
}


const aKey='jauan jennings', bKey='tua tagovailoa';
const m=manifest.cases;
for(const mode of ['static','league','own','repeat']){
  const original=run(base,mode), patched=run(target,mode);
  assert.deepEqual(original.picks,patched.picks);
  assert.deepEqual(Object.keys(original.rows),Object.keys(patched.rows));
  assert.deepEqual(Object.keys(original.rows).filter(k=>original.rows[k].fv!==patched.rows[k].fv),[aKey]);
  assert.deepEqual(Object.keys(original.rows).filter(k=>original.rows[k].raw!==patched.rows[k].raw),[aKey]);
  for(const name of [aKey,bKey]){
    const a=original.rows[name],b=patched.rows[name],q=m[name];
    assert.equal(a.id,q.id);assert.equal(b.id,q.id);
    assert.equal(a.pos,q.position);assert.equal(b.pos,q.position);
    assert.equal(a.a,b.a);
    assert.equal(a.raw,q.old_raw);assert.equal(b.raw,q.deployed_raw);
    assert.equal(a.role,q.role_old);assert.equal(b.role,'Speculative');
    assert.equal(b.team,'FA');
    assert(patched.quotes[name].kept&&patched.quotes[name].stale&&patched.quotes[name].added);
    assert.equal(patched.quotes[name].priced,b.fv);
    assert.equal(patched.quotes[name].kind,'canonical');
  }
  assert(patched.rows[aKey].fv/original.rows[aKey].fv>.70);
  assert(patched.rows[aKey].fv/original.rows[aKey].fv<.95);
  assert.equal(original.rows[bKey].fv,patched.rows[bKey].fv);
  console.log(mode,{jennings:[original.rows[aKey].fv,patched.rows[aKey].fv],tua:patched.rows[bKey].fv});
}

const afterSigning=run(target,'future-club');
assert.equal(afterSigning.rows['jauan jennings'].team,'DEN','new verified team update must take precedence');
assert.equal(afterSigning.rows['tua tagovailoa'].team,'LV','new verified team update must take precedence');
console.log('Verified later club snapshots supersede the old unsigned-team fallback.');
