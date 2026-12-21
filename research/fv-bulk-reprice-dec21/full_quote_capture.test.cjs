'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const {exact}=require('./full_quote_capture.cjs');
const fixture=[
 {key:'one',id:'9',pos:'QB',fv:1000},
 {key:'two',id:'10',pos:'WR',fv:588},
 {key:'duplicate',id:'10',pos:'WR',fv:200},
 {key:'anonymous',id:null,pos:'RB',fv:150}
];
test('identical hydration modes admit only unique exact IDs',()=>{
 const out=exact(fixture,[...fixture].reverse(),fixture.slice());
 assert.deepEqual(out.verified.map(z=>z.id),['9']);
 assert.equal(out.ambiguousRuntimeRows,2);
 assert.equal(out.notEligible,3);
});
test('hydration price or label drift cannot silently become a capture',()=>{
 const change=[{...fixture[0],fv:fixture[0].fv+1},...fixture.slice(1)];
 assert.throws(()=>exact(fixture,change,fixture));
 assert.throws(()=>exact(fixture,fixture,[{...fixture[0],pos:'WR'},...fixture.slice(1)]));
});
