const findPracticeTransfer = (() => {
  const transfers = new Map([
    ['BRM-1203-308', Object.freeze({ invoiceId: 'INV-308', amountCents: 134500, receivedOn: '2026-12-03' })],
  ]);
  return (reference) => transfers.get(reference);
})();
