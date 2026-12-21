'use strict';
// Offline browser smoke: execute the same button and meter as the trade calculator.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require('playwright');
const root=path.resolve(__dirname,'../..');
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const envWidth=[320,390,1280];
async function main(){
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH||undefined,args:['--no-sandbox']});
 for(const width of envWidth){
  const page=await browser.newPage({viewport:{width,height:850}});
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('**/*',r=>{
   const u=new URL(r.request().url());
   if(u.hostname==='log-test.invalid'&&u.pathname==='/index.html')return r.fulfill({contentType:'text/html',body:html});
   if(u.hostname==='log-test.invalid'&&u.pathname.endsWith('.js')){
    const m=path.join(root,u.pathname.replace(/^\//,''));
    if(m.startsWith(root+'/')&&fs.existsSync(m))return r.fulfill({contentType:'application/javascript',body:fs.readFileSync(m)});
   }
   return r.abort();
  });
  try{
   await page.goto('https://log-test.invalid/index.html#build-trade',{waitUntil:'load'});
   await page.waitForFunction(()=>typeof render==='function'&&document.getElementById('refreshSavedPlayerQuotes'));
   const actual=await page.evaluate(()=>{
    const a='kevin winston',b='trey mcbride';
    state.A=[];state.B=[];
    const m=(s,k)=>{const p=PLAYER_DB[k];addPlayerAsset(s,titleCase(k),p.pos,p.age,p.role);};
    m('A',a);m('B',b);
    const x=state.A[0],y=state.B[0];
    if(!x.quoteSleeperId||!y.quoteSleeperId)throw new Error('canonical fixture not ready');
    document.body.dataset.fixtureIds=x.quoteSleeperId+','+y.quoteSleeperId;
    window.atomicFixture={a:{...x,value:x.value-250},b:{...y,value:y.value-250}};
    state.A=[window.atomicFixture.a];
    state.B=[{...window.atomicFixture.b,quoteSleeperId:'99999999'}];
    render();
    return {a:x.value,b:y.value};
   });
   const notice=page.locator('#savedPlayerQuoteNotice'), button=page.locator('#refreshSavedPlayerQuotes');
   assert(!(await button.isVisible()));
   assert.match(await notice.textContent(),/Verdict includes saved FV for 2 players.+unverified player before refreshing/);
   const old=await page.evaluate(()=>JSON.stringify(state));
   const noChange=await page.evaluate(()=>refreshSavedTradePlayerQuotes());
   assert.equal(noChange,0);
   assert.equal(await page.evaluate(()=>JSON.stringify(state)),old);
   assert.match(await page.locator('#savedQuoteActionStatus').textContent(),/No values were updated/);
   await page.evaluate(()=>{state.B=[window.atomicFixture.b];render();});
   assert(await button.isVisible());
   const panel=await button.boundingBox();
   assert(panel&&panel.x>=0&&panel.x+panel.width<=width+1);
   await button.click();
   assert.deepEqual(await page.evaluate(()=>[state.A[0].value,state.B[0].value]),[actual.a,actual.b]);
   assert.match(await page.locator('#savedQuoteActionStatus').textContent(),/Updated 2 saved player values together/);
   assert(!(await button.isVisible()));
   assert(!(await notice.isVisible()));
   assert.equal(await page.evaluate(()=>document.activeElement.id),'savedQuoteActionStatus');
   assert.deepEqual(errors,[]);
   console.log('PASS blocked/atomic refresh in actual DOM at '+width+'px');
  }finally{await page.close();}
 }
 await browser.close();
}
main().catch(error=>{console.error(error);process.exit(1);});
