'use strict';
// Development-only: archive reconstruction, not prospectively eligible V6 proof.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {assetTotals,score} = require('./challengers.cjs');
const root = path.resolve(__dirname, '../..');
const read = p => JSON.parse(fs.readFileSync(path.join(root,p),'utf8'));
const dir = 'research/package-adjustment-v1/prospective/';
const evidence = read(dir+'trade_evidence.json');
const live = read('research/package-adjustment-production-candidate-v1/prospective/exact_live_oos_validation.json');
const TIERS = ['late','mid','early'];
const modes = ['raw','rank90','norm3','pairedRank50','allAssetsRank90','allAssetsNorm3'];
const round = n=>Number(n.toFixed(6));
const post = live.all_trade_classifications.filter(r=>r.created_epoch_ms >= live.release.oos_cutoff_epoch_ms);
const rows = [];
let unresolved=0, snapshotWithoutIds=0, snapshotPast24h=0;
for (const r of post) {
 const trade=evidence.trades[r.transaction_id];
 assert.ok(trade);
 assert.equal(trade.created_epoch_ms,r.created_epoch_ms);
 const archived = trade.sides.map(s=>s.received_assets);
 assert.ok(archived.flat().some(a=>a.type==='pick'));
 assert.ok(!r.eligible_for_exact_live_oos);
 if (archived.flat().some(a=>a.fv===null)) {unresolved++; continue;}
 const snapshot=read(trade.pretrade_snapshot.file);
 assert.ok(snapshot.captured_epoch_ms < trade.created_epoch_ms);
 assert.equal(snapshot.captured_at_utc,trade.pretrade_snapshot.captured_at_utc);
 const hasExactSnapshotIds=archived.flat().filter(a=>a.type==='player').every(a=>
   String(snapshot.fundamental_values[a.key]?.player_id||'')===String(a.player_id));
 if(!hasExactSnapshotIds)snapshotWithoutIds++;
 if(trade.pretrade_snapshot.age_hours_at_trade>24)snapshotPast24h++;
 for(const a of archived.flat().filter(a=>a.type==='player')){
  assert.equal(snapshot.fundamental_values[a.key]?.fv,a.fv);
  assert.equal(snapshot.fundamental_values[a.key]?.pos,a.pos);
 }
 const choices=archived.map(side=>side.map(a=>{
  if(a.type==='player')return [{type:'player',pos:a.pos,value:a.fv}];
  assert.equal(a.type,'pick');
  const p=snapshot.pick_policy, roundKey=String(a.round);
  assert.ok(p.pick_base[roundKey]);
  const tierValue=t=>Math.round(p.pick_base[roundKey][t]*(p.year_discount[a.season]??p.unknown_year_discount));
  assert.equal(tierValue(a.tier),a.fv);
  const tiers=a.tier_source==='future_pick_default_mid'?TIERS:[a.tier];
  return tiers.map(t=>({type:'pick',value:tierValue(t),tier:t,mid:a.tier}));
 }));
 const expand=chunks=>chunks.reduce((set,chunk)=>set.flatMap(xs=>chunk.map(x=>[...xs,x])),[[]]);
 const locked=(s)=>s.every(x=>x.type==='player'||x.tier===x.mid);
 const options=expand(choices[0]).flatMap(a=>expand(choices[1]).map(b=>[a,b]));
 const mid=options.findIndex(([a,b])=>locked(a)&&locked(b));
 assert.notEqual(mid,-1);
 const outputs=options.map(([a,b])=>Object.fromEntries(modes.map(m=>{
  const totals=m.startsWith('allAssets')
   ? [a,b].map(s=>score(s.map(x=>x.value),m.endsWith('Rank90')?'rank90':'norm3'))
   : assetTotals(a,b,m);
  return [m,{totals,gap:totals[0]-totals[1]}];
 })));
 const results=Object.fromEntries(modes.map(m=>{
   const series=outputs.map(o=>o[m].gap);
   const ds=series.map((g,i)=>Math.abs(g)-Math.abs(outputs[i].raw.gap));
   const changed=outputs.filter((o)=>o[m].totals.some((v,i)=>Math.abs(v-o.raw.totals[i])>1e-7)).length;
   return [m,{gapMid:round(series[mid]),gapMin:round(Math.min(...series)),gapMax:round(Math.max(...series)),
     improve:ds.filter(d=>d< -1e-7).length,worsen:ds.filter(d=>d>1e-7).length,
     equal:ds.filter(d=>Math.abs(d)<=1e-7).length,changed}];
 }));
 rows.push({id:r.transaction_id,ageHours:trade.pretrade_snapshot.age_hours_at_trade,hasExactSnapshotIds,
  sides:archived.map(s=>s.map(a=>a.type==='player'?'P':'D').join('')),
  scenarios:options.length,results});
}
const stats=Object.fromEntries(modes.map(m=>[m,{
 changedTradeCount:rows.filter(r=>r.results[m].changed>0).length,
 alwaysCloserCount:rows.filter(r=>r.results[m].improve===r.scenarios).length,
 alwaysFartherCount:rows.filter(r=>r.results[m].worsen===r.scenarios).length,
 unstableDirectionTradeCount:rows.filter(r=>r.results[m].gapMin<0&&r.results[m].gapMax>0).length
}]));
const final={purpose:'Development-only conditional tier sensitivity; no valuation or outcome backfill',
 release:live.release.released_at_utc,sourceGenerated:evidence.generated_at_utc,
 excludedBeforeRelease:live.all_trade_classifications.length-post.length,afterRelease:post.length,
 afterReleaseWithPicks:post.length,unresolved,resolved:rows.length,snapshotWithoutIds,snapshotPast24h,
 stats,rows};
console.log(JSON.stringify(final,null,2));
