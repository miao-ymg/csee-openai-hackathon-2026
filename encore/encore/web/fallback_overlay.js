// Encore fallback overlay: a plain card that implements docs/contracts.md
// sections 3 and 4 until overlay/overlay.js exists. It steps aside when the
// real overlay has already defined window.encore.
(() => {
  'use strict';
  if (window.encore) return;
  if (window.top !== window) return;

  const CARD_MODES = ['offer', 'ask', 'confirm', 'progress', 'done'];
  const MODE_LABEL = { offer: 'Suggestion', ask: 'Question', confirm: 'Check before saving', progress: 'Working', done: 'Done' };
  const STEP_MARK = { done: '✓', next: '●', todo: '○' };
  const CORNERS = ['br', 'tr', 'bl', 'tl'];
  const CURSOR_MS = 350;
  const SVG_NS = 'http://www.w3.org/2000/svg';

  const state = {
    mode: 'hide',
    msg: {},
    answered: false, // an answer was sent for the card on screen
    recording: false,
    lastKey: null, // last key this overlay consumed
    keyupToSwallow: null,
  };
  let root = null;
  let card = null;
  let cursorEl = null;
  let cursorPos = null;

  // ---------------------------------------------------------------- helpers

  function send(action, value) {
    try {
      if (typeof window.__encoreSend !== 'function') return;
      const p = window.__encoreSend({ kind: 'ui', action: action, value: value });
      if (p && typeof p.catch === 'function') p.catch(() => {});
    } catch (e) { /* never break the page */ }
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null && text !== '') node.textContent = String(text);
    return node;
  }

  const str = (v) => (v == null ? '' : String(v));
  const list = (v) => (Array.isArray(v) ? v : []);
  const cardShowing = () => CARD_MODES.includes(state.mode) && !!card && card.isConnected;

  function ensureRoot() {
    if (root && root.isConnected) return root;
    root = document.getElementById('encore-root');
    if (!root) {
      root = document.createElement('div');
      root.id = 'encore-root';
    }
    root.classList.add('efb');
    // Outside <body>, so page scripts and body text are left alone.
    document.documentElement.appendChild(root);
    if (!root.__efbBound) {
      root.__efbBound = true;
      // Pressing inside the overlay must not move focus or the selection.
      root.addEventListener('mousedown', (e) => e.preventDefault());
      root.addEventListener('click', onClick);
    }
    return root;
  }

  function optionKeys() {
    return list(state.msg.options).map((o, i) => str(o && o.key) || String(i + 1));
  }

  // ----------------------------------------------------------------- render

  function keyHint(key, label, action, value) {
    const hint = el('span', 'efb-hint-item');
    hint.setAttribute('role', 'button');
    hint.dataset.efbAction = action;
    if (value != null) hint.dataset.efbValue = value;
    hint.appendChild(el('kbd', 'efb-kbd', key));
    hint.appendChild(document.createTextNode(' ' + label));
    return hint;
  }

  function renderHints(mode) {
    const hints = el('div', 'efb-hints');
    if (state.answered) {
      hints.appendChild(el('span', 'efb-hint-item efb-wait', 'One moment…'));
    } else if (mode === 'offer') {
      hints.appendChild(keyHint('Tab', str(state.msg && state.msg.accept_label) || 'Accept', 'accept'));
    } else if (mode === 'confirm') {
      hints.appendChild(keyHint('Enter', 'Confirm', 'confirm'));
    } else if (mode === 'ask') {
      const keys = optionKeys();
      if (keys.length) {
        const hint = el('span', 'efb-hint-item');
        keys.forEach((k, i) => {
          if (i) hint.appendChild(document.createTextNode(' '));
          hint.appendChild(el('kbd', 'efb-kbd', k));
        });
        hint.appendChild(document.createTextNode(' Choose'));
        hints.appendChild(hint);
      }
    }
    const escLabel = { offer: 'Dismiss', ask: 'Dismiss', confirm: 'Cancel', progress: 'Stop', done: 'Close' }[mode];
    hints.appendChild(keyHint('Esc', escLabel, 'dismiss'));
    return hints;
  }

  function renderPreview(preview) {
    const box = el('div', 'efb-preview');
    if (preview.field) box.appendChild(el('div', 'efb-preview-field', preview.field));
    const before = str(preview.before);
    const after = str(preview.after);
    const rowBefore = el('div', 'efb-preview-row efb-before');
    rowBefore.appendChild(el('span', 'efb-tag', 'Before'));
    rowBefore.appendChild(el('div', 'efb-preview-text', before || '(empty)'));
    box.appendChild(rowBefore);
    const rowAfter = el('div', 'efb-preview-row efb-after');
    rowAfter.appendChild(el('span', 'efb-tag', 'After'));
    const afterText = el('div', 'efb-preview-text');
    if (before && after.length > before.length && after.startsWith(before)) {
      afterText.appendChild(document.createTextNode(before));
      afterText.appendChild(el('mark', 'efb-added', after.slice(before.length)));
    } else {
      afterText.textContent = after || '(empty)';
    }
    rowAfter.appendChild(afterText);
    box.appendChild(rowAfter);
    return box;
  }

  function renderCard() {
    const msg = state.msg;
    const mode = state.mode;
    const stopped = mode === 'done' && !!(msg && msg.stopped);
    const node = el('div', 'efb-card efb-mode-' + mode + (state.answered ? ' efb-answered' : '') + (stopped ? ' efb-stopped' : ''));
    node.setAttribute('role', 'status');
    node.dataset.mode = mode;

    const head = el('div', 'efb-head');
    head.appendChild(el('span', 'efb-brand', 'Encore'));
    const kind = el('span', 'efb-kind');
    if (mode === 'progress') kind.appendChild(el('span', 'efb-spinner'));
    kind.appendChild(document.createTextNode(stopped ? 'Stopped' : MODE_LABEL[mode]));
    head.appendChild(kind);
    const close = el('span', 'efb-close', '×');
    close.setAttribute('role', 'button');
    close.setAttribute('aria-label', 'Dismiss');
    close.dataset.efbAction = 'dismiss';
    head.appendChild(close);
    node.appendChild(head);

    if (msg.title) node.appendChild(el('div', 'efb-title', msg.title));
    if (msg.meta) node.appendChild(el('div', 'efb-meta', msg.meta));

    const steps = list(msg.steps);
    if (steps.length) {
      const ol = el('ol', 'efb-steps');
      steps.forEach((step) => {
        const st = STEP_MARK[step && step.state] ? step.state : 'todo';
        const li = el('li', 'efb-step efb-step-' + st);
        li.appendChild(el('span', 'efb-step-mark', STEP_MARK[st]));
        li.appendChild(el('span', 'efb-step-label', str(step && step.label)));
        ol.appendChild(li);
      });
      node.appendChild(ol);
    }

    const evidence = list(msg.evidence);
    if (evidence.length) {
      const box = el('div', 'efb-evidence');
      evidence.forEach((item) => {
        const row = el('div', 'efb-evidence-item');
        if (item && item.label) row.appendChild(el('div', 'efb-evidence-label', item.label));
        if (item && item.quote) row.appendChild(el('blockquote', 'efb-quote', '“' + item.quote + '”'));
        if (item && item.text) row.appendChild(el('div', 'efb-fact', item.text)); // a plain fact, not a quotation
        box.appendChild(row);
      });
      node.appendChild(box);
    }

    if (msg.preview && typeof msg.preview === 'object') node.appendChild(renderPreview(msg.preview));

    const options = list(msg.options);
    if (options.length) {
      const box = el('div', 'efb-options');
      const keys = optionKeys();
      options.forEach((opt, i) => {
        const row = el('div', 'efb-option');
        row.setAttribute('role', 'button');
        row.dataset.efbAction = 'choose';
        row.dataset.efbValue = keys[i];
        row.appendChild(el('kbd', 'efb-kbd', keys[i]));
        const body = el('div', 'efb-option-body');
        body.appendChild(el('div', 'efb-option-label', str(opt && opt.label)));
        if (opt && opt.detail) body.appendChild(el('div', 'efb-option-detail', opt.detail));
        row.appendChild(body);
        box.appendChild(row);
      });
      node.appendChild(box);
    }

    if (msg.note) node.appendChild(el('div', 'efb-note', msg.note));

    const foot = el('div', 'efb-foot');
    foot.appendChild(renderHints(mode));
    foot.appendChild(renderRecord());
    node.appendChild(foot);
    return node;
  }

  function renderRecord() {
    const toggle = el('span', 'efb-record' + (state.recording ? ' efb-on' : ''));
    toggle.setAttribute('role', 'switch');
    toggle.setAttribute('aria-checked', state.recording ? 'true' : 'false');
    toggle.setAttribute('aria-label', 'Record this task');
    toggle.dataset.efbAction = 'record';
    toggle.appendChild(el('span', 'efb-record-dot'));
    toggle.appendChild(document.createTextNode(state.recording ? 'Recording' : 'Record'));
    return toggle;
  }

  function render() {
    ensureRoot();
    const hadCard = !!(card && card.isConnected); // a card replaced by a card must not flash in again
    Array.from(root.children).forEach((child) => {
      if (child !== cursorEl) child.remove();
    });
    card = null;
    // Docked: the card becomes a side panel and the page gives up that strip, so the card never
    // covers what the person or the agent is working on. Asked for with `dock: true`.
    const docked = CARD_MODES.includes(state.mode) && !!(state.msg && state.msg.dock);
    document.documentElement.classList.toggle('encore-docked', docked);
    if (CARD_MODES.includes(state.mode)) {
      card = renderCard();
      if (hadCard) card.classList.add('efb-steady');
      root.insertBefore(card, root.firstChild);
      if (docked) card.dataset.pos = 'dock';
      else place();
    } else if (state.mode === 'dot') {
      const dot = el('div', 'efb-dot' + (state.recording ? ' efb-on' : ''));
      dot.setAttribute('role', 'switch');
      dot.setAttribute('aria-checked', state.recording ? 'true' : 'false');
      dot.setAttribute('aria-label', 'Encore is watching. Click to record this task.');
      dot.title = state.recording ? 'Encore is recording this task' : 'Encore is watching';
      dot.dataset.efbAction = 'record';
      if (state.recording) dot.appendChild(el('span', 'efb-dot-label', 'Recording'));
      root.insertBefore(dot, root.firstChild);
    }
  }

  // Keep the card off the field being edited.
  function place() {
    if (!card || !card.isConnected) return;
    if (state.msg && state.msg.dock) { card.dataset.pos = 'dock'; return; } // a side panel stays put
    const focused = document.activeElement;
    let field = null;
    if (focused && focused !== document.body && !root.contains(focused) &&
        (/^(INPUT|TEXTAREA|SELECT)$/.test(focused.tagName) || focused.isContentEditable)) {
      field = focused.getBoundingClientRect();
    }
    for (let i = 0; i < CORNERS.length; i++) {
      card.dataset.pos = CORNERS[i];
      if (!field) return;
      const r = card.getBoundingClientRect();
      const overlaps = r.left < field.right && r.right > field.left && r.top < field.bottom && r.bottom > field.top;
      if (!overlaps) return;
    }
    card.dataset.pos = CORNERS[0];
  }

  // ------------------------------------------------------------------- api

  function ui(msg) {
    const next = msg && typeof msg === 'object' ? msg : {};
    const mode = str(next.mode) || 'hide';
    state.msg = next;
    state.mode = CARD_MODES.includes(mode) || mode === 'dot' ? mode : 'hide';
    state.answered = false;
    if (state.mode === 'hide' || state.mode === 'dot' || state.mode === 'done' || state.mode === 'offer') hideCursor();
    render();
  }

  function hideCursor() {
    if (cursorEl) cursorEl.remove();
    cursorEl = null;
  }

  function makeCursor() {
    const node = el('div', 'efb-cursor');
    const svg = document.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('viewBox', '0 0 20 24');
    svg.setAttribute('width', '20');
    svg.setAttribute('height', '24');
    svg.setAttribute('aria-hidden', 'true');
    const path = document.createElementNS(SVG_NS, 'path');
    path.setAttribute('d', 'M1 1 L1 18 L5.6 13.8 L8.6 21 L11.6 19.7 L8.7 12.7 L15 12.7 Z');
    svg.appendChild(path);
    node.appendChild(svg);
    node.appendChild(el('span', 'efb-cursor-label'));
    return node;
  }

  function cursor(opts) {
    const o = opts && typeof opts === 'object' ? opts : {};
    const x = Number(o.x) || 0;
    const y = Number(o.y) || 0;
    const label = o.label == null ? 'Agent' : String(o.label);
    ensureRoot();
    if (!cursorEl || !cursorEl.isConnected) {
      cursorEl = makeCursor();
      const start = cursorPos || { x: Math.round(window.innerWidth / 2), y: Math.round(window.innerHeight / 2) };
      cursorPos = start;
      cursorEl.style.transform = 'translate(' + start.x + 'px, ' + start.y + 'px)';
      root.appendChild(cursorEl);
      void cursorEl.offsetWidth; // commit the start position so the move animates
    }
    const node = cursorEl;
    const labelEl = node.querySelector('.efb-cursor-label');
    labelEl.textContent = label;
    labelEl.style.display = label ? '' : 'none';
    const moved = !cursorPos || cursorPos.x !== x || cursorPos.y !== y;
    cursorPos = { x: x, y: y };
    return new Promise((resolve) => {
      if (!moved) { resolve(); return; }
      let finished = false;
      const finish = () => {
        if (finished) return;
        finished = true;
        clearTimeout(timer);
        node.removeEventListener('transitionend', onEnd);
        resolve();
      };
      const onEnd = (e) => { if (e.propertyName === 'transform') finish(); };
      const timer = setTimeout(finish, CURSOR_MS + 80); // also covers reduced motion and hidden tabs
      node.addEventListener('transitionend', onEnd);
      node.style.transform = 'translate(' + x + 'px, ' + y + 'px)';
    });
  }

  // ------------------------------------------------------------------ input

  function answer(action, value) {
    if (action === 'record') {
      state.recording = !state.recording;
      send('record', state.recording);
      render();
      return;
    }
    if (action === 'dismiss') {
      send('dismiss', false);
      if (state.mode === 'progress') {
        // The agent is mid-run: keep the panel (and the page layout) until Python says where it stopped.
        state.answered = true;
        state.msg = Object.assign({}, state.msg, { note: 'Stopping where it is...' });
        render();
        return;
      }
      state.mode = 'hide';
      state.msg = {};
      state.answered = false;
      hideCursor();
      render();
      return;
    }
    if (state.answered) return;
    state.answered = true;
    send(action, action === 'choose' ? String(value) : true);
    render(); // same card, now waiting for Python's next message
  }

  function onClick(e) {
    const target = e.target && e.target.closest ? e.target.closest('[data-efb-action]') : null;
    if (!target || !root.contains(target)) return;
    e.preventDefault();
    e.stopPropagation();
    answer(target.dataset.efbAction, target.dataset.efbValue);
  }

  function consume(e) {
    e.preventDefault();
    e.stopPropagation();
    e.stopImmediatePropagation();
    state.lastKey = e.key;
    state.keyupToSwallow = e.key;
  }

  // Section 4: capture phase, only while a card is showing. Tab accepts (offer),
  // Enter confirms (confirm), Esc dismisses (any card), 1/2/3 choose (ask).
  // Every other key, and every key when no card is up, passes through untouched.
  function onKeyDown(e) {
    if (!cardShowing()) return;
    if (e.isComposing || e.ctrlKey || e.metaKey || e.altKey) return;
    const key = e.key;
    if (key === 'Escape') {
      consume(e);
      if (!e.repeat) answer('dismiss');
      return;
    }
    if (state.answered) {
      // A held key must not leak into the page after it was accepted.
      if (e.repeat && key === state.lastKey) consume(e);
      return;
    }
    if (e.shiftKey) return;
    if (key === 'Tab' && state.mode === 'offer') {
      consume(e);
      answer('accept');
    } else if (key === 'Enter' && state.mode === 'confirm') {
      consume(e);
      answer('confirm');
    } else if (state.mode === 'ask' && optionKeys().includes(key)) {
      consume(e);
      answer('choose', key);
    }
  }

  function onKeyUp(e) {
    if (state.keyupToSwallow && e.key === state.keyupToSwallow) {
      state.keyupToSwallow = null;
      e.stopPropagation();
      e.stopImmediatePropagation();
    }
  }

  window.addEventListener('keydown', onKeyDown, true);
  window.addEventListener('keyup', onKeyUp, true);
  window.addEventListener('focusin', () => { if (cardShowing()) place(); }, true);
  window.addEventListener('resize', () => { if (cardShowing()) place(); });

  window.encore = { ui: ui, cursor: cursor, fallback: true };
})();
