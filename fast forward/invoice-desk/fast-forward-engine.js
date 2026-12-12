(() => {
  const months = [
    'january', 'february', 'march', 'april', 'may', 'june',
    'july', 'august', 'september', 'october', 'november', 'december',
  ];
  const datePattern = new RegExp(`\\b(\\d{1,2})\\s+(${months.join('|')})\\b`, 'i');
  const shortDate = new Intl.DateTimeFormat('en-GB', {
    day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC',
  });
  const money = new Intl.NumberFormat('en-IE', { style: 'currency', currency: 'EUR' });
  const formatDate = (date) => shortDate.format(new Date(date));

  function buildSopGraph(walkthroughs) {
    const root = { id: 'start', children: [] };
    for (const { id, source, gate, events } of walkthroughs) {
      let node = root;
      for (const [index, event] of events.entries()) {
        const entersBranch = event.operation && (index === 0 || !events[index - 1].operation);
        const guard = entersBranch ? gate : undefined;
        let next = node.children.find((child) => child.id === event.id && child.gate === guard);
        if (!next) {
          next = { ...event, gate: guard, children: [] };
          node.children.push(next);
        }
        node = next;
      }
      node.recording = { id, source };
    }
    return root;
  }

  function paymentDate(reply, today) {
    const dateMention = reply.match(datePattern);
    if (!dateMention || !/^\d{4}-\d{2}-\d{2}$/.test(today)) return null;
    const [, day, month] = dateMention;
    const date = new Date(Date.UTC(
      Number(today.slice(0, 4)), months.indexOf(month.toLowerCase()), Number(day),
    ));
    const iso = date.toISOString().slice(0, 10);
    return date.getUTCDate() === Number(day) && iso >= today ? iso : null;
  }

  function classifyReply(reply) {
    if (/\b(if|pending approval|subject to|not yet|haven't|hasn't|dispute|holding payment)\b/i.test(reply)) {
      return null;
    }
    if (/\bwe (have )?paid\b/i.test(reply)) return 'payment';
    if (/\bwe (will pay|promise to pay)\b/i.test(reply)) return 'follow';
    if (/\b(looking into this|expect to pay soon)\b/i.test(reply)) return 'draft';
    return null;
  }

  function resolveBranch(gate, invoice, findTransfer) {
    const evidence = [{ source: 'Customer reply', detail: invoice.reply }];
    if (gate === 'payment') {
      const match = invoice.reply.match(/\breference\s*(?:is\s+|:\s*)?([a-z0-9]+(?:-[a-z0-9]+)+)\b/i);
      const reference = match?.[1].toUpperCase();
      const transfer = reference && findTransfer?.(reference);
      if (!transfer || transfer.invoiceId !== invoice.invoiceId || transfer.amountCents !== invoice.amountCents) {
        return null;
      }
      evidence.push({
        source: 'Payment ledger',
        detail: `${reference} matches ${invoice.invoiceId} · ${money.format(transfer.amountCents / 100)} received ${formatDate(transfer.receivedOn)}`,
      });
      return {
        title: 'Record the matched payment',
        preview: 'Mark this invoice paid in the practice desk.',
        value: reference,
        evidence,
      };
    }
    if (gate === 'follow') {
      const value = paymentDate(invoice.reply, invoice.today);
      if (!value) return null;
      return {
        title: 'Schedule the next check-in',
        preview: `Set the follow-up for ${formatDate(value)}.`,
        value,
        evidence,
      };
    }
    if (gate === 'draft' && !invoice.hasDraft) {
      const value = `Hello,\n\nThanks for the update on ${invoice.invoiceId}. Could you confirm the expected payment date when you have it?\n\nBest,\nAccounts Receivable`;
      return {
        title: 'Prepare a reply draft',
        preview: value,
        value,
        evidence,
      };
    }
    return null;
  }

  function proposeFastForward(graph, invoice, findTransfer) {
    if (!invoice.invoiceId || invoice.status !== 'open' || !invoice.replyVisible || !invoice.reply) return null;

    // Recognize the known prefix from the invoice and reply the user can see.
    const opening = graph.children.find(({ id }) => id === 'open-invoice');
    const reply = opening?.children.find(({ id }) => id === 'read-reply');
    const gate = classifyReply(invoice.reply);
    let next = gate && reply?.children.find((child) => child.gate === gate);
    if (!next) return null;
    const context = resolveBranch(gate, invoice, findTransfer);
    if (!context) return null;

    const steps = [];
    while (next.operation) {
      steps.push(next);
      if (next.children.length !== 1) break;
      [next] = next.children;
    }
    if (!next.recording || next.children.length) return null;

    return {
      ...context,
      gate,
      invoiceId: invoice.invoiceId,
      steps,
      recording: next.recording,
      fingerprint: JSON.stringify([
        invoice.invoiceId, invoice.reply, invoice.amountCents, gate, context.value, context.evidence,
      ]),
    };
  }

  if (typeof module === 'object' && module.exports) module.exports = { buildSopGraph, proposeFastForward };
  else globalThis.FastForwardEngine = { buildSopGraph, proposeFastForward };
})();
