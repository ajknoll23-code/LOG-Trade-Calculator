// Usage: node scripts/validation/trade_comps_browser.cjs (Playwright and Chromium required).
// Runs the actual Trade Comps tab, blocking all external network requests.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const root = path.resolve(__dirname, '../..');
const archive = JSON.parse(fs.readFileSync(path.join(root,'data/trade_history.json'),'utf8'));
const count = archive.trade_comps.length;
const grades=JSON.parse(fs.readFileSync(path.join(root,'data/trade_grades.json'),'utf8'));
const first=Object.values(grades.grades).find(g=>g.trade_id==='1111360850427785216');
const playerOnly = row => row.sides.some(s => s.received_players.length) &&
  row.sides.every(s => !s.received_picks.length && !s.received_faab.length);
const playerOnlyCount = archive.trade_comps.filter(playerOnly).length;
const testReceipt = archive.trade_comps.find(row => row.league_season === '2025' && playerOnly(row));
assert.ok(testReceipt && playerOnlyCount && count > archive.trades_with_picks.length);
const pickIds = new Set(archive.trades_with_picks.map(t => t.transaction_id));
for (const receipt of archive.trade_comps) {
  assert.equal(receipt.sides.some(s => s.received_picks.length), pickIds.has(receipt.transaction_id));
}

