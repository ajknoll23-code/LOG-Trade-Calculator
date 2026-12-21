'use strict';
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),a=require('node:assert/strict');
const {modes,assetTotals}=require('./challengers.cjs');
const [root,book,output,proposals]=process.argv.slice(2), q=JSON.parse(fs.readFileSync(book)).verified_player_quotes;
const raw=Object.values(q);
const rows=raw.map(x=>({id:String(x.id??x.sleeper_id),name:x.key??x.name,key:x.key??x.name,playerKey:x.key??x.name,type:'player',pos:x.pos,value:x.fv}));
a.equal(rows.length,653);a.equal(new Set(rows.map(x=>x.id)).size,653);
a(rows.every(x=>x.key&&x.pos&&Number.isInteger(x.value)));
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const app=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=app.indexOf("\ndocument.getElementById('resetBtn')");a(end>0);
const h=vm.runInNewContext(app.slice(0,end)+`({
 current:(A,B)=>{state.A=A;state.B=B;const t=tradeVerdictTotals();return {values:[t.A,t.B], premium:t.packageAdjustment?.adjustment||0};},
 label:(A,B)=>tradeRobustnessVerdictClass({A,B,packageAdjustment:null}).label,pick:pickValue
})`,{URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
const picks=[];
for(let y=2027;y<=2029;y++)for(let j=1;j<=6;j++)for(const tier of ['early','mid','late']){
 const value=h.pick(j,tier,y);a(Number.isInteger(value)&&value>0);
 picks.push({type:'pick',key:`${y} ${tier} R${j}`,id:`pick${y}-${j}-${tier}`,pos:'',value});
}
const byName=new Map(rows.map(x=>[x.key,x]));
let seed=1262719;
const rand=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
const choose=arr=>arr[Math.floor(rand()*arr.length)];
const chooseA=(n)=>Array.from({length:n},()=>choose(rows));
const make=(s,n)=>({...s,value:n});
const labels=['live',...modes];
const delta=v=>v[0]-v[1];
const model=(left,right)=>Object.fromEntries([
 ['live',h.current(left,right).values],
 ...modes.map(mode=>[mode,assetTotals(left,right,mode)])
]);
const defaultStat=()=>({n:0,not_same_as_live_label:0,max_margin_change_for_one_fv:0,own_gain_made_side_worse:0,extra_asset_made_side_worse:0,max_haircut_fraction:0,max_equivalent_bonus:0,one_for_one_failure:0,mirror_failure:0,pick_marginal_failure:0});
const results={},details={};
const seen={};
const compare=proposals?JSON.parse(fs.readFileSync(proposals)):null;
const priceStress={};
function offer(f,A,B){
 const ids=[...A,...B].map(x=>x.id);
 if(new Set(ids).size!==ids.length)return false;
 const raw=assetTotals(A,B,'raw'), ratio=raw[0]/raw[1];
 if(ratio<.55||ratio>1.82)return false;
 const label=[A.map(x=>x.id).sort().join(','),B.map(x=>x.id).sort().join(',')].join('/');
 if((seen[f]??=new Set()).has(label))return false;
 seen[f].add(label);
 check(f,A,B);
 return true;
}
function check(f,A,B){
 const raw=assetTotals(A,B,'raw'),base=model(A,B), reversed=model(B,A);
 const target=Math.floor(rand()*B.length);
 const raised=B.map((x,i)=>i===target?make(x,x.value+1):x);
 const u=model(A,raised), extra=choose(rows);
 const v=model(A,[...B,{...extra,id:'unowned-probe'}]), newPick=choose(picks), k=model(A,[...B,newPick]);
 if(compare){
  for(const [scenario,quotes] of Object.entries(compare)){
   const f0=((priceStress[f]??={})[scenario]??={});
   const changed=(side)=>side.map(x=>x.type==='player'&&quotes[x.id]!==undefined?make(x,quotes[x.id]):x);
   const nA=changed(A), nB=changed(B), n=model(nA,nB), before=delta(raw), after=delta(assetTotals(nA,nB,'raw'));
   for(const m of labels){
    const r=f0[m]??={n:0,verdict_changed:0,winner_reversed_without_raw_reversal:0,max_margin_move:0};
    r.n++;r.verdict_changed+=+(h.label(...base[m])!==h.label(...n[m]));
    const x=delta(base[m]),y=delta(n[m]);
    r.winner_reversed_without_raw_reversal+=+(Math.sign(x)*Math.sign(y)===-1&&Math.sign(before)*Math.sign(after)===1);
    r.max_margin_move=Math.max(r.max_margin_move,Math.abs(y-x));
   }
  }
 }
 for(const m of labels){
  const r=((results[f]??={})[m]??=defaultStat()); r.n++;
  const x=base[m], y=u[m];
  r.not_same_as_live_label+=+(h.label(...x)!==h.label(...base.live));
  const move=Math.abs(delta(y)-delta(x));
  r.max_margin_change_for_one_fv=Math.max(r.max_margin_change_for_one_fv,move);
  if(delta(y)-delta(x)>1e-7)r.own_gain_made_side_worse++;
  if(delta(v[m])-delta(x)>1e-7)r.extra_asset_made_side_worse++;
  r.max_haircut_fraction=Math.max(r.max_haircut_fraction,(raw[0]-x[0])/raw[0],(raw[1]-x[1])/raw[1]);
  r.max_equivalent_bonus=Math.max(r.max_equivalent_bonus,delta(x)-delta(raw),delta(raw)-delta(x));
  if(A.length===1&&B.length===1&&Math.abs(delta(x)-delta(raw))>1e-7)r.one_for_one_failure++;
  if(Math.abs(delta(x)+delta(reversed[m]))>1e-7)r.mirror_failure++;
  r.pick_marginal_failure+=+(Math.abs(delta(x)-delta(k[m])-newPick.value)>1e-7);
  if(m!=='live'){
   a(move<=1.00000001);
   a(r.own_gain_made_side_worse===0&&r.extra_asset_made_side_worse===0&&r.mirror_failure===0&&r.one_for_one_failure===0&&r.pick_marginal_failure===0);
  }
 }
}
for(const [f,x,y,mix] of [['1v1',1,1],['1v2',1,2],['1v3',1,3],['1v4',1,4],['2v2',2,2],['2v3',2,3],['3v3',3,3],['mixed_1v3',1,3,true]]){
 let n=0;
 for(let i=0;n<6000&&i<200000;i++){
  const A=chooseA(x),B=chooseA(y);if(mix)B[y-1]=choose(picks);
  n+=+offer(f,A,B);
 }
 a.equal(n,6000);
}
for(const b of picks)for(const m of modes){
 const x=[b], y=picks.slice(0,4);
 a.deepEqual(assetTotals(x,y,m),assetTotals(x,y,'raw'));
}
const jeanty=byName.get('ashton jeanty'),b=['coby bryant','jalen pitre','malachi fields'].map(x=>byName.get(x));
a.equal(jeanty.value,7035);a.equal(b[2].value,1004);
const j={};
for(const [k,f] of [['baseline',1004],['candidate',1510]]){
 const B=b.map((p,i)=>i===2?make(p,f):p);
 j[k]=Object.fromEntries(Object.entries(model([jeanty],B)).map(([m,v])=>[m,{sides:v,label:h.label(...v),margin:delta(v)}]));
}
let sweep={};
for(let v=800;v<=1900;v++){
 const B=b.map((p,i)=>i===2?make(p,v):p);
 const current=model([jeanty],B);
 if(sweep.prev)for(const [m,x] of Object.entries(current)){
  const d=delta(x)-delta(sweep.prev[m]);const old=(sweep.modes??={})[m]??={max_absolute_step:0,wrong_direction_steps:0,threshold_witness:null};
  if(Math.abs(d)>old.max_absolute_step){old.max_absolute_step=Math.abs(d);old.threshold_witness={from:v-1,to:v,before:sweep.prev[m],after:x};}
  if(d>1e-7){old.wrong_direction_steps++;old.wrong_direction_witness??={from:v-1,to:v,before:sweep.prev[m],after:x};}
 }
 sweep.prev=current;
}
delete sweep.prev;
const o={note:'All alternative weights are research only; model player and pick values remained frozen.',seed:1262719,n:48000,rows:rows.length,pick_tiers:picks.length,results,jeanty:j,jeanty_fields_sweep:sweep,price_spike_stress:priceStress};
fs.writeFileSync(output,JSON.stringify(o,null,2)+'\n');
