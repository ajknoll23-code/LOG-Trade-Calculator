'use strict';
// Exact envelope for a declared family, not calibrated FV or a vendor formula.
const positional=new Set(['QB','RB','WR','TE','DL','LB','DB']);
function bounds(A,B,floor=0){
 if(!Number.isFinite(floor)||floor<0||floor>1)throw Error('bad weight floor');
 function partition(side){
  const players=[], liquid=[];
  for(const a of side){
   if(!Number.isSafeInteger(a.value)||a.value<=0)throw Error('invalid quote');
   (a.type==='player'&&positional.has(a.pos)?players:liquid).push(a.value);
  }
  return {players:players.sort((a,b)=>b-a),liquid:liquid.reduce((a,b)=>a+b,0)};
 }
 const a=partition(A),b=partition(B),D=a.liquid-b.liquid,ps=[];
 const N=Math.max(a.players.length,b.players.length);let prefix=0;
 const ap=[],bp=[];let ap0=0,bp0=0;
 for(let k=0;k<N;k++){ap0+=a.players[k]||0;bp0+=b.players[k]||0;ap.push(ap0);bp.push(bp0);prefix=ap0-bp0;ps.push(prefix);}
 if(!ps.length){ps.push(0);ap.push(0);bp.push(0);}
 const lo0=Math.min(...ps),hi0=Math.max(...ps);
 const max=D+floor*prefix+(1-floor)*hi0,min=D+floor*prefix+(1-floor)*lo0;
 const eps=1e-9;
 const result=min>eps?'A':max< -eps?'B':min>=-eps&&max<=eps?'tie':
  min>=-eps?'A_never_behind':max<=eps?'B_never_behind':'weight_sensitive';
 const vertices=ap.map((x,k)=>{
  const A0=a.liquid+floor*ap0+(1-floor)*x;
  const B0=b.liquid+floor*bp0+(1-floor)*bp[k];
  return A0/B0;
 });
 const ratioMin=Math.min(...vertices),ratioMax=Math.max(...vertices);
 const gap=r=>r<1?1-r:1-(1/r);
 const percentageGapMin=100*(ratioMin<=1&&ratioMax>=1?0:Math.min(gap(ratioMin),gap(ratioMax)));
 const percentageGapMax=100*Math.max(gap(ratioMin),gap(ratioMax));
 const edges=[['strong_B',0,.8,false,true],['slight_B',.8,.93,false,true],
  ['fair',.93,1/.93,false,false],['slight_A',1/.93,1/.8,true,false],['strong_A',1/.8,Infinity,true,true]];
 const possibleVerdicts=edges.filter(([,l,h,cl,ch])=>{
  const x=Math.max(l,ratioMin),y=Math.min(h,ratioMax);
  return x<y||(x===y&&((x>l||cl)&&(y<h||ch)));
 }).map(x=>x[0]);
 return {min,max,result,ratioMin,ratioMax,percentageGapMin,percentageGapMax,possibleVerdicts,guarantee:'ordered nonincreasing player weights, top always 1; liquid assets counted at face value',floor,
  extremal_prefix_lengths:[ps.indexOf(lo0)+1,ps.indexOf(hi0)+1],raw_gap:D+prefix};
}
module.exports={bounds};
