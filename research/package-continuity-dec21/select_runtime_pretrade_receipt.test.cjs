'use strict';
const t=require('node:test'),a=require('node:assert/strict');
const {matchTrade,sha}=require('./select_runtime_pretrade_receipt.cjs');
const freeze='2026-12-21T13:20:20Z', day='2026-12-21T13:29:00Z', now='2026-12-21T16:00:00Z';
const git='a'.repeat(40), hash='b'.repeat(64);
const fixture=()=>({
 schema_version:1, kind:'prospective_full_runtime_fv_evidence_only', mode:'candidate_for_independent_archiving',
 pinned_git_source:git,captured_at_utc:freeze,exact_unique_sleeper_id_count:500,
 quote_source_hashes:Object.fromEntries(['index.html','data/league_rosters.json','data/my_roster.json','data/players_cache.json','data/last_synced.json'].map(x=>[x,hash])),
 verified_player_quotes:Array.from({length:500},(_,i)=>({id:String(i+500),pos:['WR','DL','QB'][i%3],key:'person'+i,fv:404+i}))
});
const trade=()=>({type:'trade',status:'complete',executed_utc:day,sides:[[{kind:'player',id:'500'}],[{kind:'player',id:'501'}]]});
function run({s=fixture(),t=trade(),override={},current=now}={}){
 const bytes=Buffer.from(JSON.stringify(s));
 const contract={verified_published_main_sha:git,artifact_head_sha:git,trusted_kind:'github_actions_artifact_first_observed',
  artifact_payload_sha256:sha(bytes),verified_first_observed_utc:'2026-12-21T13:21:00Z',verified_pages_at_utc:'2026-12-21T13:19:19Z',...override};
 return matchTrade(t,bytes,contract,current);
}
t('all native quotes in a complete pretrade pairing are pinned to the exact stored IDs',()=>{
 const r=run();a.equal(r.eligible,true);a.equal(r.players[0][0].fv,404);a.equal(r.players[1][0].fv,405);
});
t('never qualifies a historical replay, changed bytes, or mismatched live source',()=>{
 const s=fixture();s.mode='labeled_replay_not_pre_trade_evidence';
 a.equal(run({s}).why,'not_a_contemporaneous_capture');
 a.equal(run({override:{artifact_payload_sha256:'c'.repeat(64)}}).why,'not_an_independently_verified_immutable_receipt');
 a.equal(run({override:{artifact_head_sha:'d'.repeat(40)}}).why,'not_an_independently_verified_immutable_receipt');
});
t('equal-time, hindsight, stale and future fixtures fail closed',()=>{
 a.equal(run({override:{verified_first_observed_utc:day}}).why,'not_strictly_published_and_archived_before_trade');
 a.equal(run({override:{verified_pages_at_utc:day}}).why,'not_strictly_published_and_archived_before_trade');
 a.equal(run({t:{...trade(),executed_utc:'2026-12-24T11:30:00Z'},current:'2026-12-24T13:00:00Z'}).why,'stale_pretrade_capture');
 a.equal(run({current:'2026-12-20T00:00:00Z'}).why,'not_strictly_published_and_archived_before_trade');
});
t('a borrowed duplicate ID or unknown player never substitutes another quote',()=>{
 const s=fixture();s.verified_player_quotes[1].id='500';
 a.equal(run({s}).why,'runtime_identity_is_ambiguous');
 const x=trade();x.sides[1][0].id='9982';
 a.equal(run({t:x}).why,'exact_pretrade_player_unresolved');
});
t('mixed asset trade keeps exact player context but does not assert verified pick values',()=>{
 const x=trade();x.sides[1].push({kind:'pick',season:2027,round:2});
 const r=run({t:x});a.equal(r.eligible,false);a.equal(r.players[1][0].fv,405);
 a.equal(r.why,'mixed_trade_needs_separately_verified_pretrade_pick_receipts');
});
