'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const {createHash,webcrypto}=require('node:crypto'),fs=require('node:fs'),p=require('node:path');
const r=require('../../assets/log_trade_usage_release.js');
const fallback=require('../../assets/log_trade_observed_usage.js');
const dir=p.resolve(__dirname,'../../data');
const manifest=JSON.parse(fs.readFileSync(p.join(dir,'trade_observed_usage_manifest.json')));
const bytes=fs.readFileSync(p.join(dir,manifest.file));
const source=JSON.parse(bytes);
const old=JSON.parse(fs.readFileSync(p.join(dir,'trade_observed_usage_2026_w14.json')));
const now=Date.parse('2026-12-21T08:00:00Z');
const simulate=(f,m=manifest,d=source,t=now)=>{
 const b=new Map([[m.file,Buffer.from(JSON.stringify(d))]]); const data=b.get(m.file);
 const sha256=createHash('sha256').update(data).digest('hex');
 const expected={...m,sha256}; f?.(expected);
 return r.verify(expected,data,webcrypto,t);
};
test('reviewed pointer retains all 617 original player observations exactly',async()=>{
 const snap=await r.verify(manifest,bytes,webcrypto,now);
 assert.equal(snap.rows.size,617);
 const compare=new Map(old.rows.map(a=>[a[0],a]));
 for(const v of source.rows)assert.deepEqual(v.slice(0,9),compare.get(v[0]));
 assert.deepEqual(r.describe(snap,'4118','LB'),{usage:'Full-time usage · 99% defensive snaps · 13 games',scoring:'9.9 LOG PPG',week:'2026 W14'});
 assert.match(r.describe(snap,'12530','WR').scoring,/all actions/);
 assert.equal(r.describe(snap,'4118','DL'),null);
});
test('manifest and file cannot disagree on exact dataset or source cut',async()=>{
 for(const f of [x=>x.through_week=15,x=>x.source_revision='a'.repeat(40),x=>x.row_count=1])await assert.rejects(simulate(f));
 await assert.rejects(r.verify({...manifest,sha256:'0'.repeat(64)},bytes,webcrypto,now),/content mismatch/);
 await assert.rejects(r.verify(manifest,new Uint8Array([1,2]),webcrypto,now),/invalid usage payload/);
 assert.throws(()=>r.pathFor({...manifest,file:'../../index.html'},now),/exact dated/);
 assert.throws(()=>r.pathFor({...manifest,through_week:13},now),/provenance/);
 assert.throws(()=>r.pathFor({...manifest,closed_week_as_of_utc:'2026-04-30T00:00:00Z'},now),/cutoff/);
 assert.throws(()=>r.pathFor({...manifest,closed_week_as_of_utc:'2026-12-22T00:00:00Z'},now),/cutoff/);
});
test('recomputed hash cannot make duplicated or future-dated player rows valid',async()=>{
 for(const mutate of [a=>a.rows[1]=a.rows[0],a=>a.rows[0][7]=15,a=>a.rows[0][9]='bogus',a=>a.rows[0][0]='x',a=>a.rows[0][2]=100]){
  const doc=structuredClone(source); mutate(doc);
  await assert.rejects(simulate(null,manifest,doc),/invalid observed player data/);
 }
});
test('failed fetch is fail-closed, only safe local path is requested',async()=>{
 const requests=[];
 const f=async (uri,o)=>{
  assert.equal(o.redirect,'error'); assert.equal(o.cache,'no-store');
  requests.push(uri);
  const data=uri.endsWith('_manifest.json')?JSON.stringify(manifest):bytes;
  return new Response(data);
 };
 assert.equal((await r.fetchActive(f,webcrypto,now)).rows.size,617);
 assert.deepEqual(requests,['./data/trade_observed_usage_manifest.json','./data/'+manifest.file]);
 let fetched=0;
 await assert.rejects(r.fetchActive(()=>{fetched++;return new Response(JSON.stringify({...manifest,file:'https://evil.invalid/'}))},webcrypto,now),/exact dated/);
 assert.equal(fetched,1);
});
test('a late fallback or older response cannot replace newer verified evidence',()=>{
 const a={format:1,season:2026,week:14};
 const b={format:2,season:2026,week:14,asOf:'2026-12-21T07:24:00Z'};
 const c={format:2,season:2026,week:15,asOf:'2026-12-22T15:00:00Z'};
 assert.equal(r.select(null,a),a);
 assert.equal(r.select(a,b),b);
 assert.equal(r.select(b,a),b);
 assert.equal(r.select(b,c),c);
 assert.equal(r.select(c,b),c);
 assert.equal(r.select(c,{...c,asOf:'2026-12-22T13:00:00Z'}),c);
 assert.equal(r.select(c,null),c);
});

test('recent workload growth never turns sub-80 percent season usage into a blanket role',async()=>{
 const snap=await r.verify(manifest,bytes,webcrypto,now);
 const pinned=fallback.parse(old);
 const cases=source.rows.filter(x=>x[6]&&x[4]<8000);
 assert.equal(cases.length,19);
 for(const [id,pos,played,observed,pct,recent] of cases){
  const display=r.describe(snap,id,pos);
  assert.deepEqual(display,fallback.presentation(pinned,id,pos));
  assert.doesNotMatch(display.usage,/Full-time/);
  if(Math.abs(pct-recent)>=500)assert.match(display.usage,new RegExp(String(Math.round(recent/100))+'% last 3 active games'));
 }
 const jordan=cases.find(x=>x[4]===4845);
 assert.match(r.describe(snap,jordan[0],jordan[1]).usage,/48% defensive snaps · 11 games · 100% last 3 active games/);
 assert.match(r.describe(snap,'4118','LB').usage,/Full-time usage · 99% defensive snaps/);
});

test('public valuation methodology distinguishes workload, quotes and the separate Team Needs view',()=>{
 const html=fs.readFileSync(p.join(dir,'../index.html'),'utf8');
 const start=html.indexOf('How values are calculated · model information');
 const h=html.slice(start,html.indexOf('</details>',start));
 assert.match(h,/Snap share and LOG points are shown separately/);
 assert.match(h,/Changing someone’s workload label does not add/);
 assert.match(h,/Team Needs view retains its historical depth rules/);
 assert.doesNotMatch(h,/Role tier|Elite → Every-down starter/);
});
