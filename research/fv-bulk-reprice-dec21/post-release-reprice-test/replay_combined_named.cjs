'use strict';
// Temporary native input coordinates; archive contains no valid production successors.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const [root,namedPath,pairPath,out]=process.argv.slice(2);
const a=JSON.parse(fs.readFileSync(namedPath)).numeric,b=JSON.parse(fs.readFileSync(pairPath)).targets;
const specs=Object.fromEntries(Object.entries(a).map(([k,v])=>[k,{...v,raw:v.raw_test_coordinate}]));
for(const [k,v] of Object.entries(b))specs[k]={...v,pos:'WR',target:v.test};
const t='2026-12-21T10:13:04Z',reviewedAt='2026-12-21T08:00:00Z';
const replay=require(path.join(root,'scripts/validation/trade_release_gate/check_quote_release.cjs')).replay;
const before=replay(root,t.slice(0,10),t);
assert.equal(before['league-first'].length,661);
const versions=['static','league-first','league','personal-first'],app=['index.html','free-agent-board.html'];
const data=['data/league_rosters.json','data/my_roster.json'];
const input=Object.fromEntries([...app,...data].map(p=>[p,fs.readFileSync(path.join(root,p))]));
const d=fs.mkdtempSync(path.join(os.tmpdir(),'log-combined-shadow-'));
const result={review_only:'no real successor or accepted price is supplied',valuation_clock:t,scenarios:{}};
const keys=Object.keys(specs).filter(k=>k!=='jeremiah trotter jr');
function patch(str,names){
 const marker='const PROD_MULT_DATA = {';
 const parts=str.split(marker);assert.equal(parts.length,2);
 const end=parts[1].indexOf('\n};');assert(end>0);
 let body=parts[1].slice(0,end);
 for(const k of names){
  const v=specs[k], token="'"+k+"':", i=body.indexOf(token);
  if(i<0){body="\n "+token+v.raw+','+body;continue;}
  assert.equal(body.indexOf(token,i+token.length),-1);
  const tail=body.slice(i+token.length);
  assert(/^\s*[0-9.]+\s*,/.test(tail));
  body=body.slice(0,i)+token+v.raw+tail.replace(/^\s*[0-9.]+(?=\s*,)/,'');
 }
 const successor='deion burks', v=specs[successor];
 const proof={id:v.id,pos:v.pos,observedRaw:v.raw,reviewedAt,
  receipt:createHash('sha256').update('POST_RELEASE_SCENARIO_ONLY\n'+v.id+'\n'+v.raw).digest('hex')};
 const x=parts[0]+marker+body+parts[1].slice(end);
 const pat=/(const LOG_NUMERIC_PRIOR_SUCCESSORS_V1\s*=\s*)\{\};/g;
 assert.equal([...x.matchAll(pat)].length,1);
 return x.replace(pat,(_,p)=>p+JSON.stringify({[successor]:proof})+';');
}
try{
 fs.mkdirSync(path.join(d,'data'));
 for(const f of data)fs.writeFileSync(path.join(d,f),input[f]);
 for(const [mode,names] of [['named_five',keys],['with_conditional_trotter',[...keys,'jeremiah trotter jr']]]){
  for(const file of app)fs.writeFileSync(path.join(d,file),patch(input[file].toString(),names));
  const after=replay(d,t.slice(0,10),t);
  assert.deepEqual(after.ownerPolicy,before.ownerPolicy);
  result.scenarios[mode]={target_players:Object.fromEntries(names.map(k=>[k,[specs[k].old,specs[k].target]])),movement:{}};
  for(const version of versions){
   const changed=[];
   assert.equal(after[version].length,before[version].length);
   for(let i=0;i<after[version].length;i++){
    const orig=before[version][i], row=after[version][i], k=orig.key;
    if(!names.includes(k)){assert.deepEqual(row,orig);continue;}
    const s=specs[k]; assert.equal(orig.fv,s.old,k);assert.equal(row.fv,s.target,k);
    if(version!=='static')assert.equal(row.id,s.id,k);
    for(const f of ['id','key','pos','age','role','birthDate','positionWeight','runtimeOnly','anchor']) assert.equal(orig[f],row[f],f);
    changed.push(k);
   }
   assert.equal(changed.length,version==='static'?5:names.length);
   result.scenarios[mode].movement[version]={changed:changed.length,unchanged:after[version].length-changed.length};
  }
 }
 for(const [f,bytes] of Object.entries(input))assert(fs.readFileSync(path.join(root,f)).equals(bytes));
 fs.writeFileSync(out,JSON.stringify(result,null,2)+'\n');
 console.log('PASS both combined native named builds, pinned IDs and prices outside the selected set.');
}finally{fs.rmSync(d,{recursive:true,force:true});}
