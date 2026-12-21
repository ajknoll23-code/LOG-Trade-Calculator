'use strict';
// Usage: node compare.cjs /path/to/private/cardinal-replay.json /path/to/fc.json /path/to/sc.json
// No raw outside ranks or prices are printed. The cardinal replay must be a same-ID intersection.
const fs=require('node:fs'),assert=require('node:assert/strict');
const read=f=>JSON.parse(fs.readFileSync(f));
const {rows}=read(process.argv[2]);
const fc=read(process.argv[3]),sc=read(process.argv[4]);
const unique=rows=>{
 const occurrences=new Map();
 for(const row of rows) if(typeof row.id==='string' && row.id){
  if(!occurrences.has(row.id))occurrences.set(row.id,[]);
  occurrences.get(row.id).push(row);
 }
 return new Map([...occurrences].filter(([,scores])=>scores.length===1).map(([id,b])=>[id,b[0]]));
};
const F=unique(fc.map(x=>({id:x.player.sleeperId,pos:x.player.position,value:x.value})));
const S=unique(sc.players.map(x=>({id:x.sleeper_id,pos:x.position,value:x.value})));
assert.equal(rows.length,unique(rows).size,'Duplicate LOG quote in the exact-match file');
function bands(rows,score){
 return new Map(rows.map(x=>{
   const v=score(x);assert(Number.isFinite(v)&&v>=0);
   return [x.id,[1+rows.filter(r=>score(r)>v).length,rows.filter(r=>score(r)>=v).length]];
 }));
}
const results=[];
for(const p of ['QB','RB','WR','TE']){
 const q=rows.filter(r=>r.pos===p);
 for(const r of q)assert(F.get(r.id)?.pos===p&&S.get(r.id)?.pos===p,'Board identity or position mismatch');
 if(q.length<25)continue;
 const [own,f,s]=[x=>x.old,x=>F.get(x.id).value,x=>S.get(x.id).value].map(fn=>bands(q,fn));
 for(const x of q){
  const l=own.get(x.id), m=f.get(x.id), n=s.get(x.id);
  const tests=[];
  for(const [top,leave] of [[6,12],[12,24],[6,18],[12,30]]){
   const low=l[0]>leave && m[1]<=top&&n[1]<=top;
   const high=l[1]<=top && m[0]>leave&&n[0]>leave;
   if(low||high)tests.push({top,leave,direction:low?'higher':'lower'});
  }
  if(tests.length)results.push({id:x.id,key:x.name,pos:p,logFv:x.old,logRank:l,overlap:x.flag,tests});
 }
}
const strict=results.filter(r=>r.tests.some(t=>t.leave===2*t.top));
console.log(JSON.stringify({common:rows.length,strict:strict.length,unflagged:strict.filter(x=>!x.overlap).length,results},null,2));
