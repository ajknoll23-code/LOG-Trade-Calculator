'use strict';

const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const root=path.resolve(__dirname,'../..');

test('runtime-only floor data cannot rescue a depth-chart QB to elite dynasty FV',()=>{
  const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
  const source=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)]
    .map(x=>x[1]).find(s=>s.includes('const PLAYER_DB = {'));
  const end=source.indexOf("\ndocument.getElementById('resetBtn')");
  assert.ok(end>0);
  const actual=vm.runInNewContext(source.slice(0,end)+`
    PLAYER_DB['mason rudolph']={pos:'QB', age:31, role:'Starter', runtimeSyncedOnly:true};
    const before=productionMultiplier('Mason Rudolph','Starter');
    const quote=playerValueByKey('mason rudolph');
    PLAYER_DB['mason rudolph'].runtimeSyncedOnly=false;
    const curated=productionMultiplier('Mason Rudolph','Starter');
    PLAYER_DB['mason rudolph'].runtimeSyncedOnly=true;
    const meaningful=PROD_MULT['mason rudolph']=0.21;
    const retained=productionMultiplier('Mason Rudolph','Starter');
    JSON.stringify({before,quote,curated,retained,meaningful,allen:playerValueByKey('josh allen')});
  `,{
    URLSearchParams,window:{location:{search:''}},
    document:{getElementById:()=>({dataset:{},style:{},setAttribute(){},focus(){}})},
    localStorage:{getItem:()=>null}
  });
  const p=JSON.parse(actual);
  assert.equal(p.before,0.15);
  assert.ok(p.quote>0&&p.quote<=p.allen/4);
  assert.equal(p.curated,1);
  assert.equal(p.retained,p.meaningful);
});
