const assert = require('node:assert/strict');
const test = require('node:test');
const { readCommission, sameSheet } = require('../scripts/commission.cjs');
const inline = require('../../data/synthetic_data/scenario_06/email.json');

test('inline evidence maps to the sheet without inventing missing premium or rate', () => {
  const plan = readCommission([{ text: inline.body }]);
  assert.equal(plan.rows.length, 5);
  assert.deepEqual(plan.rows[0], ['HI-407183', 'Naomi Brooks', '', '', '$112.40']);
  assert.equal(plan.total, '$562.75');
});

test('one policy, a brochure, and inconsistent totals all fail to qualify', () => {
  assert.equal(readCommission([{ text: 'Commission partners rewards 2026' }]), null);
  assert.equal(readCommission([{ text: 'Policy Commission\nHI-407183   | Naomi Brooks   | $112.40\nTOTAL $112.40' }]), null);
  assert.equal(readCommission([{ text: inline.body.replace('$562.75', '$561.75') }]), null);
});

test('readback requires the exact rows and order', () => {
  const expected = readCommission([{ text: inline.body }]).rows;
  assert.equal(sameSheet(expected.map(row => [...row]), expected), true);
  assert.equal(sameSheet([...expected].reverse(), expected), false);
  assert.equal(sameSheet(expected.slice(1), expected), false);
});
