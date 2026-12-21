// node --test scripts/validation/trade_leader_redraw.test.cjs
const {test}=require('node:test');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const html=fs.readFileSync(process.env.TRADE_RESULT_INDEX||path.resolve(__dirname,'../../index.html'),'utf8');
const a=html.indexOf('let tradeLeadersDataRevision=');
const start=a<0?html.indexOf('function renderPositionLeaders(){'):a;
const end=html.indexOf('/* ---------- Total Roster Strength',start);
assert.ok(start>0 && end>start);
test('trade-only redraws preserve the existing table; new roster data and a new UTC day rebuild it',()=>{
 let generation=0, clock=Date.parse('2026-12-18T22:00:00Z'), value=3000, open=false;
 const view={firstElementChild:null,html:'',
   get innerHTML(){return this.html;},set innerHTML(s){this.html=s;++generation;this.firstElementChild={};},
   querySelectorAll(){return open?[{dataset:{leadersPos:'RB'}}]:[];}
 };
 const api=vm.runInNewContext(html.slice(start,end)+
   '\n({renderPositionLeaders,advance:()=>{if(typeof tradeLeadersDataRevision!=="undefined")tradeLeadersDataRevision++;},sourceChange:()=>{productionMultiplier=()=>false;}})',
   {Date:class extends Date{constructor(...a){super(...(a.length?a:[clock]));}},
    document:{getElementById:()=>view},productionMultiplier:()=>true,
    getPositionLeaders:p=>p==='RB'?[{key:'example',val:value,role:'Starter',age:26}]:[],
    findOwnerOfPlayer:()=>null,displayPlayerAge:()=>26,injuryBadge:()=>'',titleCase:x=>x,escapeHtml:String,
    tradeObservedUsageHTML:(key,pos)=>'<span data-test-usage>'+key+' '+pos+'</span>'});
 api.renderPositionLeaders();
 assert.equal(generation,1);
 if(html.includes('tradeObservedUsageHTML'))assert.match(view.html, /data-test-usage>example RB/);
 open=true;
 for(let i=0;i<30;i++)api.renderPositionLeaders();
 assert.equal(generation,1,'unrelated activity must not replace the leaderboard nodes');
 value=3100;api.advance();api.renderPositionLeaders();
 assert.equal(generation,2);assert.match(view.html,/3,100/);assert.match(view.html,/data-leaders-pos="RB" open/);
 value=3150;clock+=1000*60*60*3;api.renderPositionLeaders();
 assert.equal(generation,3);assert.match(view.html,/3,150/);
 api.sourceChange();api.renderPositionLeaders();
 assert.equal(generation,4);
});
