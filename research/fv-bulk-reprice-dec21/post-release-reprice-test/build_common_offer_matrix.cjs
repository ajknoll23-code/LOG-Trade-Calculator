'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const [book,native,pair,out]=process.argv.slice(2);
const read=f=>JSON.parse(fs.readFileSync(f));
const named=read(native).numeric, extra=read(pair).targets;
const rows=read(book).rows.filter(x=>x.reason!=='identity_not_safe').map(x=>{
 const n=extra[x.key]?.test??(x.key!=='jeremiah trotter jr'?named[x.key]?.target:null)??x.baseline;
 return {id:x.id,key:x.key,pos:x.pos,baseline:x.baseline,broad:x.proposal,earlier_ten:/^(documented|individual)/.test(x.reason)?x.proposal:x.baseline,named_five:n,named_with_conditional:x.key==='jeremiah trotter jr'?named[x.key].target:n};
});
for(const [k,n] of Object.entries({broad:77,earlier_ten:10,named_five:5,named_with_conditional:6}))assert.equal(rows.filter(r=>r[k]!==r.baseline).length,n);
assert.equal(rows.length,653);
assert.equal(new Set(rows.map(r=>r.id)).size,653);
fs.writeFileSync(out,JSON.stringify(rows)+'\n');
