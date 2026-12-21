'use strict';
const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm'), {test}=require('node:test');
const html=fs.readFileSync(require('node:path').join(__dirname,'../../index.html'),'utf8');
const src=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)]
  .map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {')).split("\ndocument.getElementById('resetBtn')")[0];
const epoch=Date.parse('2026-12-21T01:00:00Z');
class FrozenDate extends Date{constructor(...args){super(...(args.length?args:[epoch]));}static now(){return epoch;}}
const stub=document=>({Date:FrozenDate,assert,URLSearchParams,document,console:{log(){},warn(){}},window:{location:{search:''}}});
for(const code of ['personal','league']){
 test(`a bad but plausible roster-only DOB for a reviewed RB or WR cannot move either ${code} quote`,()=>{
  vm.runInNewContext(src+`
   render=()=>{};
   const checked=Date.now()/1000;
   const inputs=[
    {name:'Amon-Ra St. Brown',key:'amonra st brown',player_id:'7547',position:'WR',age:34,birth_date:'1992-10-24',team:'DET',expected:'1999-10-24',truth:27},
    {name:'Bijan Robinson',key:'bijan robinson',player_id:'9509',position:'RB',age:31,birth_date:'1995-01-30',team:'ATL',expected:'2002-01-30',truth:24},
   ];
   const roster={roster_id:1,team_name:'Test team',starters:inputs,bench:[],taxi:[],reserve_ir:[]};
   const before=inputs.map(p=>playerValueByKey(p.key));
   if(${JSON.stringify(code)}==='league')mergeLeagueRosters({synced_at:checked,rosters:[roster]});
   else mergeLiveRoster({...roster,synced_at:checked});
   for(const [i,p] of inputs.entries()){
     const row=PLAYER_DB[p.key];
     assert.equal(row.birth_date,p.expected);
     assert.equal(row.age,p.truth);
     assert.equal(playerValueByKey(p.key),before[i]);
     assert(addPlayerAsset('A',p.name,row.pos,row.age,row.role));
     assert.equal(state.A.at(-1).value,before[i]);
     assert.equal(state.A.at(-1).quoteSleeperId,p.player_id);
     const wrong={...p,player_id:'1'};
     assert.equal(exactReviewedRosterBirthDate(wrong,p.key,row),null);
     assert.equal(exactReviewedRosterBirthDate(p,p.key,{...row,fv_age_sleeper_id:'1'}),null);
   }
  `,stub({getElementById:()=>null}));
 });
}
