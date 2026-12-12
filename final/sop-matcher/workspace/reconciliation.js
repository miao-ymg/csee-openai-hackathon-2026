import { dateLabel, el, facts, link, money, pageHeading, periodLabel, request, status } from './ui.js';

const columns = ['Policy number', 'Insured person', 'Premium (USD)', 'Rate (%)', 'Commission (USD)'];

function rowTable(entries, id, editable = true) {
  const body = el('tbody');
  const foot = el('td', { class: 'num', colspan: editable ? '2' : '1' });
  const table = el('table', { 'aria-label': id === 'policy-lines' ? 'Policy lines' : 'Proposed policy lines' },
    el('thead', {}, el('tr', {},
      columns.map((column, index) => el('th', { scope: 'col', class: index >= 2 ? 'num' : null }, column)),
      editable && el('th', { scope: 'col' }, el('span', { class: 'sr-only' }, 'Actions')))),
    body, el('tfoot', {}, el('tr', {}, el('th', { scope: 'row', colspan: '4' }, 'Commission total'), foot)));

  function updateTotal() {
    const cents = rows().reduce((sum, row) => sum + (Math.round(Number(row[4]) * 100) || 0), 0);
    foot.textContent = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(cents / 100);
  }

  function rows() {
    return Array.from(body.rows, row => columns.map((_, index) =>
      row.cells[index].querySelector('input')?.value ?? row.cells[index].textContent));
  }

  function labelInputs() {
    Array.from(body.rows).forEach((row, index) => {
      row.querySelectorAll('input').forEach((input, column) => {
        input.setAttribute('aria-label', columns[column] + ', row ' + (index + 1));
      });
      row.querySelector('button').setAttribute('aria-label', 'Remove policy row ' + (index + 1));
    });
  }

  function append(values, focus = false) {
    const row = el('tr');
    values.forEach((value, index) => {
      const field = editable ? el('input', {
        type: 'text', value, autocomplete: 'off', inputmode: index >= 2 ? 'decimal' : null,
      }) : value;
      row.append(el('td', { class: index >= 2 ? 'num' : null }, field));
    });
    if (editable) {
      const remove = el('button', { type: 'button', class: 'icon-button' }, '×');
      remove.onclick = () => {
        row.remove();
        labelInputs();
        updateTotal();
        (body.querySelector('input') || add).focus();
      };
      row.append(el('td', { class: 'row-actions' }, remove));
    }
    body.append(row);
    if (editable) labelInputs();
    if (focus) row.querySelector('input').focus();
  }

  function replace(values) {
    body.replaceChildren();
    values.forEach(row => append(row));
    updateTotal();
  }

  const add = el('button', { type: 'button' }, 'Add policy row');
  add.onclick = () => append(Array(columns.length).fill(''), true);
  body.addEventListener('input', updateTotal);
  replace(entries);
  return { wrapper: el('div', { id, class: 'table-scroll' }, table), add, rows, replace };
}

export function sourceEmail(email, href) {
  return el('section', { class: 'panel record-panel' },
    el('h2', {}, 'Source Email'),
    facts([['Subject', email.subject], ['From', email.from], ['Received', dateLabel(email.date, true)]]),
    link('Open source email', href, 'button'));
}

