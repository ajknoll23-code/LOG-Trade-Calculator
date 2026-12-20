// Read-only one-release audit: don't infer a price change or expand the DOB curve cohort.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {replay}=require('./trade_release_gate/check_quote_release.cjs');
const receipt=require('../../model/releases/dec20-verified-whole-year-age-inputs/receipt.json');
const before=replay(process.argv[2],receipt.as_of_utc);
const after=replay(process.argv[3],receipt.as_of_utc);
const result={};
for(const [mode,prior] of Object.entries(before)){
 const next=after[mode];assert.equal(prior.length,next.length);
 const previous=new Map(prior.map(x=>[x.key,x]));
 let ageChanges=0,quoteChanges=0;
 for(const x of next){
  const a=previous.get(x.key);assert(a);
  const evidence=receipt.players[x.key];
  if(!evidence){assert.deepEqual(x,a);continue;}
  assert.equal(x.id,evidence.sleeper_id);assert.equal(x.pos,evidence.primary_pos);
  const newAge=Number(receipt.as_of_utc.slice(0,4))-Number(evidence.birth_date.slice(0,4))-
   Number(receipt.as_of_utc.slice(5)<evidence.birth_date.slice(5));
  assert.deepEqual([a.age,x.age],evidence.whole_age);assert.equal(x.age,newAge);
  assert.deepEqual([a.fv,x.fv],evidence.league_first_fv);
  assert.deepEqual({...x,age:null,fv:null,ageMultiplier:null},{...a,age:null,fv:null,ageMultiplier:null});
  if(a.fv!==x.fv)quoteChanges++;
  ageChanges++;
 }
 assert.equal(ageChanges,Object.keys(receipt.players).length);
 result[mode]={ageChanges,quoteChanges,unchangedQuotes:next.length-quoteChanges};
}
console.log(JSON.stringify(result));
