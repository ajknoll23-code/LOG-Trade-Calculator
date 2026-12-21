'use strict';
// A mathematical lower bound on a local legacy-curve repair, not a proposed formula.
const fs=require('node:fs'),a=require('node:assert/strict');
const {calc}=require('./boundary_preview.cjs');
function tightestUniformRepair(y){
 let min=Infinity, maxPlus=-Infinity, whyUp,whyDown, bound=0,witness=null;
 for(let i=0;i<y.length;i++){
  if(y[i]-min>2*bound){bound=(y[i]-min)/2;witness={kind:'wrong_direction',from:whyUp,to:i,old_before:y[whyUp],old_after:y[i]};}
  if(maxPlus-y[i]-i>2*bound){bound=(maxPlus-y[i]-i)/2;witness={kind:'slope_too_steep',from:whyDown,to:i,old_before:y[whyDown],old_after:y[i]};}
  if(y[i]<min){min=y[i];whyUp=i;}
  if(y[i]+i>maxPlus){maxPlus=y[i]+i;whyDown=i;}
 }
 let suffix=-Infinity,prefix=-Infinity;
 const su=new Array(y.length),repair=[];
 for(let i=y.length-1;i>=0;i--)su[i]=(suffix=Math.max(suffix,y[i]-bound));
 for(let i=0;i<y.length;i++){
  prefix=Math.max(prefix,y[i]-bound+i);
  const x=Math.max(prefix-i,su[i]);
  a(Math.abs(x-y[i])<=bound+1e-8);
  if(i)a(x<=repair[i-1]+1e-8&&x>=repair[i-1]-1-1e-8);
  repair.push(x);
 }
 return {bound,witness,repair};
}
if(require.main===module){
 const [root,book,out]=process.argv.slice(2), mode=calc(root);
 const rows=JSON.parse(fs.readFileSync(book)).verified_player_quotes.map(q=>({...q,type:'player',name:q.key,value:q.fv}));
 const k=new Map(rows.map(x=>[x.key,x])),A=[k.get('ashton jeanty')], B=['coby bryant','jalen pitre','malachi fields'].map(x=>k.get(x));
 const start=800, y=Array.from({length:1101},(_,i)=>mode(A,B.map((q,j)=>j!==2?q:{...q,value:start+i})).adjusted);
 const {bound,witness,repair}=tightestUniformRepair(y);
 a(bound>3600);
 const report={purpose:'exact finite minimax adjustment required to make the legacy signed margin nonincreasing and 1-Lipschitz as the opposing raw input increases',
  start_fields:start,end_fields:start+y.length-1,n:y.length,minimum_worst_point_error:bound,
  witness:{...witness,from_fields:witness.from+start,to_fields:witness.to+start},
  old_margin_at_1478:y[1478-start],old_margin_at_1479:y[1479-start],
  example_feasible_projection:[1004,1478,1479,1510,1593,1594].map(x=>({fields:x,old_margin:y[x-start],monotone_projection_margin:repair[x-start]})),
  caveat:'Projection is a proof of the lower bound, not a candidate for pricing. Cannot be extrapolated beyond the tested axis or used to score today’s trade.'};
 fs.writeFileSync(out,JSON.stringify(report,null,2)+'\n');
}
module.exports={tightestUniformRepair};
