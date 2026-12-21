'use strict';
// Data-only shadow contract. No network, writes, deploy, or retrospective backfill.
const crypto=require('node:crypto');
const UTC=/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?Z$/;
const HEX=/^[a-f0-9]{64}$/;
const GIT=/^[a-f0-9]{40}$/;
const ID=/^[1-9]\d{0,11}$/;
const POS=new Set(['QB','RB','WR','TE','DL','LB','DB','K']);
const MAX_SNAPSHOT_AGE_MSEC=48*60*60*1000;
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
function stamp(x){
 if(typeof x!=='string'||!UTC.test(x))return NaN;
 const d=new Date(x);if(!Number.isFinite(d.getTime()))return NaN;
 const parts=x.slice(0,-1).split('.');
 const canonical=parts[0]+'.'+(parts[1]??'').padEnd(3,'0')+'Z';
 return d.toISOString()===canonical?d.getTime():NaN;
}
const reject=why=>({eligible:false,why});
function matchTrade(trade,frozenBytes,provenance,nowUtc){
  if(!Buffer.isBuffer(frozenBytes)||frozenBytes.length>2e6)return reject('unreadable_runtime_receipt');
  let d;
  try{d=JSON.parse(frozenBytes.toString('utf8'))}catch{return reject('unreadable_runtime_receipt');}
  if(d?.kind!=='prospective_full_runtime_fv_evidence_only'||d?.schema_version!==1||
     d.mode!=='candidate_for_independent_archiving')return reject('not_a_contemporaneous_capture');
  const published=provenance?.verified_published_main_sha;
  if(!GIT.test(published??'')||d.pinned_git_source!==published||
     provenance?.artifact_head_sha!==published||provenance?.trusted_kind!=='github_actions_artifact_first_observed'||
     !HEX.test(provenance?.artifact_payload_sha256??'')||sha(frozenBytes)!==provenance.artifact_payload_sha256){
    return reject('not_an_independently_verified_immutable_receipt');
  }
  const captured=stamp(d.captured_at_utc),archived=stamp(provenance.verified_first_observed_utc),
    publishedAt=stamp(provenance.verified_pages_at_utc),tx=stamp(trade?.executed_utc),now=stamp(nowUtc);
  if(![captured,archived,publishedAt,tx,now].every(Number.isFinite)||
     !(publishedAt<=captured&&captured<=archived&&archived<tx&&tx<=now))return reject('not_strictly_published_and_archived_before_trade');
  if(tx-captured>MAX_SNAPSHOT_AGE_MSEC)return reject('stale_pretrade_capture');
  if(!d.quote_source_hashes||Object.values(d.quote_source_hashes).some(x=>!HEX.test(x))||
     !['index.html','data/league_rosters.json','data/my_roster.json','data/players_cache.json','data/last_synced.json']
       .every(p=>HEX.test(d.quote_source_hashes[p]??'')))return reject('missing_quote_input_provenance');
  if(!Array.isArray(d.verified_player_quotes)||d.verified_player_quotes.length<500||
     d.verified_player_quotes.length!==d.exact_unique_sleeper_id_count)return reject('runtime_population_not_proven');
  const board=new Map(),keys=new Set();
  for(const p of d.verified_player_quotes){
    if(!ID.test(p?.id??'')||typeof p.id!=='string'||!POS.has(p.pos)||typeof p.key!=='string'||!p.key||
       !Number.isSafeInteger(p.fv)||p.fv<=0||board.has(p.id)||keys.has(p.key))return reject('runtime_identity_is_ambiguous');
    board.set(p.id,p);keys.add(p.key);
  }
  if(trade.type!=='trade'||trade.status!=='complete'||!Array.isArray(trade.sides)||trade.sides.length!==2||
     trade.sides.some(s=>!Array.isArray(s)||s.length<1))return reject('not_a_completed_two_side_trade');
  const flat=trade.sides.flat();
  if(flat.some(p=>p?.kind!=='player'&&p?.kind!=='pick'))return reject('nonpriceable_asset_kind');
  const wanted=flat.filter(x=>x.kind==='player').map(p=>p.id);
  if(new Set(wanted).size!==wanted.length||wanted.some(id=>typeof id!=='string'||!board.has(id))){
    return reject('exact_pretrade_player_unresolved');
  }
  const players=trade.sides.map(side=>side.filter(p=>p.kind==='player').map(x=>board.get(x.id)));
  const hasPicks=flat.some(p=>p.kind==='pick');
  return {eligible:!hasPicks,why:hasPicks?'mixed_trade_needs_separately_verified_pretrade_pick_receipts':'exact_player_quotes_only_not_fair_value_labels',
    receiptSHA256:provenance.artifact_payload_sha256, source:published, players,
    size:trade.sides.map(x=>x.length),observedAt:provenance.verified_first_observed_utc};
}
module.exports={matchTrade,sha,MAX_SNAPSHOT_AGE_MSEC};
