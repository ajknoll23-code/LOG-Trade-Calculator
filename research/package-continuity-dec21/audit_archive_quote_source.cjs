'use strict';
// Same-commit comparison: uncertainty-center archive input is not runtime price.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict'),
 {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process');
const [root,receipt]=process.argv.slice(2);
const hash=f=>createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const read=f=>JSON.parse(fs.readFileSync(f,'utf8'));
const proof=read(receipt),head=execFileSync('git',['rev-parse','HEAD'],{cwd:root,encoding:'utf8'}).trim();
a.equal(head,proof.pinned_git_source);
for(const [p,prior] of Object.entries(proof.quote_source_hashes))a.equal(hash(path.join(root,p)),prior);
const file=path.join(root,'scripts/artifacts/generated/value_uncertainty.json');
const d=read(file);
const records=Object.entries(d.players).filter(([,r])=>Number.isFinite(r.center_value)&&r.center_value>0);
const ids=records.reduce((map,[name,r])=>{
 const id=String(r.sleeper_id??'');
 if(/^\d+$/.test(id))map.set(id,[...(map.get(id)??[]),[name,r]]);
 return map;
},new Map());
const output={};
const matches={exact:0,differentFV:0,missingOrAmbiguous:0,differentPosition:0};
const diffs=[];
for(const q of proof.verified_player_quotes){
 const options=ids.get(q.id);
 const r=options?.length===1?options[0][1]:null;
 const reason=r?(r.pos===q.pos?(r.center_value===q.fv?'exact':'differentFV'):'differentPosition'):'missingOrAmbiguous';
 matches[reason]++;
 const s=output[q.pos]??={exact:0,differentFV:0,missingOrAmbiguous:0,differentPosition:0};
 s[reason]++;
 if(reason==='differentFV')diffs.push({sleeperId:q.id,position:q.pos,key:q.key,archivedCenter:r.center_value,runtimeFV:q.fv,change:q.fv-r.center_value});
}
a.equal(Object.values(matches).reduce((s,x)=>s+x,0),proof.exact_unique_sleeper_id_count);
diffs.sort((a,b)=>Math.abs(b.change)-Math.abs(a.change));
console.log(JSON.stringify({scope:'The artifact is not broken; it is a different valuation lens. This receipt does not replace or backfill historical captures.',
 source:head, archivedInputSha256:hash(file),runtimeFixtureSha256:hash(receipt),
 archiveInputCount:records.length,archiveUniqueIDs:[...ids.values()].filter(x=>x.length===1).length,
 runtimeCount:proof.runtime_quote_count,runtimeExactIDs:proof.exact_unique_sleeper_id_count,
 runtimeMissingOrAmbiguous:proof.excluded_missing_or_duplicate_id,
 matches,byPosition:output,
 diffFVOver25:diffs.filter(x=>Math.abs(x.change)>25).length,diffFVOver100:diffs.filter(x=>Math.abs(x.change)>100).length,
 largestExampleDifferences:diffs.slice(0,12)},null,2));