export function statementDetail(record, email, href, sourceHref, backHref, params) {
  const banner = el('p', { class: 'feedback', role: 'status', hidden: '' });
  const badge = status(record.status);
  const statement = el('div', {
    id: 'statement-record', 'data-record': record.id, 'data-revision': record.revision,
  });
  const table = rowTable(record.sheet.entries, 'policy-lines');
  const save = el('button', { type: 'submit', class: 'primary' }, 'Save statement');
  const csvField = el('textarea', { id: 'csv-input', rows: '6', spellcheck: 'false' });
  const importButton = el('button', { type: 'button' }, 'Apply CSV to table');
  const csvImport = el('details', { class: 'csv-import' }, el('summary', {}, 'CSV import'),
    el('label', { for: 'csv-input' }, 'Statement CSV'), csvField, importButton);
  const history = el('ol', { class: 'activity-list' });
  const summary = el('div');
  const issue = el('p', { class: 'review-note' });
  let revision = record.revision;
  let updated = record;

  function show(message, state) {
    banner.textContent = message;
    banner.dataset.outcome = state;
    banner.hidden = false;
  }

  function refresh(record) {
    updated = record;
    revision = record.revision;
    statement.dataset.revision = String(revision);
    badge.textContent = record.status;
    badge.dataset.state = record.status;
    summary.replaceChildren(facts([
      ['Carrier', record.party], ['Commission period', periodLabel(record.period)],
      ['Policy lines', String(record.sheet.rows)], ['Commission total', money(record.sheet.total) + ' USD'],
    ]));
    issue.textContent = record.issue || (record.sheet.missing
      ? record.sheet.missing + ' policy lines have missing premium or rate values.' : '');
    issue.hidden = !issue.textContent;
    history.replaceChildren(...record.activity.slice().reverse().map(event => el('li', {},
      el('strong', {}, 'Saved by ' + event.actor),
      el('span', {}, event.rows + ' policy lines · ' + money(event.total) + ' USD'),
      el('time', { datetime: event.at }, dateLabel(event.at, true)))));
    history.hidden = record.activity.length === 0;
    noActivity.hidden = record.activity.length !== 0;
  }

  importButton.onclick = async () => {
    importButton.disabled = true;
    try {
      const sheet = await request('/api/commission/parse-csv', { csv: csvField.value });
      table.replace(sheet.entries);
      csvImport.open = false;
      show('CSV applied to the table. Save the statement to keep these rows.', 'imported');
    } catch (error) {
      show(error.message, 'failed');
    } finally {
      importButton.disabled = false;
    }
  };

  const form = el('form', { class: 'panel form-panel' },
    el('div', { class: 'section-heading' }, el('h2', {}, 'Policy Lines'), el('div', { class: 'actions' }, table.add, save)),
    table.wrapper, csvImport);
  form.onsubmit = async event => {
    event.preventDefault();
    if (!event.isTrusted || save.disabled) return;
    save.disabled = true;
    try {
      const record = await request('/api/statements/' + encodeURIComponent(updated.id), {
        revision, rows: table.rows(), actor: params.get('entry') === 'assistant' ? 'Assistant' : 'Operator',
      });
      refresh(record);
      table.replace(record.sheet.entries);
      show('Save acknowledged', 'saved');
    } catch (error) {
      show(error.message, 'failed');
    } finally {
      save.disabled = false;
    }
  };

  const noActivity = el('p', { class: 'muted' }, 'No saves recorded yet.');
  const panels = {
    overview: el('section', { class: 'panel record-panel' }, el('h2', {}, 'Overview'), summary, issue),
    'policy-lines': form,
    source: sourceEmail(email, sourceHref),
    activity: el('section', { class: 'panel record-panel' }, el('h2', {}, 'Activity'), noActivity, history),
  };
  const nav = el('nav', { class: 'detail-tabs', 'aria-label': 'Statement sections' });
  const tabs = Object.entries({ overview: 'Overview', 'policy-lines': 'Policy Lines', source: 'Source Email', activity: 'Activity' });
  function selectTab(value) {
    tabs.forEach(([key], index) => {
      panels[key].hidden = key !== value;
      nav.children[index].setAttribute('aria-pressed', String(key === value));
    });
  }
  tabs.forEach(([key, title]) => {
    const button = el('button', { type: 'button' }, title);
    button.onclick = () => {
      params.set('tab', key);
      historyReplace(href, params);
      selectTab(key);
    };
    nav.append(button);
  });
  refresh(record);
  selectTab(Object.hasOwn(panels, params.get('tab')) ? params.get('tab') : 'overview');
  statement.append(
    link('← Back to statements', backHref, 'back-link'),
    pageHeading(record.id, record.party + ' · ' + periodLabel(record.period), badge),
    nav, banner, ...Object.values(panels),
  );
  return statement;
}

