// Encore adapter for the teammate's page, webapp-mockup/index.html.
// Injected by encore/browser.py before capture.js: Bridge(root, adapter="webapp_mockup").
//
// That page has no data-encore markup. This script adds it in the browser, so capture.js
// works unchanged and the page's own files are never edited. See docs/contracts.md section 1.
//
// A review row is marked as a review only after the person has scrolled it into the
// viewport. Until then it is not reported: reviews count as read only once they were on screen.
(() => {
  'use strict';
  if (window.__encoreAdapterInstalled) return;
  window.__encoreAdapterInstalled = true;
  if (window.top !== window) return; // top frame only
  if (location.href === 'about:blank') return;

  const REVIEW_ROWS = 'table[aria-label="Product Reviews"] tbody tr';
  const SEEN_FRACTION = 0.5; // this much of a row's height must be on screen
  const THRESHOLDS = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1];

  const clean = (s) => String(s == null ? '' : s).replace(/\s+/g, ' ').trim();

  // Write only when the value differs, so running again changes nothing.
  function mark(el, name, value) {
    if (el && el.getAttribute(name) !== value) el.setAttribute(name, value);
  }

  // The SKU is the value next to the "SKU" label in Product Details.
  function skuOnPage() {
    const rows = document.querySelectorAll('.detail-row');
    for (let i = 0; i < rows.length; i++) {
      const label = rows[i].querySelector('.detail-label');
      if (label && clean(label.textContent) === 'SKU') {
        return clean((rows[i].querySelector('.detail-value') || {}).textContent);
      }
    }
    return '';
  }

  function tagProduct() {
    const title = document.querySelector('h1.description-title');
    if (!title) return;
    const sku = skuOnPage();
    mark(title, 'data-encore', 'product');
    mark(title, 'data-product-id', sku); // the page shows no numeric id: the SKU stands in for it
    mark(title, 'data-sku', sku);
  }

  function tagField() {
    mark(document.querySelector('textarea#short-description'), 'data-encore', 'short-description');
    mark(document.querySelector('#save-toast'), 'data-encore', 'notice');
  }

  const watched = new WeakSet(); // rows already handed to the observer
  let rowObserver = null;

  function onRows(entries) {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      const rowHeight = entry.boundingClientRect.height;
      const viewHeight = entry.rootBounds ? entry.rootBounds.height : rowHeight;
      // Half of the row, or half of the screen for a row taller than the screen.
      const needed = SEEN_FRACTION * Math.min(rowHeight, viewHeight);
      if (rowHeight > 0 && entry.intersectionRect.height >= needed - 1) {
        mark(entry.target, 'data-encore', 'review'); // stays marked from now on
        rowObserver.unobserve(entry.target);
      }
    });
  }

  function tagReviews() {
    document.querySelectorAll(REVIEW_ROWS).forEach((row) => {
      const cells = row.cells; // columns: 0 id, 2 status, 4 nickname, 5 review text, 8 SKU
      if (!cells || cells.length < 9) return;
      mark(row, 'data-review-id', clean(cells[0].textContent));
      mark(row, 'data-status', clean((cells[2].querySelector('.status-pill') || cells[2]).textContent));
      mark(row, 'data-product-id', clean(cells[8].textContent));
      mark(cells[4], 'data-encore', 'review-author');
      mark(cells[5], 'data-encore', 'review-text');
      if (row.getAttribute('data-encore') === 'review' || watched.has(row)) return;
      if (typeof IntersectionObserver !== 'function') return; // cannot tell what was seen: report nothing
      if (!rowObserver) rowObserver = new IntersectionObserver(onRows, { threshold: THRESHOLDS });
      watched.add(row);
      rowObserver.observe(row);
    });
  }

  function tag() {
    try {
      tagProduct();
      tagField();
      tagReviews();
    } catch (e) { /* never break the page */ }
  }

  let scheduled = false;
  function schedule() {
    if (scheduled) return;
    scheduled = true;
    setTimeout(() => {
      scheduled = false;
      tag();
    }, 0);
  }

  // This runs before the page has any elements. Tag once the DOM is there, and again
  // whenever elements are added or replaced.
  tag();
  document.addEventListener('DOMContentLoaded', tag);
  try {
    new MutationObserver(schedule).observe(document, { childList: true, subtree: true });
  } catch (e) { /* the DOMContentLoaded pass still runs */ }
})();
