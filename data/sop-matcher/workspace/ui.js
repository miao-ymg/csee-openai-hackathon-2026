export function el(tag, attrs = {}, ...children) {
  const element = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (value !== null && value !== undefined) element.setAttribute(name, value);
  }
  element.append(...children.flat().filter(child => child !== null && child !== undefined && child !== false));
  return element;
}

export function link(text, href, className) {
  return el('a', { href, class: className }, text);
}

export async function request(path, data) {
  const response = await fetch(path, data === undefined ? undefined : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'The workspace request failed.');
  return result;
}

export function status(text) {
  return el('span', { class: 'badge', 'data-state': text }, text);
}

export function facts(values) {
  return el('dl', { class: 'facts' }, values.map(([label, value]) =>
    el('div', {}, el('dt', {}, label), el('dd', {}, value))));
}

export function pageHeading(title, caption, action) {
  return el('header', { class: 'page-heading' },
    el('div', {}, el('h1', {}, title), caption && el('p', { class: 'muted' }, caption)), action);
}

export function money(value) {
  return '$' + value;
}

export function periodLabel(period) {
  const [year, month] = period.split('-').map(Number);
  return new Intl.DateTimeFormat('en-US', { month: 'long', year: 'numeric' })
    .format(new Date(year, month - 1, 1));
}

export function dateLabel(date, withTime = false) {
  if (!date) return '—';
  return new Intl.DateTimeFormat('en-US', {
    dateStyle: 'medium', ...(withTime ? { timeStyle: 'short' } : {}),
  }).format(new Date(date));
}
