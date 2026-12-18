'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync(process.env.TRADE_RESULT_INDEX||'index.html','utf8');
const script=[...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)].map(m=>m[1]).find(s=>s.includes('function mergeLeagueRosters'));
const start="document.getElementById('resetBtn').addEventListener('click', clearCalculator);";
assert(script.includes(start));
const valid=JSON.parse(fs.readFileSync('data/league_rosters.json')),own=JSON.parse(fs.readFileSync('data/my_roster.json'));
function fixture(){
 const ts=valid.synced_at*1000+15*60000;
 const Clock=class extends Date {static now(){return ts;}};
 let response;const ui={};let draws=0;
 const ctx=vm.createContext({Date:Clock,URLSearchParams,window:{location:{search:''}},localStorage:{getItem:()=>null},
   fetch:()=>Promise.resolve({ok:true,json:()=>response}),document:{getElementById(id){return ui[id]??=( {value:'',style:{},innerHTML:''} );}},
   draw:()=>++draws,console:{warn(){}}});
 const run=s=>vm.runInContext(s,ctx);
 run(script.slice(0,script.indexOf(start))+'\nrender=draw;');
 return {ctx,run,ui,n:()=>draws,feed:x=>response=x};
}
const newValid=(delta=1)=>({...structuredClone(valid),synced_at:valid.synced_at+delta});
const league=f=>f.run('JSON.stringify(LEAGUE_ROSTERS)');
const roster=f=>JSON.parse(f.run('JSON.stringify(MY_ROSTER)'));
async function sync(f,data){f.feed(data);await f.run('syncLeagueFromGitHub()');}

test('reject partial, duplicate, out-of-league and wrong-league receipts before changing ownership',async()=>{
 const f=fixture();
 await sync(f,valid);const pinned=league(f),stamp=f.run('LEAGUE_ROSTERS_SOURCE_STAMP');
 for(const breakData of [
  d=>d.rosters.pop(), d=>{d.rosters[11]=structuredClone(d.rosters[0]);}, d=>{d.rosters[11].roster_id=13;},
  d=>{d.league_id='other';}, d=>{delete d.rosters[11].reserve_ir;}, d=>{d.rosters[11].bench.push(d.rosters[0].bench[0]);}
 ]){
   const late=newValid();breakData(late);
   await sync(f,late);assert.equal(league(f),pinned);assert.equal(f.run('LEAGUE_ROSTERS_SOURCE_STAMP'),stamp);
   assert.match(f.ui.leagueSyncStatus.innerHTML,/keeping the last verified/);
 }
 await sync(f,newValid());assert.equal(f.run('LEAGUE_ROSTERS_SOURCE_STAMP'),valid.synced_at+1);
});
test('preserve confirmed team after personal response; newer complete feed updates its roster',async()=>{
 const f=fixture(); await sync(f,valid);
 assert.equal(f.ui.teamPicker.value,'');
 const id=String(own.roster_id)==='12'?'11':'12';
 f.run('switchToTeam('+JSON.stringify(id)+')');
 const before=roster(f);f.ctx.personal=own;
 f.run('mergeLiveRoster(personal);populateTeamPicker();');
 assert.equal(f.ui.teamPicker.value,id);assert.deepEqual(roster(f),before);
 const after=newValid(10);const t=after.rosters.find(x=>String(x.roster_id)===id);
 const donor=after.rosters.find(x=>String(x.roster_id)!==id);
 t.bench.push(donor.bench.pop());
 await sync(f,after);assert.equal(f.ui.teamPicker.value,id);
 assert.equal(roster(f).length,before.length+1);
 await sync(f,valid);assert.equal(roster(f).length,before.length+1);
});
test('a delayed same-team personal snapshot does not strip reserve from selected complete roster',async()=>{
 const f=fixture(); await sync(f,valid);
 f.run('switchToTeam('+JSON.stringify(String(own.roster_id))+')');
 const confirmed=roster(f);
 f.ctx.personal=own;f.run('mergeLiveRoster(personal);populateTeamPicker();');
 assert.deepEqual(roster(f),confirmed);
 assert.equal(f.ui.teamPicker.value,String(own.roster_id));
});
