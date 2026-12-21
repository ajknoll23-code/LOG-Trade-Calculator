'use strict';
// Market evidence is not inferred from a suggestion. Exact balancing assets only in shadow calculators.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {calc}=require('./boundary_preview.cjs'),{assetTotals}=require('./challengers.cjs');
const [root,book,out]=process.argv.slice(2);
const quotes=JSON.parse(fs.readFileSync(book)).verified_player_quotes.map(q=>({...q,value:q.fv,type:'player',name:q.key}));
const by=new Map(quotes.map(x=>[x.key,x])), engine=calc(root);
const modes=['live','raw','rank90','slot300','norm3','pairedRank25','blendResidual25'];
const gap=(A,B,m)=>m==='live'?engine(A,B).adjusted:assetTotals(A,B,m).reduce((a,b)=>a-b);
function floor(A,B,mode,asset){
 if(gap(A,B,mode)<=0)return 0;
 if(mode==='live')return null; // live is not monotone; only enumerate its actual listed options.
 let low=0, high=1;
 const see=v=>gap(A,[...B,{...asset,value:v}],mode)<=1e-8;
 while(!see(high)&&high<50000)high*=2;
 if(!see(high))return null;
 while(high-low>1){
  const mid=Math.floor((high+low)/2);if(see(mid))high=mid;else low=mid;
 }
 assert(see(high)&&!see(high-1));
 return high;
}
function caseScore(A,B){
 const ids=new Set([...A,...B].map(x=>x.id));
 assert.equal(ids.size,A.length+B.length);
 const available=quotes.filter(x=>!ids.has(x.id)&&x.pos!=='K').sort((a,b)=>a.value-b.value||a.key.localeCompare(b.key));
 const r={};
 for(const m of modes){
  const current=gap(A,B,m);
  const evals=available.map(x=>({x,margin:gap(A,[...B,x],m)}));
  const match=current>0?evals.find(z=>z.margin<=0.00000001):null;
  let madeOwnSideWorse=evals.filter(z=>z.margin>current+1e-7).length;
  let threshold=floor(A,B,m,{...available[0],name:'Generic player',id:'scenario'});
  if(m!=='live'){
    assert.equal(madeOwnSideWorse,0);
    if(threshold!==null&&threshold>0)aAssert(evals,threshold);
  }
  r[m]={original_gap:current,theoretical_minimum_extra_player_fv:threshold,
    least_quoted_extra_player_to_tie_or_pass:match?{name:match.x.key,value:match.x.value,resulting_margin:match.margin}:null,
    options_making_b_worse:madeOwnSideWorse};
 }
 return r;
}
function aAssert(evals,threshold){for(const v of evals)assert.equal(v.margin<=1e-8,v.x.value>=threshold);}
const j=by.get('ashton jeanty'), names=['coby bryant','jalen pitre','malachi fields'];
const a=caseScore([j],[by.get('bryce young')]);
const b=caseScore([j],names.map(k=>k==='malachi fields'?{...by.get(k),value:1510}:by.get(k)));
fs.writeFileSync(out,JSON.stringify({purpose:'illustrate balancing assets in a frozen universe of quoted players; no recommendation to trade, spend or change price',
 notes:'Uses exact tie-or-pass, not the app fair percentage band; ignores actual ownership and roster occupancy. Different position weights are already in FV; all supported player position scores in these models use the same asset-value logic.',
 jeanty_for_bryce:a,jeanty_for_bryant_pitre_fields_at_1510:b},null,2)+'\n');
