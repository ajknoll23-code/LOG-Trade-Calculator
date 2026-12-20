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
    PLAYER_DB['mason rudolph']={pos:'QB', age:31, role:'Starter', runtimeSyncedOnly:true,fv_age_sleeper_id:'4972'};
    const before=productionMultiplier('Mason Rudolph','Starter');
    const quote=playerValueByKey('mason rudolph');
    const asset={id:'fixture',type:'player',quoteKind:'canonical',quoteSleeperId:'4972',name:'Mason Rudolph',pos:'QB',age:31,role:'Starter',dataDriven:true,value:quote};
    const floorFactors=getConfidence('QB',31,'Starter','Mason Rudolph').factors;
    const floorCard=assetRowHTML('A',asset);
    const staleCard=assetRowHTML('A',{...asset,value:7150});
    PLAYER_DB['mason rudolph'].runtimeSyncedOnly=false;
    const curated=productionMultiplier('Mason Rudolph','Starter');
    PLAYER_DB['mason rudolph'].runtimeSyncedOnly=true;
    const meaningful=PROD_MULT['mason rudolph']=0.21;
    const retained=productionMultiplier('Mason Rudolph','Starter');
    JSON.stringify({before,quote,curated,retained,meaningful,floorFactors,floorCard,staleCard,allen:playerValueByKey('josh allen')});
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
  assert.match(p.floorFactors.join(' '),/only the runtime floor/);
  assert.match(p.floorCard,/Production floor/);
  assert.doesNotMatch(p.staleCard,/Production floor/);
});
