'use strict';
const {app}=require('../smooth_package_shadow.cjs'), fs=require('node:fs'),assert=require('node:assert/strict');
const [root,file,out]=process.argv.slice(2), rows=JSON.parse(fs.readFileSync(file));
const p=app(root), ids=['9228','11752','13337'], mode='case_conditional';
const cases=rows.filter(x=>ids.includes(x.id));
assert.equal(cases.length,3);
const q=(side,policy)=>side.map(x=>({type:'player',id:x.id,pos:x.pos,key:x.key,name:x.key,value:policy(x)}));
const result=(A,B,k)=>{
 const appres=p.engine(q(A,k),q(B,k));
 return {side:appres.production.side,label:appres.production.label,
   raw:[appres.rawA,appres.rawB],package:appres.p.packageAdjustment?.adjustment??0};
};
let witness=null;
find:for(let i=0;i<cases.length;i++){
 const a=cases[i],other=cases.filter(x=>x.id!==a.id);
 for(const b of rows){
  if(b.pos==='K'||ids.includes(b.id))continue;
  const A=[a],B=[...other,b];
  const prior=result(A,B,x=>x.baseline),next=result(A,B,x=>x[mode]);
  if(!prior.side||prior.side!==next.side)continue;
  for(let bits=1;bits<7;bits++){
   const select=new Set(ids.filter((_,j)=>bits&(1<<j)));
   const mixed=result(A,B,x=>select.has(x.id)?x[mode]:x.baseline);
   if(mixed.side&&mixed.side!==prior.side){
    witness={A,B,mode,prior,next,mixed,newValuesUsed:[...select]};break find;
   }
  }
 }
}
assert(witness);
fs.writeFileSync(out,JSON.stringify(witness,null,2)+'\n');console.log(JSON.stringify(witness));
