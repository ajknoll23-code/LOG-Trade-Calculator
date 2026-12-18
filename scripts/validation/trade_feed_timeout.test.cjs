// node --test scripts/validation/trade_feed_timeout.test.cjs
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {runInNewContext}=require('node:vm');
const {test}=require('node:test');
const source=fs.readFileSync(process.env.TRADE_RESULT_INDEX||path.resolve(__dirname,'../../index.html'),'utf8');
const anchor="document.getElementById('resetBtn').addEventListener('click', clearCalculator);";
const script=[...source.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/gi)].map(r=>r[1]).find(s=>s.includes(anchor));
const now=1797606000000;
const sample={synced_at:now/1000-5,roster_id:4,starters:[{player_id:'1234',name:'Sample Starter',position:'WR'}],bench:[],taxi:[],reserve_ir:[]};
const pick={round:1,season:'2027',roster_id:4,owner_id:3,previous_owner_id:4};

function fixture(queue){
  const requests=[],nodes={},verifiedMerges=[];
  const fakeTimeout={aborted:false};
  const self=runInNewContext(script.slice(0,script.indexOf(anchor))+`
    render=()=>{};populateTeamPicker=()=>{};
    mergeLiveRoster=doc=>{record(doc);return true;};
    this.out={syncRosterFromGitHub,syncDraftPicksFromGitHub,
      flags:()=>[draftPickFeedState,DRAFT_PICKS_SYNC_IN_FLIGHT===null]};`,
  {Date:class extends Date{static now(){return now;}},AbortSignal:{timeout(ms){assert.equal(ms,15000);return fakeTimeout;}},
   window:{location:{search:''}}, URLSearchParams,localStorage:{getItem:()=>null},
   console:{warn(){},log(){},error(){}},document:{getElementById:id=>nodes[id]??={style:{}}},
   record:doc=>verifiedMerges.push(doc),
   fetch(url,opts){requests.push({url,...opts});const next=queue.shift();return next instanceof Error
     ? Promise.reject(next) : Promise.resolve({ok:true,json:()=>Promise.resolve(next)});}
  });
  return {self,requests,nodes,verifiedMerges,fakeTimeout};
}
test('an untrusted personal snapshot cannot overwrite any state before validation',async () => {
  const invalid=[{}, {...sample,synced_at:now/1000+601}, {...sample,roster_id:13}, {...sample,reserve_ir:undefined},
    {...sample,bench:[sample.starters[0]]}, {...sample,taxi:[{name:'No identity'}]},
    {...sample,bench:[{name:'Not a placeholder',player_id:'0',position:'WR'}]}];
  const {self,requests,nodes,verifiedMerges,fakeTimeout}=fixture([...invalid,sample]);
  for(const doc of invalid){
    await self.syncRosterFromGitHub();
    assert.equal(verifiedMerges.length,0,'Invalid input: '+JSON.stringify(doc));
    assert.match(nodes.liveStatus.innerHTML,/Personal roster sync failed/);
  }
  await self.syncRosterFromGitHub();
  assert.equal(verifiedMerges.length,1);
  assert.equal(verifiedMerges[0],sample);
  assert.ok(requests.every(r=>r.signal===fakeTimeout && r.cache==='no-store'));
});
test('a stalled pick read times out, leaves exact ownership unavailable and admits a retry',async () => {
  const {self,requests,fakeTimeout}=fixture([new Error('The operation timed out'), {synced_at:sample.synced_at,traded_picks:[pick]}]);
  await self.syncDraftPicksFromGitHub();
  assert.equal(self.flags()[0],'unavailable');
  assert.equal(self.flags()[1],true);
  await self.syncDraftPicksFromGitHub();
  assert.equal(self.flags()[0],'fresh');
  assert.equal(self.flags()[1],true);
  assert.ok(requests.every(r=>r.signal===fakeTimeout && r.cache==='no-store'));
});
