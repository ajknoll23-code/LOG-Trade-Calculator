function evaluate(oc,ss,times){
const hist={},map={};
for(const [w,z] of Object.entries(oc.weeks)){
hist[w]={};for(const x of z.players){
hist[w][x.sleeper_id]=x;for(const k of x.model_keys)(map[k]??=new Set()).add(x.sleeper_id);
}}
const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
const rk=(a,key)=>Object.fromEntries(a.map(x=>[x.id,mean([a.filter(y=>y[key]<x[key]).length,a.filter(y=>y[key]<=x[key]).length-1])/(a.length-1)]));
const score=(a,b)=>a===b?.5:a>b?1:0;const pairs=[],cells=[];
for(const [ww,s] of Object.entries(ss)){
const w=+ww, at=Date.parse(s.at);
if(at>=Math.min(...times[w]))throw Error("late snapshot");
const prior=Object.keys(times).map(Number).filter(j=>j<w&&Math.max(...times[j])+21600000<at).sort((a,b)=>a-b), four=prior.slice(-4);
for(const pos of ["WR","TE"]){
let rows=[],seen=new Set();
for(const [key,x] of Object.entries(s.input)){
const ids=map[key];if(x.pos!==pos||ids?.size!==1)continue;
const id=[...ids][0];if(seen.has(id))throw Error("duplicate");seen.add(id);
const old=prior.map(j=>hist[j]?.[id]).filter(r=>r?.raw_stats_used?.gp>0);
const recent=four.map(j=>hist[j]?.[id]).filter(r=>r?.raw_stats_used?.gp>0);
if(old.length<3||recent.length<2)continue;
function usage(z){return .5*(z.raw_stats_used.rec??0)+.1*(z.raw_stats_used.rec_yd??0);}
const recentN=recent.length;
const stable=(recent.reduce((a,r)=>a+usage(r),0)+2*mean(old.map(usage)))/(recentN+2);
rows.push({id,fv:x.value,past:mean(old.map(r=>r.fantasy_points)),stable,target:hist[w]?.[id]?.raw_stats_used?.gp>0?hist[w][id].fantasy_points:null});
}
if(rows.length<5)continue;
const fv=rk(rows,"fv"),stable=rk(rows,"stable");
const observed=rows.filter(x=>x.target!==null);
cells.push({w,pos,prior:four,at:s.at,f:s.f,forecast:rows.length,observed:observed.length});
for(let i=0;i<observed.length;i++)for(let j=i+1;j<observed.length;j++){
let a=observed[i],b=observed[j];if(a.target===b.target)continue;if(a.target<b.target)[a,b]=[b,a];
pairs.push([w,pos,a.id,b.id,score(a.fv,b.fv),score(a.past,b.past),score(.7*fv[a.id]+.3*stable[a.id],.7*fv[b.id]+.3*stable[b.id]),score(a.stable,b.stable)]);
}
}}
let rng=2345914;const rand=()=>{rng=(Math.imul(1664525,rng)+1013904223)>>>0;return rng/4294967296};
function summary(rows,boot=true){if(!rows.length)return null;
const ids=[...new Set(rows.flatMap(x=>x.slice(2,4)))], bs=[];
if(boot)for(let b=0;b<1500;b++){
const ct={};for(const unused of ids){const v=ids[Math.floor(rand()*ids.length)];ct[v]=(ct[v]||0)+1;}
let total=0,df=0,dp=0;for(const r of rows){const weight=(ct[r[2]]||0)*(ct[r[3]]||0);total+=weight;df+=weight*(r[6]-r[4]);dp+=weight*(r[6]-r[5]);}if(total)bs.push([df/total,dp/total]);
}
const interval=i=>{const v=bs.map(x=>x[i]).sort((a,b)=>a-b);return v.length?[v[Math.floor(.025*v.length)],v[Math.floor(.975*v.length)]]:null;};
return {players:ids.length,pairs:rows.length,fs:mean(rows.map(x=>x[4])),ppg:mean(rows.map(x=>x[5])),blend:mean(rows.map(x=>x[6])),usage:mean(rows.map(x=>x[7])),ciFV:interval(0),ciPPG:interval(1)};
}
return {dev:summary(pairs.filter(x=>x[0]<=10)),hold:summary(pairs.filter(x=>x[0]>=11)),splits:Object.fromEntries(["WR","TE"].map(p=>[p,summary(pairs.filter(x=>x[0]>=11&&x[1]===p))])),weeks:Object.fromEntries([11,12,13,14].map(w=>[w,summary(pairs.filter(x=>x[0]===w),false)])),cells};
}
module.exports = {evaluate};
