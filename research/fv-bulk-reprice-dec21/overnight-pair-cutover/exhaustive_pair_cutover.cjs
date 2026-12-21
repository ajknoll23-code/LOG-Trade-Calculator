'use strict';
// All fixtures are synthetic and tied to the frozen exact-ID book. No quote writes.
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),assert=require('node:assert/strict');
const [root,source,out]=process.argv.slice(2);
const script=[...fs.readFileSync(path.join(root,'index.html'),'utf8').matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=script.indexOf("\ndocument.getElementById('resetBtn')");assert(end>0);
const h=vm.runInNewContext(script.slice(0,end)+`({
 pick:pickValue,
 read:(A,B)=>{
  state.A=A;state.B=B;
  const raw=sideTotal('A')-sideTotal('B');
  const t=tradeVerdictTotals(), v=tradeRobustnessVerdictClass(t), adjust=t.A-t.B-raw;
  return {raw,adjust,label:v.label,side:v.side||null,adjusted:t.A-t.B};
 }})`,{URLSearchParams,window:{location:{search:''}},document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
const input=JSON.parse(fs.readFileSync(source));
assert.equal(input.length,653);
const idxs=['13285','13333'].map(x=>input.findIndex(p=>p.id===x));
const [f,b]=idxs;assert(f>=0&&b>=0&&f!==b);
assert.deepEqual(idxs.map(i=>input[i].baseline),[1004,1676]);
const isTarget=new Set(idxs);
const coordinates=[['parity',1340,1340],['modest',1425,1255],['balanced',1510,1170],['stronger',1595,1085],['full_swap',1676,1004]];
for(const [,x,y] of coordinates)assert.equal(x+y,2680);
const pick=[];
for(let yr=2027;yr<=2029;yr++)for(let r=1;r<=6;r++)for(const s of ['early','mid','late']){
 const value=h.pick(r,s,yr);assert(Number.isSafeInteger(value)&&value>0);
 const id=[yr,r,s].join('-');pick.push({id,type:'pick',value,pos:'',name:id,key:id});
}
const make=(p,value)=>({id:p.id,type:'player',value,pos:p.pos,name:p.key,key:p.key,playerKey:p.key});
const base=input.map(p=>make(p,p.baseline));
const boards=coordinates.map(([,x,y])=>base.map((p,i)=>i===f?make(input[i],x):i===b?make(input[i],y):p));
const empty=()=>({tested:0,verdict_changes:0,opposite_side:0,opposite_same_raw_side:0,package_toggles:0,largest_premium_delta:0,largest_premium_witness:null,opposite_same_raw_witness:null});
const results=Object.fromEntries(coordinates.map(([k,x,y])=>[k,{fields:x,burks:y,straight_player:empty(),straight_pick:empty(),player_package:empty()}]));
function check(i,j,k,type){
 const A=[base[i]], B=type==='straight_pick'?[pick[j]]:k===null?[base[j]]:[base[j],base[k]];
 const prev=h.read(A,B);
 for(let n=0;n<coordinates.length;n++){
  const board=boards[n], r=results[coordinates[n][0]][type];
  const nextA=[board[i]], nextB=type==='straight_pick'?B:k===null?[board[j]]:[board[j],board[k]];
  const next=h.read(nextA,nextB);r.tested++;
  assert(Number.isFinite(next.adjust)&&Number.isFinite(prev.adjust));
  r.verdict_changes+=+(prev.label!==next.label);
  const opposite=prev.side&&next.side&&prev.side!==next.side;
  const rawSame=Math.sign(prev.raw)===Math.sign(next.raw)&&Math.sign(prev.raw)!==0;
  r.opposite_side+=+!!opposite;r.opposite_same_raw_side+=+!!(opposite&&rawSame);
  const hasPremium=x=>Math.abs(x.adjust)>1e-7;
  r.package_toggles+=+(hasPremium(prev)!==hasPremium(next));
  const witness=()=>({old_A:A,old_B:B,next_A:nextA,next_B:nextB,prev,next});
  if(opposite&&rawSame&&!r.opposite_same_raw_witness)r.opposite_same_raw_witness=witness();
  const change=Math.abs(next.adjust-prev.adjust);
  if(change>r.largest_premium_delta){r.largest_premium_delta=change;r.largest_premium_witness=witness();}
  if(type==='straight_pick')assert(!hasPremium(next)&&!hasPremium(prev));
 }
}
for(let i=0;i<base.length;i++){
 for(let j=i+1;j<base.length;j++)if(isTarget.has(i)||isTarget.has(j))check(i,j,null,'straight_player');
 if(isTarget.has(i))for(let j=0;j<pick.length;j++)check(i,j,null,'straight_pick');
 for(let j=0;j<base.length;j++){
  if(j===i)continue;
  for(let k=j+1;k<base.length;k++)if(k!==i&&(isTarget.has(i)||isTarget.has(j)||isTarget.has(k)))check(i,j,k,'player_package');
 }
}
for(const r of Object.values(results)){
 assert.equal(r.straight_player.tested,1303);
 assert.equal(r.straight_pick.tested,108);
 assert.equal(r.player_package.tested,3*(651*650+651));
}
fs.writeFileSync(out,JSON.stringify({purpose:'synthetic scenario stress, not an estimate of actual trade demand or evidence of target FV',book_size:base.length,results},null,2)+'\n');
