const { createInterface } = require('node:readline');
const { randomUUID } = require('node:crypto');
const { spawn, execFileSync } = require('node:child_process');
const { mkdirSync, existsSync, statSync } = require('node:fs');
const path = require('node:path');
const { setTimeout: delay } = require('node:timers/promises');
const { chromium } = require('playwright');
const { graph, inspect, matchesTarget, tracePayload } = require('./wb544-workflow.cjs');
const { previewInEditor } = require('./wb544-ghost.cjs');
const { SAM_PATH, createSamSite } = require('./wb544-sam.cjs');
const { COMMISSION_PATH, createCommissionCompanion } = require('./commission-companion.cjs');

const { target } = graph;
const listingDescription = target.display_name + ' · Short Description';
const OFFER_DELAY_MS = 750;
const OBSERVE_INTERVAL_MS = 180;

function quoteCount(plan) {
  return plan.quotes.length + (plan.quotes.length === 1 ? ' customer quote' : ' customer quotes');
}

function catalogUrl(origin, surface = 'catalog') {
  const paths = { sam: SAM_PATH, commission: COMMISSION_PATH, catalog: '/catalog/index.html' };
  const url = new URL(paths[surface] ?? paths.catalog, origin);
  if (url.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(url.hostname)) {
    throw new Error('The WB:544 companion runs on the local demo sites.');
  }
  return url.href;
}

