const { randomUUID } = require('node:crypto');
const { setTimeout: delay } = require('node:timers/promises');
const { readCommission, sameSheet } = require('./commission.cjs');

const COMMISSION_PATH = '/commission/index.html';
const OFFER_DELAY_MS = 750;
const empty = rows => rows.every(row => row.every(value => !value));

function createCommissionCompanion(page, url, {
  render, renderPointer, renderSurface, now = () => performance.now(), typingDelayMs = 0, pointerTravelMs = 0,
}) {
  const expected = new URL(url);
  const fields = page.locator('#ledger tr');
  const idle = { mode: 'idle', subtitle: 'Watching Commission Desk' };
  const blankRow = ['', '', '', '', ''];
  const documents = new Map();
  let published = '';
  let offer;
  let dismissed;
  let handoff;
  let busy = false;

  function show(state) {
    const next = JSON.stringify(state);
    if (published === next) return;
    published = next;
    render(state);
  }

  async function snapshot() {
    const current = new URL(page.url());
    if (current.origin !== expected.origin || current.pathname !== expected.pathname) return null;
    return page.locator('#workspace').evaluate(workspace => {
      const { view, scenario, revision } = workspace.dataset;
      const body = view === 'message' ? document.querySelector('#email-body').textContent : null;
      const rows = [...workspace.querySelectorAll('#ledger tr')].map(row =>
        [...row.querySelectorAll('input')].map(input => input.value));
      let stored;
      try { stored = JSON.parse(sessionStorage.getItem('commission-sheet-' + scenario)); }
      catch { stored = null; }
      return { key: JSON.stringify([scenario, revision, view, body]), scenario, revision, view, body, rows, stored,
        focused: document.hasFocus() && document.visibilityState === 'visible',
        reviewing: document.querySelector('#import-review').open };
    });
  }

  async function sourcePlan(context) {
    if (context.view === 'message') return readCommission(context.body.split('\n').map((text, index) => ({ text, index })));
    if (context.view !== 'pdf') return null;
    if (!documents.has(context.scenario)) {
      const source = new URL('/api/commission/source/' + context.scenario + '/document', expected.origin);
      const response = await page.request.get(source.href, { timeout: 5000 });
      if (!response.ok()) return null;
      const { pages } = await response.json();
      documents.set(context.scenario, readCommission(pages.flatMap(item => item.lines)));
    }
    return documents.get(context.scenario);
  }

  async function overlay(plan, phase, row = null, col = null) {
    const evidence = plan.evidence.map(line => ({ page: line.page, bounds: line.bounds, index: line.index }));
    return page.evaluate(({ evidence, rows, phase, row, col }) => {
      const viewport = { screenX, screenY, outerHeight, viewportHeight: innerHeight, deviceScale: devicePixelRatio };
      function intersect(box, clip) {
        const x = Math.max(0, box.left, clip.left);
        const y = Math.max(0, box.top, clip.top);
        const width = Math.min(innerWidth, box.right, clip.right) - x;
        const height = Math.min(innerHeight, box.bottom, clip.bottom) - y;
        return width > 1 && height > 1 ? { x, y, width, height } : null;
      }
      function fit(items, padding = 0) {
        if (!items.length) return null;
        return {
          left: Math.min(...items.map(item => item.x)) - padding,
          top: Math.min(...items.map(item => item.y)) - padding,
          right: Math.max(...items.map(item => item.x + item.width)) + padding,
          bottom: Math.max(...items.map(item => item.y + item.height)) + padding,
        };
      }
      const sourceClip = document.querySelector('#mail-content').getBoundingClientRect();
      let source = [];
      if (phase === 'preview') {
        if (evidence[0]?.page) {
          const firstPage = evidence[0].page;
          const image = document.querySelector('#document:not([hidden]) img[data-page="' + firstPage + '"]');
          if (image && evidence.every(line => line.page === firstPage && line.bounds)) {
            const box = image.getBoundingClientRect();
            const area = fit(evidence.map(({ bounds: [x, y, width, height] }) => ({
              x: box.left + x * box.width, y: box.top + y * box.height,
              width: width * box.width, height: height * box.height,
            })), 4);
            source = [intersect(area, sourceClip)].filter(Boolean);
          }
        } else {
          const text = document.querySelector('#message:not([hidden]) #email-body')?.firstChild;
          if (text?.nodeType === Node.TEXT_NODE) {
            const indices = new Set(evidence.map(line => line.index));
            const lines = text.data.split('\n');
            const range = document.createRange();
            let offset = 0;
            const boxes = lines.flatMap((line, index) => {
              const start = offset;
              offset += line.length + 1;
              if (!indices.has(index)) return [];
              range.setStart(text, start);
              range.setEnd(text, start + line.length);
              return [...range.getClientRects()].map(rect => ({ x: rect.x, y: rect.y, width: rect.width, height: rect.height }));
            });
            const area = fit(boxes, 4);
            source = area ? [intersect(area, sourceClip)].filter(Boolean) : [];
          }
        }
      }
      const sheetClip = document.querySelector('.sheet-content').getBoundingClientRect();
      const bounds = [];
      const ghosts = [];
      let active;
      document.querySelectorAll('#ledger tr').forEach((line, i) => {
        if (i >= rows.length || (phase === 'writing' && i !== row)) return;
        line.querySelectorAll('input').forEach((input, j) => {
          const box = input.getBoundingClientRect();
          const clip = intersect(box, sheetClip);
          if (!clip) return;
          bounds.push(clip);
          if (phase === 'preview' && rows[i][j] && clip.width >= box.width - 1 && clip.height >= box.height - 1) {
            ghosts.push({ ...clip, text: rows[i][j] });
          }
          if (i === row && j === col) active = clip;
        });
      });
      const range = fit(bounds);
      return { viewport, phase, source, target: range ? intersect(range, sheetClip) : null, ghosts, active };
    }, { evidence, rows: plan.rows, phase, row, col });
  }

  async function observe() {
    if (busy) return;
    const context = await snapshot();
    if (busy) return;
    if (handoff && context?.key === handoff.key) {
      if (context.reviewing || !sameSheet(context.rows, handoff.expected)) renderSurface({ phase: 'clear' });
      else if (handoff.plan) renderSurface(await overlay(handoff.plan, 'verified'));
      return;
    }

    handoff = undefined;
    if (!context || context.reviewing || context.key === dismissed || !empty(context.rows)) {
      offer = undefined;
      show(idle);
      return;
    }
    const plan = offer?.key === context.key ? offer.plan : await sourcePlan(context);
    if (!plan || plan.rows.length > context.rows.length) {
      offer = undefined;
      show(idle);
      return;
    }
    if (!offer || offer.key !== context.key) {
      offer = { id: randomUUID(), key: context.key, readyAt: now() + OFFER_DELAY_MS, plan };
      show(idle);
    }
    const remaining = offer.readyAt - now();
    if (remaining > 0) return remaining;

    const current = offer;
    const regions = await overlay(plan, 'preview');
    if (busy || offer !== current) return;
    const provenance = context.view === 'pdf'
      ? 'PDF · page ' + plan.evidence[0].page
      : 'Email body';
    show({
      mode: 'offer', id: current.id, orbMode: 'inspect',
      title: 'Stage ' + plan.rows.length + ' commission rows?',
      subtitle: provenance + '  ·  ' + plan.total + ' total',
      detail: 'Stage in the ledger, verify, then hand back for ERP.',
      previewAction: 'Review rows',
      approvalTitle: 'Stage rows',
      preview: ['Policy  /  Policyholder  /  Premium  /  Rate  /  Commission',
        ...plan.rows.map(row => row.map(value => value || '—').join('   ·   '))].join('\n'),
      surface: regions,
    });
  }

  function dismiss(id) {
    if (busy || offer?.id !== id) return;
    dismissed = offer.key;
    offer = undefined;
    show(idle);
  }

  async function approve(id) {
    if (busy || !offer || offer.id !== id || now() < offer.readyAt) return;
    const current = offer;
    const { plan, key } = current;
    offer = undefined;
    busy = true;
    const before = await snapshot().catch(() => null);
    const safe = before?.key === key && before.focused && !before.reviewing && empty(before.rows);
    const expected = before?.rows.map((row, i) => plan.rows[i] ?? blankRow);
    let completed = 0;
    let verified = false;
    const isCurrent = state => state?.key === key && state.focused && !state.reviewing;
    const pointer = cue => renderPointer?.(cue);
    const status = (title, subtitle, orbMode) => show({ mode: 'working', title, subtitle, orbMode });

    try {
      if (!safe) return;
      for (const [i, values] of plan.rows.entries()) {
        const row = fields.nth(i).locator('input');
        const first = row.first();
        const ownState = expected.map((value, j) => j < i ? value : blankRow);
        status('Staging commission rows…', (i + 1) + ' of ' + plan.rows.length + ' · Commission ledger', 'pointer');
        await first.click({ trial: true, timeout: 2000 });
        const rowRegion = await overlay(plan, 'writing', i, 0);
        if (!rowRegion.active) return;
        const { active, viewport } = rowRegion;
        const point = { x: active.x + active.width / 2, y: active.y + active.height / 2, viewport };
        pointer({ phase: 'approach', ...point });
        if (pointerTravelMs) await delay(pointerTravelMs);
        const fresh = await snapshot();
        const latestRegion = await overlay(plan, 'writing', i, 0);
        if (!isCurrent(fresh) || !sameSheet(fresh.rows, ownState)
            || JSON.stringify(latestRegion.active) !== JSON.stringify(active)
            || JSON.stringify(latestRegion.viewport) !== JSON.stringify(viewport)) return;
        pointer({ phase: 'click', ...point });
        await first.click({ timeout: 2000 });
        if (pointerTravelMs) await delay(110);

        status('Staging commission rows…', (i + 1) + ' of ' + plan.rows.length + ' · Commission ledger', 'typing');
        for (const [j, value] of values.entries()) {
          const cell = row.nth(j);
          const currentRegion = await overlay(plan, 'writing', i, j);
          if (!currentRegion.active) return;
          renderSurface(currentRegion);
          const rect = currentRegion.active;
          if (!await cell.evaluate((input, match) => {
            const desk = document.querySelector('#workspace');
            return document.hasFocus() && input === document.activeElement && !input.value
              && desk.dataset.scenario === match.scenario && desk.dataset.revision === match.revision
              && desk.dataset.view === match.view && !document.querySelector('#import-review').open;
          }, { scenario: fresh.scenario, revision: fresh.revision, view: fresh.view })) return;
          pointer({ phase: 'typing', x: rect.x + Math.min(7, rect.width / 2), y: rect.y + rect.height / 2,
            viewport: currentRegion.viewport });
          if (value) await page.keyboard.type(value, { delay: typingDelayMs });
          if (await cell.inputValue() !== value) return;
          if (j < values.length - 1) await page.keyboard.press('Tab');
        }
        completed++;
      }
      status('Verifying the staged rows…', plan.rows.length + ' rows · ' + plan.total + ' total', 'inspect');
      pointer({ phase: 'clear' });
      if (pointerTravelMs) await delay(360);
      const readback = await snapshot();
      verified = isCurrent(readback) && sameSheet(readback.rows, expected) && sameSheet(readback.stored, expected);
    } catch (error) {
      console.error('Commission staging stopped:', error.name);
    } finally {
      pointer({ phase: 'clear' });
      renderSurface({ phase: 'clear' });
      handoff = { key, plan: verified ? plan : null, expected };
      show(verified ? {
        mode: 'handoff', title: 'Your turn', orbMode: 'handoff',
        subtitle: plan.rows.length + ' rows staged and verified · ' + plan.total,
        detail: 'Review ERP import in the commission ledger.',
        surface: await overlay(plan, 'verified').catch(() => null),
      } : {
        mode: 'handoff', title: 'Check the commission ledger', orbMode: 'handoff',
        subtitle: completed + ' of ' + plan.rows.length + ' rows entered',
        detail: 'Review the sheet before continuing.',
      });
      busy = false;
    }
  }

  return { observe, dismiss, approve };
}

module.exports = { COMMISSION_PATH, createCommissionCompanion };
