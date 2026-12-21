const { chromium }=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const root=path.resolve(__dirname,'../..');
const archive=require('../../data/trade_history.json');
const league_id='1326679131051532288';
const names=['Nico Collins','Justin Jefferson'];
const keys=['nico collins','justin jefferson'];
const ids=['7569','6794'];
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
 try{
  for(const width of [320,390,1280]){
   const page=await browser.newPage({viewport:{width,height:820}});
   const errors=[];page.on('pageerror',e=>errors.push(e.message));
   await page.clock.setFixedTime(new Date('2026-12-21T16:20:00Z'));
   await page.route('**/*',route=>{
    const u=new URL(route.request().url());
    if(u.hostname==='calc.invalid'){
     if(u.pathname==='/data/trade_history.json')return route.fulfill({json:archive});
     const file=path.join(root,u.pathname);if(fs.existsSync(file)&&fs.statSync(file).isFile())return route.fulfill({path:file});
    }
    if(u.hostname==='api.sleeper.app'){
     const headers={'Access-Control-Allow-Origin':'*'};
     const data={
      ['/v1/league/'+league_id]:{league_id,season:'2026',roster_positions:['WR','BN'],scoring_settings:{rec:.5,rec_yd:.1,rec_td:6}},
      ['/v1/league/'+league_id+'/rosters']:Array.from({length:12},(_,i)=>({league_id,roster_id:i+1,
       players:i<2 ? [ids[i],String(i+101)] : [String(i+101)],taxi:[],reserve:[]})),
      '/v1/state/nfl':{season:'2026',display_week:15,season_type:'regular'},
      '/projections/nfl/2026/16':ids.map((id,i)=>({player_id:id,week:16,season:'2026',season_type:'regular',category:'proj',game_id:'fixture',
        updated_at:Date.now(),stats:{rec:6,rec_yd:60+30*i,rec_td:0},
        player:{first_name:names[i].split(' ')[0],last_name:names[i].split(' ')[1],fantasy_positions:['WR']}}))
     }[u.pathname];
     if(data)return route.fulfill({json:data,headers});
    }
    return route.abort();
   });
   await page.goto('https://calc.invalid/index.html#build-trade');
   assert.equal(await page.locator('#tradeDecisionTrial').count(),0);
   await page.goto('https://calc.invalid/index.html?trade-trial=1#build-trade');
   const got=await page.evaluate(({keys,names})=>{
     keys.forEach((k,i)=>{const p=PLAYER_DB[k];addPlayerAsset(i?'B':'A',names[i],p.pos,p.age,p.role);});
     render();return window.logDecisionTrialOffer();
   },{keys,names});
   assert.deepEqual([got.A[0].id,got.B[0].id],ids);
   assert(!(await page.locator('#verdictText').isVisible()));
   const quotes=()=>page.evaluate(()=>[state.A[0].value,state.B[0].value,document.getElementById('verdictText').textContent]);
   const before=await quotes();
   await page.locator('.log-impact-preview').getByRole('button',{name:'Check lineup impact'}).click();
   await page.locator('.log-impact-team').nth(1).waitFor();
   await page.getByRole('button',{name:'Start blind comparison'}).click();
   const modal=page.getByRole('dialog'); await modal.getByRole('button',{name:'Begin rating'}).click();
   const variants=[];
   for(let i=0;i<2;i++){
    assert(await modal.getByRole('heading',{name:'View '+(i+1)+' of 2'}).isVisible());
    const text=await modal.innerText();
    assert.match(text,/Side A \(you\) sends: Nico Collins/);
    const decision=text.includes('What LOG managers paid');variants.push(decision);
    if(decision){
     assert.match(text,/\+3.0 partial projected LOG pts/);assert.match(text,/Into lineup: Justin Jefferson/);
     assert.match(text,/No cut required/);assert(!text.includes(before[2]));
    }else assert(text.includes(before[2]));
    assert(await modal.evaluate(el=>el.scrollWidth<=el.clientWidth));
    await modal.getByLabel('What would you do?').selectOption('Counter');
    await modal.getByLabel('Did this view help?').selectOption('Helped me decide');
    await modal.getByRole('button',{name:i?'Finish comparison':'Next view'}).click();
   }
   assert.deepEqual([...variants].sort(),[false,true]);
   assert(await modal.getByRole('heading',{name:'Both views rated'}).isVisible());
   await modal.getByRole('button',{name:'Close trial'}).click();
   assert.deepEqual(await quotes(),before);assert.deepEqual(errors,[]);
   console.log(width+'px: gated entry, blind views, lineup, frozen verdict, no mutation');
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
