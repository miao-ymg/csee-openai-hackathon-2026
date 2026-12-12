const workspaceDate = '2026-12-07';
const storageKey = 'invoice-desk.v1';
const money = new Intl.NumberFormat('en-IE', { style: 'currency', currency: 'EUR' });
const calendar = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC',
});
const statuses = {
  open: { label: 'Open', group: 'open' },
  follow: { label: 'Follow-up scheduled', group: 'waiting' },
  waiting: { label: 'Waiting on customer', group: 'waiting' },
  payment: { label: 'Payment review', group: 'review' },
  dispute: { label: 'Billing dispute', group: 'review' },
  paid: { label: 'Paid', group: 'paid' },
};
const actions = {
  draft: { title: 'Draft reply', label: 'Message', submit: 'Save draft', field: 'message' },
  follow: { title: 'Schedule follow-up', label: 'Follow-up date', submit: 'Save follow-up', field: 'date' },
  wait: { title: 'Wait for update', label: 'Check-in date', submit: 'Mark as waiting', field: 'date' },
  payment: { title: 'Check payment', label: 'Transfer reference', submit: 'Flag for payment review', field: 'reference' },
  dispute: { title: 'Open billing dispute', label: 'Billing issue', submit: 'Open dispute', field: 'note' },
  note: { title: 'Add internal note', label: 'Note', submit: 'Save note', field: 'note' },
};

const el = (id) => document.getElementById(id);
const setText = (id, value) => { el(id).textContent = value; };
const formatDate = (date) => date ? calendar.format(new Date(date)) : '—';
const formatMoney = (cents) => Number.isInteger(cents) ? money.format(cents / 100) : '—';
const dialog = el('action-dialog');
const form = el('action-form');
const actionButtons = [...document.querySelectorAll('[data-action]')];
const filterButtons = [...document.querySelectorAll('[data-filter]')];
const newInvoice = (source) => ({
  ...source, status: 'open', nextCheck: null, draft: '', matchedReference: '', activity: [],
});

function loadInvoices() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey));
    if (Array.isArray(saved) && saved.length) return saved;
  } catch {
    // The local page remains usable when browser storage is disabled.
  }
  return sampleInvoices.map(newInvoice);
}

let invoices = loadInvoices();
const linkedInvoice = () => new URLSearchParams(location.hash.slice(1)).get('invoice');
let invoice = invoices.find((item) => item.id === (linkedInvoice() || 'INV-204')) || invoices[0];
let filter = 'all';
let replyVisible = false;
let activeAction;
let matchReference = '';
let dialogTrigger;
let notificationTimer;

function persist() {
  try {
    sessionStorage.setItem(storageKey, JSON.stringify(invoices));
    return true;
  } catch {
    return false;
  }
}

function notify(message) {
  clearTimeout(notificationTimer);
  setText('notification', message);
  el('notification').hidden = false;
  notificationTimer = setTimeout(() => { el('notification').hidden = true; }, 5500);
}

function renderQueue() {
  const query = el('search').value.trim().toLowerCase();
  const visible = invoices.filter((item) => (
    (filter === 'all' || statuses[item.status].group === filter) &&
    `${item.id} ${item.name}`.toLowerCase().includes(query)
  ));
  setText('queue-count', `${visible.length} of ${invoices.length} invoices`);
  const rows = visible.map((item) => {
    const row = document.createElement('li');
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'queue-row';
    button.setAttribute('aria-pressed', String(item === invoice));
    button.dataset.invoice = item.id;
    for (const [tag, className, value] of [
      ['strong', '', item.name],
      ['span', 'amount', formatMoney(item.status === 'paid' ? 0 : item.amountCents)],
      ['span', 'code', item.id],
      ['span', 'queue-status', statuses[item.status].label],
    ]) {
      const part = document.createElement(tag);
      part.className = className;
      part.textContent = value;
      button.append(part);
    }
    row.append(button);
    return row;
  });
  if (!rows.length) {
    const empty = document.createElement('li');
    empty.className = 'queue-empty';
    empty.textContent = 'No invoices match this view.';
    rows.push(empty);
  }
  el('queue').replaceChildren(...rows);
}

function renderReply() {
  el('reply-preview').hidden = replyVisible;
  el('customer-reply').hidden = !replyVisible;
  setText('reply-text', replyVisible ? invoice.reply : '');
}

