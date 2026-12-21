'use strict';
// Exhaustive on the *archived roster snapshot*, not a sample of real offers.
const assert=require('node:assert/strict');
const fs=require('node:fs'), path=require('node:path'),vm=require('node:vm');
const [root,quoteFile,candidateFile]=process.argv.slice(2);
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const book=read(quoteFile), update=read(candidateFile), rosters=read(path.join(root,'data/league_rosters.json'));
const tracked={
 'bryce young':[3946,4259], 'malachi fields':[1004,1355], 'deion burks':[1676,1325]
};
for (const [key, [a,b]] of Object.entries(tracked)) {
 const record=update.selected[key];
 assert.ok(record && record.before===a && record.target===b,key+' matches candidate file');
}
const byId=new Map(book.verified_player_quotes.map(x=>[String(x.id),x]));
const active=rosters.rosters.map(r=>[...r.starters,...r.bench].map(x=>String(x.player_id)));
assert.equal(new Set(active.flat()).size,active.flat().length);
const lists=active.map(l=>l.map(id=>byId.get(id)).filter(Boolean).map(x=>({...x,type:'player',name:x.key,value:x.fv})));
const owner={};
for(const [key,[a,b]] of Object.entries(tracked)){
 const i=lists.findIndex(l=>l.some(p=>p.key===key));if(i===-1)continue;
 const p=lists[i].find(x=>x.key===key);
 assert.equal(p.value,a);owner[key]=i;
}
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const code=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
const end=code.indexOf("\ndocument.getElementById('resetBtn')");assert.ok(end>0);
const h=vm.runInNewContext(code.slice(0,end)+`({
 assess:(A,B)=>packageAdjustmentAssessment({A,B}),
 label:(A,B)=>tradeRobustnessVerdictClass({A,B,packageAdjustment:null}).label
})`,{URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
function comb(list,s,cb,p=[],i0=0){
 if(!s){cb(p);return}
 for(let i=i0;i<=list.length-s;i++) comb(list,s-1,cb,[...p,list[i]],i+1);
}
const updateOne=p=>tracked[p.key]?{...p,value:tracked[p.key][1]}:p;
const clipped=(p,step)=>tracked[p.key]?{...p,value:p.value+Math.sign(tracked[p.key][1]-p.value)*Math.min(Math.abs(tracked[p.key][1]-p.value),step)}:p;
const sum=l=>l.reduce((n,p)=>n+p.value,0);
function evaluate(A,B){
 const q=h.assess(A,B),p=q.packageAdjustment;
 assert.ok(!p||p.targetSide==='A');
 const [a,b]=[sum(A),sum(B)], bonus=p?.adjustment??0;
 const src=p?.size3Source??(p?.premiumTier||'none');
 return {src,a,b,bonus,rawLabel:h.label(a,b),label:h.label(a+bonus,b),margin:a+bonus-b};
}
const stats={};const worst={};const seen=new Set();const tops={};const steps={};
function audit(A,B){
 const id=A[0].id+'/'+B.map(x=>x.id).sort().join(',');
 if(seen.has(id))return;seen.add(id);
 const a=evaluate(A,B),b=evaluate(A.map(updateOne),B.map(updateOne));
 const s=stats[B.length]??={n:0,nearRawParity:0,verdictChanged:0,rawVerdictChanged:0,
  nearRawParityVerdictChanged:0,sourceChanged:0,bonusOnOff:0,
  changedVerdictWithSameRawVerdict:0,bonusOnOffV4:0,bonusOnOffV6:0,largestBonusChange:0};
 const near=[a,b].some(x=>x.b/x.a>=.85&&x.b/x.a<=1.15);
 s.n++;s.nearRawParity+=+near;
 if(near){
  const changed=Object.keys(tracked).filter(k=>[...A,...B].some(p=>p.key===k)).join('+');
  const li=tops[changed]??={};
  const q=li[B.length]??={n:0,rawVerdictChanged:0,packageVerdictChanged:0,broadeningOnly:0,sourceGroups:{}};
  q.n++;q.rawVerdictChanged+=+(a.rawLabel!==b.rawLabel);
  q.packageVerdictChanged+=+(a.label!==b.label);
  q.broadeningOnly+=+(a.rawLabel===b.rawLabel&&a.label!==b.label);
  const tg=a.src+' => '+b.src;
  if(a.rawLabel===b.rawLabel&&a.label!==b.label)q.sourceGroups[tg]=(q.sourceGroups[tg]??0)+1;
  for(const step of [1,5,25,100]){
   const t=evaluate(A.map(p=>clipped(p,step)),B.map(p=>clipped(p,step)));
   const l=steps[step]??={n:0,largestBonusChange:0,verdictChanged:0,rawVerdictChanged:0,broadeningOnly:0};
   l.n++;l.verdictChanged+=+(a.label!==t.label);l.rawVerdictChanged+=+(a.rawLabel!==t.rawLabel);
   l.broadeningOnly+=+(a.rawLabel===t.rawLabel&&a.label!==t.label);
   const change=Math.abs(a.bonus-t.bonus);
   if(change>l.largestBonusChange){
    l.largestBonusChange=change;
    l.worst={target:A[0].key,package:B.map(x=>x.key),before:a,after:t};
   }
  }
 }
 s.verdictChanged+=+(a.label!==b.label);s.rawVerdictChanged+=+(a.rawLabel!==b.rawLabel);
 s.nearRawParityVerdictChanged+=+(near&&a.label!==b.label);
 s.sourceChanged+=+(a.src!==b.src);
 s.changedVerdictWithSameRawVerdict+=+(a.rawLabel===b.rawLabel&&a.label!==b.label);
 if(Boolean(a.bonus)!==Boolean(b.bonus)){
  s.bonusOnOff++;s.bonusOnOffV4+=+(a.src==='V4'||b.src==='V4');s.bonusOnOffV6+=+(a.src==='V6'||b.src==='V6');
 }
 const abs=Math.abs(a.bonus-b.bonus);
 if(abs>s.largestBonusChange){s.largestBonusChange=abs;worst[B.length]={a:A[0].key,b:B.map(x=>x.key),before:a,after:b}}
}
for(const [key,i] of Object.entries(owner)){
 const player=lists[i].find(x=>x.key===key);
 for(const [j,team] of lists.entries()){
  if(j===i) continue;
  for(const size of [2,3]){
   comb(team,size,B=>audit([player],B));
   comb(lists[i].filter(p=>p.key!==key),size-1,tail=>{
    for(const t of team)audit([t],[player,...tail]);
   });
  }
 }
}
console.log(JSON.stringify({kind:'Reprice exposure on feasible two-team active-roster player-only shapes; not acceptance evidence',
 rosterSnapshot:rosters.synced_at, baselineSource:book.pinned_git_source,
 activeCount:active.flat().length, exactIdMatches:lists.flat().length,
 proposed:tracked, trackedFound:Object.keys(owner),stats,nearRatioGrouped:tops,nearRatioSmallerMoves:steps,worst},null,2));
