const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const { COMMISSION_PATH, createCommissionCompanion } = require('./commission-companion.cjs');

const url = new URL(COMMISSION_PATH, process.env.FAST_FORWARD_ORIGIN || 'http://127.0.0.1:8765');

async function exercise(browser, scenario, variant) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  let state;
  let time = 0;
  let surface;
  const pointer = [];
  const companion = createCommissionCompanion(page, url, {
    render: next => { state = next; },
    renderSurface: next => { surface = next; },
    renderPointer: cue => pointer.push(cue.phase),
    now: () => time,
  });
  const first = page.getByRole('textbox', { name: 'Policy number, row 1', exact: true });
  const erp = page.getByRole('button', { name: 'Review ERP import', exact: true });
  try {
    if (variant === 'storage unavailable') await page.addInitScript(() => { Storage.prototype.setItem = () => {}; });
    await page.goto(url.href + '?case=' + scenario);
    await companion.observe();
    assert.equal(state.mode, 'idle');
    await page.locator('#message-link').click();
    if (scenario !== '06') {
      await companion.observe();
      assert.equal(state.mode, 'idle', 'The email alone should not trigger the attachment flow');
      await page.getByRole('button', { name: 'Open attachment' }).click();
      await page.getByRole('img', { name: 'Attachment, page 1' }).waitFor();
    }
    await companion.observe();
    time = 749;
    await companion.observe();
    assert.equal(state.mode, 'idle');
    time = 750;
    await companion.observe();
    if (scenario === '08') {
      assert.equal(state.mode, 'idle');
      assert.deepEqual(pointer, []);
      assert.equal(await first.inputValue(), '');
      return;
    }
    const isPDF = scenario === '05';
    const rowCount = isPDF ? 8 : 5;
    const total = isPDF ? '$1,008.32' : '$562.75';
    assert.equal(state.mode, 'offer');
    assert.equal(state.title, 'Stage ' + rowCount + ' commission rows?');
    assert(state.subtitle.includes(total));
    assert(state.surface.source[0]?.height > 0);
    assert(state.surface.target.width > 0);
    assert.equal(state.surface.ghosts.length, isPDF ? 40 : 15);
    assert.equal(await first.inputValue(), '');
    assert(await erp.isDisabled());
    assert.deepEqual(pointer, []);
    if (variant === 'stage PDF') {
      const initialY = state.surface.source[0].y;
      await page.locator('#mail-content').evaluate(mail => { mail.scrollTop += 45; });
      await companion.observe();
      assert(state.surface.source[0].y < initialY, 'The native source cue should follow scroll geometry');
    }
    const approval = state.id;
    if (variant === 'dismissed') {
      companion.dismiss(approval);
      await companion.observe();
      await companion.approve(approval);
      assert.equal(state.mode, 'idle');
      assert.equal(await first.inputValue(), '');
      return;
    }
    if (variant === 'stale approval') await first.fill('Human edit');
    await companion.approve(approval);
    assert.equal(state.mode, 'handoff');
    assert.equal(state.orbMode, 'handoff');
    assert.equal(await page.locator('#import-review').evaluate(dialog => dialog.open), false);
    await companion.approve(approval);
    if (variant === 'stale approval') {
      assert.equal(state.title, 'Check the commission ledger');
      assert.equal(await first.inputValue(), 'Human edit');
      assert(!pointer.includes('click'));
      return;
    }
    assert.equal(await first.inputValue(), isPDF ? 'STM-61083' : 'HI-407183');
    assert.equal(pointer.filter(phase => phase === 'click').length, rowCount);
    assert.equal(pointer.filter(phase => phase === 'typing').length, rowCount * 5);
    assert.equal(surface.phase, 'clear');
    if (variant === 'storage unavailable') {
      assert.equal(state.title, 'Check the commission ledger');
      return;
    }
    assert.equal(state.title, 'Your turn');
    assert.equal(state.surface.phase, 'verified');
    assert(state.subtitle.includes(total));
    assert(await erp.isEnabled());
    await page.reload();
    assert.equal(await first.inputValue(), isPDF ? 'STM-61083' : 'HI-407183');
    if (!isPDF) assert.equal(await page.getByRole('textbox', { name: 'Premium, row 1', exact: true }).inputValue(), '');
  } finally {
    await page.context().close();
  }
}

async function main() {
  const browser = await chromium.launch();
  try {
    for (const [scenario, variant] of [
      ['05', 'stage PDF'], ['06', 'stage inline figures'], ['08', 'brochure stays quiet'],
      ['05', 'dismissed'], ['05', 'stale approval'], ['05', 'storage unavailable'],
    ]) {
      await exercise(browser, scenario, variant);
      console.log('PASS ' + variant);
    }
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
