'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const crypto = require('node:crypto');
const vm = require('node:vm');

// This is development replay only. Extract model definitions only from the
// verified production Git blob below; never execute arbitrary source.
function pinned(path, expected){
 const bytes=fs.readFileSync(path);
 const actual=crypto.createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex');
 assert.equal(actual,expected,'Input differs from the pinned Git blob: '+path);
 return bytes.toString('utf8');
}
const html=pinned(process.argv[2]||'index.html','d593085b7d59712d4bd916617a04374344362a3b');
const snapshot=JSON.parse(pinned(process.argv[3]||'data/league_rosters.json','de5b0416b1f5a2f444813cc0427259c6d9c51e5b'));
function segment(a,b){
 const i=html.indexOf(a),j=html.indexOf(b,i+a.length);
 assert.ok(i>=0&&j>i,'Missing reviewed valuation source landmark: '+a);
 return html.slice(i,j);
}
const block=[
 segment('const POSITION_WEIGHT =','/* QF2_AGE_DISPLAY_ONLY'),
 segment('const PLAYER_DB =','const ROSTER_SYNC_URL ='),
 segment('function normalizeName(s)','function titleCase'),
].join('\n');
const engine=vm.runInNewContext(block+'\n({PLAYER_DB,normalizeName,playerValue,ageMultiplier,fractionalAgeFromBirthDate,productionMultiplier,PROD_MULT,CAL26_FV_OWNER_ANCHORS,QA21_OWNER_APPROVED_QB_ROSTER_FV,POSITION_WEIGHT});',{}, {timeout:1000});
function replay(valuation, snapshot, asOf) {
 const {PLAYER_DB,normalizeName,playerValue,ageMultiplier,fractionalAgeFromBirthDate,productionMultiplier,PROD_MULT,CAL26_FV_OWNER_ANCHORS,QA21_OWNER_APPROVED_QB_ROSTER_FV,POSITION_WEIGHT}=valuation;
 const reviewed=new Set(['QB','WR','TE','DL','LB','DB']);
 const assets=snapshot.rosters.flatMap(g=>['starters','bench','taxi','reserve_ir'].flatMap(k=>g[k]??[]));
 const names=new Map();for(const p of assets){const k=normalizeName(p.name);names.set(k,(names.get(k)??0)+1);}
 function factor(b,role,raw,x){
  const lo=Math.floor(x), w=x-lo;
  const y0=ageMultiplier(b.pos,lo,b.role,role,raw),y1=ageMultiplier(b.pos,lo+1,b.role,role,raw);
  return y0+w*(y1-y0);
 }
 const rows=[];
 for(const p of assets){
  const key=normalizeName(p.name), b=PLAYER_DB[key];
  if(!b||!reviewed.has(b.pos)||!Number.isInteger(p.age)||names.get(key)!==1||!/^\d{4}-\d{2}-\d{2}$/.test(p.birth_date??''))continue;
  const parsed=new Date(p.birth_date+'T00:00:00Z');if(!Number.isFinite(parsed.getTime())||parsed.toISOString().slice(0,10)!==p.birth_date)continue;
  const age=fractionalAgeFromBirthDate(p.birth_date,-1,asOf);
  if(Math.floor(age)!==p.age)continue;
  const saved=b.age;let current;
  try{b.age=p.age;current=playerValue(b.pos,p.age,b.role,key);}finally{b.age=saved;}
  const locked=Object.prototype.hasOwnProperty.call(CAL26_FV_OWNER_ANCHORS,key)||b.pos==='QB'&&Object.prototype.hasOwnProperty.call(QA21_OWNER_APPROVED_QB_ROSTER_FV,key);
  const prod=productionMultiplier(key,b.role),raw=PROD_MULT[key]??null;
  function pv(x){return locked?current:Math.round(100*POSITION_WEIGHT[b.pos]*factor(b,prod,raw,x)*prod*55);}
  if(pv(p.age)!==current)throw Error('Live price parity failed: '+p.name);
  const midpoint=pv(age-.5),birthday=pv(age);
  rows.push({name:p.name,pos:b.pos,age,locked,current,midpoint,birthday,midpoint_delta:midpoint-current,birthday_delta:birthday-current});
 }
 function stats(field){const d=rows.map(p=>p[field]-p.current);return {count:d.filter(x=>x!==0).length,up:d.filter(x=>x>0).length,down:d.filter(x=>x<0).length,at_least_250:d.filter(x=>Math.abs(x)>=250).length,max_absolute:Math.max(...d.map(Math.abs))};}
 return {asOf,scope:'Exact-name roster match; QB/WR/TE/DL/LB/DB only; no manual/unknown DOB',matched:rows.length,midpoint:stats('midpoint'),birthday:stats('birthday'),
 examples:rows.filter(p=>['Zack Baun','Myles Garrett','Carson Schwesinger','Dak Prescott','Nico Collins','Fred Warner','Malik Nabers','Dre Greenlaw'].includes(p.name)),rows};
}
const result=replay(engine,snapshot,'2026-12-17');
assert.equal(result.matched,331);
assert.deepEqual(result.midpoint,{count:156,up:88,down:68,at_least_250:2,max_absolute:490});
assert.deepEqual(result.birthday,{count:152,up:90,down:62,at_least_250:19,max_absolute:1017});
assert.ok(result.rows.filter(p=>p.locked).every(p=>p.current===p.midpoint&&p.current===p.birthday));
const baun=result.rows.find(p=>p.name==='Zack Baun');
assert.deepEqual([baun.current,baun.midpoint,baun.birthday],[4810,4320,3793]);
process.stdout.write(JSON.stringify(result,null,2)+'\n');
