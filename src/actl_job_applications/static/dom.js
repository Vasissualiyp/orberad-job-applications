// A small element builder. Text only ever becomes text nodes: companies, titles, notes and answers
// are other people's text.

const usable = (kid) => kid !== null && kid !== undefined && kid !== false && kid !== '';
const FLAGS = ['checked', 'disabled', 'hidden', 'selected', 'open'];

/** `h(tag, attrs, ...kids)`: class, text, on<event>, boolean properties, value; anything else is
 * an attribute. */
export function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs || {})) setOne(el, name, value);
  el.append(...kids.flat(3).filter(usable));
  return el;
}

function setOne(el, name, value) {
  if (value === undefined || value === null) return;
  if (name === 'class') el.className = value;
  else if (name === 'text') el.textContent = String(value);
  else if (typeof value === 'function') el.addEventListener(name.slice(2), value);
  else if (FLAGS.includes(name)) el[name] = Boolean(value);
  else if (name === 'value') el.value = value;
  else el.setAttribute(name, String(value));
}

/** Replace the children of `el`. */
export const clear = (el, ...kids) => el.replaceChildren(...kids.flat(3).filter(usable));

/** Run `paint` and give the focus back to the element with the same test id (and row id) that had
 * it inside `box`: a repaint must not throw the keyboard off. */
export function keepFocus(box, paint) {
  const had = box.contains(document.activeElement) ? document.activeElement : null;
  const test = had?.getAttribute('data-testid');
  const id = had?.getAttribute('data-id');
  paint();
  if (!had || had.isConnected || !test) return;
  const found = [...box.querySelectorAll(`[data-testid="${test}"]`)].find(
    (el) => el.getAttribute('data-id') === id,
  );
  found?.focus({ preventScroll: true });
}

export const button = (text, onclick, extra = {}) =>
  h('button', {
    type: 'button',
    ...extra,
    class: ['btn', extra.class].filter(Boolean).join(' '),
    text,
    onclick,
  });

export function debounce(fn, ms) {
  let timer = 0;
  const out = (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
  out.cancel = () => clearTimeout(timer);
  return out;
}

export const PHONE = '(max-width: 719px)';
export const isPhone = () => matchMedia(PHONE).matches;

/** A link to an http(s) address of the source; null for anything else. */
export function openLink(url, label, extra = {}) {
  if (!/^https?:\/\//i.test(url || '')) return null;
  const rel = 'noopener noreferrer';
  return h('a', { class: 'btn', href: url, target: '_blank', rel, text: label, ...extra });
}