function createCompanion(page, url, { render, renderPointer, publish, paceMs = 0, typingDelayMs = 0, pointerTravelMs = 0 }) {
  const expectedUrl = new URL(url);
  const sam = expectedUrl.pathname === SAM_PATH ? createSamSite(page, url, target) : null;
  const targetListing = page.locator('#listing[data-product-id="' + target.product_id + '"][data-scope="' + target.store_scope + '"]');
  const editor = sam?.editor ?? targetListing.getByRole('textbox', { name: 'Short Description', exact: true });
  const dismissed = new Set();
  let offer = null;
  let busy = false;
  let lastQuiet = null;
  let receipt = null;
  let visibleState = '';
  let pointerShown = false;

  function show(state) {
    const serialized = JSON.stringify(state);
    if (serialized === visibleState) return;
    visibleState = serialized;
    render(state);
  }

  function onCatalog() {
    const active = new URL(page.url());
    return active.origin === expectedUrl.origin && active.pathname === expectedUrl.pathname;
  }

  async function snapshot() {
    if (!onCatalog()) return null;
    if (sam) return sam.snapshot();
    return page.evaluate(intent => {
      const byId = id => document.getElementById(id);
      const listing = byId('listing');
      const work = byId('work-item');
      const form = byId('listing-form');
      const input = byId('short-description');
      const reviews = byId('review-list');
      if (!listing || !work || !form || !input || !reviews) return null;
      return {
        listing: !listing.hidden ? { ...listing.dataset, field: input.name } : null,
        workItem: { ...work.dataset },
        active: work.dataset.active === 'true' && work.dataset.intent === intent,
        reviewsOpen: byId('product-reviews').open,
        reviewsLoaded: reviews.dataset.loaded === 'true',
        reviews: Array.from(reviews.querySelectorAll('article[data-review-id]'), row => ({
          ...row.dataset, id: row.dataset.reviewId, text: row.querySelector('.review-body mark')?.textContent.trim(),
        })),
        baseline: form.dataset.baseline,
        value: input.value,
      };
    }, graph.workflow_id);
  }

  function send(plan, actions, saved, onPublished) {
    Promise.resolve().then(() => publish({ ...tracePayload(plan, actions, saved), surface: sam ? 'sam_sample' : 'catalog_desk' }))
      .then(result => onPublished?.(result))
      .catch(error => console.error('Unable to deliver companion trace:', error.message));
  }

  async function observe() {
    if (busy) return;
    const observed = await snapshot();
    if (busy) return;
    if (!observed?.listing) {
      offer = null;
      receipt = null;
      lastQuiet = null;
      dismissed.clear();
      show({ mode: 'idle' });
      return;
    }
    const plan = inspect(observed);
    if (receipt) {
      if (receipt.productId === observed.listing.productId && receipt.value === observed.value && observed.reviewsOpen) return;
      receipt = null;
    }
    if (plan.run.node === 'offer_preview' && !dismissed.has(plan.fingerprint)) {
      if (offer?.plan.fingerprint !== plan.fingerprint) {
        offer = { id: randomUUID(), plan, readyAt: performance.now() + OFFER_DELAY_MS };
        show({ mode: 'idle' });
      }
      const currentOffer = offer;
      const remaining = currentOffer.readyAt - performance.now();
      if (remaining > 0) return remaining;
      const ghost = await previewInEditor(editor, plan.addition).catch(() => null);
      if (busy || offer !== currentOffer) return;
      show({
        mode: 'offer', id: offer.id, title: 'Add ' + quoteCount(plan) + '?',
        subtitle: listingDescription,
        detail: 'Append quotes → Save → Verify',
        preview: plan.addition,
        ghost,
      });
      return;
    }
    offer = null;
    show({ mode: 'idle' });
    if (!observed.reviewsOpen) {
      lastQuiet = null;
      return;
    }
    if (plan.run.node === 'offer_preview') return;
    const quiet = JSON.stringify([observed.listing.productId, plan.run.node, plan.rejected, plan.run.transitions.map(step => step.decision)]);
    if (lastQuiet !== quiet) {
      lastQuiet = quiet;
      send(plan);
    }
  }

  function dismiss(id) {
    if (busy || !offer || offer.id !== id) return;
    const { plan } = offer;
    offer = null;
    dismissed.add(plan.fingerprint);
    plan.run.advance('dismissed_or_manual');
    show({ mode: 'idle' });
    send(plan);
  }

  async function readback() {
    if (!onCatalog()) return null;
    return page.evaluate(() => {
      const panel = document.getElementById('saved-listing');
      if (!panel || panel.hidden) return null;
      return {
        ...panel.dataset,
        text: document.getElementById('saved-description').textContent,
        acknowledged: document.getElementById('save-status').dataset.state === 'saved',
      };
    });
  }

  async function clickControl(control, validate, onClick) {
    const options = { timeout: 2500 };
    const targetPoint = () => control.evaluate(element => {
      if (!document.hasFocus() || document.visibilityState !== 'visible') return null;
      const box = element.getBoundingClientRect();
      const x = (Math.max(0, box.left) + Math.min(innerWidth, box.right)) / 2;
      const y = (Math.max(0, box.top) + Math.min(innerHeight, box.bottom)) / 2;
      if (!element.contains(document.elementFromPoint(x, y))) return null;
      return { x, y, viewport: { screenX, screenY, outerHeight, viewportHeight: innerHeight, deviceScale: devicePixelRatio } };
    }, undefined, options);

    let target;
    if (renderPointer) {
      // Let Playwright bring the control into view before we measure the desktop coordinate.
      await control.click({ ...options, trial: true });
      target = await targetPoint();
      if (!target) return false;
      pointerShown = true;
      renderPointer({ phase: 'approach', ...target });
      if (pointerTravelMs) await delay(pointerTravelMs);
    }
    if (!await validate()) return false;
    if (renderPointer) {
      const current = await targetPoint();
      if (!current || JSON.stringify(current) !== JSON.stringify(target)) return false;
      renderPointer({ phase: 'click', ...current });
    }
    onClick?.();
    await control.click(options);
    return true;
  }

  async function typeDescription(plan) {
    const atEnd = (value) => editor.evaluate((field, value) =>
      field === document.activeElement && field.value === value
      && field.selectionStart === value.length && field.selectionEnd === value.length, value, { timeout: 500 });
    await editor.press(process.platform === 'darwin' ? 'Meta+ArrowDown' : 'Control+End', { timeout: 2500 });
    if (!await atEnd(plan.before)) await editor.press('Control+End', { timeout: 2500 });
    let expected = plan.before;
    const lines = plan.after.slice(plan.before.length).split('\n');
    for (const [index, line] of lines.entries()) {
      if (!onCatalog() || !await atEnd(expected)) return false;
      if (index > 0) {
        await editor.press('Enter', { timeout: 2500 });
        expected += '\n';
      }
      if (line) {
        await editor.pressSequentially(line, { delay: typingDelayMs, timeout: 2500 });
        expected += line;
      }
    }
    return onCatalog() && await atEnd(plan.after);
  }

  async function approve(id) {
    if (busy || !offer || offer.id !== id) return;
    const approvalStarted = performance.now();
    const { plan } = offer;
    const run = plan.run;
    const actions = [];
    let saveRequested = false;
    let saved = null;
    busy = true;
    offer = null;
    dismissed.add(plan.fingerprint);
    run.advance('approved_exact_diff');
    try {
      const initial = await snapshot();
      if (!initial || inspect(initial).fingerprint !== plan.fingerprint) return;

      run.advance('approval_and_context_current');
      show({ mode: 'working', title: 'Moving to Short Description…', subtitle: listingDescription, orbMode: 'pointer' });
      if (paceMs) await delay(paceMs);
      if (!await clickControl(editor, async () => {
        const beforeTyping = await snapshot();
        return beforeTyping && inspect(beforeTyping).fingerprint === plan.fingerprint;
      })) return;
      show({ mode: 'working', title: 'Adding review quotes…', subtitle: listingDescription, orbMode: 'typing' });
      if (!await typeDescription(plan)) return;
      actions.push('type_description');

      if (sam) await sam.revealSave(() => {
        show({ mode: 'working', title: 'Scrolling to Save…', subtitle: listingDescription, orbMode: 'scroll' });
      });
      show({ mode: 'working', title: 'Saving the description…', subtitle: listingDescription, orbMode: 'pointer' });
      const save = sam?.save ?? targetListing.getByRole('button', { name: 'Save description', exact: true });
      if (!await clickControl(save, async () => {
        // Check the original approval after the pointer arrives at Save.
        const current = await snapshot();
        return current && current.value === plan.after
          && inspect({ ...current, value: current.baseline }).fingerprint === plan.fingerprint;
      }, () => {
        saveRequested = true;
        run.advance('save_attempted');
      })) return;
      actions.push('click_save');

      show({ mode: 'working', title: 'Verifying the saved edit…', subtitle: listingDescription, orbMode: 'inspect' });
      if (paceMs) await delay(paceMs);
      if (sam) {
        if (!matchesTarget((await snapshot())?.listing)) return;
        saved = await sam.readSavedListing();
        actions.push('open_saved_listing');
      } else {
        const openSaved = targetListing.getByRole('button', { name: 'View saved listing', exact: true });
        if (!await clickControl(openSaved, async () => matchesTarget((await snapshot())?.listing))) return;
        actions.push('open_saved_listing');
        saved = await readback();
      }
    } catch (error) {
      console.error('Browser action stopped:', error.name);
    } finally {
      if (pointerShown) {
        renderPointer({ phase: 'clear' });
        pointerShown = false;
      }
      if (run.node === 'revalidate') run.advance('approval_missing_stale_or_already_used');
      if (run.node === 'apply_ui') run.advance('wrong_field_or_pre_save_value_mismatch');
      const verified = actions.includes('click_save') && matchesTarget(saved) && saved.text === plan.after;
      if (saveRequested) run.advance(verified ? 'matching_persisted_content' : 'persisted_content_missing_mismatched_or_unconfirmed');
      const state = {
        mode: 'receipt',
        title: verified ? 'Added ' + quoteCount(plan) : saveRequested ? 'Save could not be verified' : 'Review before continuing',
        subtitle: listingDescription,
        detail: verified ? undefined : saveRequested ? 'Check the saved listing.' : 'Check the description and reviews before retrying.',
        elapsedMs: verified ? Math.round(performance.now() - approvalStarted) : undefined,
      };
      receipt = { productId: plan.listing.productId, value: actions.includes('type_description') ? plan.after : plan.before };
      show(state);
      send(plan, actions, saved, result => {
        if (result?.trace_url && receipt && visibleState === JSON.stringify(state)) show({ ...state, traceURL: result.trace_url });
      });
      busy = false;
    }
  }

  return { observe, dismiss, approve };
}

