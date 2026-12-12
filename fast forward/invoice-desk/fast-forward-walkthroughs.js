(() => {
  const opening = [
    { id: 'open-invoice', label: 'Open invoice' },
    { id: 'read-reply', label: 'Read latest reply' },
  ];

  // Semantic actions transcribed from two Marble practice rollouts and
  // a local walkthrough of the existing simulated payment form.
  const walkthroughs = [
    {
      id: 'marble-demo-01',
      source: 'Marble practice walkthrough · reminder draft',
      gate: 'draft',
      events: [
        ...opening,
        { id: 'open-draft', operation: 'open', target: 'draft', label: 'Open reply draft' },
        { id: 'fill-draft', operation: 'fill', label: 'Enter reply draft' },
        { id: 'save-draft', operation: 'save', label: 'Save draft' },
      ],
    },
    {
      id: 'marble-demo-02',
      source: 'Marble practice walkthrough · follow-up date',
      gate: 'follow',
      events: [
        ...opening,
        { id: 'open-follow', operation: 'open', target: 'follow', label: 'Open follow-up form' },
        { id: 'fill-follow', operation: 'fill', label: 'Enter follow-up date' },
        { id: 'save-follow', operation: 'save', label: 'Save follow-up' },
      ],
    },
    {
      id: 'local-ledger',
      source: 'Invoice Desk practice walkthrough · matched payment',
      gate: 'payment',
      events: [
        ...opening,
        { id: 'open-payment', operation: 'open', target: 'payment', label: 'Open payment form' },
        { id: 'fill-reference', operation: 'fill', label: 'Enter transfer reference' },
        { id: 'check-payment', operation: 'lookup', label: 'Verify against the ledger' },
        { id: 'save-payment', operation: 'record-payment', label: 'Record matched payment' },
      ],
    },
  ];

  if (typeof module === 'object' && module.exports) module.exports = { walkthroughs };
  else globalThis.FastForwardWalkthroughs = walkthroughs;
})();
