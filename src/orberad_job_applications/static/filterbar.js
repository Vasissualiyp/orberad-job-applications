// The filter bar: scope, the three-state stage chips, materials, tags, kind and search. On a phone
// it is one "Filters (n)" button and a sheet. The search box is one element for the page's life: a
// repaint never takes it away, so typing is not interrupted.
import { button, clear, debounce, h, isPhone, keepFocus, PHONE } from './dom.js';
import { MATERIALS, SCOPES, STATUSES } from './logic/stages.js';
import {
  activeFilterCount,
  chipState,
  kindsOf,
  nextChipState,
  tagsOf,
  withChipState,
} from './logic/filters.js';
import { SCOPE_WORDS, stageWord, tagWord } from './logic/words.js';

const STATE_WORDS = ['shown with the others', 'only these', 'hidden'];

function select(label, value, options, onchange, testid) {
  return h(
    'label',
    { class: 'ja-sel' },
    h('span', { text: label }),
    h(
      'select',
      { 'data-testid': testid, onchange: (e) => onchange(e.target.value) },
      options.map(([v, text]) => h('option', { value: v, selected: v === value, text })),
    ),
  );
}

function chips(page) {
  return h(
    'div',
    { class: 'ja-stages', role: 'group', 'aria-label': 'Stage' },
    STATUSES.map((s) => {
      const state = chipState(page.f, s.status);
      const mark = state === 2 ? '● ' : state === 3 ? '⊘ ' : '';
      return h('button', {
        type: 'button',
        class: `ja-stage ja-tone-${s.tone} ja-state-${state}`,
        'data-testid': `ja-chip-${s.status}`,
        'data-ja-status': s.status,
        'data-state': String(state),
        title: `${s.label}: ${STATE_WORDS[state - 1]}. Press to change.`,
        'aria-label': `${stageWord(s.status)}, ${STATE_WORDS[state - 1]}`,
        text: `${mark}${s.glyph} ${stageWord(s.status)}`,
        onclick: () => page.setFilter(withChipState(page.f, s.status, nextChipState(state))),
      });
    }),
  );
}

function tags(page) {
  const all = tagsOf(page.all());
  const rest = all.filter((t) => !page.f.tag.includes(t));
  const chosen = page.f.tag.map(tagWord).join(' + ');
  return [
    select(
      'Tag',
      '',
      [['', chosen || 'any'], ...rest.map((t) => [t, tagWord(t)])],
      (v) => v && page.setFilter({ tag: [...page.f.tag, v] }),
      'ja-tag',
    ),
    page.f.tag.length > 0 && button('Clear tags', () => page.setFilter({ tag: [] })),
  ];
}

function controls(page) {
  const charts = page.f.tab === 'charts';
  const materials = [['', 'any'], ...MATERIALS.map((m) => [m.stage, m.label])];
  const kinds = [['', 'any'], ...kindsOf(page.all()).map((k) => [k, k])];
  return [
    !charts &&
      select(
        'Scope',
        page.f.scope,
        SCOPES.map((s) => [s, SCOPE_WORDS[s]]),
        (v) => page.setFilter({ scope: v }),
        'ja-scope',
      ),
    !charts && chips(page),
    !charts &&
      select('Materials', page.f.mat, materials, (v) => page.setFilter({ mat: v }), 'ja-mat'),
    tags(page),
    select('Kind', page.f.kind, kinds, (v) => page.setFilter({ kind: v }), 'ja-kind'),
  ];
}

export function createFilterBar(page) {
  const later = debounce(() => page.setFilter({ q: input.value }), 200);
  const input = h('input', {
    type: 'search',
    class: 'ja-search',
    placeholder: 'Company, title, tag, id…',
    'aria-label': 'Search applications',
    'data-testid': 'ja-search',
    value: page.f.q,
    oninput: () => later(),
  });
  const rest = h('div', { class: 'ja-rest' });
  const inner = h('div', { class: 'ja-bar' }, rest, input);
  let sheet = null;
  const open = button(
    'Filters',
    () => {
      sheet = page.ctx.sdk.ui.sheet(
        'Filters',
        h(
          'div',
          { class: 'ja-sheet ja-filters' },
          inner,
          button('Done', () => sheet.close(), { class: 'primary' }),
        ),
        { onClose: () => ((sheet = null), place()) },
      );
    },
    { class: 'ja-filtersbtn', 'data-testid': 'ja-filters' },
  );
  const el = h('div', { class: 'ja-barwrap' });
  const place = () => {
    if (!isPhone()) {
      sheet?.close();
      if (inner.parentNode !== el) el.replaceChildren(inner);
    } else if (!sheet) el.replaceChildren(open);
  };
  const media = matchMedia(PHONE);
  media.addEventListener('change', place);
  place();
  return {
    el,
    update() {
      if (document.activeElement !== input) input.value = page.f.q;
      open.textContent = `Filters (${activeFilterCount(page.f)})`;
      if (page.data) keepFocus(rest, () => clear(rest, controls(page)));
    },
    /** The `/` key. */
    search() {
      if (isPhone() && !sheet) open.click();
      input.focus();
    },
    destroy() {
      later.cancel();
      media.removeEventListener('change', place);
      sheet?.close();
    },
  };
}
