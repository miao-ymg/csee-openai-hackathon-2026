import { dateLabel, el, facts, link, money, pageHeading, periodLabel, request, status } from './ui.js';
import { proposal, sourceEmail, statementDetail } from './reconciliation.js';

const sections = {
  home: { title: 'My Work', path: '/' },
  mail: { title: 'Mail', path: '/mail' },
  reconciliation: { title: 'Commission Reconciliation', group: 'Finance', path: '/finance/reconciliation' },
  payables: { title: 'Accounts Payable', group: 'Finance', path: '/finance/payables' },
  refunds: { title: 'Refund Requests', group: 'Customer Service', path: '/service/refunds' },
};
const main = document.querySelector('#main');
const route = location.pathname.replace(/\/$/, '') || '/';
const params = new URLSearchParams(location.search);
const section = Object.keys(sections).find(key => route === sections[key].path || route.startsWith(sections[key].path + '/'));
const config = sections[section];
const recordId = config && route.length > config.path.length ? decodeURIComponent(route.slice(config.path.length + 1)) : null;
const read = new Set(JSON.parse(localStorage.getItem('cedarbridge.read-mail') || '[]'));

function remembered(key) {
  return new URLSearchParams(sessionStorage.getItem('cedarbridge.view.' + key) || '');
}

function href(key, id, query = remembered(key)) {
  return sections[key].path + (id ? '/' + encodeURIComponent(id) : '') + (query.size ? '?' + query : '');
}

function remember(key, filters) {
  sessionStorage.setItem('cedarbridge.view.' + key, filters.toString());
}

function filtersFor(names) {
  const values = new URLSearchParams();
  for (const name of names) {
    if (params.has(name)) values.set(name, params.get(name));
  }
  return values;
}

function readEmail(id, value) {
  if (value) read.add(id);
  else read.delete(id);
  localStorage.setItem('cedarbridge.read-mail', JSON.stringify([...read]));
}

function toolbar(filters, definitions, onChange) {
  const controls = el('div', { class: 'filters' });
  for (const [key, title, choices] of definitions) {
    const input = choices ? el('select', {},
      el('option', { value: '' }, 'All ' + title.toLowerCase()),
      choices.map(([value, name]) => el('option', { value }, name)))
      : el('input', { type: 'search', placeholder: title });
    input.setAttribute('aria-label', title);
    input.value = filters.get(key) || '';
    input.addEventListener(choices ? 'change' : 'input', () => {
      if (input.value) filters.set(key, input.value);
      else filters.delete(key);
      onChange();
    });
    controls.append(el('label', {}, el('span', { class: choices ? '' : 'sr-only' }, title), input));
  }
  return controls;
}

function updateNavigation() {
  for (const item of document.querySelectorAll('[data-section]')) {
    if (item.dataset.section === section) item.setAttribute('aria-current', 'page');
    if (item.dataset.section !== 'home') item.href = href(item.dataset.section);
  }
  const crumbs = document.getElementById('breadcrumbs');
  crumbs.append(link('Workspace', '/'), el('span', { 'aria-hidden': 'true' }, '/'));
  if (!config) {
    crumbs.append('Page not found');
    return;
  }
  if (config.group) crumbs.append(config.group, el('span', { 'aria-hidden': 'true' }, '/'));
  crumbs.append(recordId ? link(config.title, href(section)) : el('span', { 'aria-current': 'page' }, config.title));
  if (recordId && section !== 'mail') {
    crumbs.append(el('span', { 'aria-hidden': 'true' }, '/'), el('span', { 'aria-current': 'page' }, recordId));
  }
}

