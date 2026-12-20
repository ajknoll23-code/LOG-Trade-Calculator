// Cross-sectional stress, not a validated pricing change or a market-price model.
'use strict';
const path=require('path'),fs=require('fs');
const root=path.resolve(process.argv[2]), at=process.argv[3], market=path.resolve(process.argv[4]);
const {replay,rank}=require(path.join(root,'scripts/validation/trade_release_gate/check_quote_release.cjs'));
const get=file=>JSON.parse(fs.readFileSync(path.join(market,file),'utf8'));
const log=replay(root,at.slice(0,10),at)['league-first'];
const fc=get('fc.json').map(x=>({id:x.player.sleeperId,pos:x.player.position,fv:x.value}));
const rawSC=get('sc.json'), sc=rawSC.players.map(x=>({id:x.sleeper_id,pos:x.position,fv:x.value}));
function unique(a){
 const counts=new Map();for(const x of a)counts.set(x.id,(counts.get(x.id)||0)+1);
 return new Map(a.filter(x=>x.id&&counts.get(x.id)===1&&Number.isFinite(x.fv)&&x.fv>=0).map(x=>[x.id,x]));
}
const L=unique(log),F=unique(fc),S=unique(sc);
const ids=[...L.keys()].filter(i=>['QB','RB','WR','TE'].includes(L.get(i).pos)&&L.get(i).pos===F.get(i)?.pos&&L.get(i).pos===S.get(i)?.pos);
function quantile(v,q){
 const t=Math.min(v.length-1,Math.max(0,q*(v.length-1))),lo=Math.floor(t),hi=Math.ceil(t);
 return v[lo]+(t-lo)*(v[hi]-v[lo]);
}
const guard=process.argv.includes('--preserve-anchors-and-flagged-only');const rows=[]; const summary={};
for(const p of ['QB','RB','WR','TE']){
 const candidates=ids.filter(i=>L.get(i).pos===p);
 const [a,b,c]=[L,F,S].map(m=>rank(candidates.map(i=>m.get(i))));
 // Midrank pivots preserve ties, unlike interpolation across sorted duplicate slots.
 const byPct=new Map(candidates.map(i=>[a.get(i),L.get(i).fv]));
 const grid=[...byPct].sort((a,b)=>a[0]-b[0]);
 function inverse(q){
   if(q<=grid[0][0])return grid[0][1];if(q>=grid.at(-1)[0])return grid.at(-1)[1];
   const j=grid.findIndex(g=>g[0]>=q), hi=grid[j],lo=grid[j-1];
   return lo[1]+(q-lo[0])*(hi[1]-lo[1])/(hi[0]-lo[0]);
 }
 for(const i of candidates){
  const old=L.get(i).fv, q=a.get(i), fb=b.get(i),sc=c.get(i),cons=(fb+sc)/2,abs=Math.abs(fb-sc);
  const flag=Math.abs(q-fb)>=25&&Math.abs(q-sc)>=25&&Math.sign(q-fb)===Math.sign(q-sc);
  const anchor=L.get(i).anchor!=null;
  const eligible=abs<=15&&(!guard||(flag&&!anchor));
  const shift=eligible?Math.min(5,Math.max(-5,.25*(cons-q))):0;
  const next=shift===0?old:Math.round(inverse(q+shift));
  rows.push({id:i,name:L.get(i).key,pos:p,old,next,eligible,shift,delta:next-old,flag,sourceSpread:abs,
      anchor,pct:100*(next-old)/old});
 }
}
for(const p of ['all','QB','RB','WR','TE']){
 const r=rows.filter(x=>p==='all'||x.pos===p), abs=r.map(x=>Math.abs(x.delta)).sort((a,b)=>a-b);
 summary[p]={matched:r.length,eligible:r.filter(x=>x.eligible).length,changed:r.filter(x=>x.delta!==0).length,
  anchorsChanged:r.filter(x=>x.anchor&&x.delta!==0).length, gapFlags:r.filter(x=>x.flag).length,gapFlagsChanged:r.filter(x=>x.flag&&x.delta!==0).length,nonGapChanged:r.filter(x=>!x.flag&&x.delta!==0).length,
  absoluteMedian:quantile(abs,.5),absolute95:quantile(abs,.95),absoluteMax:abs.at(-1),
  review:r.filter(x=>Math.abs(x.delta)>=250&&Math.abs(x.pct)>=15).length,
  atLeast250:r.filter(x=>Math.abs(x.delta)>=250).length,
  atLeast10pct:r.filter(x=>Math.abs(x.pct)>=10).length};
}
const privateRows=process.env.PRIVATE_DETAIL==='1'?rows:null;
console.log(JSON.stringify({kind:'current cross-sectional stress, no repricing',guard,at,statChasersUpdatedAt:rawSC.updated_at,
  summary,...(privateRows?{rows:privateRows}:{}),topMoves:rows.slice().sort((a,b)=>Math.abs(b.delta)-Math.abs(a.delta)).slice(0,10).map(({name,pos,old,next,delta,shift,flag})=>({name,pos,old,next,delta,shift,flag}))},null,2));
