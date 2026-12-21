'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),a=require('node:assert/strict');
const [root,quote,out]=process.argv.slice(2);
const data=JSON.parse(fs.readFileSync(path.join(root,'data/league_rosters.json')));
const history=JSON.parse(fs.readFileSync(path.join(root,'data/trade_history.json')));
const setting=history.seasons.find(x=>String(x.league_id)===String(data.league_id)&&String(x.season)==='2026');
a(setting);const n=setting.roster_positions.length;
const hash=require('node:crypto').createHash('sha256').update(fs.readFileSync(quote)).digest('hex');
const prices=new Map(JSON.parse(fs.readFileSync(quote)).verified_player_quotes.map(x=>[x.id,x]));
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const app=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=app.indexOf("\ndocument.getElementById('resetBtn')");a(end>0);
const optimizer=vm.runInNewContext(app.slice(0,end)+`({limit:TU_ACTIVE_ROSTER_LIMIT,run:tuOptimizeLegalRoster})`,
{URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
a.equal(n,optimizer.limit);a.equal(n,37);
const active=data.rosters.map(r=>[...r.starters,...r.bench]);
a.equal(active.length,12);a.equal(new Set(active.flatMap(r=>r.map(x=>x.player_id))).size,active.flat().length,'no active player appears twice');
const toP=p=>p.map(x=>{
 const q=prices.get(x.player_id);
 if(!q)return null;
 return {key:q.id,pos:q.pos,value:q.fv};
});
const bins={}, coverage={}, witness=[];
for(let delta=1;delta<=3;delta++){
 const s=bins[delta]={};let full=0;
 for(let i=0;i<active.length;i++){
  const required=Math.max(0,active[i].length+delta-n);
  s[required]=(s[required]??0)+1;
  const ours=toP(active[i]), other=toP(active[(i+1)%active.length]);
  if(ours.some(x=>!x)||other.some(x=>!x))continue;
  const a0=ours.sort((x,y)=>y.value-x.value), b0=other.sort((x,y)=>y.value-x.value);
  const target=a0[Math.floor(a0.length/3)];
  const incoming=b0.slice(7,8+delta);
  const pool=[...a0.filter(x=>x.key!==target.key),...incoming];
  a.equal(pool.length,a0.length+delta);
  const o=optimizer.run(pool,n);a.equal(o.cuts.length,required);
  full++;witness.push({extra_players:delta,was_active:a0.length,projected_cuts:o.cuts.length,quoted_value_removed:o.cuts.reduce((s,x)=>s+x.value,0)});
 }
 coverage[delta]=full;
}
const o={source:'committed exact LOG 2026 settings and visible roster data; no trades or membership changed',snapshot_epoch:data.synced_at,
 source_quote_sha256:hash,active_roster_capacity:n,team_count:12,cut_counts_by_added_active_players:bins,
 fully_quote_matched_optimizer_examples_by_extra_player_count:coverage,examples:witness};
fs.writeFileSync(out,JSON.stringify(o,null,2)+'\n');