function home(data) {
  const unread = data.emails.filter(email => !email.hidden_from_inbox && !read.has(email.id)).length;
  const statements = data.records.filter(record => record.module === 'reconciliation');
  const metrics = [
    ['Unread mail', unread, href('mail', null, new URLSearchParams({ read: 'unread' })), 'Shared inbox'],
    ['Draft statements', statements.filter(record => record.status === 'Draft').length,
      href('reconciliation', null, new URLSearchParams({ status: 'Draft' })), 'Commission reconciliation'],
    ['Needs review', statements.filter(record => record.status === 'Needs review').length,
      href('reconciliation', null, new URLSearchParams({ status: 'Needs review' })), 'Commission exceptions'],
  ];
  return [
    pageHeading('My Work', 'Insurance operations'),
    el('section', { class: 'overview-links', 'aria-label': 'Work queues' }, metrics.map(([label, count, url, queue]) =>
      el('a', { class: 'metric', href: url }, el('span', { class: 'muted' }, queue),
        el('strong', {}, String(count)), el('span', {}, label), el('span', { class: 'arrow', 'aria-hidden': 'true' }, '↗')))),
    el('section', { class: 'panel shortcuts', 'aria-labelledby': 'queue-heading' },
      el('h2', { id: 'queue-heading' }, 'Business modules'),
      Object.entries(sections).filter(([, item]) => item.group).map(([key, item]) =>
        el('a', { href: href(key) }, el('span', {}, item.title), el('span', { class: 'muted' }, item.group)))),
  ];
}

function pdfAttachment(title, url, text, attributes = {}, action = null) {
  const viewer = el('iframe', { class: 'pdf-preview', title: 'PDF preview' });
  const attachment = el('details', { class: 'attachment', ...attributes },
    el('summary', {}, title),
    el('a', { href: url, class: 'attachment-link', target: '_blank', rel: 'noopener' }, 'Open PDF'),
    viewer,
    text && el('details', { class: 'attachment-text' },
      el('summary', {}, 'Extracted text'), el('pre', {}, text)),
    action);
  attachment.addEventListener('toggle', () => {
    if (attachment.open && !viewer.hasAttribute('src')) viewer.src = url + '#view=FitH&navpanes=0';
  });
  return attachment;
}

function attachment(email) {
  if (email.attachment_summary === null) return null;
  return pdfAttachment('Attachment preview', '/attachments/' + encodeURIComponent(email.id) + '.pdf',
    email.attachment_summary);
}

function documentPreviews(email, records, labels) {
  return (email.documents || []).map(document => {
    const record = records.find(item => item.id === document.record);
    const file = encodeURIComponent(document.filename);
    return pdfAttachment(document.filename, '/attachments/' + encodeURIComponent(email.id) + '/' + file,
      document.summary, { name: 'document-previews', 'data-document': document.filename },
      record && link(labels[record.module], href(record.module, record.id), 'button primary'));
  });
}

