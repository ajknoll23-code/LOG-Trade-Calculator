'use strict';
const t=require('node:test');
const a=require('node:assert/strict');
const {assetTotals,modes}=require('./challengers.cjs');
const p=(value,pos='WR')=>({type:'player',pos,value});
const pick=value=>({type:'pick',pos:'PICK',value});
const d=x=>x[0]-x[1];
for(const mode of modes){
 t(mode+' leaves singleton, draft pick and exceptional asset unchanged',()=>{
  a.deepEqual(assetTotals([p(7035)],[p(6900)],mode),[7035,6900]);
  a.deepEqual(assetTotals([pick(7035)],[p(6900,'K')],mode),[7035,6900]);
 });
 t(mode+' no one-FV margin cliff through equality, filler, sorting, or cutoff',()=>{
  for(const n of [1,2,3,4,6,8]){
   const A=Array.from({length:n},(_,i)=>p(2000-175*i,i%2?'DB':'WR'));
   const rest=[p(1483,'DL'),p(1300),p(999),pick(585)];
   let prev=null;
   for(let q=0;q<=2060;q++){
    const B=[...rest,p(q,'LB')], forward=assetTotals(A,B,mode), reverse=assetTotals(B,A,mode);
    a(Math.abs(d(forward)+d(reverse))<1e-8);
    if(prev!==null){const dd=d(prev)-d(forward);a(dd>=-1e-8&&dd<=1.00000001);}
    prev=forward;
   }
   const x=assetTotals(A,rest,mode), withBlank=assetTotals(A,[...rest,p(0)],mode);
   a.deepEqual(x,withBlank);
   a(d(assetTotals(A,[...rest,p(1)],mode))<=d(x)+1e-8);
   a(Math.abs(d(assetTotals(A,[...rest,pick(1275)],mode))-d(x)+1275)<1e-8);
  }
 });
}
