'use strict';
// Independent, review-only formulas. Numbers are stress coordinates, not fitted league preferences.
const valid=new Set(['QB','RB','WR','TE','DL','LB','DB']);
const total=a=>a.reduce((s,x)=>s+x,0);
const modes=['raw','rank90','concentration35','slot300','geometric50','norm3','norm3floor75'];
function score(values,mode){
 const sorted=[...values].sort((a,b)=>b-a);
 const sum=total(sorted);
 if(sorted.length<=1||mode==='raw')return sum;
 if(mode==='rank90')return total(sorted.map((x,i)=>x*Math.max(.8,.9**i)));
 if(mode==='concentration35')return .65*sum+.35*Math.hypot(...sorted);
 if(mode==='slot300')return sorted[0]+total(sorted.slice(1).map(x=>x-Math.min(300,.20*x)));
 if(mode==='norm3'||mode==='norm3floor75'){
  const norm=Math.cbrt(total(sorted.map(x=>x**3)));
  return mode==='norm3'?norm:Math.max(norm,.75*sum);
 }
 if(mode==='geometric50')return total(sorted.map((x,i)=>x*.5**i));
 throw Error(mode);
}
function assetTotals(a,b,mode){
 const calc=side=>{
  const p=[], other=[];
  for(const x of side){
   if(!Number.isFinite(x.value)||x.value<0)throw Error('bad asset');
   (x.type==='player'&&valid.has(x.pos)?p:other).push(x.value);
  }
  return score(p,mode)+total(other);
 };
 return [calc(a),calc(b)];
}
module.exports={modes,score,assetTotals};
