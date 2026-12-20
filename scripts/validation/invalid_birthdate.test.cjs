'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict'), fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'../..');
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const script=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(s=>s.includes('function tradeVerifiedISOCalendarDay'));
const edge=script.indexOf("\ndocument.getElementById('resetBtn')");
const utc=Date.parse('2026-12-20T22:15:00Z');
class D extends Date {constructor(...x){super(...(x.length?x:[utc]));}static now(){return utc;}}
const e=vm.runInNewContext(script.slice(0,edge)+`
({age:fractionalAgeFromBirthDate,birth:tradeRBAgeBirthDate,values:PLAYER_DB,reference:RB_BIRTH_DATE_DATA,
  display:displayPlayerAge,quote:playerValueByKey});`,
{Date:D,URLSearchParams,window:{location:{search:''}},document:{getElementById(){return null;}}});
test('impossible calendar dates cannot enter leap-day birthday math or be normalized',()=>{
  for(const invalid of ['2000-04-31','2001-02-29','2000-02-30','2000-13-01','1999-01-00','1999-2-28',''])
    assert.equal(e.age(invalid,24,'2026-12-20'),24);
  for(const invalid of ['2026-02-29','2026-12-32','2026-2-01',''])
    assert.equal(e.age('2000-05-10',24,invalid),24);
  assert.equal(e.age('2000-02-29',1,'2026-02-28'),26);
  assert.ok(e.age('2000-02-29',1,'2026-02-27')<26);
  assert.equal(e.age('2000-02-29',1,'2024-02-29'),24);
});
test('malformed roster DOB preserves an RB canonical reference and cannot move the quote',()=>{
  const key='saquon barkley',row=e.values[key],before={...row};
  try{
    const correct=e.reference[key], quote=e.quote(key);
    assert.match(correct,/^\d{4}-\d{2}-\d{2}$/);
    row.birth_date='1997-11-31';
    assert.equal(e.birth(key),correct);
    assert.equal(e.quote(key),quote);
    assert.match(e.display('RB',row.age,key),/^\d{2}\.\d$/);
  }finally{Object.assign(row,before);if(!Object.hasOwn(before,'birth_date'))delete row.birth_date;}
});
