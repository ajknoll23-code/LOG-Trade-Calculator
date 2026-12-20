'use strict';
// Diagnostic math on current FV inputs only, never deploy or alter quote code.
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
const {replay}=require('../../scripts/validation/trade_release_gate/check_quote_release.cjs');
const root=path.resolve(__dirname,'../..');
const day='2026-12-20';
const [results,output]=process.argv.slice(2);
assert.ok(results&&output);
const curve=Object.entries(JSON.parse(fs.readFileSync(results,'utf8')).positions.WR.age_knots)
  .map(([a,v])=>[Number(a),v]).sort(([a],[b])=>a-b);
function at(age){
  if(age<=curve[0][0])return curve[0][1];
  for(let i=1;i<curve.length;i++){
    const [hi,yy]=curve[i],[lo,y]=curve[i-1];
    if(age<=hi)return y+(yy-y)*(age-lo)/(hi-lo);
  }
  return curve.at(-1)[1];
}
for(let year=29.001;year<=45;year+=.001)assert.ok(at(year)<=at(year-.001)+1e-12);
const scale=at(27);
const board=replay(root,day)['league-first'];
const cache=require('../../data/players_cache.json').players;
const counts=new Map();
for(const p of board)if(p.id)counts.set(p.id,(counts.get(p.id)||0)+1);
const norm=s=>String(s??'').toLowerCase().replace(/\s+(jr|sr|ii|iii|iv)\.?$/,'').replace(/[^a-z0-9]+/g,'');
let anchors=0,unresolved=0;
const checked=[];
for(const p of board){
  if(p.pos!=='WR')continue;
  if(p.anchor!==null){anchors++;continue;}
  const r=cache[p.id], label=r?.full_name || [r?.first_name,r?.last_name].filter(Boolean).join(' ');
  if(counts.get(p.id)!==1 || norm(label)!==norm(p.key) || !r?.fantasy_positions?.includes('WR') ||
     typeof r.birth_date!=='string' || !/^\d{4}-\d{2}-\d{2}$/.test(r.birth_date) ||
     (p.birthDate && p.birthDate!==r.birth_date)){
    unresolved++;continue;
  }
  const age=(new Date(day+'T00:00:00Z')-new Date(r.birth_date+'T00:00:00Z'))/(86400000*365.2425);
  assert.ok(Number.isFinite(age)&&age>=18&&age<=48 && p.ageMultiplier>0 && p.fv>0);
  const f=at(age)/scale/p.ageMultiplier;
  const fv=Math.round(f*p.fv);
  assert.ok(fv>0);
  checked.push({name:p.key,old:p.fv,shadow:fv,relativeDelta:(fv-p.fv)/p.fv,age:Math.round(age*100)/100});
}
checked.sort((a,b)=>Math.abs(b.relativeDelta)-Math.abs(a.relativeDelta)||a.name.localeCompare(b.name));
fs.writeFileSync(output,JSON.stringify({research_only:true,promoted:false,as_of:day,checked:checked.length,
  retained_manual_anchors:anchors,unresolved,quote_changes_over_10pct:checked.filter(p=>Math.abs(p.relativeDelta)>.10).length,
  quote_changes_over_20pct:checked.filter(p=>Math.abs(p.relativeDelta)>.20).length,
  largest:checked.slice(0,4)},null,2)+'\n');
