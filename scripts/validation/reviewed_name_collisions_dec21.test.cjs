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

test('same-name quote rejects contradictory roster identity even when typed name and option agree',()=>{
 const priorAsset={team:'keep',value:12};
 for(const [name,id,team,pos] of targets){
  const conflict=Object.values(cache).find(p=>p.sport==='nfl'&&p.full_name===name&&p.player_id!==id);
  const f=new Map();
  const document={getElementById(k){if(!f.has(k))f.set(k,{value:'',innerHTML:'',textContent:'',dataset:{},style:{},setAttribute(){},focus(){}});return f.get(k)}};
  const got=JSON.parse(vm.runInNewContext(source.slice(0,end)+`
     render=()=>{};
     mergeLeagueRosters(league);
     const key=normalizeName(name);
     const el=document.getElementById('pname-A');
     state.B=[priorAsset];
     PLAYER_DB[key].fv_age_sleeper_id=conflictId;
     el.value=name;
     el.dataset.confirmedTradePlayerId=reviewedId;
     const result=submitTradePlayerQuote('A',false);
     const unsafeChoice=selectAndAddMatch('A',key);
     JSON.stringify({result,unsafeChoice,canonical:tradeCollisionChoice(key),A:state.A,B:state.B,tag:document.getElementById('matchTag-A').textContent});
  `,{name,league,conflictId:conflict.player_id,reviewedId:id,priorAsset,document,URLSearchParams,
      window:{location:{search:''}},localStorage:{getItem:()=>null},console:{log(){},warn(){}}}));
  assert.equal(got.result,false);
  assert.equal(got.unsafeChoice,false);
  assert.equal(got.canonical,null);
  assert.equal(got.A.length,0);
  assert.deepEqual(got.B,[priorAsset]);
  assert.match(got.tag,/No verified match/);
 }
});
