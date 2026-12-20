// Usage: node scripts/validation/trade_result_display_browser.cjs
// Optional: set TRADE_RESULT_INDEX, TRADE_RESULT_BASELINE and CHROMIUM_PATH.
// Requires Playwright and Chromium. Data fetches are isolated; no live writes.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const root = path.resolve(__dirname, '../..');
const entry = fs.readFileSync(process.env.TRADE_RESULT_INDEX || path.join(root, 'index.html'), 'utf8');
const baseline = process.env.TRADE_RESULT_BASELINE
  ? fs.readFileSync(process.env.TRADE_RESULT_BASELINE, 'utf8') : null;
const runtimePath = process.env.TRADE_RESULT_RUNTIME || path.join(root, 'scripts/team_utility_projection_runtime.js');
const runtime = fs.existsSync(runtimePath) ? fs.readFileSync(runtimePath, 'utf8') : null;
const players = [[5000], [3300, 3100]];
const rawOnly = [[5500], [5000]];
const unsupported = [[5000], [4800, 1500]];
const valueText = (n, locale, opts) => Number(n).toLocaleString(locale, opts);

async function setTrade(page, sides) {
  return page.evaluate(([valuesA, valuesB]) => {
    const assets = (values, side) => values.map((value, i) => ({
      id: side + i, type:'player', pos:'WR', age:25, role:'Starter',
      name:'Example ' + side + ' ' + i, value
    }));
    state.A = assets(valuesA, 'A');
    state.B = assets(valuesB, 'B');
    render();
    const totals = tradeVerdictTotals();
    return {
      raw: [sideTotal('A'), sideTotal('B')],
      verdictTotals: [totals.A, totals.B],
      applied: Boolean(totals.packageAdjustment),
      verdict: document.getElementById('verdictText').textContent,
      sub: document.getElementById('verdictSub').textContent,
      threshold: document.getElementById('verdictThreshold').textContent,
      fill: [document.getElementById('fillA').style.width, document.getElementById('fillB').style.width]
    };
  }, sides);
}

async function openFixture(browser, html, width) {
  const page = await browser.newPage({ viewport:{ width, height:800 }, locale:'en-US' });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.hostname === 'log-test.invalid' && url.pathname === '/index.html')
      return route.fulfill({ contentType:'text/html', body:html });
    if (url.hostname === 'log-test.invalid' && /\/team_utility_projection_runtime\.js$/.test(url.pathname) && runtime)
      return route.fulfill({ contentType:'text/javascript', body:runtime });
    return route.abort();
  });
  await page.goto('https://log-test.invalid/index.html', { waitUntil:'load' });
  return { page, errors };
}

async function requireText(page, id, expected) {
  await page.waitForFunction(([selector, text]) =>
    document.querySelector(selector)?.textContent.trim() === text, ['#' + id, expected]);
}

async function checkViewport(browser, width) {
  const {page, errors} = await openFixture(browser, entry, width);
  const old = baseline ? await openFixture(browser, baseline, width) : null;
  try {
    const changed = await setTrade(page, players);
    if (old) assert.deepEqual(changed, await setTrade(old.page, players));
    assert.deepEqual(changed.raw, [5000,6400]);
    assert.ok(changed.verdictTotals[0] > changed.verdictTotals[1]);
    assert.equal(changed.verdict, 'Slightly Favors Side A');
    assert.equal(changed.applied, true);
    assert.equal(await page.locator('#tradeResultAdjusted').isVisible(), true);
    await requireText(page, 'tradeResultAdjustedHeading', 'After Package Adjustment · used for verdict');
    await requireText(page, 'tradeResultRawHeading', 'Raw FV · before adjustment');
    await requireText(page, 'labelA', 'SIDE A — 5,000');
    await requireText(page, 'labelB', 'SIDE B — 6,400');
    await requireText(page, 'tradeResultAdjustedA', valueText(changed.verdictTotals[0],'en-US',{maximumFractionDigits:0}));
    await requireText(page, 'tradeResultAdjustedB', '6,400');
    if (width <= 760) {
      for (const selector of ['.meter-wrap','#tradeResultAdjusted','#tradeResultRawHeading']) {
        const box = await page.locator(selector).boundingBox();
        assert.ok(box && box.x >= 0 && box.x + box.width <= width + 1, 'Viewport overflow: ' + selector);
      }
    }

    for (const sides of [rawOnly, unsupported]) {
      const next = await setTrade(page, sides);
      if (old) assert.deepEqual(next, await setTrade(old.page, sides));
      assert.equal(next.applied, false);
      assert.equal(await page.locator('#tradeResultAdjusted').isVisible(), false);
      await requireText(page,'tradeResultRawHeading','Raw FV · used for verdict');
    }

    for (const [piece,visible] of [[298,false],[299,true],[300,true],[301,false]]){
      const pair=[[5000],[3300,3100,piece]];
      const result=await setTrade(page,pair);
      if(old) assert.deepEqual(result,await setTrade(old.page,pair));
      const warning=page.locator('#packageBoundaryStatus .package-adjustment-warning');
      assert.equal(await warning.isVisible(),visible);
      if(visible){
        assert.match(await warning.innerText(),/Near a package cutoff/i);
        const box=await warning.boundingBox();
        assert.ok(box && box.x>=0 && box.x+box.width<=width+1,'Cutoff warning overflows');
      }
    }

    const baselineValues=await page.evaluate(()=>{
      const key='kevin winston',now=playerValueByKey(key),p=PLAYER_DB[key];
      state.A=[{id:'current-able',type:'player',name:'Kevin Winston',pos:p.pos,age:p.age,role:p.role,quoteKind:'canonical',quoteSleeperId:'12588',value:now+300},
               {id:'what-if',type:'player',name:'Test What If',pos:'WR',age:22,role:'Starter',quoteKind:'what-if',value:110}];
      state.B=[{id:'draft-pick',type:'pick',name:'Hypothetical 2027 2nd',value:250}];
      render();
      return [now,sideTotal('A'),sideTotal('B')];
    });
    const refresh=page.getByRole('button',{name:'Refresh saved player values'});
    assert(await refresh.isVisible());
    await refresh.click();
    assert.deepEqual(await page.evaluate(()=>[sideTotal('A'),sideTotal('B'),state.A[0].id,state.A[1].value]),[baselineValues[1]-300,baselineValues[2],'current-able',110]);
    assert.equal(await refresh.isVisible(),false);
    assert.match(await page.locator('#savedQuoteActionStatus').innerText(),/Updated 1 saved player value/);
    
    // Exercise the actual button in the mobile/desktop entry point after a complete trade.
    await page.locator('#resetBtn').click();
    const empty = await page.evaluate(() => [sideTotal('A'),sideTotal('B')]);
    assert.deepEqual(empty,[0,0]);
    assert.equal(await page.locator('#tradeResultAdjusted').isVisible(), false);
    await requireText(page,'tradeResultRawHeading','Raw FV · before adjustment');
    assert.deepEqual(errors,[]);
    if (old) assert.deepEqual(old.errors,[]);
  } finally {
    await page.close();
    if (old) await old.page.close();
  }
}

(async () => {
  const browser = await chromium.launch({
    executablePath:process.env.CHROMIUM_PATH || undefined,
    args:['--no-sandbox']
  });
  try {
    for (const width of [360,1280]) {
      await checkViewport(browser,width);
      console.log('PASS Trade Desk at ' + width + 'px' + (baseline ? ' with verdict/value parity' : ''));
    }
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode=1; });