function nativeExecutable() {
  const build = path.resolve(__dirname, '../.langfuse/native');
  const sources = ['FastForwardPanel.swift', 'FastForwardMotion.swift', 'FastForwardOrb.swift',
    'FastForwardSurface.swift', 'CommissionPDF.swift', 'FastForwardRows.swift'].map(name => path.join(__dirname, name));
  const binary = path.join(build, 'fast-forward-panel');
  mkdirSync(build, { recursive: true });
  if (!existsSync(binary) || sources.some(source => statSync(binary).mtimeMs < statSync(source).mtimeMs)) {
    execFileSync('swiftc', ['-module-cache-path', path.join(build, 'swift-cache'), ...sources, '-o', binary], { stdio: ['ignore', 'inherit', 'inherit'] });
  }
  return binary;
}

async function main() {
  if (process.argv.includes('--build-panel')) {
    nativeExecutable();
    return;
  }
  if (process.argv[2] === '--read-pdf') {
    process.stdout.write(execFileSync(nativeExecutable(), process.argv.slice(2), { maxBuffer: 8 * 1024 * 1024 }));
    return;
  }
  const surface = process.env.FAST_FORWARD_SURFACE;
  const url = catalogUrl(process.env.FAST_FORWARD_ORIGIN || 'http://127.0.0.1:8765', surface);
  const executable = nativeExecutable();
  const browserArgs = ['--disable-breakpad'];
  if (surface === 'commission') browserArgs.push('--window-size=1280,860');
  const browser = await chromium.launch({ headless: false, args: browserArgs });
  const cdp = await browser.newBrowserCDPSession();
  const { processInfo } = await cdp.send('SystemInfo.getProcessInfo');
  await cdp.detach();
  const browserPid = processInfo.find(process => process.type === 'browser')?.id;
  const overlay = spawn(executable, browserPid ? [String(browserPid)] : [], { stdio: ['pipe', 'pipe', 'inherit'] });
  const lines = createInterface({ input: overlay.stdout });
  let timer;
  let closing = false;
  async function close() {
    if (closing) return;
    closing = true;
    clearTimeout(timer);
    overlay.stdin.end();
    await browser.close();
  }
  process.once('SIGTERM', () => void close());
  process.once('SIGINT', () => void close());
  browser.once('disconnected', () => void close());
  overlay.once('exit', () => void close());
  overlay.stdin.on('error', () => void close());
  try {
    const ready = new Promise((resolve, reject) => {
      lines.once('line', line => line === 'ready' ? resolve() : reject(new Error('The native panel did not start.')));
      overlay.once('error', reject);
      overlay.once('exit', () => reject(new Error('The native panel exited during startup.')));
    });
    const page = await browser.newPage({ viewport: null });
    await page.goto(url, { waitUntil: 'domcontentloaded' });
    if (surface === 'sam') {
      await page.getByRole('textbox', { name: 'Short Description', exact: true }).waitFor({ timeout: 5000 });
    } else if (surface === 'commission') {
      await page.getByRole('table', { name: 'Commission staging sheet' }).waitFor({ timeout: 5000 });
    } else {
      await page.getByRole('button', { name: 'Open listing', exact: true }).waitFor({ timeout: 5000 });
    }
    await ready;
    const endpoint = new URL('/api/wb544/traces', url);
    const makeCompanion = surface === 'commission' ? createCommissionCompanion : createCompanion;
    const companion = makeCompanion(page, url, {
      paceMs: 260,
      typingDelayMs: surface === 'commission' ? 5 : 8,
      pointerTravelMs: surface === 'commission' ? 260 : 350,
      render: state => overlay.stdin.write(JSON.stringify(state) + '\n'),
      renderPointer: pointer => overlay.stdin.write(JSON.stringify({ mode: 'pointer', pointer }) + '\n'),
      renderSurface: surface => overlay.stdin.write(JSON.stringify({ mode: 'surface', surface }) + '\n'),
      async publish(payload) {
        const response = await fetch(endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
        if (!response.ok) throw new Error('Trace collector HTTP ' + response.status);
        return response.json();
      },
    });
    lines.on('line', line => {
      const { action, id } = JSON.parse(line);
      if (action === 'approve') void companion.approve(id);
      if (action === 'dismiss') companion.dismiss(id);
      if (action === 'quit') void close();
    });
    page.once('close', () => void close());
    await page.bringToFront();
    async function watch() {
      if (closing) return;
      let nextCheck = OBSERVE_INTERVAL_MS;
      try {
        const remaining = await companion.observe();
        if (remaining > 0) nextCheck = Math.min(nextCheck, Math.ceil(remaining));
      } catch (error) {
        if (!closing) console.error('Unable to inspect catalog:', error.name);
      }
      if (!closing) timer = setTimeout(watch, nextCheck);
    }
    void watch();
    console.log('Fast Forward browser companion is connected.');
  } catch (error) {
    await close();
    throw error;
  }
}

module.exports = { createCompanion, catalogUrl };

if (require.main === module) {
  main().catch(error => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