function historyReplace(path, params) {
  window.history.replaceState(null, '', path + '?' + params);
}

export function proposal(email, record, recordHref) {
  if (email.decision === 'ask') {
    return el('section', { id: 'handover', class: 'suggestion', 'aria-label': 'Clarification needed' },
      el('h3', {}, 'Clarification needed'), el('p', {}, email.clarification_question));
  }
  if (email.decision !== 'offer' || record?.module !== 'reconciliation' || record.revision || !record.sheet.rows) return null;

  const preview = rowTable(record.sheet.entries, 'preview-lines', false);
  const previewDetails = el('details', {}, el('summary', {}, 'Review proposed policy lines'), preview.wrapper);
  const feedback = el('p', { class: 'feedback', role: 'status', hidden: '' });
  const accept = el('button', { type: 'button', class: 'primary' }, 'Accept');
  const edit = el('button', { type: 'button' }, 'Edit');
  const reject = el('button', { type: 'button' }, 'Reject');
  const actions = el('div', { class: 'actions' }, accept, edit, reject);
  const card = el('section', { id: 'handover', class: 'suggestion', 'aria-label': 'Commission suggestion' },
    el('h3', {}, 'Prepare commission statement', ' ',
      el('span', { class: 'badge confidence-badge' }, email.confidence + '% confident')),
    el('p', {}, email.reasoning),
    el('p', { class: 'muted' }, link(record.id, recordHref), ' · ', record.sheet.rows + ' policy lines · ' + money(record.sheet.total) + ' USD'),
    previewDetails, actions, feedback);
  let editor = null;

  function show(message, state) {
    feedback.textContent = message;
    feedback.dataset.outcome = state;
    feedback.hidden = false;
  }

  if (typeof window.applyApprovedStatement !== 'function') {
    accept.disabled = true;
    edit.disabled = true;
    show('Start the local browser agent to approve this suggestion.', 'info');
  }
  edit.onclick = () => {
    if (editor) return;
    editor = rowTable(record.sheet.entries, 'approval-lines');
    previewDetails.open = true;
    preview.wrapper.replaceWith(editor.wrapper, editor.add);
    accept.textContent = 'Confirm changes';
    edit.hidden = true;
    editor.wrapper.querySelector('input')?.focus();
  };
  reject.onclick = () => {
    actions.hidden = true;
    previewDetails.hidden = true;
    show('Suggestion rejected.', 'rejected');
  };
  accept.onclick = async event => {
    if (!event.isTrusted || accept.disabled) return;
    const token = crypto.randomUUID();
    const rows = editor ? editor.rows() : record.sheet.entries;
    const approval = { record: record.id, revision: record.revision, rows, token };
    card.dataset.approval = JSON.stringify(approval);
    for (const button of card.querySelectorAll('button')) button.disabled = true;
    for (const input of card.querySelectorAll('input')) input.readOnly = true;
    show('Saving and verifying in Cedarbridge ERP…', 'info');
    try {
      const receipt = await window.applyApprovedStatement(approval);
      show(receipt.message, receipt.outcome);
      if (receipt.path) feedback.append(' · ', link(
        receipt.outcome === 'verified' ? 'Open saved statement' : 'Open statement', receipt.path));
      if (receipt.outcome !== 'invalid') actions.hidden = true;
    } catch {
      show('Browser operation failed. Review the statement before retrying.', 'failed');
      actions.hidden = true;
    } finally {
      delete card.dataset.approval;
      for (const button of card.querySelectorAll('button')) button.disabled = false;
      for (const input of card.querySelectorAll('input')) input.readOnly = false;
    }
  };
  return card;
}
