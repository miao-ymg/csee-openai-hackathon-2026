(() => {
  const el = (id) => document.getElementById(id);
  const storageKey = 'fast-forward-catalog-v1';
  const targetId = '1108';
  const storeScope = 'all_store_views';
  const scopeLabel = 'All Store Views';
  const products = [
    { id: targetId, sku: 'WH05', name: 'Selene Yoga Hoodie', type: 'configurable_parent', description: 'A full-zip yoga hoodie with a roomy hood.' },
    { id: '1094', sku: 'WH05-XS-Purple', name: 'Selene Yoga Hoodie · XS Purple', type: 'variant', description: 'The Selene Yoga Hoodie in XS Purple.' },
    { id: '1098', sku: 'WH05-S-White', name: 'Selene Yoga Hoodie · S White', type: 'variant', description: 'The Selene Yoga Hoodie in S White.' },
  ];
  // Review text and the selected spans come from WB:544, 2024-02-04, trace state 18.
  const reviews = [
    { id: '197', title: 'Kept me warm', parts: [
      "So I borrowed this from my mom and I have to say It's not my style but ",
      'I was super cold and it did the job.',
      '',
    ] },
    { id: '198', title: 'Great value', parts: [
      "The sleeves are definitely thicker than you realize, which is a good thing! The photo is a little misleading because it makes the hoodie look thin but it's ",
      'really quite substantial',
      '! Great value.',
    ] },
    { id: '199', title: "Best hoodies I've owned.", parts: [
      'im planning on buying another one of these in another color. ',
      'the best hoodie ive ever owned',
      '.',
    ] },
  ];
  const workItem = el('work-item');
  const listing = el('listing');
  const form = el('listing-form');
  const field = el('short-description');
  const panel = el('product-reviews');
  const reviewList = el('review-list');
  const savedListing = el('saved-listing');
  let selected = null;

  Object.assign(workItem.dataset, {
    intent: 'catalog-review-to-short-description',
    productId: targetId,
    sku: products[0].sku,
    scope: storeScope,
    field: field.name,
  });

  function savedValues() {
    return JSON.parse(sessionStorage.getItem(storageKey) || '{}');
  }

  function readDescription(product) {
    return savedValues()[product.id] ?? product.description;
  }

  function renderReviews(product) {
    const records = product.id === targetId ? reviews : [];
    reviewList.replaceChildren(...records.map(({ id, title, parts: [before, quote, after] }) => {
      const article = document.createElement('article');
      Object.assign(article.dataset, {
        reviewId: id, sku: product.sku, scope: storeScope, status: 'approved',
        sourceText: before + quote + after,
      });
      article.id = `review-${id}`;
      const heading = document.createElement('h3');
      heading.textContent = title;
      const meta = document.createElement('p');
      meta.className = 'review-meta muted';
      meta.textContent = `Review ${id} · Approved`;
      const body = document.createElement('p');
      body.className = 'review-body';
      const highlight = document.createElement('mark');
      highlight.textContent = quote;
      body.append(before, highlight, after);
      article.append(heading, meta, body);
      return article;
    }));
    reviewList.dataset.loaded = 'true';
    el('review-count').textContent = String(records.length);
  }

  function syncSaveButton() {
    el('save-description').disabled = field.value === form.dataset.baseline;
  }

  function openListing(product) {
    if (selected === product && field.value !== form.dataset.baseline) {
      return;
    }
    selected = product;
    Object.assign(listing.dataset, { productId: product.id, sku: product.sku, type: product.type, scope: storeScope });
    el('product-sku').textContent = product.sku;
    el('product-name').textContent = product.name;
    el('product-scope').textContent = scopeLabel;
    form.dataset.baseline = readDescription(product);
    field.value = form.dataset.baseline;
    el('save-status').textContent = '';
    delete el('save-status').dataset.state;
    syncSaveButton();
    panel.open = false;
    renderReviews(product);
    savedListing.hidden = true;
    el('catalog-intro').hidden = true;
    listing.hidden = false;
    for (const row of el('products').querySelectorAll('button')) {
      row.setAttribute('aria-pressed', String(row.dataset.productId === product.id));
    }
  }

  for (const product of products) {
    const row = document.createElement('li');
    const button = document.createElement('button');
    button.className = 'queue-row catalog-row';
    button.type = 'button';
    button.dataset.productId = product.id;
    button.setAttribute('aria-pressed', 'false');
    const sku = document.createElement('span');
    sku.className = 'code';
    sku.textContent = product.sku;
    const name = document.createElement('strong');
    name.textContent = product.name;
    button.append(sku, name);
    button.addEventListener('click', () => openListing(product));
    row.append(button);
    el('products').append(row);
  }

  el('open-work-item').addEventListener('click', () => {
    workItem.dataset.active = 'true';
    openListing(products[0]);
    el('reviews-toggle').focus();
  });
  field.addEventListener('input', syncSaveButton);

  form.addEventListener('submit', (event) => {
    if (event.defaultPrevented) return;
    event.preventDefault();
    if (!selected || el('save-description').disabled) return;
    try {
      const values = savedValues();
      values[selected.id] = field.value;
      sessionStorage.setItem(storageKey, JSON.stringify(values));
      form.dataset.baseline = field.value;
      syncSaveButton();
      savedListing.hidden = true;
      el('save-status').textContent = 'Description saved.';
      el('save-status').dataset.state = 'saved';
    } catch {
      el('save-status').textContent = 'The catalog could not save this description.';
      el('save-status').dataset.state = 'failed';
    }
  });

  el('open-saved').addEventListener('click', (event) => {
    if (!selected) return;
    savedListing.hidden = true;
    try {
      const description = readDescription(selected);
      Object.assign(savedListing.dataset, { productId: selected.id, sku: selected.sku, scope: storeScope, field: field.name });
      el('saved-product').textContent = `${selected.name} · ${selected.sku} · ${scopeLabel}`;
      el('saved-description').textContent = description;
      savedListing.hidden = false;
      if (event.isTrusted) {
        el('saved-heading').focus({ preventScroll: true });
        savedListing.scrollIntoView({ block: 'nearest' });
      }
    } catch {
      el('save-status').textContent = 'The saved listing is unavailable.';
    }
  });

  el('reset-catalog').addEventListener('click', () => {
    try {
      sessionStorage.removeItem(storageKey);
    } catch {
      el('catalog-announcement').textContent = 'The catalog demo could not be reset.';
      return;
    }
    selected = null;
    workItem.dataset.active = 'false';
    panel.open = false;
    for (const row of el('products').querySelectorAll('button')) row.setAttribute('aria-pressed', 'false');
    listing.hidden = true;
    el('catalog-intro').hidden = false;
    el('catalog-announcement').textContent = 'Catalog demo reset.';
    el('open-work-item').focus();
  });
})();
