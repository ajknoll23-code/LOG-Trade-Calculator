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


test('late cached personal data cannot roll back newer league player evidence',async()=>{
 const f=fixture();
 const newer=newValid(10), target=structuredClone(own.starters.find(x=>x.player_id&&x.player_id!=='0'));
 const same=newer.rosters.find(r=>String(r.roster_id)===String(own.roster_id));
 assert.ok(same);
 const clean=[...same.starters,...same.bench,...same.taxi,...same.reserve_ir].find(p=>p.player_id===target.player_id);
 clean.injury_status='Questionable';
 await sync(f,newer);
 f.ctx.sid=String(target.player_id);
 const before=f.run('Object.values(PLAYER_DB).find(row=>row.fv_age_sleeper_id===sid)?.injury');
 assert.equal(before,'Questionable');
 const stale=structuredClone(own);
 stale.starters.find(p=>p.player_id===target.player_id).injury_status='Out';
 f.feed(stale);await f.run('syncRosterFromGitHub()');
 const after=f.run('Object.values(PLAYER_DB).find(row=>row.fv_age_sleeper_id===sid)?.injury');
 assert.equal(after,before);
 assert.match(f.ui.liveStatus.innerHTML,/Kept the newer verified/);
 assert.equal(f.run('String(OWN_ROSTER_ID)'),String(own.roster_id));
});


test('switching KTC identity discards a pending ballot and prevents sending it as another team',()=>{
 const f=fixture(); f.ctx.localStorage.setItem=()=>{}; f.ctx.localStorage.removeItem=()=>{};
 f.run(`state.teamConfirmed=true;MY_ROSTER_ID=2;
 LEAGUE_ROSTERS={2:{players:[]},3:{players:[{key:'abdul carter'}]}};
 ktcTrioVoter='2';ktcTrio=[{key:'abdul carter'},{key:'brian burns'},{key:'cj stroud'}];
 ktcAssignments={'abdul carter':'keep','brian burns':'trade','cj stroud':'cut'};
 renderKTC=()=>{};
 `);
 assert.equal(f.run('ktcBallotStillEligible()'),true);
 f.run('MY_ROSTER_ID=3;ktcSubmit()');
 assert.equal(f.run('ktcTrio'),null);
 assert.equal(f.run('Object.keys(ktcAssignments).length'),0);
 assert.equal(f.run('ktcTrioVoter'),'3');
});
test('same-team refresh does not retain a ballot after ownership changes',()=>{
 const f=fixture();
 f.run(`state.teamConfirmed=true;MY_ROSTER_ID=2;LEAGUE_ROSTERS={2:{players:[]}};
 ktcTrioVoter='2';ktcTrio=[{key:'abdul carter'}];ktcAssignments={'abdul carter':'keep'};`);
 assert.equal(f.run('ktcBallotStillEligible()'),true);
 f.run("LEAGUE_ROSTERS[2].players.push({key:'abdul carter'});");
 assert.equal(f.run('ktcBallotStillEligible()'),false);
 assert.equal(f.run('Object.keys(ktcAssignments).length'),0);
});


test('repeated retry reuses the in-flight roster request and permits recovery afterward', async()=>{
 const f=fixture();const initial=valid;
 let release,count=0;
 f.ctx.fetch=()=>{count++;return new Promise(resolve=>{release=resolve;});};
 const one=f.run('syncLeagueFromGitHub()'), two=f.run('syncLeagueFromGitHub()');
 assert.equal(one,two);assert.equal(count,1);
 release({ok:false,status:503});await one;assert.equal(f.run('LEAGUE_ROSTERS_SOURCE_STAMP'),null);
 const next=f.run('syncLeagueFromGitHub()');assert.equal(count,2);
 release({ok:true,json:()=>initial});await next;
 assert.equal(f.run('Object.keys(LEAGUE_ROSTERS).length'),12);
});
