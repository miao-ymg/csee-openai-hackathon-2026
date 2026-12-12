const byId = id => document.getElementById(id);
const workspace = byId('workspace');
const scenario = byId('scenario');
const messageLink = byId('message-link');
const attachment = byId('attachment');
const documentView = byId('document');
const ledger = byId('ledger');
const erp = byId('erp');
const columns = ['Policy number', 'Policyholder', 'Premium', 'Rate', 'Commission'];
const fields = [];
let revision = 0;
let brief = null;

for (let i = 0; i < 8; i++) {
  const row = ledger.insertRow();
  const number = document.createElement('th');
  number.scope = 'row';
  number.textContent = i + 1;
  row.append(number);
  fields.push(columns.map(column => {
    const input = document.createElement('input');
    input.type = 'text';
    input.autocomplete = 'off';
    input.spellcheck = false;
    input.setAttribute('aria-label', column + ', row ' + (i + 1));
    row.insertCell().append(input);
    return input;
  }));
}

const storeKey = id => 'commission-sheet-' + id;
const localSource = (id, kind) => '/api/commission/source/' + id + '/' + kind;

async function readJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error('Could not load sample');
  return response.json();
}

function values() {
  return fields.map(row => row.map(input => input.value));
}

function showSheetStatus() {
  const staged = values().filter(row => row[0] && row[1] && row[4]).length;
  byId('sheet-status').textContent = staged ? staged + (staged === 1 ? ' row staged' : ' rows staged') : 'No rows staged';
  erp.disabled = staged === 0;
}

async function loadMail() {
  const loading = ++revision;
  const id = scenario.value;
  workspace.dataset.scenario = id;
  workspace.dataset.revision = loading;
  workspace.dataset.view = 'inbox';
  brief = null;
  messageLink.disabled = true;
  messageLink.setAttribute('aria-expanded', 'false');
  attachment.setAttribute('aria-expanded', 'false');
  byId('message').hidden = true;
  documentView.hidden = true;
  documentView.replaceChildren();
  byId('mail-content').scrollTop = 0;
  byId('inbox-from').textContent = '';
  byId('inbox-subject').textContent = 'Loading inbox…';
  let saved;
  try { saved = JSON.parse(sessionStorage.getItem(storeKey(id))); } catch { saved = null; }
  fields.forEach((row, i) => row.forEach((input, j) => { input.value = saved?.[i]?.[j] ?? ''; }));
  showSheetStatus();

  try {
    const mail = await readJson(localSource(id, 'email'));
    if (loading !== revision) return;
    brief = mail;
    byId('inbox-from').textContent = mail.from;
    byId('inbox-subject').textContent = mail.subject;
    messageLink.disabled = false;
  } catch {
    if (loading === revision) byId('inbox-subject').textContent = 'Could not load sample';
  }
}

messageLink.addEventListener('click', () => {
  if (!brief) return;
  const opening = byId('message').hidden;
  messageLink.setAttribute('aria-expanded', String(opening));
  byId('message').hidden = !opening;
  if (!opening) {
    documentView.hidden = true;
    attachment.setAttribute('aria-expanded', 'false');
    workspace.dataset.view = 'inbox';
    return;
  }
  byId('subject').textContent = brief.subject;
  byId('sender').textContent = brief.from;
  byId('email-body').textContent = brief.body;
  byId('attachment-bar').hidden = scenario.value === '06';
  byId('original').href = localSource(scenario.value, 'pdf');
  workspace.dataset.view = 'message';
});

attachment.addEventListener('click', async () => {
  const loading = revision;
  if (!documentView.hidden) {
    documentView.hidden = true;
    attachment.setAttribute('aria-expanded', 'false');
    workspace.dataset.view = 'message';
    return;
  }
  attachment.setAttribute('aria-expanded', 'true');
  documentView.hidden = false;
  documentView.textContent = 'Opening attachment…';
  try {
    const doc = await readJson(localSource(scenario.value, 'document'));
    if (loading !== revision || documentView.hidden) return;
    const pages = doc.pages.map(page => {
      const image = new Image();
      image.alt = 'Attachment, page ' + page.number;
      image.dataset.page = page.number;
      image.src = 'data:image/png;base64,' + page.image;
      return image;
    });
    await Promise.all(pages.map(image => image.decode()));
    if (loading !== revision || documentView.hidden) return;
    documentView.replaceChildren(...pages);
    workspace.dataset.view = 'pdf';
  } catch {
    if (loading === revision && !documentView.hidden) documentView.textContent = 'Could not open attachment.';
  }
});

ledger.addEventListener('input', () => {
  try { sessionStorage.setItem(storeKey(scenario.value), JSON.stringify(values())); }
  catch { /* Leave the editable sheet available if local storage is unavailable. */ }
  showSheetStatus();
});
scenario.addEventListener('change', loadMail);
byId('reset').addEventListener('click', () => {
  try { sessionStorage.removeItem(storeKey(scenario.value)); } catch {}
  void loadMail();
});
erp.addEventListener('click', () => {
  byId('import-summary').textContent = byId('sheet-status').textContent + ' in the commission ledger.';
  byId('import-review').showModal();
});
if (new URLSearchParams(location.search).get('case') === '06') scenario.value = '06';
if (new URLSearchParams(location.search).get('case') === '08') scenario.value = '08';
void loadMail();
