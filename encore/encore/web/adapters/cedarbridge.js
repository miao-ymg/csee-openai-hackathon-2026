// Page reader for the Cedarbridge ERP workspace (data/sop-matcher/workspace).
// Defines window.__encoreContext(), which capture.js attaches to every event (docs/contracts.md, section 9).
// It reports only what the page shows: the open email, its attachment preview, the open statement
// and its Policy Lines. Python turns this into the matcher's page context (encore/cedarbridge.py).
(() => {
  'use strict';
  if (window.top !== window) return;

  // Cedarbridge draws its own offline suggestion under an email. While Encore is attached it is
  // hidden, so the clerk sees one companion, not two.
  const hideOwnSuggestion = () => {
    if (document.getElementById('encore-cedarbridge-style')) return;
    const style = document.createElement('style');
    style.id = 'encore-cedarbridge-style';
    style.textContent = '#mail-message > #handover { display: none !important; }';
    (document.head || document.documentElement).appendChild(style);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', hideOwnSuggestion, { once: true });
  else hideOwnSuggestion();

  const clean = (s) => String(s == null ? '' : s).replace(/\s+/g, ' ').trim();
  const text = (el) => (el ? clean(el.innerText == null ? el.textContent : el.innerText) : '');

  function facts(scope) {
    const out = {};
    if (!scope) return out;
    scope.querySelectorAll('dl.facts > div').forEach((pair) => {
      const dt = pair.querySelector('dt');
      const dd = pair.querySelector('dd');
      if (dt && dd) out[text(dt)] = text(dd);
    });
    return out;
  }

  function section() {
    const current = document.querySelector('.sidebar [aria-current="page"]');
    return current ? current.dataset.section : 'home';
  }

  function mail() {
    const message = document.getElementById('mail-message');
    if (!message) return null;
    const head = facts(message.querySelector('header'));
    const id = decodeURIComponent((location.pathname.split('/mail/')[1] || '').replace(/\/$/, ''));
    const recordLink = message.querySelector('.message-actions a.button');
    const details = message.querySelector('details.attachment');
    const pdf = details && details.querySelector('a.attachment-link');
    const pdfHref = pdf ? pdf.getAttribute('href') : null;
    const filename = pdfHref ? decodeURIComponent(pdfHref.split('/').pop()) : null;
    const body = message.querySelector('.message-body');
    return {
      email: {
        id: id,
        from: head.From || '',
        to: head.To || '',
        received: head.Received || '',
        subject: text(message.querySelector('header h2')),
        // The body keeps its line breaks: a table pasted into an email is read line by line.
        body: body ? String(body.textContent || '').trim() : '',
        attachments: filename ? [filename] : [],
        record: recordLink ? {
          label: text(recordLink),
          href: recordLink.getAttribute('href'),
          id: decodeURIComponent((recordLink.getAttribute('href') || '').split('?')[0].split('/').pop() || ''),
        } : null,
      },
      // The attachment counts as open once the clerk expanded its preview.
      attachment: details && details.open ? {
        filename: filename,
        href: pdfHref,
        preview: details.querySelector('pre') ? String(details.querySelector('pre').textContent || '') : '',
      } : null,
    };
  }

  function statement() {
    const record = document.getElementById('statement-record');
    if (!record) return null;
    const banner = record.querySelector(':scope > p.feedback');
    const tab = record.querySelector('.detail-tabs button[aria-pressed="true"]');
    const table = record.querySelector('#policy-lines table');
    const columns = table ? Array.from(table.querySelectorAll('thead th'), text).filter((c) => c && c !== 'Actions') : [];
    const rows = table ? Array.from(table.querySelectorAll('tbody tr'), (tr) =>
      Array.from(tr.querySelectorAll('input'), (input) => input.value)) : [];
    const source = Array.from(record.querySelectorAll('section.record-panel')).find((s) => text(s.querySelector('h2')) === 'Source Email');
    const sourceLink = source && source.querySelector('a.button');
    const overview = Array.from(record.querySelectorAll('section.record-panel')).find((s) => text(s.querySelector('h2')) === 'Overview');
    const badge = record.querySelector('.page-heading .badge');
    return {
      id: record.dataset.record,
      revision: Number(record.dataset.revision),
      status: text(badge),
      tab: text(tab),
      overview: facts(overview),
      columns: columns,
      rows: rows,
      total: text(table && table.querySelector('tfoot td')),
      banner: banner && !banner.hidden ? { text: text(banner), outcome: banner.dataset.outcome || '' } : null,
      source: source ? Object.assign(facts(source), {
        href: sourceLink ? sourceLink.getAttribute('href') : null,
        id: sourceLink ? decodeURIComponent((sourceLink.getAttribute('href') || '').split('?')[0].split('/').pop() || '') : null,
      }) : null,
    };
  }

  window.__encoreContext = () => {
    const st = statement();
    return {
      app: 'cedarbridge',
      tool: section(),
      route: location.pathname,
      cedarbridge_mail: mail(),
      statement: st,
      status: st && st.banner ? st.banner.text : '',
    };
  };
})();
