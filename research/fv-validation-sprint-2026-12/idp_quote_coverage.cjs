'use strict';
// Coverage only: no quote or model parameter is modified.
const fs=require('node:fs'), path=require('node:path'),assert=require('node:assert/strict');
const {replay}=require('../../scripts/validation/trade_release_gate/check_quote_release.cjs');
const root=path.resolve(__dirname,'../..');
const [freezePath,bioPath,out]=process.argv.slice(2);
assert.ok(freezePath&&bioPath&&out);
const bio=JSON.parse(fs.readFileSync(bioPath,'utf8'));
const snapshot=JSON.parse(fs.readFileSync(freezePath,'utf8'));
assert.equal(snapshot.new_prices_or_game_scoring_changed,false);
const freeze=new Map();
for(const f of snapshot.forecasts){
  assert.ok(!freeze.has(f.gsis_id));
  freeze.set(f.gsis_id,f);
}
const cache=require('../../data/players_cache.json').players;
const board=replay(root,snapshot.as_of_utc.slice(0,10))['league-first'];
const ids=new Map(), gsises=new Map();
for(const q of board)if(q.id)ids.set(q.id,(ids.get(q.id)||0)+1);
const gsis=v=>String(v??'').trim().replaceAll('–','-');
const norm=n=>String(n??'').toLowerCase().replace(/\s+(jr|sr|ii|iii|iv)\.?$/,'').replace(/[^a-z0-9]+/g,'');
function proof(q){
  const c=cache[q.id];
  if(!c || norm(c.full_name)!==norm(q.key))return null;
  const g=gsis(c.gsis_id);
  const dob=c.birth_date??'';
  const peers=bio[norm(c.full_name)+'|'+dob]??[];
  if(/^00-\d{7}$/.test(g)){
    if(peers.length && !peers.includes(g))return null;
    return {g,method:'direct_sleeper_gsis'};
  }
  if(peers.length===1 && /^\d{4}-\d{2}-\d{2}$/.test(dob))
    return {g:peers[0],method:'unique_exact_name_and_dob'};
  return null;
}
for(const q of board){
  const p=proof(q);
  if(p)gsises.set(p.g,(gsises.get(p.g)||0)+1);
}
const median=x=>[...x].sort((a,b)=>a-b)[Math.floor((x.length-1)/2)];
const results={};
for(const p of ['LB','DB']){
  const eligible=board.filter(x=>x.pos===p);
  const changed=[];
  const notes={fixed_anchor_checked:0,not_in_forward_signal:0,uncertain_identity:0,position_mismatch:0,matched_by_name_and_dob:0};
  for(const q of eligible){
    const c=cache[q.id],link=proof(q),g=link?.g,f=freeze.get(g), label=c?.full_name;
    if(ids.get(q.id)!==1 || gsises.get(g)!==1 || !norm(label) || norm(q.key)!==norm(label)){
      notes.uncertain_identity++;continue;
    }
    if(!f){notes.not_in_forward_signal++;continue;}
    if(f.position!==p || !c.fantasy_positions?.includes(p)){notes.position_mismatch++;continue;}
    assert.ok(q.fv>0&&f.defensive_snaps>=200);
    if(q.anchor!==null)notes.fixed_anchor_checked++;
    if(link.method==='unique_exact_name_and_dob')notes.matched_by_name_and_dob++;
    const difference=f.smoothed_full_log_points_per_100-f.raw_full_log_points_per_100;
    assert.ok(Number.isFinite(difference));
    changed.push(difference);
  }
  results[p]={current_quotes:eligible.length,matched_diagnostic_signal:changed.length,...notes,
    median_absolute_rate_delta_per_100:median(changed.map(Math.abs)),
    rate_up:changed.filter(d=>d>1e-8).length,rate_down:changed.filter(d=>d<-1e-8).length};
}
const report={quote_date:snapshot.as_of_utc.slice(0,10),board_rows:board.length,price_updates:0,
  measure:'Changes refer exclusively to rate forecasts in LOG points per 100 defensive snaps.',results};
fs.writeFileSync(out,JSON.stringify(report,null,2)+'\n');