function renderActivity() {
  const history = [...invoice.activity];
  if (invoice.replyDate) history.push({ detail: 'Customer replied', date: invoice.replyDate });
  if (invoice.reminderDate) history.push({ detail: 'Initial reminder sent', date: invoice.reminderDate });
  el('activity').replaceChildren(...history.map((event) => {
    const item = document.createElement('li');
    const timestamp = document.createElement('time');
    item.textContent = event.detail;
    timestamp.dateTime = event.date;
    timestamp.textContent = formatDate(event.date);
    item.append(timestamp);
    return item;
  }));
}

function renderInvoice() {
  const status = statuses[invoice.status];
  setText('invoice-number', invoice.id);
  setText('customer-name', invoice.name);
  setText('invoice-subject', invoice.subject || '');
  setText('invoice-status', status.label);
  el('invoice-status').dataset.state = invoice.status;
  el('invoice-status').dataset.group = status.group;
  const outstanding = invoice.status === 'paid' ? 0 : invoice.amountCents;
  setText('balance', formatMoney(outstanding));
  el('balance').dataset.amountCents = Number.isInteger(outstanding) ? outstanding : '';
  setText('due-date', formatDate(invoice.dueDate));
  setText('next-check', formatDate(invoice.nextCheck));
  el('next-check').dataset.date = invoice.nextCheck || '';
  setText('reminder-date', formatDate(invoice.reminderDate));
  el('prior-message').parentElement.hidden = !invoice.reminderDate;
  setText('reply-preview-date', invoice.replyDate ? formatDate(invoice.replyDate) : '');
  setText('reply-author', invoice.contact || invoice.name);
  setText('reply-date', invoice.replyDate ? formatDate(invoice.replyDate) : '');
  setText('draft-text', invoice.draft);
  el('draft-card').hidden = !invoice.draft;
  setText('line-description', invoice.subject || '—');
  setText('original-total', formatMoney(invoice.amountCents));
  setText('payment-reference', invoice.matchedReference || '—');
  for (const button of actionButtons) {
    button.disabled = invoice.status === 'paid' && !['draft', 'note'].includes(button.dataset.action);
  }
  renderReply();
  renderActivity();
}

function selectInvoice(item, writeLocation) {
  if (invoice !== item) replyVisible = false;
  invoice = item;
  if (writeLocation) location.hash = new URLSearchParams({ invoice: item.id });
  renderQueue();
  renderInvoice();
}

function record(detail, changed = {}) {
  Object.assign(invoice, changed);
  invoice.activity.unshift({ detail, date: workspaceDate });
  const saved = persist();
  dialog.close();
  renderQueue();
  renderInvoice();
  notify(saved ? detail : `${detail} Reloading will clear local changes.`);
}

function formButton(text, name, style = 'primary') {
  const button = document.createElement('button');
  button.type = 'submit';
  button.className = style;
  button.name = 'intent';
  button.value = name;
  button.textContent = text;
  return button;
}

function openAction(type, trigger) {
  activeAction = type;
  dialogTrigger = trigger;
  matchReference = '';
  const action = actions[type];
  setText('dialog-title', action.title);
  const label = document.createElement('label');
  label.htmlFor = 'action-value';
  label.textContent = action.label;
  const field = document.createElement(action.field === 'reference' || action.field === 'date' ? 'input' : 'textarea');
  field.id = 'action-value';
  field.required = true;
  if (action.field === 'date') {
    field.type = 'date';
    field.min = workspaceDate;
    field.value = invoice.nextCheck || '';
  } else {
    field.maxLength = action.field === 'reference' ? 100 : 2000;
    if (type === 'draft') field.value = invoice.draft;
  }
  const fields = el('action-fields');
  const controls = el('action-controls');
  fields.replaceChildren(label, field);
  controls.replaceChildren();
  if (type === 'payment') {
    const hint = document.createElement('p');
    hint.className = 'muted';
    hint.textContent = 'Search the simulated ledger using the customer’s transfer reference.';
    const result = document.createElement('p');
    result.id = 'payment-result';
    result.setAttribute('role', 'status');
    fields.append(hint, result);
    const commit = formButton(action.submit, 'save-payment', 'secondary');
    commit.hidden = true;
    controls.append(formButton('Look up transfer', 'lookup-payment'), commit);
    field.addEventListener('input', () => {
      matchReference = '';
      result.textContent = '';
      commit.hidden = true;
    });
  } else {
    controls.append(formButton(action.submit, 'save'));
  }
  dialog.showModal();
  field.focus();
}

