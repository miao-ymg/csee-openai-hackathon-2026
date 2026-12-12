const { fixture } = require('../dataset_research/fast_forward_wonderbread/replay_cases.json');

const SAM_PATH = '/webapp-mockup/index.html';
const reviewStore = 'Main Website / Default Store View';
const excerpts = new Map(fixture.review_excerpts.map(review => [review.review_id, review.excerpt]));

function createSamSite(page, url, target) {
  const editor = page.getByRole('textbox', { name: 'Short Description', exact: true });
  const save = page.getByRole('button', { name: 'Save', exact: true });
  let reviewsSeen = false;
  page.on('framenavigated', frame => {
    if (frame === page.mainFrame()) reviewsSeen = false;
  });

  async function readSite(tab) {
    return tab.evaluate(({ target, reviewStore }) => {
      const field = document.getElementById('short-description');
      const name = document.querySelector('.description-title')?.textContent.trim();
      const sku = Array.from(document.querySelectorAll('.detail-row'))
        .find(row => row.querySelector('.detail-label')?.textContent.trim() === 'SKU')
        ?.querySelector('.detail-value')?.textContent.trim();
      if (!field || field.name !== target.field || name !== target.display_name || sku !== target.sku) return null;

      // The sample has one product and one store. Map it to the WB:544 fixture identity.
      const listing = {
        productId: target.product_id, sku, scope: target.store_scope, field: field.name, type: target.required_product_type,
      };
      const rows = [...document.querySelectorAll('table[aria-label="Product Reviews"] tbody tr')];
      const reviews = rows.map(row => ({
        id: row.cells[0]?.textContent.trim(),
        status: row.cells[2]?.textContent.trim().toLowerCase(),
        sku: row.cells[8]?.textContent.trim(),
        sourceText: row.querySelector('.review-text')?.textContent.trim(),
        scope: row.cells[6]?.textContent.trim() === reviewStore ? target.store_scope : null,
      }));
      const reviewsVisible = rows.some(row => {
        const box = row.getBoundingClientRect();
        return box.height > 0 && box.top < innerHeight - 22 && box.bottom > 66;
      });
      return { listing, value: field.value, baseline: field.defaultValue, reviews, reviewsVisible };
    }, { target, reviewStore });
  }

  async function snapshot() {
    const observed = await readSite(page);
    if (!observed) return null;
    reviewsSeen ||= observed.reviewsVisible;
    return {
      ...observed,
      active: true,
      workItem: observed.listing,
      reviewsOpen: reviewsSeen,
      reviewsLoaded: observed.reviews.length > 0,
      reviews: observed.reviews.map(review => ({ ...review, text: excerpts.get(review.id) })),
    };
  }

  async function revealSave(onScroll) {
    const bar = page.locator('.top-bar');
    if ((await bar.getAttribute('class'))?.split(' ').includes('visible')) return;
    const point = await page.evaluate(() => ({ x: innerWidth - 24, y: Math.min(110, innerHeight / 2) }));
    onScroll();
    await page.mouse.move(point.x, point.y);
    await page.mouse.wheel(0, 245);
    await page.locator('.top-bar.visible').waitFor({ timeout: 2500 });
  }

  async function readSavedListing() {
    const acknowledged = await page.getByRole('status').filter({ hasText: 'Product changes saved.' }).isVisible();
    const fresh = await page.context().newPage();
    try {
      await fresh.goto(url, { waitUntil: 'domcontentloaded', timeout: 5000 });
      const saved = await readSite(fresh);
      return saved ? { ...saved.listing, text: saved.value, acknowledged } : null;
    } finally {
      await fresh.close();
      await page.bringToFront();
    }
  }

  return { editor, save, snapshot, revealSave, readSavedListing };
}

module.exports = { SAM_PATH, createSamSite };
