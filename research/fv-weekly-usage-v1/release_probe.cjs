'use strict';
// Public build read-only quote checks; use the same add-player entry point.
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const assert=require('node:assert/strict');
const root=process.argv[2];
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const app=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
const end=app.indexOf("\ndocument.getElementById('resetBtn')");
assert(end>0);
const read=p=>JSON.parse(fs.readFileSync(path.join(root,p),'utf8'));
const league=read('data/league_rosters.json');
const mine=read('data/my_roster.json');
const cache=read('data/players_cache.json').players;
assert.equal(cache['13338'].full_name,'Kevin Coleman Jr.');
assert.equal(cache['13338'].position,'WR');
const out=[];
for(const order of ['','L','ML','LM']){
 const state=new Map();
 const document={getElementById:id=>{
    if(!state.has(id))state.set(id,{value:'',textContent:'',dataset:{},style:{},setAttribute(){},focus(){}});
    return state.get(id);
 }};
 const result=JSON.parse(vm.runInNewContext(app.slice(0,end)+`
   render=()=>{};
   for(const mode of order)if(mode==='L')mergeLeagueRosters(league);else mergeLiveRoster(mine);
   const a=document.getElementById('pname-A');
   const b=document.getElementById('pname-B');
   a.value='Kevin Coleman';
   const short=submitTradePlayerQuote('A',false);
   b.value='Kevin Coleman Jr.';
   const repeat=submitTradePlayerQuote('B',false);
   const quote=state.A[0]??null;
   state.A=[];state.B=[];
   b.value='Kevin Coleman Jr.';
   const full=submitTradePlayerQuote('B',false);
   JSON.stringify({short,full,repeat,quote:quote&&{v:quote.value,id:quote.quoteSleeperId},
      fullQuote:state.B[0]&&{v:state.B[0].value,id:state.B[0].quoteSleeperId}});
 `,{URLSearchParams,window:{location:{search:''}},document,localStorage:{getItem:()=>null},
    console:{warn(){},log(){}},order,league,mine}));
 if(!order) assert(!result.short&&!result.full);
 else{
  assert(result.short&&result.full&&!result.repeat);
  assert.equal(result.quote.id,'13338');
  assert.deepEqual(result.quote,result.fullQuote);
 }
 out.push({order,...result});
}
console.log(JSON.stringify(out,null,2));
