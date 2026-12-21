'use strict';
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const {bounds}=require('./dominance.cjs');
const [root,out]=process.argv.slice(2);
const cases=[
 ['V6 1v3 proof-domain','package-adjustment-v6','package_vote_challenges_v6_prospective_v1.json','prospective_exact_1800_frozen_v1.json'],
 ['NextGen mixed shapes','package-adjustment-nextgen-v2','package_vote_challenges_prospective_v1.json','prospective_exact_900_frozen_v1.json'],
 ['V3 broader confirmation','package-adjustment-v3-ktc-style','phase3_confirmation_catalog.json','phase3_exact_600_frozen.json'],
 ['V4 broader confirmation','package-adjustment-v4-elite-fragmentation','phase3b_confirmation_catalog.json','phase3_exact_600_frozen.json'],
];
const read=(sub,file)=>JSON.parse(fs.readFileSync(path.join(root,'research',sub,file)));
const asset=r=>({type:r.kind==='pick'?'pick':'player',value:r.fv,pos:r.pos});
const result={};
for(const [label,sub,cat,ballots] of cases){
 const catalog=new Map(read(sub,cat).challenges.map(q=>[q.id,q])), votes=read(sub,ballots).ballots;
 const v={raw_ballots:votes.length,effective_ballots:0,by_floor:{}};
 for(const row of votes){
  const c=catalog.get(row.challenge_id);a(c);
  const A=(c.side_a?.assets??c.side_a??c.package).map(asset), B=(c.side_b?.assets??c.side_b??[c.target]).map(asset);
  const y=c.side_a?row.human_choice==='A':row.package_preferred;
  const w=row.frozen_ballot_weight;
  a(typeof y==='boolean');v.effective_ballots+=w;
  for(const floor of [0,.8,1]){
   const r=bounds(A,B,floor);
   const ts=v.by_floor[floor]??={certified_weight:0,non_strict_or_sensitive_weight:0,matches:0,y_choice_sum:0,id_coverage:new Set()};
   if(r.result==='A'||r.result==='B'){
    ts.certified_weight+=w;
    ts.matches+=w*Number(y===(r.result==='A'));ts.id_coverage.add(row.challenge_id);
   }else ts.non_strict_or_sensitive_weight+=w;
  }
 }
 for(const h of Object.values(v.by_floor)){
  h.distinct_certified_challenges=h.id_coverage.size;delete h.id_coverage;delete h.y_choice_sum;
  h.descriptive_agreement=h.certified_weight?h.matches/h.certified_weight:null;
 }
 result[label]=v;
}
fs.writeFileSync(out,JSON.stringify({purpose:'compare a mechanical direction check with previously spent ballots; votes can contradict raw rankings; no price assertions, no new validation',datasets:result},null,2)+'\n');
