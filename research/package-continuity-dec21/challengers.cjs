'use strict';
// Independent, review-only formulas. Numbers are stress coordinates, not fitted league preferences.
const valid=new Set(['QB','RB','WR','TE','DL','LB','DB']);
const total=a=>a.reduce((s,x)=>s+x,0);
const modes=['raw','rank90','concentration35','slot300','geometric50','norm3','norm3floor75','pairedRank50','pairedRank25','pairedResidual3','blendResidual25','valueScaleFirst','valueScaleSecond','valueScaleFifth'];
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
 const tau={valueScaleFirst:5076,valueScaleSecond:3142,valueScaleFifth:1394}[mode];
 if(tau){
  // H(v)=v+v^3/tau^2, invert analytically. This uses LOG reference pick levels as
  // shape coordinates, not pick value changes or third-party coefficients.
  const totalTransformed=total(sorted.map(v=>v+v**3/tau**2));
  return (2*tau/Math.sqrt(3))*Math.sinh(Math.asinh((3*Math.sqrt(3)*totalTransformed)/(2*tau))/3);
 }
 if(mode==='geometric50')return total(sorted.map((x,i)=>x*.5**i));
 throw Error(mode);
}
function assetTotals(a,b,mode){
 const groups=side=>{
  const p=[], other=[];
  for(const x of side){
   if(!Number.isFinite(x.value)||x.value<0)throw Error('bad asset');
   (x.type==='player'&&valid.has(x.pos)?p:other).push(x.value);
  }
  return [p.sort((x,y)=>y-x),total(other)];
 };
 const [p,po]=groups(a),[q,qo]=groups(b);
 if(mode==='pairedRank50'||mode==='pairedRank25'){
  let outA=po,outB=qo;
  for(let i=0;i<Math.max(p.length,q.length);i++){
   const x=p[i]||0,y=q[i]||0,base=Math.min(x,y),d=Math.abs(x-y);
   const w=(mode==='pairedRank50'?.50:.25)**i;
   const credited=w*d+Math.min((1-w)*d,.95*w*base);
   outA+=base+(x>=y?credited:0);
   outB+=base+(y>x?credited:0);
  }
  return [outA,outB];
 }
 if(mode==='pairedResidual3'||mode==='blendResidual25'){
  const pa=[],pb=[];let common=0;
  for(let i=0;i<Math.max(p.length,q.length);i++){
   const x=p[i]||0,y=q[i]||0; common+=Math.min(x,y);
   if(x>y)pa.push(x-y);else if(y>x)pb.push(y-x);
  }
  const f=(s,r,o)=>o+(mode==='pairedResidual3'?common+score(r,'norm3'):.25*(common+score(r,'norm3'))+.75*score(s,'norm3'));
  return [f(p,pa,po),f(q,pb,qo)];
 }
 return [score(p,mode)+po,score(q,mode)+qo];
}
module.exports={modes,score,assetTotals};
