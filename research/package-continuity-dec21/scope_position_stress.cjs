'use strict';
const {calc}=require('./boundary_preview.cjs'),{assetTotals}=require('./challengers.cjs');
const fs=require('node:fs'),a=require('node:assert/strict');
const [root,file,out]=process.argv.slice(2);
const base=calc(root),rows=JSON.parse(fs.readFileSync(file)).verified_player_quotes.map(q=>({...q,value:q.fv,type:'player',name:q.key}));
const o=new Set(['QB','RB','WR','TE']),d=new Set(['DL','LB','DB']);
const offense=rows.filter(x=>o.has(x.pos)),defense=rows.filter(x=>d.has(x.pos));
const pick=[3,4,5].flatMap(round=>['early','mid','late'].map(slot=>({id:'pick-'+round+slot,type:'pick',pos:'',name:'2027 '+slot+' R'+round,value:base.pick(round,slot,2027)})));
let seed=7860651;const rand=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
const draw=l=>l[Math.floor(rand()*l.length)];
const controls=Object.freeze(['raw','rank90','slot300','norm3','pairedRank25','blendResidual25']);
const data={};
const reduced=(l,e)=>l.map(x=>({...x,pos:x.type==='pick'?x.pos:e}));
for(const [xname,X] of [['offense',offense],['idp',defense]])for(const m of [2,3])for(const pn of ['offense','idp','mixed','with_pick']){
 const Y=pn==='offense'?offense:pn==='idp'?defense:null;
 const condition=xname+'/'+m+'/'+pn, set=new Set();
 const tally=Object.fromEntries(['live',...controls].map(k=>[k,{single_wins:0,package_wins:0,raw_underdog_to_single:0,sum_normalized_gap:0}]));
 let reached=0;
 for(let i=0;reached<1200&&i<350000;i++){
  const A=[draw(X)], B=Array.from({length:m},(_,j)=>draw(Y??(j%2===0?offense:defense)));
  if(pn==='with_pick')B[m-1]=draw(pick);
  const key=[A[0].id,B.map(x=>x.id).sort().join(',')].join('/');
  if(new Set([...A,...B].map(x=>x.id)).size!==1+B.length||set.has(key)||B.some(b=>b.value>=A[0].value))continue;
  const [r0,r1]=assetTotals(A,B,'raw'),ratio=r1/r0;
  if(ratio<.92||ratio>1.08)continue;
  set.add(key);reached++;
  const x=base(A,B), vv=Object.fromEntries([['live',x.adjusted],...controls.map(k=>{
   const [u,v]=assetTotals(A,B,k);return [k,u-v];
  })]);
  for(const [k,difference] of Object.entries(vv)){
   const rr=tally[k];
   rr.single_wins+=+(difference>1e-8);
   rr.package_wins+=+(difference< -1e-8);
   rr.raw_underdog_to_single+=+(r0<r1&&difference>1e-8);
   rr.sum_normalized_gap+=difference/r0;
   if(k!=='live'){
    const [z,w]=assetTotals(reduced(A,'QB'),reduced(B,'LB'),k);
    a(Math.abs((z-w)-difference)<1e-7,'advertised positional independence at fixed FV');
   }
  }
 }
 const sum=Object.fromEntries(Object.entries(tally).map(([k,v])=>{
  const {sum_normalized_gap,...res}=v;
  return [k,{...res,mean_signed_gap_pct:100*sum_normalized_gap/reached}];
 }));
 assertCoverage(reached,condition);
 data[condition]={reached,stats:sum};
}
function assertCoverage(n,k){a(n>=300,'insufficient finite candidate trade coverage '+k+' '+n);}
const o0={purpose:'low raw margin, unique synthetic offers. Within-section topology is controlled; asset distribution differs naturally. No approval or frequency estimate.',seed:7860651,cut:{package_raw_ratio:[.92,1.08],every_piece_below_target:true},results:data};
fs.writeFileSync(out,JSON.stringify(o0,null,2)+'\n');