function handlePayment(intent, reference) {
  const normalized = reference.toUpperCase();
  const transfer = findPracticeTransfer(normalized);
  const matches = transfer && transfer.invoiceId === invoice.id && transfer.amountCents === invoice.amountCents;
  if (intent === 'lookup-payment') {
    matchReference = matches ? normalized : '';
    let result = `No simulated transfer found for ${normalized}.`;
    if (transfer) {
      result = `${formatMoney(transfer.amountCents)} received ${formatDate(transfer.receivedOn)} for ${transfer.invoiceId}.`;
      if (!matches) result += ' This transfer does not match the current invoice.';
    }
    setText('payment-result', result);
    const button = el('action-controls').querySelector('[value="save-payment"]');
    button.textContent = matches ? 'Record matched payment' : 'Flag for payment review';
    button.hidden = false;
    return;
  }
  if (matchReference && matches && matchReference === normalized) {
    record(`Payment matched · ${normalized}`, { status: 'paid', matchedReference: normalized, nextCheck: null });
  } else {
    record(`Payment to verify · ${normalized}`, { status: 'payment', nextCheck: null });
  }
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  const field = el('action-value');
  const value = field.value.trim();
  if (!value) {
    field.value = '';
    field.reportValidity();
    return;
  }
  switch (activeAction) {
    case 'draft': record('Reply draft saved', { draft: value }); break;
    case 'follow': record(`Follow-up scheduled for ${formatDate(value)}`, { status: 'follow', nextCheck: value }); break;
    case 'wait': record(`Waiting for customer until ${formatDate(value)}`, { status: 'waiting', nextCheck: value }); break;
    case 'payment': handlePayment(event.submitter?.value || 'lookup-payment', value); break;
    case 'dispute': record(`Billing dispute opened · ${value}`, { status: 'dispute', nextCheck: null }); break;
    case 'note': record(value); break;
  }
});

el('action-dialog').querySelector('.close-dialog').addEventListener('click', () => dialog.close());
dialog.addEventListener('close', () => {
  if (dialogTrigger && !dialogTrigger.disabled) dialogTrigger.focus();
});
for (const button of actionButtons) {
  button.addEventListener('click', () => openAction(button.dataset.action, button));
}
el('edit-draft').addEventListener('click', (event) => openAction('draft', event.currentTarget));
el('queue').addEventListener('click', (event) => {
  const button = event.target.closest('[data-invoice]');
  if (!button) return;
  selectInvoice(invoices.find((item) => item.id === button.dataset.invoice), true);
  el('customer-name').setAttribute('tabindex', '-1');
  el('customer-name').focus({ preventScroll: true });
  if (matchMedia('(max-width: 680px)').matches) el('invoice').scrollIntoView({ block: 'start' });
});
window.addEventListener('hashchange', () => {
  const item = invoices.find((candidate) => candidate.id === linkedInvoice());
  if (item && item !== invoice) selectInvoice(item, false);
});
el('reveal-reply').addEventListener('click', () => {
  replyVisible = true;
  renderReply();
  el('customer-reply').setAttribute('tabindex', '-1');
  el('customer-reply').focus({ preventScroll: true });
});
el('reset-invoice').addEventListener('click', () => {
  Object.assign(invoice, newInvoice(invoice));
  replyVisible = false;
  persist();
  renderQueue();
  renderInvoice();
  document.dispatchEvent(new CustomEvent('invoice-reset', { detail: invoice.id }));
  el('reveal-reply').focus({ preventScroll: true });
  notify(`Demo reset for ${invoice.id}`);
});
el('search').addEventListener('input', renderQueue);
for (const button of filterButtons) {
  button.addEventListener('click', () => {
    filter = button.dataset.filter;
    for (const item of filterButtons) item.setAttribute('aria-pressed', String(item === button));
    renderQueue();
  });
}

el('import').addEventListener('change', async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  try {
    const rows = JSON.parse(await file.text());
    const valid = Array.isArray(rows) && rows.length && rows.every((row) =>
      ['id', 'name', 'reply'].every((key) => typeof row?.[key] === 'string' && row[key].trim())
    );
    if (!valid || new Set(rows.map(({ id }) => id)).size !== rows.length) {
      notify('Use a JSON array with a unique id, name and reply for each case.');
      return;
    }
    const byId = new Map(invoices.map((item) => [item.id, item]));
    for (const { id, name, reply } of rows) {
      const existing = byId.get(id);
      if (existing) Object.assign(existing, { name, reply });
      else byId.set(id, newInvoice({ id, name, reply }));
    }
    invoices = [...byId.values()];
    const saved = persist();
    renderQueue();
    renderInvoice();
    notify(`${rows.length} cases imported.${saved ? '' : ' Reloading will clear local changes.'}`);
  } catch {
    notify('Could not read the case pack. Use a valid JSON file.');
  } finally {
    event.target.value = '';
  }
});

el('workspace-date').dateTime = workspaceDate;
renderQueue();
renderInvoice();