function mail(data) {
  const email = data.emails.find(item => item.id === recordId);
  let filters = filtersFor(['q', 'read']);
  if (!location.search) filters = remembered('mail');
  if (email) readEmail(email.id, true);
  const items = el('ul', { class: 'mail-items' });
  const resultCount = el('p', { class: 'list-count muted' });
  const resultBox = el('div', { class: 'mail-results' }, resultCount, items);

  function results() {
    const q = (filters.get('q') || '').toLowerCase().trim();
    const mode = filters.get('read');
    const matches = data.emails
      .filter(item => (!item.hidden_from_inbox || item.id === recordId) &&
        (item.subject + ' ' + item.from).toLowerCase().includes(q) &&
        (!mode || (mode === 'read') === read.has(item.id) || item.id === recordId))
      .sort((left, right) => (Date.parse(right.date) || 0) - (Date.parse(left.date) || 0));
    items.replaceChildren(...matches.map(item => {
      const row = el('a', { href: href('mail', item.id, filters), 'aria-current': item.id === recordId ? 'page' : null },
        el('span', { class: 'mail-meta' },
          el('span', { class: 'mail-sender' }, item.from),
          el('time', { datetime: item.date }, dateLabel(item.date))),
        el('span', { class: 'mail-subject' }, item.subject),
        !read.has(item.id) && status('Unread'));
      return el('li', { class: read.has(item.id) ? '' : 'unread' }, row);
    }));
    resultCount.textContent = matches.length ? matches.length + (matches.length === 1 ? ' message' : ' messages') : 'No matching messages';
  }

  function applyFilters() {
    remember('mail', filters);
    history.replaceState(null, '', href('mail', recordId, filters));
    results();
  }

  const queue = el('section', { id: 'inbox', class: 'panel mail-queue', 'aria-label': 'Shared inbox', tabindex: '-1' },
    toolbar(filters, [['q', 'Search subject or sender'], ['read', 'Messages', [['unread', 'Unread'], ['read', 'Read']]]], applyFilters),
    resultBox);
  applyFilters();

  let reader = el('section', { class: 'panel empty-state' },
    el('h2', {}, recordId ? 'Message not found' : 'Select a message'),
    el('p', { class: 'muted' }, 'Choose a message from the shared inbox.'));
  if (email) {
    const record = data.records.find(item => item.id === email.record);
    const linked = [record, ...(email.related_records || []).map(id => data.records.find(item => item.id === id))].filter(Boolean);
    const recordHref = record && href(record.module, record.id);
    const labels = { reconciliation: 'Open reconciliation', payables: 'Open invoice', refunds: 'Open refund request' };
    const preview = attachment(email);
    const actions = linked.map(item => {
      const url = href(item.module, item.id);
      const control = link(labels[item.module], url, 'button primary');
      if (email.refund_handoff && item.module === 'refunds' && preview) {
        control.addEventListener('click', () => {
          const target = new URL(url, location.origin);
          if (preview.open) target.searchParams.set('receipt', email.id);
          control.href = target.href;
        });
      }
      return control;
    });
    const mark = el('button', { type: 'button' }, 'Mark as unread');
    mark.onclick = () => {
      readEmail(email.id, !read.has(email.id));
      mark.textContent = read.has(email.id) ? 'Mark as unread' : 'Mark as read';
      results();
    };
    reader = el('article', { id: 'mail-message', class: 'panel message', 'aria-label': 'Message' },
      link('Back to inbox', '#inbox', 'inbox-link'),
      el('header', {}, el('h2', {}, email.subject),
        facts([['From', email.from], ['To', email.to || 'Shared inbox'], ['Received', dateLabel(email.date, true)]])),
      el('div', { class: 'actions message-actions' }, actions, mark),
      el('p', { class: 'message-body' }, email.body),
      preview, documentPreviews(email, data.records, labels),
      data.approval_surface !== 'orb' && proposal(email, record, recordHref));
  }

  return [pageHeading('Mail', 'Shared operations inbox'), el('div', { class: 'mail-layout' }, queue, reader)];
}

const recordLayouts = {
  reconciliation: {
    left: 'Statement', party: 'Carrier', third: 'Period',
    number: record => periodLabel(record.period), amount: record => record.sheet.total,
    search: 'Search statements or carriers', empty: 'No statements match these filters.',
  },
  payables: {
    left: 'Invoice', party: 'Supplier', third: 'Purchase order',
    number: record => record.reference, amount: record => record.amount,
    search: 'Search invoices, suppliers, or POs', empty: 'No invoices match these filters.',
  },
  refunds: {
    left: 'Request', party: 'Customer', third: 'Order',
    number: record => record.reference, amount: record => record.amount,
    search: 'Search requests, customers, or orders', empty: 'No refund requests match these filters.',
  },
};

