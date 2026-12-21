const { test } = require('node:test');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');

function checkOwnership(html, verify){
  function segment(start,end){
    const a=html.indexOf(start), b=html.indexOf(end,a+1);
    if(a<0||b<=a)throw Error('Delimiter '+start);
    return html.slice(a,b);
  }
  const input=[
    segment('let DRAFT_PICKS_LAST_SYNCED','const PICK_ROUNDS'),
    segment('function normalizeLiveTradedPicks(','/* Builds an honest label'),
    segment('function addPickAsset(','function removeAsset('),
    segment('function currentTradeMarketFinding(','function cal09InjuryStatus('),
    segment('function assetRowHTML(','function formHTML('),
    segment('function escapeHtml(','function applyMatch(')
  ].join('\n');
  const factory = new Function('TRADED_PICKS','LEAGUE_ROSTERS','state','document','PICK_ROUNDS','PICK_SEASONS','pickValue','pickSlotForSeason','console','DRAFT_PICKS_SYNC_URL',input+'\n'+
    "let network; let count=0;const DRAFT_SLOT_FINAL_REGULAR_SEASON='2027';function render(){count++;}function uid(){return 'id'+count;}function fetch(){return network();}"+
    "function savedTradePlayerQuoteIsStale(){return false;}function tradeQuoteProductionEvidenceHTMLV1(){return '';}function tradeAvailabilityContextHTML(){return '';}"+
    "return {set:fn=>network=fn, sync:syncDraftPicksFromGitHub, notice:draftPickOwnershipNotice, fresh:draftPickOwnershipVerified, "+
    "expire:()=>{DRAFT_PICKS_LAST_SYNCED-=49*3600;}, add:addExactPickAsset, hypothetical:addPickAsset, "+
    "form:exactPickFormHTML,row:assetRowHTML,league:LEAGUE_ROSTERS,rows:TRADED_PICKS,state};");
  function setup(){
    const teams = Object.fromEntries(Array.from({length:12},(_,i)=>[i+1,{team_name:i===0?'Original <Team>':i===1?'Holder & Co':'Team '+(i+1)}]));
    const doc={getElementById:()=>({textContent:''})};
    const price=(round,slot,season)=>Number(season)+round*100+({early:10,mid:5,late:1})[slot];
    return factory([{fallback:true}],teams,{A:[],B:[]},doc,[1,2,3,4,5,6],['2027','2028'],price,(id,season)=>String(season)==='2027'&&id===1?'early':'mid',{warn(){}},'mock');
  }
  const ok=x=>()=>Promise.resolve({ok:true,json:()=>x});
  const now=Date.now()/1000, row={round:2,season:'2027',roster_id:1,owner_id:2,previous_owner_id:1};
  async function run(){
    for(const [name,response,reason] of [
      ['network',()=>Promise.reject(Error('offline')),/unavailable/],['undated',ok({traded_picks:[row]}),/unavailable/],
      ['future',ok({synced_at:now+3600,traded_picks:[row]}),/unavailable/],['old',ok({synced_at:now-49*3600,traded_picks:[row]}),/too old/],
      ['duplicate feed',ok({synced_at:now,traded_picks:[row,row]}),/unavailable/]
    ]){
      const f=setup(); f.set(response); await f.sync();
      verify(!f.fresh()&&f.rows[0].fallback&&reason.test(f.notice())&&!f.add('A','2027:2:1'),name);
      verify(f.hypothetical('A','2029',4,'mid')&&f.state.A[0].value===2434,'hypothetical still uses prior price');
    }
    const f=setup(); f.set(ok({synced_at:now,traded_picks:[row]}));await f.sync();
    verify(f.fresh()&&/snapshot:/.test(f.notice()),'fresh snapshot');
    verify(/Original &lt;Team&gt;/.test(f.form('A'))&&/Holder &amp; Co/.test(f.form('A')),'escaped picker names');
    verify(f.add('A','2027:2:1'),'add acquired pick');
    const a=f.state.A[0], snapshot=JSON.stringify(a);
    verify(a.originalRosterId===1&&a.currentOwnerId===2&&a.value===2237&&a.pickKey==='2027:2:1','original-franchise tier sets pick value');
    verify(f.row('A',a).includes('via Original &lt;Team&gt; · owned by Holder &amp; Co'),'safe saved asset provenance');
    verify(!f.add('B','2027:2:1'),'cross-side duplicate guard');
    verify(f.add('B','2027:2:2')&&f.state.B[0].value===2232,'different actual pick remains available');
    f.league[2].team_name='Changed';f.set(ok({synced_at:now,traded_picks:[{...row,owner_id:3}]}));await f.sync();
    verify(JSON.stringify(f.state.A[0])===snapshot,'no retroactive reprice or relabel');
    f.set(ok({synced_at:now+1,traded_picks:[{...row,owner_id:99}]}));await f.sync();
    verify(!f.fresh()&&!f.add('B','2027:2:3')&&f.rows[0].owner_id===2,'invalid recent feed rejected without committing custody');
    f.set(ok({synced_at:now+1,traded_picks:[{...row,owner_id:3}]}));await f.sync();
    verify(f.fresh()&&f.rows[0].owner_id===3,'correction at same source timestamp becomes authoritative');
    verify(JSON.stringify(f.state.A[0])===snapshot,'correction does not rewrite saved trade');
    f.expire();
    verify(!f.fresh()&&!f.add('A','2027:2:3')&&JSON.stringify(f.state.A[0])===snapshot,'expired snapshot blocks new exact picks, respects saved trade');
  }
  return run();
}

test('pick snapshot gating, identities, safe display and valuation invariants',async()=>{
  const html=fs.readFileSync(process.env.TRADE_RESULT_INDEX||path.resolve(__dirname,'../../index.html'),'utf8');
  await checkOwnership(html,(ok,message)=>assert.ok(ok,message));
});
