'use strict';
// Exhaustive two-piece player packages anchored by a changed player on either
// side, plus every 1-for-1 and generic pick bracket. All offers fictional.
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),assert=require('node:assert/strict');
const [root,source,out]=process.argv.slice(2);
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const fragment=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=fragment.indexOf("\ndocument.getElementById('resetBtn')");assert(end>0);
const evaluate=vm.runInNewContext(fragment.slice(0,end)+`({pick:pickValue,read:(A,B)=>{
 state.A=A;state.B=B;
 const raw=sideTotal('A')-sideTotal('B');
 const t=tradeVerdictTotals(),label=tradeRobustnessVerdictClass(t),delta=t.A-t.B;
 return {raw,delta,adjustment:delta-raw,label:label.label,side:label.side||null};
 }})`,{URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},
 localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
const P=JSON.parse(fs.readFileSync(source));
assert.equal(P.length,653);
const mode='three_receipted_cases', opp='with_trotter_opportunity_scenario';
const indexes=P.flatMap((p,i)=>p.baseline===p[opp]?[]:[i]);assert.equal(indexes.length,4);
const asset=(p,k)=>({id:p.id,type:p.type||'player',value:p[k],pos:p.pos,name:p.key,key:p.key,playerKey:p.key});
const fields=(x,k)=>x.map(p=>asset(p,k));
const all={};
const empty=()=>({tested:0,changed_verdict:0,opposite_side:0,opposite_with_same_raw_side:0,package_applied_switches:0,
 max_absolute_premium_change:0,extreme_example:null,opposite_same_raw_example:null});
const result=(name,topology,k)=>((all[name]??={})[topology]??={})[k]??=empty();
const sane=x=>Number.isFinite(x.raw)&&Number.isFinite(x.delta)&&Number.isFinite(x.adjustment);
const books=new Map(['baseline',mode,opp].map(k=>[k,P.map(p=>asset(p,k))]));
const affected=(i,j,h,k)=>P[i].baseline!==P[i][k]||P[j].baseline!==P[j][k]||(h>=0&&P[h].baseline!==P[h][k]);
function check(a,b,h,name,topology,pick){
 const readFor=k=>{
   const book=books.get(k);
   return evaluate.read([book[a]],pick?[asset(pick,k)]:h<0?[book[b]]:[book[b],book[h]]);
 };
 const old=readFor('baseline');assert(sane(old));
 for(const k of [mode,opp]){
  if(pick?P[a][k]===P[a].baseline:!affected(a,b,h,k))continue;
  const trial=readFor(k);assert(sane(trial));
  const r=result(name,topology,k);r.tested++;
  if(old.label!==trial.label)r.changed_verdict++;
  const opposite=old.side&&trial.side&&old.side!==trial.side;
  if(opposite)r.opposite_side++;
  const unchanged=Math.sign(old.raw)===Math.sign(trial.raw)&&Math.sign(old.raw)!==0;
  const switchPremium=(Math.abs(old.adjustment)>.000001)!==(Math.abs(trial.adjustment)>.000001);
  r.package_applied_switches+=+switchPremium;
  const by=(i,f)=>[P[i].id,P[i].key,P[i][f]];
  function fixture(){return {A:by(a,'baseline'),B:pick?[[pick.id,pick.key,pick.baseline]]:h<0?[by(b,'baseline')]:[by(b,'baseline'),by(h,'baseline')],old,trial};}
  if(opposite&&unchanged){r.opposite_with_same_raw_side++;if(!r.opposite_same_raw_example)r.opposite_same_raw_example=fixture();}
  const jump=Math.abs(trial.adjustment-old.adjustment);
  if(jump>r.max_absolute_premium_change){r.max_absolute_premium_change=jump;r.extreme_example=fixture();}
  if(pick)assert.equal(trial.adjustment,0,'pick must not activate player premium');
 }
}
const picks=[];
for(let year=2027;year<=2029;year++)for(let round=1;round<=6;round++)for(const slot of ['early','mid','late']){
 const n=evaluate.pick(round,slot,year);assert(Number.isSafeInteger(n)&&n>0);
 picks.push({id:`${year}-${round}-${slot}`,key:`${year} ${slot} R${round}`,type:'pick',pos:'',baseline:n,[mode]:n,[opp]:n});
}
const started=Date.now();
for(const t of indexes){
 const name=P[t].key;
 for(let i=0;i<P.length;i++)if(i!==t)check(t,i,-1,name,'straight_up');
 for(const pick of picks)check(t,-1,-1,name,'generic_pick',pick);
 for(let i=0;i<P.length;i++)if(i!==t){
  for(let j=i+1;j<P.length;j++)if(j!==t)check(t,i,j,name,'named_single_vs_two');
  for(let j=0;j<P.length;j++)if(j!==t&&j!==i)check(i,t,j,name,'two_including_named_vs_single');
 }
 console.log(name,'done',Math.round((Date.now()-started)/1000),'s');
}
fs.writeFileSync(out,JSON.stringify({purpose:'all exact fictional named-player anchored matches; overlaps by name counted separately',rows:P.length,unchanged_pick_tiers:picks.length,books:all},null,2)+'\n');
