(() => {
  const { buildSopGraph, proposeFastForward } = globalThis.FastForwardEngine;
  const graph = buildSopGraph(globalThis.FastForwardWalkthroughs);
  const el = (id) => document.getElementById(id);
  const card = el('fast-forward');
  const dialog = el('action-dialog');
  const dismissedByInvoice = new Map();
  const branchLabels = {
    draft: 'Ask for a date → Save reply draft',
    follow: 'Payment date known → Schedule follow-up',
    payment: 'Payment reported → Check ledger and record',
  };
  const submitIntent = { lookup: 'lookup-payment', 'record-payment': 'save-payment', save: 'save' };
  let presented = null;
  let outcome = null;

  function currentInvoice() {
    const balance = el('balance').dataset.amountCents;
    return {
      invoiceId: el('invoice-number').textContent,
      status: el('invoice-status').dataset.state,
      amountCents: balance === '' ? null : Number(balance),
      today: el('workspace-date').dateTime,
      replyVisible: !el('customer-reply').hidden,
      reply: el('reply-text').textContent,
      hasDraft: !el('draft-card').hidden,
    };
  }

  function verifiedResult(plan) {
    switch (plan.gate) {
      case 'draft':
        return !el('draft-card').hidden && el('draft-text').textContent === plan.value
          ? 'The reply is saved as a draft in Correspondence.' : null;
      case 'follow':
        return el('invoice-status').dataset.state === 'follow' && el('next-check').dataset.date === plan.value
          ? `The next check-in is set for ${el('next-check').textContent}.` : null;
      case 'payment':
        return el('invoice-status').dataset.state === 'paid' && el('payment-reference').textContent === plan.value
          ? `Marked paid with transfer ${plan.value} in the practice desk.` : null;
      default:
        return null;
    }
  }

  function useBrowserControls(plan) {
    for (const step of plan.steps) {
      if (currentInvoice().invoiceId !== plan.invoiceId) return null;
      if (step.operation === 'open') {
        document.querySelector(`[data-action="${step.target}"]`)?.click();
        if (!dialog.open) return null;
        continue;
      }
      if (!dialog.open) return null;
      if (step.operation === 'fill') {
        const field = el('action-value');
        if (!field) return null;
        field.value = plan.value;
        field.dispatchEvent(new Event('input', { bubbles: true }));
        continue;
      }
      const intent = submitIntent[step.operation];
      if (!intent) return null;
      const button = el('action-controls').querySelector(`[value="${intent}"]`);
      if (!button || button.hidden || button.disabled) return null;
      if (step.operation === 'record-payment' && button.textContent !== 'Record matched payment') return null;
      button.click();
    }
    return verifiedResult(plan);
  }

  function showOffer(plan) {
    el('ff-title').textContent = plan.title;
    el('ff-preview').textContent = plan.preview;
    el('ff-source-summary').textContent = plan.evidence.map(({ source }) => source).join(' · ');
    el('ff-evidence').replaceChildren(...plan.evidence.map(({ source, detail }) => {
      const row = document.createElement('li');
      const heading = document.createElement('strong');
      const value = document.createElement('span');
      heading.textContent = source;
      value.textContent = detail;
      row.append(heading, value);
      return row;
    }));
    const opening = graph.children.find(({ id }) => id === 'open-invoice');
    const reply = opening?.children.find(({ id }) => id === 'read-reply');
    el('ff-prefix').textContent = [opening.label, reply.label].join(' · ');
    el('ff-branches').replaceChildren(...(reply?.children || []).map(({ gate }) => {
      const row = document.createElement('li');
      row.textContent = branchLabels[gate];
      if (gate === plan.gate) row.setAttribute('aria-current', 'step');
      return row;
    }));
    el('ff-steps').replaceChildren(...plan.steps.map(({ label }) => {
      const step = document.createElement('li');
      step.textContent = label;
      return step;
    }));
    el('ff-recording').textContent = plan.recording.source;
    card.dataset.state = 'ready';
    el('ff-offer').hidden = false;
    card.hidden = false;
    el('ff-announcement').textContent = `Fast Forward available. ${plan.title}.`;
  }

  function refresh() {
    const invoice = currentInvoice();
    if (outcome && outcome.invoiceId !== invoice.invoiceId) outcome = null;
    if (outcome) {
      presented = null;
      el('ff-title').textContent = outcome.confirmed ? 'Fast forward complete' : 'Review the invoice';
      el('ff-preview').textContent = outcome.message;
      el('ff-offer').hidden = true;
      card.dataset.state = outcome.confirmed ? 'complete' : 'review';
      card.hidden = false;
      return;
    }
    const next = dialog.open ? null : proposeFastForward(graph, invoice, findPracticeTransfer);
    if (!next || dismissedByInvoice.get(invoice.invoiceId)?.has(next.fingerprint)) {
      presented = null;
      card.hidden = true;
      return;
    }
    if (presented?.fingerprint !== next.fingerprint) {
      card.querySelector('details').open = false;
      showOffer(next);
    }
    presented = next;
  }

  el('ff-dismiss').addEventListener('click', () => {
    if (!presented) return;
    const dismissed = dismissedByInvoice.get(presented.invoiceId) ?? new Set();
    dismissed.add(presented.fingerprint);
    dismissedByInvoice.set(presented.invoiceId, dismissed);
    refresh();
    el('customer-reply').focus({ preventScroll: true });
    el('ff-announcement').textContent = 'Fast Forward dismissed for this reply.';
  });

  el('ff-approve').addEventListener('click', () => {
    if (!presented || dialog.open) return;
    const plan = proposeFastForward(graph, currentInvoice(), findPracticeTransfer);
    if (!plan || plan.fingerprint !== presented.fingerprint) {
      refresh();
      el('ff-announcement').textContent = 'The invoice context changed. Review the current suggestion.';
      return;
    }
    const confirmed = useBrowserControls(plan);
    if (!confirmed && dialog.open) dialog.close();
    outcome = {
      invoiceId: plan.invoiceId,
      confirmed: Boolean(confirmed),
      message: confirmed || 'The expected result could not be verified. Check the invoice and its activity.',
    };
    refresh();
    el('ff-announcement').textContent = outcome.message;
  });

  document.addEventListener('invoice-reset', ({ detail: invoiceId }) => {
    dismissedByInvoice.delete(invoiceId);
    if (outcome?.invoiceId === invoiceId) outcome = null;
    el('ff-announcement').textContent = '';
    refresh();
  });

  const observer = new MutationObserver(refresh);
  const changes = { attributes: true, childList: true, characterData: true, subtree: true };
  for (const id of ['invoice-number', 'invoice-status', 'customer-reply', 'balance', 'draft-card']) {
    observer.observe(el(id), changes);
  }
  observer.observe(dialog, { attributes: true, attributeFilter: ['open'] });
  refresh();
})();
