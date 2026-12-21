'use strict';
// Optional release review. No writes to source, prices, roster, or workflows.
const a=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),
      {execFileSync}=require('node:child_process'),vm=require('node:vm');
const [baseRoot,newRoot,oldQuotes,newQuotes]=process.argv.slice(2);
const read=f=>JSON.parse(fs.readFileSync(f));
const hash=f=>require('node:crypto').createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const exact=(root,f)=>{
 const b=read(f);
 a.equal(b.pinned_git_source,execFileSync('git',['rev-parse','HEAD'],{cwd:root,encoding:'utf8'}).trim());
 a.equal(b.quote_source_hashes['index.html'],hash(path.join(root,'index.html')));
 a.equal(b.runtime_quote_count,b.exact_unique_sleeper_id_count+b.excluded_missing_or_duplicate_id);
 const p=new Map(b.verified_player_quotes.map(x=>[x.id,{...x,type:'player',name:x.key,value:x.fv}]));
 a.equal(p.size,b.exact_unique_sleeper_id_count);
 return [b,p];
};
const [oldB,oldP]=exact(baseRoot,oldQuotes),[newB,newP]=exact(newRoot,newQuotes);
a.equal(hash(path.join(baseRoot,'data/league_rosters.json')),hash(path.join(newRoot,'data/league_rosters.json')),'review prices against one unchanged roster snapshot');
a.deepEqual([...oldP.keys()].sort(),[...newP.keys()].sort(),'identity/population changes require separate review');
const change=new Set();
for(const [id,p] of oldP){
 const q=newP.get(id);
 a.equal(q.key,p.key,'name key changed');
 a.equal(q.pos,p.pos,'position or scoring eligibility changed');
 if(q.fv!==p.fv)change.add(id);
}
if(change.size>8)throw Error('This exact targeted sweep is capped at 8 changed quotes; use separate bulk-reprice risk analysis.');
const ov=(appRoot)=>{
 const html=fs.readFileSync(path.join(appRoot,'index.html'),'utf8');
 const css=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
 a(css);
 const end=css.indexOf("\ndocument.getElementById('resetBtn')");a(end>0);
 return vm.runInNewContext(css.slice(0,end)+`({
   p:(A,B)=>packageAdjustmentAssessment({A,B}).packageAdjustment,
   v:(A,B)=>tradeRobustnessVerdictClass({A,B}).label
 })`,{URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
};
const models=[ov(baseRoot),ov(newRoot)];
const data=read(path.join(baseRoot,'data/league_rosters.json'));
const active=data.rosters.map(r=>[...r.starters,...r.bench].map(x=>String(x.player_id)));
a.equal(new Set(active.flat()).size,active.flat().length);
const roster=active.map(team=>team.filter(x=>oldP.has(x)));
function subsets(list,n,cb,start=0,prior=[]){
 if(!n){cb(prior);return;}
 for(let i=start;i<=list.length-n;i++)subsets(list,n-1,cb,i+1,[...prior,list[i]]);
}
function score(h,A,B,rawA,rawB){
 const p=h.p(A,B);
 a.ok(!p||p.targetSide==='A');
 const bonus=p?.adjustment??0;
 return {rawA,rawB,rawLabel:h.v(rawA,rawB),packageLabel:h.v(rawA+bonus,rawB),
         method:p?.size3Source??p?.premiumTier??null,bonus};
}
const zone=[.85,1.15], sum=atoms=>atoms.reduce((s,p)=>s+p.value,0);
const check=new Set(), count={},top=[];
function compared(id,ids){
 const unique=id+'/'+ids.slice().sort().join(',');
 if(check.has(unique))return;check.add(unique);
 const oldA=oldP.get(id), newA=newP.get(id);
 const oldSide=ids.map(x=>oldP.get(x)),newSide=ids.map(x=>newP.get(x));
 const ra=oldA.value, rb=sum(oldSide),ca=newA.value,cb=sum(newSide);
 if(![rb/ra,cb/ca].some(x=>x>=zone[0]&&x<=zone[1]))return;
 const before=score(models[0],[oldA],oldSide,ra,rb);
 const after=score(models[1],[newA],newSide,ca,cb);
 const n=count[ids.length]??={tested:0,changedRawBand:0,changedPackageBand:0,changedOnlyPackageBand:0,
  wrongWayMaterialSwing:0,warningsDivergentAfter:0,wrongWayStillSameBandAfter:0};
 n.tested++;
 n.changedRawBand+=+(before.rawLabel!==after.rawLabel);
 n.changedPackageBand+=+(before.packageLabel!==after.packageLabel);
 n.changedOnlyPackageBand+=+(before.rawLabel===after.rawLabel&&before.packageLabel!==after.packageLabel);
 const afterDisagrees=after.rawLabel!==after.packageLabel;
 n.warningsDivergentAfter+=+afterDisagrees;
 const rawDelta=(ca-cb)-(ra-rb),finalDelta=rawDelta+after.bonus-before.bonus;
 if(rawDelta*finalDelta<0&&Math.abs(finalDelta)>=Math.max(100,.02*Math.max(ra,rb,ca,cb))){
  n.wrongWayMaterialSwing++;
  n.wrongWayStillSameBandAfter+=+!afterDisagrees;
 }
 const swing=Math.abs(after.bonus-before.bonus);
 const min=top.length<10?Infinity:top[top.length-1].swing;
 if(top.length<10||swing>min){
  top.push({target:oldA.key,package:oldSide.map(x=>x.key),before,after,rawDelta,finalDelta,swing,splitWarningWouldShow:afterDisagrees});
  top.sort((a,b)=>b.swing-a.swing);if(top.length>10)top.pop();
 }
}
for(const pid of change){
 const j=roster.findIndex(t=>t.includes(pid));
 if(j<0)continue;
 for(let k=0;k<roster.length;k++){
  if(j===k)continue;
  for(const n of [2,3]){
   subsets(roster[k],n,B=>compared(pid,B));
   subsets(roster[j].filter(id=>id!==pid),n-1,other=>{
    const B=[pid,...other];for(const target of roster[k])compared(target,B);
   });
  }
 }
}
console.log(JSON.stringify({
 scope:'Exact targeted quote diffs on one frozen active roster snapshot. Hypothetical stress, not measured offer frequency.',
 changedQuotes:[...change].map(id=>({id,key:oldP.get(id).key,before:oldP.get(id).fv,after:newP.get(id).fv,active:roster.some(t=>t.includes(id))})),
 baseline:oldB.pinned_git_source,candidate:newB.pinned_git_source,publicRosterEpoch:data.synced_at,
 possibleDistinctTestedBeforeRatioFilter:check.size,ratioFilter:zone,byPackageSize:count,
 reviewFlag:top.some(r=>r.swing>=1000)?'Review quoted FV and raw/adjusted verdict together':'No large package jump found in this limited replay',
 witnesses:top
},null,2));
