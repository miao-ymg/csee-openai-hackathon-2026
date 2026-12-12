// Finance desk: a mock mail client, sheet tool and ERP on one page.
// Everything lives in memory. The only request the page makes is for its case file.
(() => {
  'use strict';

  const DEFAULT_CASE = 'recon-northwind-oct';
  const TOOLS = { mail: 'Mail', sheets: 'Sheets', erp: 'ERP' };
  const KIND_LABELS = { csv: 'CSV', pdf: 'PDF', scan: 'Scan' };
  const MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const DAY_NAMES = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

  // All the state of the page. Switching tools only changes what is shown.
  const state = {
    caseId: DEFAULT_CASE,
    today: '',
    tool: 'mail',
    status: '',
    statusKind: 'ok',
    carriers: [], // {name, code, email, rate}
    emails: [], // what is in the inbox now
    archived: [], // emails taken out of the inbox
    replies: [], // {email_id, to, to_email, text}
    mail: { view: 'inbox', emailId: null, attachment: null, replyOpen: false },
    sheets: {
      sheet: 'Commission tracker',
      tracker: [], // {carrier, month, policy_no, agent, premium, commission, added}
      disputes: [],
      payables: [],
      exports: [], // {file, carrier, month, rows, total, csv}
      exportCarrier: '',
      exportMonth: '',
    },
    erp: {
      screen: 'Commission import',
      batches: [], // {file, rows, total, status}
      scheduled: [],
      selectedFile: '',
    },
  };

  // ---------------------------------------------------------------- helpers

  const $ = (id) => document.getElementById(id);

  // Make an element: el('td', {class: 'num'}, 'text', childElement, ...)
  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([key, value]) => {
      if (value === false || value == null) return;
      node.setAttribute(key, value === true ? '' : String(value));
    });
    children.forEach((child) => {
      if (child == null || child === false) return;
      node.append(child.nodeType ? child : document.createTextNode(String(child)));
    });
    return node;
  }

  const round2 = (n) => Math.round((Number(n) + Number.EPSILON) * 100) / 100;

  // 1240.5 -> "1,240.50"
  function money(n) {
    return Number(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  // "1240", "1240.5", "1,240.50" (and "$1,240.50") -> a number, or null when it is not one.
  function parseAmount(text) {
    const cleaned = String(text == null ? '' : text).trim().replace(/^(-?)\$\s*/, '$1');
    if (!/^-?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?$/.test(cleaned)) return null;
    const value = Number(cleaned.replace(/,/g, ''));
    return Number.isFinite(value) ? round2(value) : null;
  }

  const looksNumeric = (text) => /^-?\$?\s?[\d,]+(\.\d+)?%?$/.test(String(text).trim());

  // "2026-11-06 09:42" -> {y, m, d, time}
  function dateParts(text) {
    const m = /^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}:\d{2}))?/.exec(String(text || ''));
    return m ? { y: Number(m[1]), m: Number(m[2]), d: Number(m[3]), time: m[4] || '' } : null;
  }

  function shortDate(text) {
    const p = dateParts(text);
    if (!p) return String(text || '');
    return p.d + ' ' + MONTH_NAMES[p.m - 1] + (p.time ? ', ' + p.time : '');
  }

  function longDate(text) {
    const p = dateParts(text);
    if (!p) return String(text || '');
    const day = DAY_NAMES[new Date(Date.UTC(p.y, p.m - 1, p.d)).getUTCDay()];
    return day + ' ' + p.d + ' ' + MONTH_NAMES[p.m - 1] + ' ' + p.y + (p.time ? ', ' + p.time : '');
  }

  const sameText = (a, b) => String(a).trim().toLowerCase() === String(b).trim().toLowerCase();

  // The code used in export file names: the carrier's code, or its initials when it is not a known carrier.
  function carrierCode(name) {
    const known = state.carriers.find((c) => sameText(c.name, name) || sameText(c.code, name));
    if (known) return String(known.code);
    const words = String(name).split(/[^A-Za-z0-9]+/).filter(Boolean);
    const initials = words.map((w) => w[0]).join('').slice(0, 4);
    return initials || 'unknown';
  }

  function openEmail() {
    if (state.mail.view !== 'message') return null;
    return state.emails.find((e) => e.id === state.mail.emailId) || null;
  }

  function openAttachment() {
    const email = openEmail();
    if (!email || !state.mail.attachment) return null;
    return (email.attachments || []).find((a) => a.filename === state.mail.attachment) || null;
  }

  // ----------------------------------------------------------------- status

  function setStatus(text, kind) {
    state.status = text;
    state.statusKind = kind || 'ok';
    renderStatus();
  }

  function renderStatus() {
    const box = $('status');
    box.textContent = state.status;
    box.dataset.kind = state.statusKind;
    box.hidden = !state.status;
  }

  // ------------------------------------------------------------------- rail

  function renderRail() {
    document.title = TOOLS[state.tool] + ' — Finance desk';
    $('tool-title').textContent = TOOLS[state.tool];
    Object.keys(TOOLS).forEach((tool) => {
      const active = tool === state.tool;
      $('tool-' + tool).hidden = !active;
      const button = $('nav-' + tool);
      if (active) button.setAttribute('aria-current', 'page');
      else button.removeAttribute('aria-current');
    });
    const unread = state.emails.filter((e) => e.unread).length;
    const count = $('mail-count');
    count.textContent = String(unread);
    count.hidden = unread === 0;
  }

  // ------------------------------------------------------------------- mail

  function renderInbox() {
    const list = $('inbox-list');
    list.replaceChildren();
    state.emails.forEach((email) => {
      const firstLine = String(email.body || '').split('\n').map((s) => s.trim()).filter(Boolean)[1] || '';
      const files = (email.attachments || []).length;
      const button = el('button', {
        type: 'button',
        id: 'email-' + email.id,
        class: 'inbox-row' + (email.unread ? ' unread' : ''),
        // The name is only sender and subject; date and markers are for the eye.
        'aria-label': email.from + ' — ' + email.subject,
      },
      el('span', { class: 'dot' }, email.unread ? '●' : ''),
      el('span', { class: 'from' }, email.from),
      el('span', { class: 'subject' }, el('b', null, email.subject), el('i', null, firstLine)),
      el('span', { class: 'marks' },
        email.answered ? el('span', { class: 'tag' }, 'Replied') : null,
        files ? el('span', { class: 'tag tag-file' }, files === 1 ? '1 file' : files + ' files') : null),
      el('span', { class: 'date' }, shortDate(email.received)));
      button.addEventListener('click', () => showEmail(email.id));
      list.append(el('li', null, button));
    });
    const unread = state.emails.filter((e) => e.unread).length;
    $('inbox-summary').textContent = state.emails.length + ' messages, ' + unread + ' unread';
    $('inbox-empty').hidden = state.emails.length > 0;
  }

  function renderMessage() {
    const email = openEmail();
    $('mail-inbox').hidden = !!email;
    $('mail-message').hidden = !email;
    if (!email) return;

    $('msg-subject').textContent = email.subject;
    $('msg-from').textContent = email.from;
    $('msg-email').textContent = '<' + email.from_email + '>';
    $('msg-date').textContent = longDate(email.received);
    $('msg-body').textContent = email.body;

    const files = $('msg-attachments');
    files.replaceChildren();
    (email.attachments || []).forEach((attachment) => {
      const button = el('button', {
        type: 'button',
        class: 'file-chip',
        'aria-pressed': attachment.filename === state.mail.attachment ? 'true' : 'false',
      }, 'Open ' + attachment.filename);
      button.addEventListener('click', () => {
        state.mail.attachment = attachment.filename;
        renderMessage();
      });
      files.append(button);
    });
    files.hidden = !(email.attachments || []).length;

    const reply = state.replies.filter((r) => r.email_id === email.id).pop();
    $('sent-reply').hidden = !reply;
    $('sent-reply-text').textContent = reply ? reply.text || '(no text)' : '';
    $('reply-box').hidden = !state.mail.replyOpen;

    renderViewer(openAttachment());
  }

  // Numbers, dates and policy numbers stay on one line; only longer wording may wrap.
  function cellClass(text, isNumber) {
    const wraps = /\s/.test(String(text)) && String(text).length > 16;
    return [isNumber ? 'num' : '', wraps ? 'wrap' : ''].filter(Boolean).join(' ') || null;
  }

  // The attachment viewer: the same DOM for all three kinds, only the styling differs.
  function renderViewer(attachment) {
    const viewer = $('viewer');
    viewer.replaceChildren();
    viewer.hidden = !attachment;
    $('message-layout').classList.toggle('with-viewer', !!attachment);
    if (!attachment) return;

    const kind = KIND_LABELS[attachment.kind] ? attachment.kind : 'pdf';
    viewer.className = 'viewer kind-' + kind;
    viewer.append(el('div', { class: 'viewer-head' },
      el('h3', null, attachment.filename),
      el('span', { class: 'badge badge-' + kind }, KIND_LABELS[kind])));

    const paper = el('div', { class: 'paper' });
    const lines = attachment.title_lines || [];
    if (lines.length) {
      paper.append(el('div', { class: 'title-lines' }, ...lines.map((line) => el('p', null, line))));
    }
    const columns = attachment.columns || [];
    const rows = attachment.rows || [];
    const numeric = columns.map((_, i) => rows.length > 0 && rows.every((row) => looksNumeric(row[i])));
    paper.append(el('table', { 'aria-label': attachment.filename },
      el('thead', null, el('tr', null,
        ...columns.map((name, i) => el('th', { class: numeric[i] ? 'num' : null }, name)))),
      el('tbody', null, ...rows.map((row) => el('tr', null,
        ...row.map((cell, i) => el('td', { class: cellClass(cell, numeric[i]) }, cell)))))));
    if (attachment.total_line) paper.append(el('p', { class: 'total-line' }, attachment.total_line));
    viewer.append(paper);
  }

  function showEmail(id) {
    const email = state.emails.find((e) => e.id === id);
    if (!email) return;
    email.unread = false;
    state.mail = { view: 'message', emailId: id, attachment: null, replyOpen: false };
    $('reply-text').value = '';
    render();
  }

  function backToInbox() {
    state.mail = { view: 'inbox', emailId: null, attachment: null, replyOpen: false };
    $('reply-text').value = '';
    render();
  }

  function startReply() {
    if (!openEmail()) return;
    state.mail.replyOpen = true;
    renderMessage();
  }

  function sendReply() {
    const email = openEmail();
    if (!email) return;
    const box = $('reply-text');
    state.replies.push({ email_id: email.id, to: email.from, to_email: email.from_email, text: box.value });
    email.answered = true;
    state.mail.replyOpen = false;
    box.value = '';
    render();
    setStatus('Reply sent to ' + email.from);
  }

  function archiveEmail() {
    const email = openEmail();
    if (!email) return;
    state.emails = state.emails.filter((e) => e !== email);
    state.archived.push(email);
    backToInbox();
    setStatus('Archived');
  }

  // ----------------------------------------------------------------- sheets

  function fillRows(tableId, rows, toCells) {
    const body = $(tableId).tBodies[0];
    body.replaceChildren(...rows.map((row) => {
      const tr = el('tr', { class: row.added ? 'added' : null });
      toCells(row).forEach(([text, cls]) => tr.append(el('td', { class: cls || null }, text)));
      return tr;
    }));
  }

  // Rebuild a <select>, keeping the wanted value selected when it is still on offer.
  function fillSelect(select, values, wanted, placeholder) {
    select.replaceChildren();
    if (placeholder != null) select.append(el('option', { value: '' }, placeholder));
    values.forEach((value) => select.append(el('option', { value: value }, value)));
    if (values.includes(wanted)) select.value = wanted;
    else select.selectedIndex = 0;
    return select.value;
  }

  const plural = (n, word) => n + ' ' + word + (n === 1 ? '' : 's');

  function renderSheets() {
    const s = state.sheets;
    document.querySelectorAll('#sheet-tabs button').forEach((button) => {
      button.setAttribute('aria-pressed', button.dataset.sheet === s.sheet ? 'true' : 'false');
    });
    document.querySelectorAll('[data-sheet-panel]').forEach((panel) => {
      panel.hidden = panel.dataset.sheetPanel !== s.sheet;
    });

    fillRows('tracker-table', s.tracker, (r) => [
      [r.carrier], [r.month], [r.policy_no], [r.agent], [money(r.premium), 'num'], [money(r.commission), 'num'],
    ]);
    $('tracker-caption').textContent = plural(s.tracker.length, 'row');

    const carriers = Array.from(new Set(s.tracker.map((r) => r.carrier))).sort();
    const months = Array.from(new Set(s.tracker.map((r) => r.month))).sort();
    s.exportCarrier = fillSelect($('export-carrier'), carriers, s.exportCarrier);
    s.exportMonth = fillSelect($('export-month'), months, s.exportMonth);

    const list = $('exports-list');
    list.replaceChildren(...s.exports.map((x) => el('li', null,
      x.file + ' · ' + x.rows + ' rows · total ' + money(x.total))));
    $('exports-empty').hidden = s.exports.length > 0;

    fillRows('disputes-table', s.disputes, (r) => [
      [r.carrier], [r.month], [r.policy_no], [r.issue], [money(r.amount), 'num'],
    ]);
    $('disputes-caption').textContent = plural(s.disputes.length, 'row');

    fillRows('payables-table', s.payables, (r) => [
      [r.carrier], [r.invoice_no], [money(r.amount), 'num'], [r.due_date], [r.status],
    ]);
    $('payables-caption').textContent = plural(s.payables.length, 'row');
  }

  // The trimmed values of a form's fields, in order.
  const valuesOf = (ids) => ids.map((id) => $(id).value.trim());
  const clearFields = (ids) => ids.forEach((id) => { $(id).value = ''; });

  const ROW_FIELDS = ['row-carrier', 'row-month', 'row-policy', 'row-agent', 'row-premium', 'row-commission'];

  function addRow() {
    const [carrier, month, policyNo, agent, premiumText, commissionText] = valuesOf(ROW_FIELDS);
    if (!carrier || !month || !policyNo || !agent || !premiumText || !commissionText) {
      return setStatus('Fill in all six fields', 'warn');
    }
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(month)) return setStatus('Month must be YYYY-MM', 'warn');
    const premium = parseAmount(premiumText);
    const commission = parseAmount(commissionText);
    if (premium == null || commission == null) {
      return setStatus('Premium and Commission must be numbers', 'warn');
    }
    const s = state.sheets;
    if (s.tracker.some((r) => r.carrier === carrier && r.month === month && r.policy_no === policyNo)) {
      return setStatus('Row already exists', 'warn');
    }
    s.tracker.push({
      carrier: carrier, month: month, policy_no: policyNo, agent: agent,
      premium: premium, commission: commission, added: true,
    });
    // The export choice follows the row just entered.
    s.exportCarrier = carrier;
    s.exportMonth = month;
    clearFields(ROW_FIELDS);
    renderSheets();
    setStatus('Row added');
  }

  function csvCell(value) {
    const text = String(value);
    return /[",\n]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text;
  }

  function exportCsv() {
    const s = state.sheets;
    const carrier = $('export-carrier').value;
    const month = $('export-month').value;
    const rows = s.tracker.filter((r) => r.carrier === carrier && r.month === month);
    if (!carrier || !month || !rows.length) {
      return setStatus('No rows for ' + (carrier || 'that carrier') + ' in ' + (month || 'that month'), 'warn');
    }
    const file = 'commissions_' + carrierCode(carrier).toLowerCase() + '_' + month + '.csv';
    const lines = [['Carrier', 'Month', 'Policy no.', 'Agent', 'Premium', 'Commission']].concat(
      rows.map((r) => [r.carrier, r.month, r.policy_no, r.agent, r.premium.toFixed(2), r.commission.toFixed(2)]));
    const made = {
      file: file,
      carrier: carrier,
      month: month,
      rows: rows.length,
      total: round2(rows.reduce((sum, r) => sum + r.commission, 0)),
      csv: lines.map((line) => line.map(csvCell).join(',')).join('\n') + '\n',
    };
    // The same name again replaces the earlier export. The newest export is always the last one.
    s.exports = s.exports.filter((x) => x.file !== file);
    s.exports.push(made);
    state.erp.selectedFile = file; // the ERP offers the newest export first
    renderSheets();
    renderErp();
    setStatus('Exported ' + file);
  }

  const DISPUTE_FIELDS = ['dispute-carrier', 'dispute-month', 'dispute-policy', 'dispute-issue', 'dispute-amount'];

  function logDispute() {
    const [carrier, month, policyNo, issue, amountText] = valuesOf(DISPUTE_FIELDS);
    if (!carrier || !month || !policyNo || !issue || !amountText) {
      return setStatus('Fill in all five fields', 'warn');
    }
    const amount = parseAmount(amountText);
    if (amount == null) return setStatus('Disputed amount must be a number', 'warn');
    state.sheets.disputes.push({
      carrier: carrier, month: month, policy_no: policyNo, issue: issue, amount: amount, added: true,
    });
    clearFields(DISPUTE_FIELDS);
    renderSheets();
    setStatus('Dispute logged');
  }

  // -------------------------------------------------------------------- erp

  function renderErp() {
    const e = state.erp;
    document.querySelectorAll('#erp-tabs button').forEach((button) => {
      button.setAttribute('aria-pressed', button.dataset.screen === e.screen ? 'true' : 'false');
    });
    document.querySelectorAll('[data-screen-panel]').forEach((panel) => {
      panel.hidden = panel.dataset.screenPanel !== e.screen;
    });

    const files = state.sheets.exports.map((x) => x.file);
    e.selectedFile = fillSelect($('export-file'), files, e.selectedFile,
      files.length ? 'Choose an export file' : 'No exports yet');

    fillRows('batches-table', e.batches, (b) => [
      [b.file], [String(b.rows), 'num'], [money(b.total), 'num'], [b.status],
    ]);
    $('batches-empty').hidden = e.batches.length > 0;

    fillRows('payments-table', e.scheduled, (p) => [
      [p.carrier], [p.invoice_no], [money(p.amount), 'num'], [p.due_date], [p.status || 'Scheduled'],
    ]);

    fillRows('carriers-table', state.carriers, (c) => [
      [c.name], [c.code], [c.email],
      [c.rate == null || c.rate === '' ? 'not set' : Number(c.rate).toFixed(1) + '%', 'num'],
    ]);
  }

  function uploadExport() {
    const e = state.erp;
    const file = $('export-file').value;
    const made = state.sheets.exports.find((x) => x.file === file);
    if (!file || !made) return setStatus('Choose an export file', 'warn');
    if (e.batches.some((b) => b.file === file)) return setStatus('Already imported', 'warn');
    e.batches.push({ file: file, rows: made.rows, total: made.total, status: 'Imported', added: true });
    renderErp();
    setStatus('Imported ' + made.rows + ' rows · total commission ' + money(made.total));
  }

  const PAYMENT_FIELDS = ['pay-carrier', 'pay-invoice', 'pay-amount', 'pay-due'];

  function schedulePayment() {
    const [carrier, invoiceNo, amountText, dueDate] = valuesOf(PAYMENT_FIELDS);
    if (!carrier || !invoiceNo || !amountText || !dueDate) return setStatus('Fill in all four fields', 'warn');
    const amount = parseAmount(amountText);
    if (amount == null) return setStatus('Amount must be a number', 'warn');
    state.erp.scheduled.push({
      carrier: carrier, invoice_no: invoiceNo, amount: amount, due_date: dueDate, status: 'Scheduled', added: true,
    });
    clearFields(PAYMENT_FIELDS);
    renderErp();
    setStatus('Payment scheduled');
  }

  const CARRIER_FIELDS = ['carrier-name', 'carrier-code', 'carrier-email'];

  function addCarrier() {
    const [name, code, email] = valuesOf(CARRIER_FIELDS);
    if (!name || !code || !email) return setStatus('Fill in all three fields', 'warn');
    if (state.carriers.some((c) => sameText(c.name, name) || sameText(c.code, code))) {
      return setStatus('Carrier already exists', 'warn');
    }
    state.carriers.push({ name: name, code: code.toUpperCase(), email: email, rate: null, added: true });
    clearFields(CARRIER_FIELDS);
    renderErp();
    setStatus('Carrier added');
  }

  // ------------------------------------------------------------- everything

  function render() {
    renderRail();
    renderInbox();
    renderMessage();
    renderSheets();
    renderErp();
    renderStatus();
  }

  function showTool(tool) {
    state.tool = tool;
    renderRail();
  }

  function onSubmit(formId, handler) {
    $(formId).addEventListener('submit', (event) => {
      event.preventDefault();
      handler();
    });
  }

  function wire() {
    Object.keys(TOOLS).forEach((tool) => $('nav-' + tool).addEventListener('click', () => showTool(tool)));

    $('btn-back').addEventListener('click', backToInbox);
    $('btn-reply').addEventListener('click', startReply);
    $('btn-send').addEventListener('click', sendReply);
    $('btn-archive').addEventListener('click', archiveEmail);

    document.querySelectorAll('#sheet-tabs button').forEach((button) => {
      button.addEventListener('click', () => {
        state.sheets.sheet = button.dataset.sheet;
        renderSheets();
      });
    });
    onSubmit('add-row-form', addRow);
    onSubmit('dispute-form', logDispute);
    $('btn-export').addEventListener('click', exportCsv);
    $('export-carrier').addEventListener('change', (e) => { state.sheets.exportCarrier = e.target.value; });
    $('export-month').addEventListener('change', (e) => { state.sheets.exportMonth = e.target.value; });

    document.querySelectorAll('#erp-tabs button').forEach((button) => {
      button.addEventListener('click', () => {
        state.erp.screen = button.dataset.screen;
        renderErp();
      });
    });
    $('btn-upload').addEventListener('click', uploadExport);
    $('export-file').addEventListener('change', (e) => { state.erp.selectedFile = e.target.value; });
    onSubmit('payment-form', schedulePayment);
    onSubmit('carrier-form', addCarrier);
  }

  // ------------------------------------------------------------ the context
  //
  // What is on screen now, as plain JSON. Read by the capture script (facts().context).
  // An email's "type" is never part of it.

  window.__encoreContext = () => {
    const email = openEmail();
    const attachment = openAttachment();
    return {
      tool: state.tool,
      mail: {
        view: state.mail.view,
        email: email ? {
          id: email.id,
          from: email.from,
          from_email: email.from_email,
          subject: email.subject,
          received: email.received,
          body: email.body,
          attachments: (email.attachments || []).map((a) => a.filename),
          answered: !!email.answered,
        } : null,
        attachment: attachment ? {
          filename: attachment.filename,
          kind: attachment.kind,
          title_lines: (attachment.title_lines || []).map(String),
          columns: (attachment.columns || []).map(String),
          rows: (attachment.rows || []).map((row) => row.map(String)),
          total_line: attachment.total_line || '',
        } : null,
      },
      sheets: {
        sheet: state.sheets.sheet,
        tracker_rows: state.sheets.tracker.length,
        exports: state.sheets.exports.map((x) => ({ file: x.file, rows: x.rows, total: x.total })),
      },
      erp: {
        screen: state.erp.screen,
        batches: state.erp.batches.map((b) => ({ file: b.file, rows: b.rows, total: b.total })),
      },
      status: state.status,
    };
  };

  // Not part of the contract: the whole desk as JSON, for checking a finished run.
  window.__deskState = () => {
    const strip = (row) => {
      const copy = Object.assign({}, row);
      delete copy.added;
      return copy;
    };
    return JSON.parse(JSON.stringify({
      case_id: state.caseId,
      inbox: state.emails.map((e) => e.id),
      archived: state.archived.map((e) => e.id),
      replies: state.replies,
      tracker_rows: state.sheets.tracker.map(strip),
      disputes: state.sheets.disputes.map(strip),
      exports: state.sheets.exports,
      batches: state.erp.batches.map(strip),
      scheduled_payments: state.erp.scheduled.map(strip),
      carriers: state.carriers.map(strip),
    }));
  };

  // ---------------------------------------------------------------- loading

  function load(data) {
    state.today = data.today || '';
    state.carriers = (data.carriers || []).map((c) => Object.assign({}, c));
    // Newest first. The email's type stays in the data and is never shown.
    state.emails = (data.emails || [])
      .map((e) => ({
        id: String(e.id),
        from: e.from,
        from_email: e.from_email,
        subject: e.subject,
        received: e.received,
        unread: !!e.unread,
        answered: false,
        body: e.body || '',
        attachments: e.attachments || [],
      }))
      .sort((a, b) => String(b.received).localeCompare(String(a.received)));
    state.sheets.tracker = (data.tracker_rows || []).map((r) => Object.assign({}, r));
    state.sheets.disputes = (data.disputes || []).map((r) => Object.assign({}, r));
    state.sheets.payables = (data.payables || []).map((r) => Object.assign({}, r));
    state.erp.scheduled = (data.scheduled_payments || []).map((r) => Object.assign({}, r));
    $('today').textContent = longDate(state.today);
    $('inbox-empty').textContent = 'No messages in the inbox.';
  }

  function start() {
    const asked = new URLSearchParams(location.search).get('case') || '';
    state.caseId = /^[A-Za-z0-9_-]+$/.test(asked) ? asked : DEFAULT_CASE;
    wire();
    render();
    fetch('data/' + state.caseId + '.json')
      .then((response) => {
        if (!response.ok) throw new Error('HTTP ' + response.status);
        return response.json();
      })
      .then((data) => {
        load(data);
        render();
      })
      .catch((error) => {
        $('inbox-empty').textContent = 'Could not load case "' + state.caseId + '" (' + error.message + ').';
        $('inbox-empty').hidden = false;
      });
  }

  start();
})();
