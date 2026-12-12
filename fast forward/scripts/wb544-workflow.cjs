const { createHash, randomUUID } = require('node:crypto');
const graph = require('../dataset_research/fast_forward_wonderbread/sop_tree.json');
const nodes = new Map(graph.nodes.map(node => [node.id, node]));
const { target } = graph;
const digest = value => createHash('sha256').update(value).digest('hex');

function matchesTarget(data) {
  return data?.productId === target.product_id && data.sku === target.sku
    && data.scope === target.store_scope && data.field === target.field;
}

function startRun() {
  const started = performance.now();
  return {
    node: graph.entry,
    transitions: [],
    advance(decision) {
      const current = this.node;
      const edge = nodes.get(current).edges.find(edge => edge.when === decision);
      if (!edge) throw new Error('Invalid SOP transition at ' + current);
      this.node = edge.to;
      this.transitions.push({ node: current, decision, next: this.node, elapsed_ms: Math.round(performance.now() - started) });
      return this;
    },
  };
}

function inspect(snapshot) {
  const run = startRun();
  const plan = { run, listing: snapshot.listing, quotes: [], quoteValidation: null, rejected: [] };
  if (!snapshot.active || !snapshot.listing) {
    run.advance('intent_missing_or_unrelated');
    return plan;
  }
  run.advance('matching_work_item_and_editor_prefix');
  if (!matchesTarget(snapshot.workItem) || !matchesTarget(snapshot.listing) || snapshot.listing.type !== target.required_product_type) {
    run.advance('target_missing_ambiguous_or_mismatched');
    return plan;
  }
  run.advance('target_verified');
  if (!snapshot.reviewsOpen || !snapshot.reviewsLoaded) {
    run.advance('source_unavailable_or_still_loading');
    return plan;
  }
  const eligible = snapshot.reviews.filter(row => row.sku === target.sku && row.scope === target.store_scope
    && row.status === 'approved' && row.sourceText && row.text);
  run.advance(eligible.length ? 'eligible_review_text_available' : 'no_eligible_review_text');
  if (!eligible.length) return plan;
  if (typeof snapshot.baseline !== 'string') {
    run.advance('editor_state_unavailable');
    return plan;
  }
  if (snapshot.value !== snapshot.baseline) {
    run.advance('editor_has_unsaved_changes');
    return plan;
  }
  plan.rejected = eligible.filter(row => !row.sourceText.includes(row.text)).map(row => row.id);
  if (plan.rejected.length) {
    plan.quoteValidation = false;
    run.advance('invalid_unsupported_or_redundant_diff');
    return plan;
  }
  plan.quotes = eligible.filter(row => !snapshot.baseline.includes(row.text))
    .map(({ id, text, sku, scope }) => ({ id, text, sku, scope }));
  if (!plan.quotes.length) {
    run.advance('invalid_unsupported_or_redundant_diff');
    return plan;
  }
  plan.quoteValidation = true;
  plan.before = snapshot.baseline;
  plan.addition = ['From customer reviews', ...plan.quotes.map(({ text }) => '“' + text + '”')].join('\n');
  plan.after = plan.before ? plan.before + '\n\n' + plan.addition : plan.addition;
  plan.fingerprint = JSON.stringify([plan.before, plan.quotes]);
  run.advance('valid_new_diff');
  return plan;
}

function tracePayload(plan, actions = [], saved = null) {
  const { listing, run } = plan;
  const attempts = Number(actions.includes('click_save'));
  return {
    id: randomUUID().replaceAll('-', ''),
    workflow: graph.workflow_id,
    sop_version: graph.version,
    listing: { product_id: listing.productId, sku: listing.sku, scope: listing.scope },
    transitions: run.transitions,
    terminal: run.node,
    offer_count: Number(run.transitions.some(step => step.node === 'offer_preview')),
    quote_validation: plan.quoteValidation,
    rejected_review_ids: plan.rejected,
    quotes: plan.quotes,
    execution_driver: 'playwright',
    browser_actions: actions,
    save_attempts: attempts,
    readback: run.transitions.some(step => step.node === 'verify_saved') ? {
      acknowledged: saved?.acknowledged === true,
      target_matches: matchesTarget(saved),
      approved_sha256: digest(plan.after),
      persisted_sha256: saved?.text == null ? null : digest(saved.text),
    } : null,
  };
}

module.exports = { graph, inspect, matchesTarget, tracePayload };
