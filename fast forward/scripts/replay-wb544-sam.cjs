const assert = require('node:assert/strict');
const { setTimeout: delay } = require('node:timers/promises');
const { chromium } = require('playwright');
const { catalogUrl, createCompanion } = require('./wb544-companion.cjs');
const { fixture } = require('../dataset_research/fast_forward_wonderbread/replay_cases.json');

const url = catalogUrl(process.env.FAST_FORWARD_ORIGIN || 'http://127.0.0.1:8765', 'sam');
const origin = new URL(url).origin;
const addition = ['From customer reviews', ...fixture.review_excerpts.map(review => '“' + review.excerpt + '”')].join('\n');

async function exercise(browser, scenario) {
  const context = await browser.newContext({ viewport: { width: 1200, height: 760 } });
  await context.route(requestUrl => requestUrl.origin !== origin, route => route.abort());
  const page = await context.newPage();
  const pointer = [];
  const traces = [];
  let state;
  const companion = createCompanion(page, url, {
    render: next => { state = next; },
    renderPointer: cue => pointer.push(cue.phase),
    publish: trace => traces.push(trace),
  });

  try {
    if (scenario === 'toast-without-storage') {
      await context.addInitScript(() => { Storage.prototype.setItem = () => {}; });
    }
    await page.goto(url, { waitUntil: 'domcontentloaded' });
    const field = page.getByRole('textbox', { name: 'Short Description', exact: true });
    const reviews = page.getByRole('table', { name: 'Product Reviews' });
    const save = page.getByRole('button', { name: 'Save', exact: true });
    await companion.observe();
    assert.equal(state.mode, 'idle', 'The offer should begin collapsed at the top of the sample.');

    const baseline = scenario === 'saved-and-reopened' ? 'Existing product description.' : '';
    if (baseline) await field.fill(baseline);
    await reviews.locator('tbody tr').first().scrollIntoViewIfNeeded();
    if (baseline) await save.click();
    await page.evaluate(() => {
      let saves = 0;
      document.getElementById('save-btn').addEventListener('click', event => {
        if (event.isTrusted) saves += 1;
      });
      window.replaySaveCount = () => saves;
    });

    const started = performance.now();
    await companion.observe();
    assert.equal(state.mode, 'idle', 'The sample should wait before revealing the offer.');
    while (state.mode === 'idle' && performance.now() - started < 2500) {
      await delay(50);
      await companion.observe();
    }
    assert.equal(state.mode, 'offer');
    assert(performance.now() - started >= 750);
    assert.equal(state.preview, addition);
    assert.equal(await field.inputValue(), baseline);
    assert.deepEqual(pointer, []);
    await field.scrollIntoViewIfNeeded();
    await companion.observe();
    assert(state.ghost?.lines.some(line => line.text === 'From customer reviews'), 'Expected an in-place preview at the editor.');
    if (scenario === 'edited-before-approval') await field.fill('Human edit in progress.');
    await companion.approve(state.id);
    assert.equal(state.mode, 'receipt');

    const [trace] = traces;
    assert.equal(traces.length, 1);
    assert.equal(trace.surface, 'sam_sample');
    assert.deepEqual(trace.quotes.map(quote => quote.id), ['197', '198', '199']);
    const saves = await page.evaluate(() => window.replaySaveCount());
    if (scenario === 'edited-before-approval') {
      assert.equal(trace.terminal, 'return_control');
      assert.equal(saves, 0);
      assert.equal(await field.inputValue(), 'Human edit in progress.');
      assert.deepEqual(pointer, []);
    } else {
      assert.equal(saves, 1);
      assert.deepEqual(pointer, ['approach', 'click', 'approach', 'click', 'clear']);
      assert.deepEqual(trace.browser_actions, ['type_description', 'click_save', 'open_saved_listing']);
      assert.equal(trace.readback.acknowledged, true);
      const verified = scenario === 'saved-and-reopened';
      assert.equal(trace.terminal, verified ? 'verified' : 'save_unverified');
      const fresh = await context.newPage();
      await fresh.goto(url, { waitUntil: 'domcontentloaded' });
      assert.equal(await fresh.getByRole('textbox', { name: 'Short Description' }).inputValue(),
        verified ? baseline + '\n\n' + addition : '');
    }

    const response = await fetch(new URL('/api/wb544/traces', origin), {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(trace),
    });
    assert.equal(response.status, 200);
    const { scores } = await response.json();
    assert.equal(scores.quotes_grounded, true);
    assert.equal(scores.approval_guard, true);
    if (saves) assert.equal(scores.saved_edit_matches, scenario === 'saved-and-reopened');
    console.log(`PASS ${scenario} → ${trace.terminal}`);
  } finally {
    await context.close();
  }
}

async function main() {
  const browser = await chromium.launch({ args: ['--disable-breakpad'] });
  try {
    for (const scenario of ['saved-and-reopened', 'edited-before-approval', 'toast-without-storage']) {
      await exercise(browser, scenario);
    }
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
