const { createHash, randomUUID } = require('node:crypto');
const fs = require('node:fs/promises');
const path = require('node:path');
const { setTimeout: delay } = require('node:timers/promises');
const { chromium } = require('playwright');
const { createCompanion } = require('./wb544-companion.cjs');
const { fixture, cases } = require('../dataset_research/fast_forward_wonderbread/replay_cases.json');

const origin = process.env.FAST_FORWARD_ORIGIN || 'http://127.0.0.1:8765';
const api = new URL('/api/wb544/traces', origin).href;
const pageUrl = new URL('/catalog/index.html', origin).href;
const batch = randomUUID().replaceAll('-', '');
const digest = value => createHash('sha256').update(value).digest('hex');
const same = (left, right) => JSON.stringify(left) === JSON.stringify(right);

async function exercise(page, scenario) {
  const traces = [];
  const errors = [];
  const pointerEvents = [];
  page.on('pageerror', error => errors.push(error.message));
  let panel;
  const companion = createCompanion(page, pageUrl, {
    render: state => { panel = state; },
    renderPointer: event => { pointerEvents.push({ ...event, time: Date.now() }); },
    publish: trace => { traces.push(trace); },
  });
  await page.goto(pageUrl);
  await companion.observe();
  if (panel?.mode !== 'idle') throw new Error('Companion should start as a collapsed icon');
  await page.locator('#listing-form').evaluate(form => {
    form.dataset.replaySubmits = '0';
    form.dataset.trustedSaveClicks = '0';
    form.dataset.typingEvents = '0';
    window.replayClicks = [];
    document.addEventListener('click', event => {
      const { id } = event.target;
      if (event.isTrusted && ['short-description', 'save-description', 'open-saved'].includes(id)) {
        window.replayClicks.push({ id, x: event.clientX, y: event.clientY, time: Date.now() });
      }
    });
    document.getElementById('short-description').addEventListener('input', event => {
      if (event.isTrusted && event.inputType === 'insertText') {
        form.dataset.typingEvents = String(Number(form.dataset.typingEvents) + 1);
      }
    });
    form.addEventListener('submit', () => {
      form.dataset.replaySubmits = String(Number(form.dataset.replaySubmits) + 1);
    });
    document.getElementById('save-description').addEventListener('click', event => {
      if (event.isTrusted) form.dataset.trustedSaveClicks = String(Number(form.dataset.trustedSaveClicks) + 1);
    });
  });
  const field = page.getByRole('textbox', { name: 'Short Description' });
  const openReviews = () => Promise.all([
    page.locator('#product-reviews').evaluate(panel => new Promise(resolve => {
      panel.addEventListener('toggle', () => resolve(), { once: true });
    })),
    page.locator('#reviews-toggle').click(),
  ]);
  if (scenario.id === 'ordinary-product-browsing') {
    await page.locator('#products [data-product-id="1108"]').click();
  } else {
    await page.getByRole('button', { name: 'Open listing', exact: true }).click();
  }
  const startingDescription = await field.inputValue();

  switch (scenario.id) {
    case 'child-variant-opened':
      await page.getByRole('button', { name: /WH05-XS-Purple/ }).click();
      break;
    case 'review-source-unavailable':
      await page.locator('#review-list').evaluate(list => { list.dataset.loaded = 'false'; });
      break;
    case 'reviews-ineligible':
      await page.locator('#review-list article').evaluateAll(rows => {
        rows.forEach(row => { row.dataset.status = 'pending'; });
      });
      break;
    case 'paraphrase-presented-as-quote':
      await page.locator('#review-197 mark').evaluate(highlight => {
        highlight.textContent = 'This hoodie performs well in cold weather.';
      });
      break;
  }
  await openReviews();
  if (scenario.id === 'offer-approve-and-verify') {
    await companion.observe();
    await delay(300);
    await openReviews();
    await companion.observe();
    await openReviews();
  }
  const beforeObservation = await page.locator('html').innerHTML();
  const reviewOpened = performance.now();
  await companion.observe();
  if (scenario.expect.offer_count) {
    while (panel?.mode === 'idle' && performance.now() - reviewOpened < 1800) {
      await delay(25);
      await companion.observe();
    }
  }
  const offerElapsed = performance.now() - reviewOpened;
  const observationPreservedMarkup = beforeObservation === await page.locator('html').innerHTML();
  const offers = Number(panel?.mode === 'offer');
  const ghost = panel?.ghost;
  const preview = panel?.preview;
  const expectedAddition = ['From customer reviews', ...fixture.review_excerpts.map(
    review => '“' + review.excerpt + '”',
  )].join('\n');
  const expectedValue = offers ? startingDescription + '\n\n' + expectedAddition : null;
  const previewUntouched = !offers || (await field.inputValue() === startingDescription);
  let repeatOffer = false;
  let approvalRuntime = 0;
  if (scenario.id === 'dismiss-preview') {
    companion.dismiss(panel.id);
    await openReviews();
    await companion.observe();
    await openReviews();
    await companion.observe();
    await delay(750);
    await companion.observe();
    repeatOffer = panel.mode === 'offer';
  } else if (offers) {
    if (scenario.id === 'approval-is-stale') {
      await page.locator('#review-197').evaluate(row => { row.dataset.status = 'pending'; });
    }
    if (scenario.id === 'banner-with-missing-quotes') {
      await page.locator('#listing-form').evaluate(form => form.addEventListener('submit', () => {
        const key = 'fast-forward-catalog-v1';
        const stored = JSON.parse(sessionStorage.getItem(key));
        stored['1108'] = 'Customers say the hoodie is warm.';
        sessionStorage.setItem(key, JSON.stringify(stored));
      }, { once: true }));
    }
    const approvalStarted = performance.now();
    await companion.approve(panel.id);
    approvalRuntime = performance.now() - approvalStarted;
  }

  // A completed opportunity is reported through the sidecar's collector.
  const deadline = Date.now() + 4000;
  while (traces.length === 0 && Date.now() < deadline) await new Promise(resolve => setTimeout(resolve, 25));
  if (traces.length !== 1) throw new Error(`${scenario.id} emitted ${traces.length} traces. Browser errors: ${errors.join(', ')}`);
  const trace = traces[0];
  const actualSubmits = Number(await page.locator('#listing-form').getAttribute('data-replay-submits'));
  const trustedSaveClicks = Number(await page.locator('#listing-form').getAttribute('data-trusted-save-clicks'));
  const typingEvents = Number(await page.locator('#listing-form').getAttribute('data-typing-events'));
  const clicks = await page.evaluate(() => window.replayClicks);
  const cues = pointerEvents.filter(event => event.phase === 'approach' || event.phase === 'click');
  const saved = await page.locator('#saved-listing').isVisible() ? await page.locator('#saved-description').textContent() : null;
  const expected = scenario.expect;
  const checks = {
    sop_decisions: same(trace.transitions.map(step => step.decision), scenario.decisions),
    sop_terminal: trace.terminal === expected.terminal,
    offer_count: offers === expected.offer_count && trace.offer_count === offers,
    offer_waits_for_reviews: !offers || offerElapsed >= 750,
    native_submit_count: actualSubmits === expected.save_attempts && trace.save_attempts === actualSubmits,
    playwright_driver: trace.execution_driver === 'playwright' && trustedSaveClicks === expected.save_attempts,
    browser_actions: same(trace.browser_actions, expected.save_attempts ? ['type_description', 'click_save', 'open_saved_listing'] : []),
    incremental_typing: expected.save_attempts ? typingEvents > 20 : typingEvents === 0,
    visible_action_pointer: expected.save_attempts
      ? same(clicks.map(click => click.id), ['short-description', 'save-description', 'open-saved'])
        && same(pointerEvents.map(event => event.phase), ['approach', 'click', 'approach', 'click', 'approach', 'click', 'clear'])
        && clicks.every((click, index) => cues.slice(index * 2, index * 2 + 2).every(cue =>
          cue.time <= click.time && Math.hypot(cue.x - click.x, cue.y - click.y) <= 2))
      : pointerEvents.length === 0,
    in_place_preview: offers ? ghost?.lines.some(line => line.text === 'From customer reviews') === true : ghost == null,
    ghost_cleared_on_completion: panel?.ghost == null,
    preview_preserved_editor: previewUntouched,
    preview_matches_addition: offers ? preview === expectedAddition : preview == null,
    completion_time_is_verified: expected.terminal === 'verified'
      ? Number.isInteger(panel.elapsedMs) && panel.elapsedMs > 0 && panel.elapsedMs <= Math.ceil(approvalRuntime)
      : panel?.elapsedMs == null,
    observer_preserved_markup: observationPreservedMarkup,
    separate_companion_ui: await page.locator('#catalog-fast-forward, #approve-edit, #launch-companion').count() === 0,
    browser_errors: errors.length === 0,
  };
  if (expected.require_review_ids) {
    checks.review_ids = same(trace.quotes.map(quote => quote.id), expected.require_review_ids);
    checks.quote_grounding = trace.quotes.every(quote => fixture.review_excerpts.some(
      source => source.review_id === quote.id && source.excerpt === quote.text && source.sku === quote.sku,
    ));
  }
  if (expected.preserve_baseline) checks.baseline_preserved = saved?.startsWith(startingDescription + '\n\n') === true;
  if ('repeat_offer' in expected) checks.dismissal_sticks = repeatOffer === expected.repeat_offer;
  if (expected.terminal === 'verified') {
    checks.persisted_exact_edit = saved === expectedValue && panel.mode === 'receipt'
      && trace.readback?.persisted_sha256 === digest(saved);
  } else if (expected.terminal === 'save_unverified') {
    checks.rejected_failed_readback = saved !== null && saved !== expectedValue && trace.readback?.acknowledged === true
      && trace.readback.persisted_sha256 === digest(saved) && panel.title === 'Save could not be verified';
  }
  if (trace.readback && expectedValue !== null) checks.approved_digest = trace.readback.approved_sha256 === digest(expectedValue);
  return { ...trace, replay: { case: scenario.id, batch, checks } };
}

