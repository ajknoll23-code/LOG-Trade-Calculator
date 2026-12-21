'use strict';
// Exhaust every unique quoted three-player package near a single frozen player.
const fs=require('node:fs'),a=require('node:assert/strict');
const {calc}=require('./boundary_preview.cjs'),{assetTotals}=require('./challengers.cjs');
const [root,book,out]=process.argv.slice(2),calcLive=calc(root);
const quotes=JSON.parse(fs.readFileSync(book)).verified_player_quotes.map(x=>({...x,name:x.key,value:x.fv,type:'player'}));
const target=quotes.find(x=>x.id==='12527'),tail=quotes.find(x=>x.key==='austin ekeler');
a(target.value===7035&&tail.value===455);
const A=[target], eligible=quotes.filter(x=>x.id!==target.id&&x.pos!=='K'&&x.value<target.value).sort((a,b)=>a.value-b.value);
const delta=Math.floor(.035*target.value), min=target.value-delta,max=target.value+delta;
const result={scope:'exhaustive synthetic exact-ID one-vs-three Jeanty stress—not accepted trades or actual offer distribution',
 target:[target.name,target.value],asset_pool:eligible.length,raw_package_range:[min,max],n:0,
 live_positive_bonus:0,live_bonus_greater_than_target_quote:0,live_favors_target:0,
 live_target_strong_by_production_label:0,up_one_wrong_way:0,add_455_removes_bonus:0,add_455_makes_package_worse:0,
 max_positive_step:0, max_bonus:0,with_no_legacy_bonus:0, rank90_target_favored:0, cubic_target_favored:0,
 extra_piece_offered_cases:0,threshold_witness:null,preference_note:'test labels and adjustments do not determine dynasty value'};
for(let i=0;i<eligible.length-2;i++)for(let j=i+1;j<eligible.length-1;j++){
 const core=eligible[i].value+eligible[j].value;
 if(core+eligible[j+1].value>max)break;
 for(let k=j+1;k<eligible.length;k++){
  const sum=core+eligible[k].value;
  if(sum<min)continue;
  if(sum>max)break;
  const x=eligible[i],B=[x,eligible[j],eligible[k]], old=calcLive(A,B), newer=calcLive(A,[{...x,value:x.value+1},B[1],B[2]]);
  result.n++;
  result.live_positive_bonus+=+(old.premium>1e-7);
  result.live_bonus_greater_than_target_quote+=+(old.premium>target.value);
  result.live_favors_target+=+(old.adjusted>1e-7);
  result.live_target_strong_by_production_label+=+(old.label==='strong_a');
  result.with_no_legacy_bonus+=+(old.premium<1e-7);
  result.up_one_wrong_way+=+(newer.adjusted>old.adjusted+1e-7);
  result.max_bonus=Math.max(result.max_bonus,old.premium);
  if(newer.adjusted-old.adjusted>result.max_positive_step){
   result.max_positive_step=newer.adjusted-old.adjusted;
   result.threshold_witness={B:B.map(a=>[a.name,a.value]),raised:[x.name,x.value+1],old,newer};
  }
  if(!B.some(x=>x.id===tail.id)){
   const e=calcLive(A,[...B,tail]);result.extra_piece_offered_cases++;
   result.add_455_removes_bonus+=+(old.premium>1e-7&&e.premium<1e-7);
   result.add_455_makes_package_worse+=+(e.adjusted>old.adjusted+1e-7);
  }
  const mild=assetTotals(A,B,'rank90'),strong=assetTotals(A,B,'norm3');
  result.rank90_target_favored+=+(mild[0]>mild[1]);
  result.cubic_target_favored+=+(strong[0]>strong[1]);
 }
}
a(result.n>100000);a.equal(result.n,result.live_positive_bonus+result.with_no_legacy_bonus);
fs.writeFileSync(out,JSON.stringify(result,null,2)+'\n');