function recordList(records) {
  const layout = recordLayouts[section];
  const commission = section === 'reconciliation';
  const fields = ['q', 'party', 'status', 'period', 'selected'];
  const filters = location.search ? filtersFor(fields) : remembered(section);
  const headers = [layout.left, layout.party, layout.third, ...(commission ? ['Policy lines'] : []), 'Amount (USD)', 'Status'];
  const options = field => [...new Set(records.map(record => record[field]))].sort();
  const choices = values => values.map(value => [value, value]);
  const body = el('tbody');
  const table = el('table', { 'aria-label': config.title },
    el('thead', {}, el('tr', {}, headers.map(title =>
      el('th', { scope: 'col', class: ['Amount (USD)', 'Policy lines'].includes(title) ? 'num' : null }, title)))),
    body);
  const count = el('p', { class: 'list-count muted' });
  const definitions = [
    ['q', layout.search],
    ['party', layout.party + 's', choices(options('party'))],
    ...(commission ? [['period', 'Periods', options('period').map(value => [value, periodLabel(value)])]] : []),
    ['status', 'Statuses', choices(options('status'))],
  ];

  function render() {
    const q = (filters.get('q') || '').trim().toLowerCase();
    const matches = records.filter(record =>
      [record.id, record.party, record.reference, record.description].join(' ').toLowerCase().includes(q) &&
      ['party', 'period', 'status'].every(field => !filters.has(field) || filters.get(field) === record[field]));
    body.replaceChildren(...matches.map(record => {
      const detail = href(section, record.id, new URLSearchParams());
      const selected = filters.get('selected') === record.id;
      const title = link(record.id, detail);
      if (selected) title.setAttribute('aria-current', 'true');
      title.onclick = () => {
        filters.set('selected', record.id);
        history.replaceState(null, '', href(section, null, filters));
        remember(section, filters);
      };
      return el('tr', { class: selected ? 'selected-row' : null },
        el('th', { scope: 'row' }, title), el('td', {}, record.party), el('td', {}, layout.number(record)),
        commission && el('td', { class: 'num' }, String(record.sheet.rows)),
        el('td', { class: 'num' }, money(layout.amount(record))),
        el('td', {}, status(record.status)));
    }));
    table.hidden = matches.length === 0;
    count.textContent = matches.length ? matches.length + (matches.length === 1 ? ' record' : ' records') : layout.empty;
  }

  function applyFilters() {
    remember(section, filters);
    history.replaceState(null, '', href(section, null, filters));
    render();
  }

  const panel = el('section', { class: 'panel records' }, toolbar(filters, definitions, applyFilters),
    count, el('div', { class: 'table-scroll' }, table));
  applyFilters();
  return [pageHeading(config.title, config.group), panel];
}

function business(data) {
  const records = data.records.filter(record => record.module === section);
  if (!recordId) return recordList(records);
  const record = records.find(item => item.id === recordId);
  if (!record) return [pageHeading('Record not found'), link('Back to ' + config.title, href(section), 'button')];

  const filters = remembered(section);
  filters.set('selected', record.id);
  remember(section, filters);
  const email = data.emails.find(item => item.id === record.source);
  const sourceHref = href('mail', email.id);
  const backHref = href(section, null, filters);
  if (section === 'reconciliation') {
    return [statementDetail(record, email, route, sourceHref, backHref, params)];
  }

  const payable = section === 'payables';
  return [
    link('← Back to ' + config.title, backHref, 'back-link'),
    pageHeading(record.id, record.party, status(record.status)),
    el('section', { class: 'panel record-panel' }, el('h2', {}, payable ? 'Invoice details' : 'Request details'),
      facts([
        [payable ? 'Supplier' : 'Customer', record.party],
        [payable ? 'Purchase order' : 'Order number', record.reference],
        [payable ? 'Invoice total' : 'Requested amount', money(record.amount) + ' USD'],
        [payable ? 'Description' : 'Reason', record.description],
        ...(payable ? [['Due date', record.due]] : []),
      ])),
    record.po_amount && el('section', { class: 'panel record-panel', 'aria-label': 'Invoice and purchase order' },
      el('h2', {}, 'Invoice and purchase order'),
      facts([
        ['Invoice hours', String(record.invoice_hours)], ['Invoice hourly rate', money(record.invoice_rate) + ' USD'],
        ['Purchase order hours', String(record.po_hours)], ['Purchase order hourly rate', money(record.po_rate) + ' USD'],
        ['Purchase order total', money(record.po_amount) + ' USD'],
      ])),
    sourceEmail(email, sourceHref),
  ];
}

window.addEventListener('pageshow', event => {
  if (event.persisted) location.reload();
});

try {
  const data = await request('/api/workspace');
  document.title = (config?.title || 'Workspace') + ' · Marble Corp.';
  const view = section === 'home' ? home(data) : section === 'mail' ? mail(data) :
    config ? business(data) : [pageHeading('Page not found'), link('Return to My Work', '/')];
  updateNavigation();
  main.replaceChildren(...view);
  if (section === 'mail' && recordId && matchMedia('(max-width: 960px)').matches) {
    document.getElementById('mail-message')?.scrollIntoView();
  }
} catch (error) {
  main.replaceChildren(pageHeading('Workspace unavailable'), el('p', { role: 'alert' }, error.message));
}