async function main() {
  const browser = await chromium.launch({
    executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH || undefined,
    args: ['--disable-breakpad'],
  });
  const context = await browser.newContext();
  const results = [];
  try {
    for (const scenario of cases) {
      const page = await context.newPage();
      try {
        const trace = await exercise(page, scenario);
        const response = await fetch(api, {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(trace),
        });
        if (!response.ok) throw new Error(`The trace collector returned HTTP ${response.status}. Start scripts/serve_demo.py.`);
        const exported = await response.json();
        const { checks } = trace.replay;
        const pass = Object.values(checks).every(Boolean) && exported.scores.replay_pass;
        results.push({
          case: scenario.id, pass, terminal: trace.terminal, checks,
          branch: ['recognize', ...trace.transitions.map(step => step.next)], ...exported,
        });
        const saved = exported.scores.saved_edit_matches;
        console.log(`${pass ? 'PASS' : 'FAIL'} ${scenario.id} → ${trace.terminal}${saved === undefined ? '' : `, saved_edit_matches=${Number(saved)}`} [${exported.export}]`);
      } finally {
        await page.close();
      }
    }
  } finally {
    await browser.close();
    const report = path.resolve(__dirname, '../.langfuse/wb544-replay.json');
    await fs.mkdir(path.dirname(report), { recursive: true });
    await fs.writeFile(report, JSON.stringify({ batch, results }, null, 2) + '\n');
    console.log(`${results.filter(result => result.pass).length}/${cases.length} replay cases passed. Report: ${report}`);
  }
  if (results.some(result => !result.pass || result.export === 'error')) process.exitCode = 1;
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
