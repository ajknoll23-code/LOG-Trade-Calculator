'use strict';
// Two exact WRs: deliberately synthetic successor metadata in a temporary book.
// No approved or production successor proof is generated here.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const [base,out]=process.argv.slice(2),clock='2026-12-21T08:00:00Z',now=Date.parse(clock);
const {replay}=require(path.join(base,'scripts/validation/trade_release_gate/check_quote_release.cjs'));
const before=replay(base,clock.slice(0,10),clock),books=['static','league-first','league','personal-first'];
const moves={'malachi fields':{id:'13285',old:1004,test:1510},'deion burks':{id:'13333',old:1676,test:1170}};
assert.equal(Object.values(moves).reduce((x,z)=>x+z.test-z.old,0),0);
const files=['index.html','free-agent-board.html','data/league_rosters.json','data/my_roster.json'];
const read=name=>fs.readFileSync(path.join(base,name));
const src=[...read('index.html').toString().matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=src.indexOf("\ndocument.getElementById('resetBtn')");assert(end>0);
class Clock extends Date{constructor(...z){super(...(z.length?z:[now]));}static now(){return now;}}
const nodes=new Map();
const mock={Date:Clock,URLSearchParams,window:{location:{search:''}},document:{getElementById:k=>{
 if(!nodes.has(k))nodes.set(k,{dataset:{},style:{},setAttribute(){},focus(){}});return nodes.get(k);}},
 localStorage:{getItem:()=>null},console:{warn(){},log(){}},league:JSON.parse(read(files[2])),mine:JSON.parse(read(files[3]))};
const config={...moves}, date='2026-12-21T07:59:00Z';
const get=vm.runInNewContext(src.slice(0,end)+`
 render=()=>{};mergeLeagueRosters(league);mergeLiveRoster(mine);
 (k,raw,proof)=>{
   const row=PLAYER_DB[k],keyId=tradeCurrentQuoteId(k,'WR');
   if(!row||!keyId)throw Error('cannot resolve exact receiver');
   const old=PROD_MULT[k],had=Object.hasOwn(PROD_MULT,k);
   if(raw!==null)PROD_MULT[k]=raw;
   if(proof)LOG_NUMERIC_PRIOR_SUCCESSORS_V1[k]=proof;
   try{return {fv:playerValueByKey(k),id:keyId,carry:quotePriceInputs(k,row.pos,row.age,row.role,keyId).carryforward};}
   finally{if(had)PROD_MULT[k]=old;else delete PROD_MULT[k];delete LOG_NUMERIC_PRIOR_SUCCESSORS_V1[k];}
 }`,mock);
const draftProof=(x,raw)=>({id:x.id,pos:'WR',observedRaw:raw,reviewedAt:date,
  receipt:createHash('sha256').update('SYNTHETIC_CLOSED_WEEK_PLAYER_PAIR_REVIEW_ONLY\n'+x.id+'\n'+raw).digest('hex')});
for(const [k,x] of Object.entries(config)){
 const i=get(k,null,null);assert.deepEqual([i.fv,i.id],[x.old,x.id]);
 function lower(n){let lo=.15,hi=1.55;for(let j=0;j<54;j++){
  const r=(lo+hi)/2, y=get(k,r,draftProof(x,r));if(y.fv<n)lo=r;else hi=r;
 }return hi;}
 x.raw=Number(((lower(x.test)+lower(x.test+1))/2).toFixed(12));x.proof=draftProof(x,x.raw);
 const solved=get(k,x.raw,x.proof);assert.deepEqual([solved.fv,solved.id,solved.carry],[x.test,x.id,null]);
 if(k==='deion burks'){
  assert.equal(get(k,x.raw,{...x.proof,id:'13285'}).fv,x.old);
  assert.equal(get(k,x.raw,{...x.proof,reviewedAt:'2026-12-21T08:15:00Z'}).fv,x.old);
  assert.equal(get(k,x.raw,{...x.proof,observedRaw:x.raw+.001}).fv,x.old);
 }
}
const temp=fs.mkdtempSync(path.join(os.tmpdir(),'log-provisional-pair-'));
function patch(text){
 const marker='const PROD_MULT_DATA = {',list=text.split(marker);assert.equal(list.length,2);
 const end=list[1].indexOf('\n};');assert(end>0);
 let chunk=list[1].slice(0,end);
 for(const [k,x] of Object.entries(config)){
  const pattern=new RegExp("'"+k+"':\\s*[0-9.]+,",'g'), hits=[...chunk.matchAll(pattern)];assert(hits.length<=1);
  if(hits.length)chunk=chunk.replace(pattern,"'"+k+"':"+x.raw+",");
  else chunk="\n '"+k+"':"+x.raw+","+chunk;
 }
 const flat=list[0]+marker+chunk+list[1].slice(end);
 const re=/(const LOG_NUMERIC_PRIOR_SUCCESSORS_V1\s*=\s*)\{\};/g;assert.equal([...flat.matchAll(re)].length,1);
 return flat.replace(re,(all,lead)=>lead+JSON.stringify(Object.fromEntries(Object.entries(config).map(([k,x])=>[k,x.proof])))+';');
}
try{
 fs.mkdirSync(path.join(temp,'data'));
 for(const k of files){
  const p=path.join(temp,k);fs.writeFileSync(p,k.endsWith('.html')?patch(read(k).toString()):read(k));
 }
 const tested=replay(temp,clock.slice(0,10),clock), proof={};
 assert.deepEqual(tested.ownerPolicy,before.ownerPolicy);
 for(const b of books){
  assert.equal(tested[b].length,before[b].length);
  proof[b]=0;
  for(let n=0;n<tested[b].length;n++){
   const a=before[b][n],t=tested[b][n],x=config[a.key];
   if(!x){assert.deepEqual(a,t);continue;}
   assert.equal(t.fv,x.test);
   for(const key of ['key','pos','id','age','role','birthDate','anchor']) assert.equal(t[key],a[key]);
   proof[b]++;
  }
  assert.equal(proof[b],2);
 }
 fs.writeFileSync(out,JSON.stringify({review_only_no_authorization:true,clock,changes:proof,targets:Object.fromEntries(Object.entries(config).map(([k,{proof,...r}])=>[k,r])),
   unchanged_hydrated:659,unchanged_static:563,scope:'source quote math, target coordinate not a measured production coefficient'},null,2)+'\n');
 console.log('PASS budget-neutral two-WR quote order scenario; invalid proof leaves historic prior intact.');
}finally{fs.rmSync(temp,{recursive:true,force:true});}
