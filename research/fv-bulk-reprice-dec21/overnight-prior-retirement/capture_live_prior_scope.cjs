'use strict';
// Inspect actual draft pricing, then remove each prior in isolation in memory.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const [root,out]=process.argv.slice(2),time='2026-12-21T06:29:00Z',ms=Date.parse(time);
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const source=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
class Clock extends Date{constructor(...a){super(...(a.length?a:[ms]));}static now(){return ms;}}
const data=x=>JSON.parse(fs.readFileSync(path.join(root,'data',x)));
const cutoff=source.indexOf("\ndocument.getElementById('resetBtn')");assert(cutoff>0);
const document={getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})};
const replay=vm.runInNewContext(source.slice(0,cutoff)+`
  render=()=>{};mergeLeagueRosters(league);mergeLiveRoster(personal);
  const matches={};
  for(const key of Object.keys(PLAYER_DB)){
   const row=PLAYER_DB[key],id=tradeCurrentQuoteId(key,row.pos);
   if(id!==null)(matches[id]??=[]).push(key);
  }
  const priors=LOG_NUMERIC_CARRYFORWARDS_V1,rows=[];
  for(const [key,prior] of Object.entries(priors)){
   const row=PLAYER_DB[key],expectedId=tradeCurrentQuoteId(key,prior.pos);
   const quality=prior.id&&row&&row.pos===prior.pos&&expectedId===prior.id&&matches[expectedId].length===1;
   if(!quality){rows.push({key,prior,id_on_board:expectedId,state:'not_exact_on_canonical_board'});continue;}
   const initial=playerValueByKey(key);
   const owner=Object.hasOwn(QA21_OWNER_APPROVED_QB_ROSTER_FV,key)||Object.hasOwn(CAL26_FV_OWNER_ANCHORS,key);
   const before=quotePriceInputs(key,row.pos,row.age,row.role,expectedId);
   let test=null;
   try{delete priors[key];test=playerValueByKey(key);}finally{priors[key]=prior;}
   if(playerValueByKey(key)!==initial)throw Error('non-reversible trial');
   rows.push({key,prior,id_on_board:expectedId,state:owner?'owner_pinned':before.carryforward?'used_input':'superseded_or_unused',
      effective_input:before.carryforward,fv:initial,without_this_prior_for_diagnostic_only:test,raw:before.raw,production:before.production});
  }
  rows;
`,{Date:Clock,document,URLSearchParams,window:{location:{search:''}},localStorage:{getItem:()=>null},
 league:data('league_rosters.json'),personal:data('my_roster.json'),console:{warn(){},log(){}}});
assert.equal(replay.length,82);
const outdata={as_of:time,purpose:'audit_only_price_freeze',rows:replay};
fs.writeFileSync(out,JSON.stringify(outdata,null,2)+'\n');
