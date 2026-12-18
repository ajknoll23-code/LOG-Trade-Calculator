// node --test scripts/validation/trade_roster_numeric_inputs.test.cjs
const {test}=require('node:test');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const html=fs.readFileSync(process.env.TRADE_RESULT_INDEX||path.resolve(__dirname,'../../index.html'),'utf8');
const anchor="document.getElementById('resetBtn').addEventListener('click', clearCalculator);";
const script=[...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)].map(x=>x[1]).find(x=>x.includes(anchor));
function setup(){
 return vm.runInNewContext(script.slice(0,script.indexOf(anchor))+`
   render=()=>{};
   this.api={resolveSyncedRosterAge,rosterValuationRole,mergeLeagueRosters,PLAYER_DB,playerValueByKey};
   this.api;`,{window:{location:{search:''}},URLSearchParams,localStorage:{getItem:()=>null},
    console:{warn(){},log(){},error(){}},document:{getElementById:()=>({style:{},dataset:{}})}});
}
test('malformed roster age preserves a known input; supported whole-year ages still apply',()=>{
 const x=setup(),row={age:27,role:'Elite',pos:'WR'};
 for(const age of [-4,0,17,99,Infinity,28.5,null,undefined,'28']){
   assert.equal(x.resolveSyncedRosterAge({age},'some player',row,1797609600),27);
   assert.equal(x.resolveSyncedRosterAge({age},'some player',null,1797609600),24);
 }
 for(const age of [18,28,35,55]){
   assert.equal(x.resolveSyncedRosterAge({age},'some player',row,1797609600),age);
 }
});
test('a boolean or string cannot create runtime QB1/2 evidence, but official numeric depth still works',()=>{
 const x=setup();
 const direct=(depth_chart_order,row=null)=>x.rosterValuationRole(row,'made-up passer','QB',{depth_chart_order});
 for(const malformed of [true,false,'1','2',-1,0,1.5,null]) {
   assert.equal(direct(malformed).role,'Speculative');
   assert.equal(direct(malformed).depth_chart_order,null);
 }
 assert.equal(direct(1).role,'Starter');
 assert.equal(direct(2).role,'Understudy');
 assert.equal(direct(3).role,'Speculative');
 assert.equal(direct(null,{runtimeSyncedOnly:true,depth_chart_order:1}).role,'Starter');
});
test('a broken age in an identified roster refresh cannot overwrite the saved canonical age',()=>{
 const x=setup();
 const key='josh allen';
 const before=x.PLAYER_DB[key].age;
 const snap={synced_at:1797609600,rosters:[{roster_id:1,team_name:'Example',
   starters:[{player_id:'4984',name:'Josh Allen',age:-23,position:'QB',fantasy_positions:['QB'],
     birth_date:'1996-05-21',team:'BUF',depth_chart_order:1}],bench:[],taxi:[],reserve_ir:[]}]};
 x.mergeLeagueRosters(snap);
 assert.equal(x.PLAYER_DB[key].age,before);
 assert.equal(x.PLAYER_DB[key].fv_age_sleeper_id,'4984');
 assert.ok(x.playerValueByKey(key)>0);
});
