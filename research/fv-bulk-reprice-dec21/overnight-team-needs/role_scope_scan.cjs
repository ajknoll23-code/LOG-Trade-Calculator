'use strict';
// Explicitly check where editorial role strings still affect a display.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const [root,out]=process.argv.slice(2);
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const source=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=source.indexOf("\ndocument.getElementById('resetBtn')");assert(end>0);
const instant=Date.parse('2026-12-21T06:29:00Z');
class TestClock extends Date{constructor(...a){super(...(a.length?a:[instant]));}static now(){return instant;}}
const data=x=>JSON.parse(fs.readFileSync(path.join(root,'data',x)));
const receipt=vm.runInNewContext(source.slice(0,end)+`
 render=()=>{};mergeLeagueRosters(league);mergeLiveRoster(mine);
 const rows=[];
 const ls=Object.entries(LEAGUE_ROSTERS);
 for(const [id,roster] of ls){
  const own=roster.players.map(p=>p.key),baseNeeds=computeRosterNeeds(own);
  for(const key of new Set(own)){
   const row=PLAYER_DB[key];if(!row||!baseNeeds[row.pos]||!tradeCurrentQuoteId(key,row.pos))continue;
   const tag=row.role,fv=playerValueByKey(key);
   try{
    row.role=isQualityDepth(key,row.pos,tag)?'Speculative':'Starter';
    const trial=computeRosterNeeds(own)[row.pos];
    if(fv!==playerValueByKey(key))throw Error('label changed a canonical FV');
    rows.push({key,id:tradeCurrentQuoteId(key,row.pos),team:Number(id),position:row.pos,
        fv,legacy_tag:tag,synthetic_tag:row.role,base:baseNeeds[row.pos],after:trial,
        depth_count_changed:baseNeeds[row.pos].count!==trial.count,class_changed:baseNeeds[row.pos].tier!==trial.tier});
   }finally{row.role=tag;}
  }
 }
 ({teams:ls.length,rows});
`,{Date:TestClock,URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},
 localStorage:{getItem:()=>null},console:{warn(){},log(){}},league:data('league_rosters.json'),mine:data('my_roster.json')});
assert.equal(receipt.teams,12);
const required=new Set();
for(const r of receipt.rows){const k=r.team+':'+r.key;assert(!required.has(k));required.add(k);}
const outdata={review_only:true,purpose:'Team Needs depth labels are not player Fair Value',exact_roster_quote_cases:receipt.rows.length,
 count_moves:receipt.rows.filter(r=>r.depth_count_changed).length,tier_moves:receipt.rows.filter(r=>r.class_changed).length,
 unique_team_position_cells_with_tier_move:new Set(receipt.rows.filter(r=>r.class_changed).map(r=>r.team+':'+r.position)).size,
 examples:receipt.rows.filter(r=>['jordan howden','alex anzalone','tommy devito','dre greenlaw'].includes(r.key))};
fs.writeFileSync(out,JSON.stringify(outdata,null,2)+'\n');console.log(outdata);
