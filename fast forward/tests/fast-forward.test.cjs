const assert = require('node:assert/strict');
const test = require('node:test');
const { buildSopGraph, proposeFastForward } = require('../invoice-desk/fast-forward-engine.js');
const { walkthroughs } = require('../invoice-desk/fast-forward-walkthroughs.js');

const graph = buildSopGraph(walkthroughs);
const visible = {
  invoiceId: 'INV-204',
  customer: 'Fern Workshop',
  status: 'open',
  amountCents: 428000,
  today: '2026-12-07',
  replyVisible: true,
  reply: 'Thanks for checking. We will pay this Friday, 11 December.',
  hasDraft: false,
};
const bramble = {
  ...visible,
  invoiceId: 'INV-308',
  customer: 'Bramble Audio',
  amountCents: 134500,
  reply: 'We paid this by bank transfer. The transfer reference is BRM-1203-308.',
};
const findsBramble = (reference) => reference === 'BRM-1203-308'
  ? { invoiceId: 'INV-308', amountCents: 134500, receivedOn: '2026-12-03' }
  : undefined;

test('recorded walkthroughs share a prefix and branch at the reply', () => {
  const opening = graph.children[0];
  const reply = opening.children[0];
  assert.equal(opening.id, 'open-invoice');
  assert.equal(reply.id, 'read-reply');
  assert.deepEqual(reply.children.map(({ gate }) => gate).sort(), ['draft', 'follow', 'payment']);
});

test('a visible promise grounds a walkthrough-backed follow-up date', () => {
  const plan = proposeFastForward(graph, visible);
  assert.equal(plan.gate, 'follow');
  assert.equal(plan.value, '2026-12-11');
  assert.deepEqual(plan.steps.map(({ operation }) => operation), ['open', 'fill', 'save']);
  assert.ok(plan.evidence.some(({ source }) => source === 'Customer reply'));
});

test('a vague reply leads to an unsent draft and leaves the date open', () => {
  const plan = proposeFastForward(graph, {
    ...visible, reply: 'We are looking into this and expect to pay soon.',
  });
  assert.equal(plan.gate, 'draft');
  assert.match(plan.value, /INV-204/);
  assert.match(plan.value, /confirm the expected payment date/i);
});

test('payment needs a ledger entry for the same invoice and amount', () => {
  const proposal = proposeFastForward(graph, bramble, findsBramble);
  assert.equal(proposal.gate, 'payment');
  assert.equal(proposal.value, 'BRM-1203-308');
  assert.ok(proposal.evidence.some(({ source }) => source === 'Payment ledger'));
  assert.equal(proposeFastForward(graph, bramble, () => undefined), null);
  assert.equal(proposeFastForward(graph, { ...bramble, amountCents: 130000 }, findsBramble), null);
  assert.equal(proposeFastForward(graph, { ...bramble, invoiceId: 'INV-999' }, findsBramble), null);
});

test('waiting for the user to read the reply or confirm a conditional promise keeps the desk quiet', () => {
  assert.equal(proposeFastForward(graph, { ...visible, replyVisible: false }), null);
  assert.equal(proposeFastForward(graph, {
    ...visible, reply: 'We will pay on 11 December if Finance signs off.',
  }), null);
  assert.equal(proposeFastForward(graph, { ...visible, status: 'follow' }), null);
});

test('a matching payment alone cannot offer a route with no recorded walkthrough', () => {
  const graphWithoutPayment = buildSopGraph(walkthroughs.filter(({ id }) => id !== 'local-ledger'));
  assert.equal(proposeFastForward(graphWithoutPayment, bramble, findsBramble), null);
});
