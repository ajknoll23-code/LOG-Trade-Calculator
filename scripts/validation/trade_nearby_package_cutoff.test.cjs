'use strict';
const t=require('node:test'),a=require('node:assert/strict');
const {nearestCutoff,supports,outsideLegacyScope,verdictComparison}=require('../../assets/log_trade_package_cutoff_preview.js');
const p=(value,name='WR',pos='WR')=>({type:'player',pos,name,value});
const A=[p(7035,'Jeanty','RB')],B=[p(2294,'Bryant','DB'),p(3202,'Pitre','DB'),p(1510,'Fields')];
t('reports adjacent integer witness 31 points from current value without mutating the basket',async()=>{
 const baseline=JSON.stringify([A,B]);
 let n=0;
 const result=await nearestCutoff(A,B,(_a,b)=>{n++;return b[2].value>=1479&&b[2].value<1594?7395.45359430214:0;});
 a.equal(result.status,'witness');
 a.deepEqual(result.nearest,{name:'Fields',before:1478,after:1479,distance:31,change:7395.45359430214});
 a.equal(n,804);
 a.equal(JSON.stringify([A,B]),baseline);
});
t('sub-material moves do not show a claim',async()=>{
 const r=await nearestCutoff(A,B,(_a,b)=>b[2].value*.97);
 a.equal(r.status,'no_single_axis_witness');
});
t('does not run on mixed assets, unsupported positions or equal sized packages',async()=>{
 for(const args of [[A,[B[0],{type:'pick',pos:'',value:900}]],[[A[0],A[0]],B],[A,[B[0],p(600,'K','K')]]]){
  a.equal(supports(...args),false);
  a.equal((await nearestCutoff(...args,()=>{throw Error('unexpected evaluation')})).status,'unsupported');
 }
});
t('a changed offer cancels cleanly between player axes',async()=>{
 let n=0,frames=0;
 const r=await nearestCutoff(A,B,()=>{n++;return 0;},async()=>{frames++;},()=>frames===1);
 a.equal(r.status,'cancelled');a.equal(n,201);a.equal(frames,2);
});

t('legacy-domain annotation does not relabel V6 or the V4 catalog window',()=>{
 const v=(ratio,m='V4')=>({size3Source:m,targetFv:7035,meaningfulPackageFv:ratio*7035});
 a.equal(outsideLegacyScope(v(7006/7035)),7006/7035);
 for(const r of [1.715,1.75,1.86,2.15,2.185])a.equal(outsideLegacyScope(v(r)),null);
 a.equal(outsideLegacyScope(v(1.2,'V6')),null);
 a.equal(outsideLegacyScope(null),null);
 a.equal(outsideLegacyScope(v(2.2)),2.2);
});

t('comparison preserves both results for a changed band or side and never relabels agreement',()=>{
 a.deepEqual(verdictComparison('fair','strong_a'),{headline:'Depends on package adjustment',text:'Raw FV: Fair trade · Package estimate: Strongly favors A'});
 a.equal(verdictComparison('strong_b','slight_a').text,'Raw FV: Strongly favors B · Package estimate: Slightly favors A');
 a.equal(verdictComparison('strong_b','strong_b'),null);
 a.equal(verdictComparison('unavailable','strong_b'),null);
 a.equal(verdictComparison('__proto__','strong_b'),null);
});
