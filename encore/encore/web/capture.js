// Encore capture: reports what the person (or the agent) does on the page.
// Injected into every document by encore/browser.py. See docs/contracts.md.
(() => {
  'use strict';
  if (window.__encoreCaptureInstalled) return;
  window.__encoreCaptureInstalled = true;
  if (window.top !== window) return; // top frame only
  if (location.href === 'about:blank') return;

  const ROOT = '#encore-root';
  const TYPING_MS = 1500; // "typing" = a keystroke this recently, focus in a text field
  const DEBOUNCE_MS = 300; // input events, per element
  const QUIET_MS = 40; // wait this long after the event / last DOM change before reading facts
  const MAX_WAIT_MS = 400;
  const LOAD_QUIET_MS = 120;
  const LOAD_MAX_WAIT_MS = 2000;
  const SCROLL_SETTLE_MS = 350; // scrolling has stopped after this long without a scroll event
  const NAME_MAX = 80;
  const TEXT_MAX = 3000;

  let lastKeyAt = -Infinity;
  let lastMutationAt = performance.now();

  // The acting flag survives navigations inside the same tab.
  try {
    if (sessionStorage.getItem('__encoreActing') === '1') window.__encoreActing = true;
  } catch (e) { /* storage unavailable */ }

  // ---------------------------------------------------------------- helpers

  const isEl = (n) => !!n && n.nodeType === 1;
  const inOverlay = (n) => {
    const el = isEl(n) ? n : n && n.parentElement;
    return !!(el && el.closest && el.closest(ROOT));
  };
  const clean = (s) => String(s == null ? '' : s).replace(/\s+/g, ' ').trim();
  const clip = (s, n) => (s.length > n ? s.slice(0, n) : s);
  const attr = (el, name) => (el.getAttribute(name) == null ? '' : String(el.getAttribute(name)));
  const text = (el) => String(el.innerText == null ? el.textContent || '' : el.innerText).trim();
  const actorNow = () => (window.__encoreActing ? 'agent' : 'user');

  function visible(el) {
    if (!isEl(el) || !el.isConnected) return false;
    if (el.closest('[hidden]')) return false;
    // Content of a closed <details> still reports client rects in Chromium, so rule it out explicitly.
    const closed = el.closest('details:not([open])');
    if (closed) {
      const summary = el.closest('summary');
      if (!(summary && summary.parentElement === closed)) return false;
    }
    if (el.checkVisibility && !el.checkVisibility()) return false;
    if (el.getClientRects().length === 0) return false;
    return getComputedStyle(el).visibility !== 'hidden';
  }

  function inputType(el) {
    return (el.getAttribute('type') || 'text').toLowerCase();
  }

  function isField(el) {
    if (!isEl(el)) return false;
    const tag = el.tagName;
    return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || el.isContentEditable;
  }

  const NON_TEXT_INPUTS = ['checkbox', 'radio', 'button', 'submit', 'reset', 'file', 'image', 'range', 'color', 'hidden'];

  function isTextEntry(el) {
    if (!isEl(el)) return false;
    if (el.isContentEditable || el.tagName === 'TEXTAREA') return true;
    return el.tagName === 'INPUT' && !NON_TEXT_INPUTS.includes(inputType(el));
  }

  function isTyping() {
    return isTextEntry(document.activeElement) && performance.now() - lastKeyAt < TYPING_MS;
  }

  // Accessible name: aria-label, associated label, own text, then placeholder/name/id.
  function nameOf(el) {
    if (!isEl(el) || el === document.body || el === document.documentElement) return '';
    let n = clean(el.getAttribute('aria-label'));
    if (n) return clip(n, NAME_MAX);
    const ids = el.getAttribute('aria-labelledby');
    if (ids) {
      n = clean(ids.split(/\s+/).map((id) => {
        const ref = document.getElementById(id);
        return ref ? ref.innerText || ref.textContent : '';
      }).join(' '));
      if (n) return clip(n, NAME_MAX);
    }
    if (el.labels && el.labels.length) {
      n = clean(Array.prototype.map.call(el.labels, (l) => l.innerText || l.textContent).join(' '));
      if (n) return clip(n, NAME_MAX);
    }
    if (el.tagName === 'INPUT' && ['button', 'submit', 'reset'].includes(inputType(el))) {
      n = clean(el.value);
      if (n) return clip(n, NAME_MAX);
    }
    if (!isField(el)) {
      n = clean(el.innerText || el.textContent);
      if (n) return clip(n, NAME_MAX);
    }
    n = clean(el.getAttribute('placeholder') || el.getAttribute('alt') || el.getAttribute('title') ||
      el.getAttribute('name') || el.id);
    return clip(n, NAME_MAX);
  }

  const TAG_ROLES = {
    button: 'button', summary: 'button', textarea: 'textbox', img: 'img', option: 'option',
    h1: 'heading', h2: 'heading', h3: 'heading', h4: 'heading', h5: 'heading', h6: 'heading',
    ul: 'list', ol: 'list', li: 'listitem', table: 'table', tr: 'row', td: 'cell', th: 'columnheader',
    nav: 'navigation', main: 'main', form: 'form', label: 'label', p: 'paragraph', body: 'document',
  };
  const INPUT_ROLES = {
    checkbox: 'checkbox', radio: 'radio', button: 'button', submit: 'button', reset: 'button',
    image: 'button', range: 'slider', number: 'spinbutton', search: 'searchbox',
  };

  function roleOf(el) {
    if (!isEl(el)) return '';
    const explicit = clean(el.getAttribute('role'));
    if (explicit) return explicit.split(' ')[0];
    const tag = el.tagName.toLowerCase();
    if (tag === 'a') return el.hasAttribute('href') ? 'link' : 'generic';
    if (tag === 'input') return INPUT_ROLES[inputType(el)] || 'textbox';
    if (tag === 'select') return el.multiple || el.size > 1 ? 'listbox' : 'combobox';
    if (TAG_ROLES[tag]) return TAG_ROLES[tag];
    return el.isContentEditable ? 'textbox' : 'generic';
  }

  const cssEscape = (s) => (window.CSS && CSS.escape ? CSS.escape(s) : String(s).replace(/[^\w-]/g, '\\$&'));
  const attrSel = (name, value) => '[' + name + '="' + String(value).replace(/["\\]/g, '\\$&') + '"]';

  // Short CSS path: the id if there is one, else the shortest unique path upwards.
  function selectorOf(el) {
    if (!isEl(el)) return '';
    if (el.id) return '#' + cssEscape(el.id);
    const parts = [];
    let cur = el;
    while (isEl(cur) && cur !== document.documentElement) {
      if (cur === document.body) { parts.unshift('body'); break; }
      if (cur.id) { parts.unshift('#' + cssEscape(cur.id)); break; }
      let part = cur.tagName.toLowerCase();
      const region = cur.getAttribute('data-encore');
      const reviewId = cur.getAttribute('data-review-id');
      if (region) part += attrSel('data-encore', region);
      if (reviewId) part += attrSel('data-review-id', reviewId);
      const parent = cur.parentElement;
      if (parent && !reviewId) {
        const same = Array.prototype.filter.call(parent.children, (c) => c.tagName === cur.tagName);
        if (same.length > 1) part += ':nth-of-type(' + (same.indexOf(cur) + 1) + ')';
      }
      parts.unshift(part);
      try {
        if (document.querySelectorAll(parts.join(' > ')).length === 1) break;
      } catch (e) { /* keep walking */ }
      cur = parent;
    }
    return parts.join(' > ');
  }

  function valueOf(el) {
    if (!isEl(el)) return null;
    const tag = el.tagName;
    if (tag === 'INPUT') {
      const type = inputType(el);
      if (type === 'password' || type === 'file') return null;
      if (type === 'checkbox') return el.checked ? 'true' : 'false';
      return String(el.value);
    }
    if (tag === 'TEXTAREA' || tag === 'SELECT') return String(el.value);
    if (el.isContentEditable) return String(el.innerText);
    return null;
  }

  // ------------------------------------------------------------------ facts

  function firstVisible(selector) {
    const found = document.querySelectorAll(selector);
    for (let i = 0; i < found.length; i++) {
      if (!inOverlay(found[i]) && visible(found[i])) return found[i];
    }
    return null;
  }

  function productName(el) {
    const named = el.querySelector('[data-encore="product-name"], h1, h2, h3');
    const raw = text(named && visible(named) ? named : el);
    return clip(clean(raw.split('\n')[0]), 200);
  }

  function visibleText() {
    const body = document.body;
    if (!body) return '';
    const root = document.querySelector(ROOT);
    if (!root || !body.contains(root)) return body.innerText || '';
    // The overlay sits inside <body>: read around it.
    const out = [];
    body.childNodes.forEach((node) => {
      if (node === root) return;
      if (node.nodeType === 3) {
        const t = node.textContent.trim();
        if (t) out.push(t);
      } else if (isEl(node) && !node.contains(root)) {
        if (/^(SCRIPT|STYLE|TEMPLATE|NOSCRIPT)$/.test(node.tagName)) return;
        if (getComputedStyle(node).display === 'none') return;
        const t = (node.innerText || '').trim();
        if (t) out.push(t);
      }
    });
    return out.join('\n');
  }

  function facts() {
    const request = firstVisible('[data-encore="request"]');
    const product = firstVisible('[data-encore="product"]');
    const shortDescription = firstVisible('[data-encore="short-description"]');
    const notice = firstVisible('[data-encore="notice"]');

    const reviews = [];
    document.querySelectorAll('[data-encore="review"]').forEach((row) => {
      if (inOverlay(row) || !visible(row)) return;
      const body = row.querySelector('[data-encore="review-text"]');
      const author = row.querySelector('[data-encore="review-author"]');
      reviews.push({
        id: attr(row, 'data-review-id'),
        status: attr(row, 'data-status'),
        product_id: attr(row, 'data-product-id'),
        author: author ? text(author) : '',
        text: body ? text(body) : '',
      });
    });

    let active = null;
    const focused = document.activeElement;
    if (focused && focused !== document.body && focused !== document.documentElement && !inOverlay(focused)) {
      active = { name: nameOf(focused), role: roleOf(focused), selector: selectorOf(focused) };
    }

    return {
      request: request ? text(request) || null : null,
      product: product
        ? { id: attr(product, 'data-product-id'), sku: attr(product, 'data-sku'), name: productName(product) }
        : null,
      reviews: reviews,
      short_description: shortDescription
        ? String('value' in shortDescription ? shortDescription.value : text(shortDescription))
        : null,
      notice: notice ? text(notice) || null : null,
      active: active,
      url: location.href,
      title: document.title,
      visible_text: clip(visibleText(), TEXT_MAX),
      // What the page itself says is on screen, when it offers that (the finance desk does).
      context: (() => {
        try {
          return typeof window.__encoreContext === 'function' ? window.__encoreContext() : null;
        } catch (e) {
          return null;
        }
      })(),
    };
  }

  window.__encoreFacts = facts;

  function safeFacts() {
    try {
      return facts();
    } catch (e) {
      return { error: String(e), url: location.href, title: document.title };
    }
  }

  // ---------------------------------------------------------------- sending
  //
  // What was acted on (name, selector, position, actor) is read when the event
  // happens, before the page reacts. The page state (facts, url, title) is read
  // a moment later, once the page has handled the event and the DOM is quiet,
  // so that facts describe the result of the action. Order is preserved.

  const queue = [];
  let flushTimer = null;

  function post(msg) {
    try {
      if (typeof window.__encoreSend !== 'function') return;
      const p = window.__encoreSend(msg);
      if (p && typeof p.catch === 'function') p.catch(() => {});
    } catch (e) { /* never break the page */ }
  }

  function flushQueue() {
    if (flushTimer) { clearTimeout(flushTimer); flushTimer = null; }
    if (!queue.length) return;
    const state = safeFacts();
    const batch = queue.splice(0, queue.length);
    batch.forEach((item) => {
      const msg = item.msg;
      msg.url = location.href;
      msg.title = document.title;
      msg.facts = state;
      post(msg);
    });
  }

  function tick() {
    flushTimer = null;
    if (!queue.length) return;
    const now = performance.now();
    let quiet = 0;
    let deadline = Infinity;
    queue.forEach((item) => {
      quiet = Math.max(quiet, item.quiet);
      deadline = Math.min(deadline, item.at + item.max);
    });
    const settledAt = Math.max(lastMutationAt, queue[queue.length - 1].at) + quiet;
    const due = Math.min(settledAt, deadline);
    if (now >= due) flushQueue();
    else flushTimer = setTimeout(tick, Math.max(4, due - now));
  }

  function enqueue(msg, quiet, max) {
    queue.push({ msg: msg, at: performance.now(), quiet: quiet, max: max });
    if (!flushTimer) flushTimer = setTimeout(tick, 0);
  }

  function describe(type, el, e) {
    let x = null;
    let y = null;
    if (e && typeof e.clientX === 'number' && (e.clientX || e.clientY)) {
      x = e.clientX;
      y = e.clientY;
    } else if (isEl(el) && el !== document.body) {
      const r = el.getBoundingClientRect();
      if (r.width || r.height) {
        x = Math.round(r.left + r.width / 2);
        y = Math.round(r.top + r.height / 2);
      }
    }
    return {
      kind: 'event',
      type: type,
      t_ms: performance.now(),
      actor: actorNow(),
      target: nameOf(el),
      role: roleOf(el),
      selector: selectorOf(el),
      value: valueOf(el),
      x: x,
      y: y,
      url: location.href,
      title: document.title,
      typing: isTyping(),
      facts: {},
    };
  }

  // Debounced input events, per element.
  const pendingInputs = new Map(); // element -> {timer, actor, t, typing}

  function queueInput(el, p) {
    pendingInputs.delete(el);
    clearTimeout(p.timer);
    const msg = describe('input', el, null);
    msg.actor = p.actor;
    msg.t_ms = p.t;
    msg.typing = p.typing || msg.typing; // as it was when the text changed
    queue.push({ msg: msg, at: performance.now(), quiet: QUIET_MS, max: MAX_WAIT_MS });
  }

  function flushInputs() {
    Array.from(pendingInputs.entries()).forEach(([el, p]) => queueInput(el, p));
  }

  function emit(type, el, e, quiet, max) {
    try {
      flushInputs(); // keep order: typing before whatever came next
      enqueue(describe(type, el, e), quiet == null ? QUIET_MS : quiet, max == null ? MAX_WAIT_MS : max);
    } catch (err) { /* never break the page */ }
  }

  // -------------------------------------------------------------- listeners

  const INTERACTIVE = 'button, a[href], input, select, textarea, summary, label, [role="button"], ' +
    '[role="link"], [role="tab"], [role="menuitem"], [role="checkbox"], [role="radio"], [role="switch"], ' +
    '[role="option"], [contenteditable=""], [contenteditable="true"]';

  function elementOf(e) {
    const t = e.target;
    return isEl(t) ? t : t && t.parentElement;
  }

  document.addEventListener('click', (e) => {
    const raw = elementOf(e);
    if (!raw || inOverlay(raw)) return;
    emit('click', raw.closest(INTERACTIVE) || raw, e);
  }, true);

  document.addEventListener('input', (e) => {
    const el = elementOf(e);
    if (!el || inOverlay(el)) return;
    // Checkboxes, radios and selects report through "change".
    if (el.tagName === 'SELECT' || (el.tagName === 'INPUT' && ['checkbox', 'radio', 'file'].includes(inputType(el)))) return;
    const prev = pendingInputs.get(el);
    if (prev) clearTimeout(prev.timer);
    if (!prev) {
      // First keystroke of a burst: report it at once, without waiting for the pause that ends
      // the burst, so an open offer disappears the moment the person starts typing.
      try {
        const first = describe('typing', el, null);
        first.typing = true;
        window.__encoreSend(first);
      } catch (err) { /* never break the page */ }
    }
    const p = { actor: actorNow(), t: performance.now(), typing: isTyping(), timer: null };
    p.timer = setTimeout(() => {
      if (pendingInputs.get(el) !== p) return;
      try {
        queueInput(el, p);
        flushQueue();
      } catch (err) { /* never break the page */ }
    }, DEBOUNCE_MS);
    pendingInputs.set(el, p);
  }, true);

  document.addEventListener('change', (e) => {
    const el = elementOf(e);
    if (!el || inOverlay(el)) return;
    emit('change', el, e);
  }, true);

  document.addEventListener('focusin', (e) => {
    const el = elementOf(e);
    if (!el || inOverlay(el) || el === document.body) return;
    emit('focus', el, e);
  }, true);

  const MODIFIER_KEYS = ['Shift', 'Control', 'Alt', 'Meta', 'CapsLock'];

  document.addEventListener('keydown', (e) => {
    if (e.defaultPrevented) return; // consumed by the overlay
    const el = elementOf(e);
    if (el && inOverlay(el)) return;
    if (MODIFIER_KEYS.includes(e.key)) return;
    lastKeyAt = performance.now();
    // Only keys that act on their own are reported; text arrives through "input".
    if ((e.key === 'Enter' || e.key === 'Escape') && !e.repeat) {
      const target = el && el !== document.body ? el : document.activeElement;
      try {
        flushInputs();
        const msg = describe('keydown', target, null);
        msg.value = e.key;
        enqueue(msg, QUIET_MS, MAX_WAIT_MS);
      } catch (err) { /* never break the page */ }
    }
  }, true);

  // One "scroll" event per scroll, sent once it has come to rest. It goes through the same
  // queue as every other event, so its facts describe the page after the scroll.
  let scrollTimer = null;
  let scrollTarget = null; // the element that scrolled, or null for the page itself
  let scrollActor = null;

  function sendScroll() {
    const el = scrollTarget;
    const actor = scrollActor;
    scrollTimer = null;
    scrollTarget = null;
    scrollActor = null;
    try {
      flushInputs();
      const msg = describe('scroll', el, null);
      msg.actor = actor || msg.actor; // who scrolled, not who is acting 350 ms later
      if (!el) msg.role = 'document';
      msg.value = String(Math.round(el ? el.scrollTop : window.scrollY));
      enqueue(msg, QUIET_MS, MAX_WAIT_MS);
    } catch (err) { /* never break the page */ }
  }

  document.addEventListener('scroll', (e) => {
    const el = isEl(e.target) ? e.target : null;
    if (el && (inOverlay(el) || isField(el))) return; // a text box moving its own text is not navigation
    if (scrollActor !== 'agent') scrollActor = actorNow();
    scrollTarget = el;
    clearTimeout(scrollTimer);
    scrollTimer = setTimeout(sendScroll, SCROLL_SETTLE_MS);
  }, true);

  // Nothing may be lost when the page goes away.
  window.addEventListener('pagehide', () => {
    try {
      flushInputs();
      flushQueue();
    } catch (err) { /* ignore */ }
  }, true);

  // DOM activity outside the overlay postpones reading the facts.
  try {
    new MutationObserver((records) => {
      for (let i = 0; i < records.length; i++) {
        if (!inOverlay(records[i].target)) {
          lastMutationAt = performance.now();
          return;
        }
      }
    }).observe(document, { subtree: true, childList: true, attributes: true, characterData: true });
  } catch (e) { /* facts are then read after the fixed delay */ }

  function sendLoad() {
    try {
      const msg = describe('load', null, null);
      msg.role = 'document';
      enqueue(msg, LOAD_QUIET_MS, LOAD_MAX_WAIT_MS);
    } catch (err) { /* ignore */ }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', sendLoad, { once: true });
  } else {
    sendLoad();
  }
})();
