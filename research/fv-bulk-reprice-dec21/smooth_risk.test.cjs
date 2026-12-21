'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const path=require('node:path');
const {app,smoothPremium,ramp}=require('./smooth_package_shadow.cjs');
const c=app(path.resolve(__dirname,'../..'));
const p=(t,x)=>smoothPremium(c.cfg,c.size2,t,x);
const row=(value,id)=>({value,id,key:id,type:'player',pos:'WR',name:id});
const actual=(t,x)=>c.engine([row(t,'target')],x.map((v,i)=>row(v,'p'+i))).p.packageAdjustment?.adjustment??0;
const confirm=(f,pt,tol=1e-3)=>{
 const a=f(pt-1e-7),b=f(pt+1e-7);
 assert(Math.abs(a-b)<tol,{a,b,pt});
};
test('outer two-piece and four empirical V6 apex boundaries do not jump',()=>{
 const t=5000;
 confirm(x=>p(t,[3000*x,3000*(1-x)]),.6);
 for(const apex of c.cfg.size3V6ApexLevels)for(const s of [-1,1]){
  const edge=apex+s*c.cfg.size3V6ApexTolerance;
  if(edge>=1)continue;
  confirm(x=>p(t,[.60,.25,.15].map(q=>t*x*q/.6)),edge);
  // Independently admitted V4 polygon overlapping the V6 apex supports.
  confirm(x=>p(t,[.445,.333,.222].map(q=>t*x*q/.445)),edge);
 }
});
test('meaningful-piece and largest-piece boundary transitions do not jump',()=>{
 const t=5000;
 confirm(x=>p(t,[1530,1470,x]),300);
 confirm(x=>p(t,[x,4600]),5000);
});
test('no premium unsupported, and no taper increases calibrated live premium',()=>{
 let seed=159745;
 const rnd=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/2**32;};
 let supported=0;
 for(let k=0;k<4000;k++){
   const t=4e3+5e3*rnd();
   const values=Array.from({length:k%3+2},()=> t*(.02+.985*rnd()));
   const z=actual(t,values),w=p(t,values);
   if(z>0)supported++;
   assert(w>=0&&w<=z+1e-8);
 }
 assert(supported>100);
});
test('Apex witness remains on the raw favored side under the shadow',()=>{
 const old=actual(5476,[1584,3243,2173]), next=actual(5490,[1579,3243,2207]);
 assert.equal(old,0);
 assert(next>5500);
 assert(p(5490,[1579,3243,2207])<1);
 assert.equal(p(5476,[1584,3243,2173]),0);
});
