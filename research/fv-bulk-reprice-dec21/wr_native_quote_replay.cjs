'use strict';
// Render candidate inputs only under an isolated temporary directory. No repository writes.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const crypto=require('node:crypto');
const os=require('node:os');
const vm=require('node:vm');
const [basePath,fixture,at,mode='pilot_35']=process.argv.slice(2);
assert.match(at,/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/);
const base=path.resolve(basePath);
const {replay}=require(path.join(base,'scripts/validation/trade_release_gate/check_quote_release.cjs'));
const q=JSON.parse(fs.readFileSync(fixture,'utf8'));
const changes=q.filter(r=>r[mode]!==r.baseline);
assert.equal(changes.length,4,'exact pilot only');
const strip=(a)=>JSON.stringify(a);
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
const monitored=['index.html','free-agent-board.html','data/league_rosters.json','data/my_roster.json'];
const bytes=Object.fromEntries(monitored.map(p=>[p,fs.readFileSync(path.join(base,p))]));
const d=at.slice(0,10);
const originals=replay(base,d,at);
const keys=new Map();
const dataKeyStart='const PROD_MULT_DATA = {';
const span=p=>{
 const begin=p.indexOf(dataKeyStart);
 const end=p.indexOf('\n};',begin);
 assert.ok(begin>=0&&end>begin);
 return [begin,end];
};
const page=bytes['index.html'].toString();
const runtime=[...page.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(x=>x.includes('const PLAYER_DB = {'));
const end=runtime.indexOf("\ndocument.getElementById('resetBtn')");
assert.ok(end>0);
const ms=Date.parse(at);
class FrozenDate extends Date {
 constructor(...args){super(...(args.length?args:[ms]));}
 static now(){return ms;}
}
const nodes=new Map(),document={getElementById:id=>{
 if(!nodes.has(id))nodes.set(id,{dataset:{},style:{},setAttribute(){},focus(){}});
 return nodes.get(id);
}};
const probe=vm.runInNewContext(runtime.slice(0,end)+`\n
 render=()=>{};
 mergeLeagueRosters(league);
 mergeLiveRoster(mine);
 (k,guess)=>{
  const p=PROD_MULT[k];
  try {
   PROD_MULT[k]=guess;
   return playerValueByKey(k);
  } finally {PROD_MULT[k]=p;}
 }`,{Date:FrozenDate,URLSearchParams,window:{location:{search:''}},document,
 league:JSON.parse(bytes['data/league_rosters.json'].toString()),mine:JSON.parse(bytes['data/my_roster.json'].toString()),
 localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
function solve(k,oldRaw,old,target){
 assert.equal(probe(k,oldRaw),old);
 for(let i=1;i<=140;i++){
  const x=.15+i/100;
  assert(probe(k,x)>=probe(k,x-.01),'Nonmonotone candidate '+k);
 }
 assert(probe(k,.15)<target&&probe(k,1.55)>target);
 const edge=(check)=>{
  let lo=.15,hi=1.55;
  for(let i=0;i<48;i++){
   const m=(lo+hi)/2;
   if(check(probe(k,m)))lo=m;else hi=m;
  }
  return (hi+lo)/2;
 };
 const raw=Number(((edge(v=>v<target)+edge(v=>v<=target))/2).toFixed(12));
 assert.equal(probe(k,raw),target,'No exact modeled quote at resolved input');
 return raw;
}
for(const row of changes){
 const p=originals['league-first'].find(x=>x.id===row.id);
 assert(p&&p.key===row.key&&p.pos==='WR'&&p.anchor===null&&p.fv===row.baseline);
 const scale=5500*p.positionWeight*p.ageMultiplier;
 assert.ok(scale>0 && p.raw===p.productionMultiplier,'direct raw input needed');
 assert.equal(Math.round(scale*p.raw),p.fv);
 keys.set(row.key,{key:row.key,id:row.id,before:row.baseline,candidate:row[mode],
   oldRaw:p.raw,newRaw:solve(row.key,p.raw,row.baseline,row[mode])});
}
function patch(src){
 const page=src.toString(),[i,j]=span(page);
 let body=page.slice(i,j);
 for(const v of keys.values()){
  const rx=new RegExp("(^\\s*'"+v.key+"':)([0-9.]+)(,?$)",'gm');
  const matches=[...body.matchAll(rx)];
  assert.equal(matches.length,1,v.key);
  assert.equal(Number(matches[0][2]),v.oldRaw,v.key);
  body=body.replace(rx,(_,a,raw,b)=>a+v.newRaw+b);
 }
 return page.slice(0,i)+body+page.slice(j);
}
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'log-wr-native-shadow-'));
try{
 fs.mkdirSync(path.join(tmp,'data'));
 for(const p of ['index.html','free-agent-board.html'])fs.writeFileSync(path.join(tmp,p),patch(bytes[p]));
 for(const p of ['data/league_rosters.json','data/my_roster.json'])fs.writeFileSync(path.join(tmp,p),bytes[p]);
 const newBoards=replay(tmp,d,at);
 assert.deepEqual(originals.ownerPolicy,newBoards.ownerPolicy);
 const out={synthetic_only:true,as_of_utc:at,policy:mode,expected:[...keys.values()],confirmed_sourceHashes:Object.fromEntries(monitored.map(p=>[p,sha(bytes[p])])),boards:{}};
 for(const [name,old] of Object.entries(originals)){
  const n=newBoards[name];assert.equal(old.length,n.length);
  const found=[];
  for(let i=0;i<old.length;i++){
   const a=old[i],b=n[i],wanted=keys.get(a.key);
   if(!wanted){assert.equal(strip(b),strip(a),'Unexpected '+name+' '+a.key);continue;}
   const {raw,productionMultiplier,fv,ageMultiplier:beforeAge,...aFields}=a, {raw:newRaw,productionMultiplier:newProd,fv:newFv,ageMultiplier:afterAge,...bFields}=b;
   assert.deepEqual(bFields,aFields);
   assert.equal(newRaw,wanted.newRaw);
   assert.equal(newRaw,newProd);
   if(name!=='static')assert.equal(fv,wanted.before);
   assert.equal(newFv,Math.round(5500*b.positionWeight*b.ageMultiplier*b.productionMultiplier));
   if(name!=='static')assert.equal(newFv,wanted.candidate);
   found.push({id:b.id,key:b.key,base:fv,shadow:newFv,beforeAge,afterAge});
  }
  assert.equal(found.length,keys.size);
  out.boards[name]={total:n.length,changed:found};
 }
 for(const p of monitored)assert.equal(sha(fs.readFileSync(path.join(base,p))),sha(bytes[p]));
 console.log(JSON.stringify(out,null,2));
}finally{
 fs.rmSync(tmp,{recursive:true,force:true});
}
