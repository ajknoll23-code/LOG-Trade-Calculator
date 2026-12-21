'use strict';
// A read-only full quote capture for future trade/waiver research.
// This optional entry point never mutates public prices or extends a workflow.
// It records exact runtime prices, not just archived static rows.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const crypto=require('node:crypto');
const {execFileSync}=require('node:child_process');
const INPUTS=[
 'index.html','data/league_rosters.json','data/my_roster.json','data/players_cache.json','data/last_synced.json'
];
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
function keyRows(rows){
 return rows.map(({key,id,pos,fv,anchor})=>({key,id:id==null?null:String(id),pos,fv,anchor:anchor??null}))
  .sort((a,b)=>a.key.localeCompare(b.key,'en'));
}
function exact(rows,referenceA,referenceB) {
 const ft=keyRows(rows), alt=keyRows(referenceA), alt2=keyRows(referenceB);
 assert.deepEqual(ft,alt);
 assert.deepEqual(ft,alt2);
 assert(ft.every(z=>z.key&&z.pos&&Number.isSafeInteger(z.fv)&&z.fv>0));
 assert.equal(new Set(ft.map(k=>k.key)).size,ft.length);
 const ids=new Map();
 for(const e of ft){
   if(e.id==null||!/^\d{1,12}$/.test(e.id))continue;
   ids.set(e.id,(ids.get(e.id)??0)+1);
 }
 const verified=ft.filter(z=>ids.get(z.id)===1);
 const ambiguity=ft.filter(z=>ids.get(z.id)>1);
 return {customerBoard:ft,verified,ambiguousRuntimeRows:ambiguity.length,
         notEligible:ft.length-verified.length};
}
function run(root, file, opts={}) {
 const clean=opts.replayAt==null;
 const captured=new Date(opts.replayAt||Date.now());
 assert(Number.isFinite(captured.valueOf()));
 const stamp=captured.toISOString();
 const state=new Map();
 const inputs=Object.fromEntries(INPUTS.map(f=>{
   const bytes=fs.readFileSync(path.join(root,f));
   state.set(f,bytes);
   return [f,sha(bytes)];
 }));
 const head=execFileSync('git',['rev-parse','HEAD'],{cwd:root,encoding:'utf8'}).trim();
 assert(/^[a-f0-9]{40}$/.test(head));
 if(clean){
  assert.equal(opts.publishedRef,head,'pin exact independently verified published revision');
  for(const [rel,bytes] of state){
    const committed=execFileSync('git',['show',head+':'+rel],{cwd:root,maxBuffer:120*1024*1024});
    assert(bytes.equals(committed),'source differs from pinned published data: '+rel);
  }
 }
 const r=JSON.parse(state.get('data/last_synced.json').toString());
 if(clean){
    const delta=captured.valueOf()-Number(r.synced_at)*1000;
    assert(Number.isFinite(delta)&&delta>=0&&delta<=48*3600*1000,'published roster evidence is stale or future-dated');
 }
 const proof=require(path.join(root,'scripts/validation/trade_release_gate/check_quote_release.cjs'));
 const boards=proof.replay(root,stamp.slice(0,10),stamp);
 const board=exact(boards['league-first'],boards['league'],boards['personal-first']);
 // No mutation or races with local writes while taking a snapshot.
 for(const [rel,bytes] of state) assert(bytes.equals(fs.readFileSync(path.join(root,rel))));
 const out={
  schema_version:1,
  kind:'prospective_full_runtime_fv_evidence_only',
  mode:clean?'candidate_for_independent_archiving':'labeled_replay_not_pre_trade_evidence',
  captured_at_utc:stamp,
  pinned_git_source:head,
  important:'Do not use a local timestamp or a backfill as independent proof. For actual trades or waiver bids verify the uploaded artifact hash and independent archival timestamp are strictly before the decision.',
  quote_source_hashes:inputs,
  static_quote_count:boards.static.length,
  runtime_quote_count:board.customerBoard.length,
  exact_unique_sleeper_id_count:board.verified.length,
  excluded_missing_or_duplicate_id:board.notEligible,
  excluded_duplicate_id_rows:board.ambiguousRuntimeRows,
  verified_player_quotes:board.verified
 };
 const payload=JSON.stringify(out,null,2)+'\n';
 fs.writeFileSync(file,payload,{flag:'wx'});
 return {runtime:out.runtime_quote_count,static:out.static_quote_count,
  exact:out.exact_unique_sleeper_id_count,receipt_sha256:sha(payload),mode:out.mode};
}
if(require.main===module){
 const [base,file,mode,value]=process.argv.slice(2);
 if(!base||!file||!['--replay-at','--published-ref'].includes(mode)||!value)throw new Error('root output --replay-at ISO_TIME | --published-ref VERIFIED_EXACT_MAIN_SHA');
 console.log(JSON.stringify(run(path.resolve(base),file,mode==='--replay-at'?{replayAt:value}:{publishedRef:value}),null,2));
}
module.exports={exact,run};