async function check(browser, width) {
  const page = await browser.newPage({viewport:{width,height:850}});
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  const source = JSON.parse(JSON.stringify(archive));
  if (width === 320) {
    source.trade_comps.find(t => t.transaction_id === testReceipt.transaction_id)
      .sides.find(s => s.received_players.length).received_players[0].name =
      '<img src=x onerror=alert(1)> Untrusted Name';
  }
  let requests = 0, failGrades=false, corruptGrades=null;
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    const raw=url.host==='raw.githubusercontent.com'&&url.pathname.startsWith('/ajknoll23-code/LOG-Trade-Calculator/refs/heads/main/data/');
    if (url.host !== 'log-comps-test.invalid' && !raw) return route.abort();
    const file = raw ? 'data/'+url.pathname.split('/').at(-1) : url.pathname.slice(1);
    const headers={'Access-Control-Allow-Origin':'*'};
    if(file==='data/trade_grades.json')return route.fulfill(failGrades?{status:503,headers}:{json:corruptGrades||grades,headers});
    if (file === 'data/trade_history.json') {
      requests += 1;
      if (width === 320 && requests <= 2) return route.fulfill({status:503});
      return route.fulfill({json:source,headers});
    }
    const types = new Map([
      ['index.html','text/html'], ['assets/log-trade-comps.js','text/javascript'],
      ['assets/log-trade-comps.css','text/css']
    ]);
    if (!types.has(file)) return route.abort();
    return route.fulfill({contentType:types.get(file), body:fs.readFileSync(path.join(root,file))});
  });
  try {
    await page.goto('https://log-comps-test.invalid/index.html', {waitUntil:'load'});
    const initialTrade = await page.evaluate(() => {
      state.A = [{id:'fixtureA', type:'player', name:'Fixture A', pos:'WR', value:5000, age:24, role:'Starter'}];
      state.B = [{id:'fixtureB', type:'player', name:'Fixture B', pos:'RB', value:4700, age:24, role:'Starter'}];
      render();
      return [sideTotal('A'),sideTotal('B'),tradeVerdictTotals()];
    });
    const market = page.locator('button[data-td-tab="market"]');
    await market.click();
    assert.equal(await page.evaluate(() => location.hash), '#market-research');
    assert.equal(await page.locator('#tdPane-market').isVisible(), true);
    assert.equal(await page.locator('#tdPane-market #logTradeComps').count(), 0);
    assert.equal(requests,0,'History must only load when the Trade Comps tab is visited');
    const tab = page.getByRole('button',{name:'Trade Comps',exact:true});
    await tab.press('Enter');
    const comps = page.locator('#tdPane-comps #logTradeComps');
    assert.equal(await tab.getAttribute('aria-current'), 'page');
    assert.equal(await tab.getAttribute('aria-controls'), 'tdPane-comps');
    assert.equal(await page.evaluate(() => location.hash), '#trade-comps');
    assert.equal(await comps.isVisible(), true);
    if (width === 320) {
      await comps.getByRole('button',{name:'Retry'}).click();
      assert.equal(requests, 3);
    }
    const status = comps.getByRole('status').first();
    await page.waitForFunction(n => document.querySelector('#logTradeComps [role=status]')
      .textContent.includes('of '+n+' matching trades'),count);
    await page.waitForFunction(n=>document.querySelector('.log-trade-grade-status')?.dataset.scored===String(n),count);
    assert.equal(await comps.getByLabel('Sort').inputValue(),'old');
    const firstCard = comps.locator('article').first();
    assert.match(await firstCard.textContent(),/Dontayvion Wicks/);
    assert.match(await firstCard.textContent(),/Carl Granderson/);
    const firstBody=await firstCard.innerText();
    assert.match(firstBody,/Jun 25, 2024/);
    assert.match(firstBody,/Team pts tied/);
    assert.deepEqual(await firstCard.locator('h4').allTextContents(),['Just Run Power','Dynasty Quest']);
    assert.deepEqual(await firstCard.locator('dd').allTextContents(),['0.00','198.90','0.00','415.75']);
    assert.deepEqual(await firstCard.locator('.log-score-asset-name').allTextContents(),['Dontayvion Wicks','Carl Granderson']);
    assert.match(firstBody,/moved again before the draft/);
    assert.match(firstBody,/Dynasty Quest leads in total points by 216.85/);
    assert.equal(await firstCard.locator('details, summary').count(),0);
    assert.deepEqual(await firstCard.locator('.log-trade-side-grade').allTextContents(),['Grade: Tie','Grade: Tie']);
    assert.doesNotMatch(await firstCard.locator('h4').allTextContents().then(x=>x.join(' ')),/Roster #/);
    const board=comps.getByRole('table',{name:'Teams ranked by net team points'});
    assert.equal(await board.locator('tbody tr').count(),12);
    assert.match(await board.locator('tbody tr').first().innerText(),/Landry.s Hat/);
    assert.match(await board.locator('tbody tr').first().innerText(),/1,591.24/);
    await board.getByRole('button',{name:"Show Landry's Hat trades"}).click();
    assert.match(await comps.locator('.log-active-team').innerText(),/Landry.s Hat/);
    const teamPicker=comps.getByLabel('Team',{exact:true});
    assert.equal(await teamPicker.inputValue(),'4');
    assert(await page.evaluate(()=>{
      const header=document.querySelector('.log-app-shell.td-reorg-shell');
      const heading=document.getElementById('logTradeHistoryTitle');
      return heading.getBoundingClientRect().top >= header.getBoundingClientRect().bottom-1;
    }));
    assert.match(await firstCard.innerText(),/Landry.s Hat/);
    await comps.getByRole('button',{name:'Clear team'}).click();
    assert.equal(await comps.locator('.log-active-team').isVisible(),false);
    assert.equal(await teamPicker.inputValue(),'');
    assert.equal(await teamPicker.locator('option').count(),13);
    assert.match(await firstCard.innerText(),/Jun 25, 2024/);
    for(let teamId=1;teamId<=12;teamId++){
      const ids=new Set(archive.trade_comps.filter(t=>t.sides.some(s=>s.roster_id===teamId)).map(t=>t.transaction_id));
      await teamPicker.selectOption(String(teamId));
      assert.match(await status.textContent(),new RegExp(`of ${ids.size} matching trades`));
      const shown=await comps.locator('article').evaluateAll(cards=>cards.map(c=>c.dataset.tradeId));
      assert.equal(shown.length,Math.min(12,ids.size));
      assert.ok(shown.every(id=>ids.has(id)));
    }
    await teamPicker.selectOption('4');
    await comps.getByText('More filters',{exact:true}).click();
    await comps.locator('#logCompHistory').getByLabel('Season').selectOption('2025');
    assert.equal(await teamPicker.inputValue(),'4');
    const yearTeamIds=new Set(archive.trade_comps.filter(t=>t.league_season==='2025'&&t.sides.some(s=>s.roster_id===4))
      .map(t=>t.transaction_id));
    assert.match(await status.textContent(),new RegExp(`of ${yearTeamIds.size} matching trades`));
    assert.ok((await comps.locator('article').evaluateAll(cards=>cards.map(c=>c.dataset.tradeId)))
      .every(id=>yearTeamIds.has(id)));
    await comps.locator('#logCompHistory').getByLabel('Season').selectOption('all');
    await comps.getByText('More filters',{exact:true}).click();
    await teamPicker.selectOption('');
    assert.equal(await comps.locator('.log-active-team').isVisible(),false);
    const dashButton=comps.getByRole('button',{name:'Trade Dashboard',exact:true});
    await dashButton.click();
    const dash=comps.locator('#logCompDashboard');
    assert.equal(await dash.isVisible(),true);
    assert.equal(await comps.locator('#logCompHistory').isVisible(),false);
    assert.equal(await dashButton.getAttribute('aria-pressed'),'true');
    assert.equal(await page.evaluate(()=>new URL(location.href).searchParams.get('comps')),'dashboard');
    assert.match(await dash.locator('.log-dashboard-metrics').innerText(),new RegExp('Trades.*'+count,'s'));
    assert.match(await dash.innerText(),/Draft pick trail/);
    assert.match(await dash.innerText(),/When the winner changes/);
    const link=await dash.locator('.log-dashboard-flips a').first().getAttribute('href');
    assert.equal(new URL(link).searchParams.get('comps'),null);
    assert.equal(new URL(link).hash,'#trade-comps');
    await dash.getByLabel('Dashboard franchise').selectOption('4');
    await dash.getByLabel('Dashboard season').selectOption('2025');
    const scoped=archive.trade_comps.filter(t=>t.league_season==='2025'&&t.sides.some(s=>s.roster_id===4)).length;
    assert.equal(await dash.locator('.log-dashboard-metric').first().locator('dd').first().textContent(),String(scoped));
    assert.match(await dash.innerText(),/Most frequent partners/);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    if(process.env.COMPS_DASH_SCREENSHOT && width===390){
      await page.evaluate(()=>window.scrollTo(0,0)); await page.screenshot({path:process.env.COMPS_DASH_SCREENSHOT});
    }
    await comps.getByRole('button',{name:'Trade History',exact:true}).click();
    assert.equal(await dash.isVisible(),false);
    assert.equal(await comps.getByLabel('Sort').inputValue(),'old');
    assert.match(await firstCard.innerText(),/Dontayvion Wicks/);
    const compSearch=comps.getByLabel('Search');
    await compSearch.fill('2024 3.06');
    assert.deepEqual(await comps.locator('article').evaluateAll(cards=>cards.map(c=>c.dataset.tradeId)),['1112972595529498624']);
    assert.equal(await firstCard.locator('.log-scorecell').count(),4);
    const geometry=await firstCard.evaluate(article=>{
      const sides=[...article.querySelectorAll('.log-trade-comp-side')];
      const a=sides[0].getBoundingClientRect(),b=sides[1].getBoundingClientRect();
      return {sides:[a.x,a.right,b.left,a.top,b.top],fits:
        [...article.querySelectorAll('.log-scorecell')].map(cell=>{
          const flex=getComputedStyle(cell).display==='flex';
          const value=cell.querySelector('dd'), range=document.createRange();
          range.selectNodeContents(value);
          const number=range.getBoundingClientRect();
          const label=cell.querySelector('dt').getBoundingClientRect();
          return [value.textContent, flex, label.right, number.left, number.right, cell.closest('.log-trade-grade-compare').getBoundingClientRect().right];
        })};
    });
    assert.equal(geometry.sides[1]<=geometry.sides[2]+1&&Math.abs(geometry.sides[3]-geometry.sides[4])<1&&geometry.fits.every(([,flex,label,right,numEnd,boxEnd])=>(!flex||label<=right+1)&&numEnd<=boxEnd+1),true,JSON.stringify({width,geometry}));
    assert.equal(await firstCard.locator('.log-score-more').isVisible(),true);
    if(process.env.COMPS_SCORECARD_SCREENSHOT && width===390){
      await firstCard.screenshot({path:process.env.COMPS_SCORECARD_SCREENSHOT,style:'.log-app-shell{visibility:hidden!important}'});
    }
    await compSearch.fill('Gibbs 2024 2.12');
    assert.deepEqual(await comps.locator('article').evaluateAll(cards=>cards.map(c=>c.dataset.tradeId)),['1112871152503861248']);
    assert.match(await firstCard.locator('.log-score-asset-meta').allTextContents().then(x=>x.join(' ')),/2024 2\.12/);
    await compSearch.fill('2024 2.12');
    assert.equal(await comps.locator('article').count(),1);
    await compSearch.fill('2024 2.13');
    assert.equal(await comps.locator('article').count(),0);
    await compSearch.fill('');
    const sortPicker=comps.getByLabel('Sort');
    await teamPicker.selectOption('4');
    await sortPicker.selectOption('best-team');
    assert.equal(await firstCard.getAttribute('data-trade-id'),'1113190054618415104');
    assert.match(await firstCard.innerText(),/Landry.s Hat leads in team points by 612\.90/);
    await sortPicker.selectOption('worst-team');
    const firstWorst=await firstCard.getAttribute('data-trade-id');
    assert.notEqual(firstWorst,'1113190054618415104');
    assert.match(await firstCard.locator('.log-trade-comp-side').filter({hasText:/Landry.s Hat/}).innerText(),/Grade: Loss/);
    await teamPicker.selectOption('');
    assert.equal(await sortPicker.inputValue(),'old');
    if(process.env.COMPS_SCREENSHOT && width===390){
      await page.evaluate(()=>window.scrollTo(0,0));
      await page.screenshot({path:process.env.COMPS_SCREENSHOT});
    }
    await comps.getByLabel('Search').fill('Dynasty Quest');
    assert.match(await firstCard.locator('h4').allTextContents().then(x=>x.join(' ')),/Dynasty Quest/);
    await comps.getByLabel('Search').fill('Dontayvion Wicks');
    assert.match(await comps.locator('article').first().textContent(), /Dontayvion Wicks/);
    await comps.getByLabel('Search').fill('');
    await comps.getByLabel('Sort').selectOption('new');
    assert.equal(await comps.locator('article').count(),12);
    await comps.getByRole('button',{name:'Show more'}).click();
    assert.equal(await comps.locator('article').count(),24);
    await comps.getByText('More filters',{exact:true}).click();
    await comps.getByLabel('Trade type').selectOption('players');
    assert.match(await status.textContent(), new RegExp(`of ${playerOnlyCount} matching trades`));
    await comps.locator('#logCompHistory').getByLabel('Season').selectOption('2025');
    assert.ok(await comps.locator('article h3').count());
    assert.ok((await comps.locator('article h3').allTextContents()).every(t => /2025$/.test(t)));
    assert.match(await comps.locator('article').first().textContent(), /Different format from latest/);
    const gradeFilter=comps.getByLabel('Grade status');
    await comps.locator('#logCompHistory').getByLabel('Season').selectOption('all');
    await comps.getByLabel('Trade type').selectOption('all');
    const gradedCount=Object.values(grades.grades).filter(g=>g.team_status==='graded').length;
    const openCount=Object.values(grades.grades).filter(g=>g.team_status==='open_picks').length;
    await gradeFilter.selectOption('graded');
    assert.match(await status.textContent(),new RegExp('of '+gradedCount+' matching trades'));
    assert.ok((await comps.locator('.log-trade-side-grade').allTextContents()).every(t=>/Grade: (Win|Loss|Tie)/.test(t)));
    await gradeFilter.selectOption('open_picks');
    assert.match(await status.textContent(),new RegExp('of '+openCount+' matching trades'));
    assert.ok((await comps.locator('.log-trade-side-grade').allTextContents()).every(t=>t==='Grade: Open'));
    await teamPicker.selectOption('4');
    const opensForLandry=Object.values(grades.grades).filter(g=>g.team_status==='open_picks'&&g.sides.some(s=>s.roster_id===4)).length;
    assert.match(await status.textContent(),new RegExp('of '+opensForLandry+' matching trades'));
    await teamPicker.selectOption('');
    await gradeFilter.selectOption('all');
    await comps.getByLabel('Trade type').selectOption('players');
    await comps.locator('#logCompHistory').getByLabel('Season').selectOption('2025');
    const person = testReceipt.sides.find(s => s.received_players.length).received_players[0].name;
    const search = comps.getByLabel('Search');
    await search.fill(width === 320 ? 'Untrusted Name' : person);
    assert.ok(await comps.locator('article').count());
    assert.equal(await comps.locator('article img').count(),0);
    assert.match(await comps.locator('article').first().textContent(),
      width === 320 ? /<img src=x onerror=alert\(1\)>/ : /Received/);
    assert.equal(await search.evaluate(el => document.activeElement === el), true);
    const box = await comps.boundingBox();
    assert.ok(box && box.x >= 0 && box.x + box.width <= width + 1);
    assert.equal(await comps.evaluate(el => el.scrollWidth > el.clientWidth + 1), false);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    const navWidth = await page.locator('.log-app-nav-inner').evaluate(el => [el.scrollWidth,el.clientWidth]);
    assert.ok(navWidth[0] <= navWidth[1] + 1, 'All four tabs and utility links fit the header');
    await search.fill('this-name-does-not-match');
    assert.match(await status.textContent(), /No completed trades/);
    await page.locator('button[data-td-tab="build"]').click();
    assert.equal(await comps.isVisible(),false);
    await page.goBack();
    assert.equal(await comps.isVisible(),true);
    assert.equal(await search.inputValue(),'this-name-does-not-match');
    await page.goto('https://log-comps-test.invalid/index.html#team-research', {waitUntil:'load'});
    await page.waitForFunction(() => document.documentElement.dataset.tradeDeskTab === 'team');
    await page.goto('https://log-comps-test.invalid/index.html#trade-comps', {waitUntil:'load'});
    await page.waitForFunction(() => document.documentElement.dataset.tradeDeskTab === 'comps');
    assert.equal(await comps.isVisible(),true);
    assert.deepEqual(await page.evaluate(() => [sideTotal('A'),sideTotal('B'),tradeVerdictTotals()]),initialTrade);
    await page.goto('https://log-comps-test.invalid/index.html?trade=1112871152503861248#trade-comps',{waitUntil:'load'});
    await page.waitForFunction(() => document.querySelector('.log-trade-grade-status')?.dataset.scored);
    assert.deepEqual(await comps.locator('article').evaluateAll(cards=>cards.map(c=>c.dataset.tradeId)),['1112871152503861248']);
    const receiptLink=await comps.getByRole('link',{name:/Link to trade on/}).getAttribute('href');
    assert.equal(new URL(receiptLink).searchParams.get('trade'),'1112871152503861248');
    assert.equal(new URL(receiptLink).hash,'#trade-comps');
    assert.match(await firstCard.innerText(),/Jahmyr Gibbs/);
    await comps.getByRole('button',{name:'Show all trades'}).click();
    assert.match(await status.textContent(),new RegExp('of '+count+' matching trades'));
    assert.equal(await page.evaluate(()=>new URL(location.href).searchParams.has('trade')),false);
    assert.match(await firstCard.innerText(),/Dontayvion Wicks/);
    await page.goto('https://log-comps-test.invalid/index.html?trade=999999999999999999#trade-comps',{waitUntil:'load'});
    await page.waitForFunction(() => document.querySelector('.log-trade-grade-status')?.dataset.scored);
    assert.match(await status.textContent(),/Trade not found/);
    assert.equal(await comps.locator('article').count(),0);
    await comps.getByRole('button',{name:'Show all trades'}).click();
    assert.match(await status.textContent(),new RegExp('of '+count+' matching trades'));
    await page.locator('button[data-td-tab="build"]').click();
    if(width===320){
      failGrades=true;
      await page.goto('https://log-comps-test.invalid/index.html?comps=dashboard#trade-comps',{waitUntil:'load'});
      const retryDash=comps.getByRole('button',{name:'Retry dashboard data'});
      await retryDash.waitFor({state:'visible'});
      assert.equal(await dash.locator('.log-dashboard-metric').first().locator('dd').first().textContent(),String(count));
      assert.match(await dash.innerText(),/Point grades could not load/);
      failGrades=false;
      await retryDash.click();
      await page.waitForFunction(()=>document.querySelector('#logCompDashboard [role=status]')?.textContent.startsWith('Points through'));
      await dash.locator('.log-dashboard-flips a').first().click();
      await page.waitForFunction(()=>document.querySelector('#logCompHistory')&&!document.querySelector('#logCompHistory').hidden&&document.querySelectorAll('#logCompHistory article').length===1);
      assert.equal(await dash.isVisible(),false);
      assert.equal(await comps.locator('article').count(),1);
    }
    if(width===390){
      // Keep the real receipt visible but do not accept a false final grade.
      const open=Object.values(grades.grades).find(g=>g.team_status==='open_picks');
      assert.ok(open);
      corruptGrades=structuredClone(grades);
      corruptGrades.grades[open.season+':'+open.trade_id].team_status='graded';
      await page.goto('https://log-comps-test.invalid/index.html?trade='+open.trade_id+'#trade-comps',{waitUntil:'load'});
      await page.waitForFunction(n=>document.querySelector('.log-trade-grade-status')?.dataset.scored===String(n),count-1);
      assert.equal(await comps.locator('article').count(),1);
      assert.ok((await comps.locator('.log-trade-side-grade').allTextContents()).every(label=> label==='Grade: Pending'));
    }
    assert.deepEqual(errors,[]);
  } finally {
    await page.close();
  }
}

(async () => {
  const browser = await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH || '/usr/bin/chromium',args:['--no-sandbox']});
  try {
    for (const width of [320,390,1280]) await check(browser,width);
  } finally {
    await browser.close();
  }
  console.log('Trade Comps: actual page passed 320, 390 and 1280 px.');
})().catch(e => { console.error(e); process.exitCode = 1; });
