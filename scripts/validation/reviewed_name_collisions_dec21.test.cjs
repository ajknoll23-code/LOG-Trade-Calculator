'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const root=path.resolve(__dirname,'../..');
const targets=[['Devin Neal','12476','WAS','RB',798],['Cam Miller','12688','GB','QB',1438],
               ['Myles Murphy','10875','CIN','DL',2157]];
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const source=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(r=>r[1]).find(x=>x.includes('const PLAYER_DB = {'));
const end=source.indexOf("\ndocument.getElementById('resetBtn')");
const read=file=>JSON.parse(fs.readFileSync(path.join(root,file),'utf8'));
const cache=read('data/players_cache.json').players;
const league=read('data/league_rosters.json');
const mine=read('data/my_roster.json');
function entry(order){
 const fields=new Map();
 const document={getElementById(id){if(!fields.has(id))fields.set(id,{value:'',innerHTML:'',textContent:'',dataset:{},style:{},setAttribute(){},focus(){}});return fields.get(id)}};
 return JSON.parse(vm.runInNewContext(source.slice(0,end)+`
   render=()=>{};
   for(const mode of order)if(mode==='L')mergeLeagueRosters(league);else mergeLiveRoster(mine);
   const out=[];
   for(const [name] of targets){
     state.A=[];state.B=[];
     const input=document.getElementById('pname-A');
     input.value=name;
     const before=submitTradePlayerQuote('A',false);
     const suggested=document.getElementById('suggest-A').innerHTML;
     const k=normalizeName(name);
     const match=tradeCollisionChoice(k);
     const clicked=selectAndAddMatch('A',k);
     const got=state.A[0]||null;
     out.push({before,suggested,match,clicked,got});
   }
   JSON.stringify(out);
 `,{order,targets,league,mine,document,URLSearchParams,window:{location:{search:''}},
    localStorage:{getItem:()=>null},console:{log(){},warn(){}}},{timeout:15000}));
}
test('shared-name rows require the expected team and position and keep the same quote',()=>{
 for(const [name,id,team,role] of targets){
    const a=cache[id];
    assert.ok(a&&a.player_id===id&&a.full_name===name&&a.team===team&&a.fantasy_positions.includes(role));
    assert.equal(Object.values(cache).filter(p=>p.sport==='nfl'&&p.full_name===name&&p.player_id!==id).length,1);
 }
 for(const order of ['', 'L','ML','LM']){
  for(const [i,row] of entry(order).entries()){
    const [name,id,team,pos,value]=targets[i];
    assert.equal(row.before,false,order+name+' typed alone');
    assert.match(row.suggested,new RegExp(team+' '+pos));
    assert.equal(row.match.id,id);
    assert.equal(row.clicked,true);
    assert.equal(row.got.quoteSleeperId,id);
    assert.equal(row.got.name,name);
    assert.equal(row.got.value,value);
  }
 }
});
