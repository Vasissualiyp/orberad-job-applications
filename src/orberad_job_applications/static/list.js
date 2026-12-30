// The list: a sortable table, cards on a phone, the chips of a row and the fold with the queue.
import { button, h, isPhone } from './dom.js';
import { source } from './drag.js';
import { dueText, dueTone, lastMove, lastMoveText, starText } from './logic/format.js';
import { materialOf, PROGRESS, statusOf } from './logic/stages.js';
import { nextLabel } from './logic/timeline.js';
import { nextSort, parseSort } from './logic/sort.js';
import { stageWord, tagWord } from './logic/words.js';
import { canPlay, playNext } from './steps.js';

export const stageChip = (row) => {
  const s = statusOf(row.status);
  return h('span', {
    class: `ja-chip ja-tone-${s.tone} ja-st-${row.status}`,
    title: s.label,
    text: `${s.glyph} ${stageWord(row.status)}`,
  });
};

export const matChip = (row) => {
  const m = materialOf(row.materials.stage);
  return h('span', {
    class: `ja-chip ja-tone-${m.tone}`,
    title: row.materials.label,
    text: `${m.glyph} ${m.label}`,
  });
};

export function progressBar(row) {
  const p = row.progress || { step: 0, pct: 0, label: '' };
  return h(
    'span',
    {
      class: 'ja-prog',
      'data-testid': 'ja-progress',
      title: `${p.label} · ${p.pct}%`,
      role: 'img',
      'aria-label': `${p.label}, ${p.pct} percent`,
    },
    PROGRESS.map((_, i) => h('b', { class: i <= p.step ? 'ja-on' : '' })),
    h('span', { text: `${p.pct}%` }),
  );
}

export const dueChip = (row) =>
  h('span', { class: `ja-due ja-due-${dueTone(row)}`, text: dueText(row) });

export const star = (row) =>
  row.star > 0 &&
  h('span', { class: 'ja-star', title: `${row.star} of 3`, text: starText(row.star) });

export const closedChip = (row) =>
  row.closed &&
  row.status !== 'cancelled' &&
  h('span', {
    class: 'ja-chip ja-tone-bad',
    text: `closed: ${row.closed.reason || 'no reason given'}`,
  });

export const adviceChip = (row) =>
  row.advice &&
  row.open &&
  h('span', {
    class: 'ja-chip ja-advice',
    title: `${row.advice.by || 'The source'}: ${row.advice.text}`,
    text: '⚠ advice',
  });

export const tagChips = (row) => [
  ...row.tags.map((t) => h('span', { class: 'ja-tag', text: t })),
  ...row.auto.map((t) => h('span', { class: 'ja-tag ja-auto', text: tagWord(t) })),
];

function agentChip(page, row) {
  const card = row.agent && page.ctx.agentBySid(row.agent);
  if (!row.agent) return null;
  const name = card?.name || card?.title || 'agent';
  return h('button', {
    type: 'button',
    class: 'ja-chip ja-agent',
    'data-testid': 'ja-agent',
    title: 'An agent works on this application',
    text: `⚙ ${name}`,
    onclick: (e) => {
      e.stopPropagation();
      if (card) page.ctx.sdk.nav.go(page.ctx.sdk.nav.agent(card.ref));
    },
  });
}

/** Chips of other plugins (`job-applications.row_chips`); one that throws is left out. */
function extChips(page, row) {
  const items = [...page.ctx.sdk.points.items('job-applications.row_chips')];
  items.sort((a, b) => (a.order ?? 100) - (b.order ?? 100));
  return items.map((item) => {
    try {
      const chip = item.render(row);
      if (!chip?.text) return null;
      const tone = ['active', 'good', 'bad'].includes(chip.tone) ? chip.tone : 'neutral';
      const attrs = { class: `ja-chip ja-tone-${tone}`, title: chip.title, text: chip.text };
      if (!chip.onClick) return h('span', attrs);
      return h('button', {
        ...attrs,
        type: 'button',
        onclick: (e) => {
          e.stopPropagation();
          chip.onClick(row, extCtx(page));
        },
      });
    } catch (error) {
      console.warn(`row chip ${item.id} failed`, error);
      return null;
    }
  });
}

/** What the items of other plugins are given. */
export const extCtx = (page) => ({
  sdk: page.ctx.sdk,
  phone: isPhone(),
  refresh: () => page.load({ fresh: true }),
  openDetail: (id) => page.openDetail(id),
  closeDetail: () => page.detail?.close(),
});

const chips = (page, row) => [
  star(row),
  closedChip(row),
  adviceChip(row),
  agentChip(page, row),
  extChips(page, row),
];

export function stepButton(page, row) {
  if (!canPlay(page, row)) return null;
  const label = nextLabel(row, page.data.actions);
  return h('button', {
    type: 'button',
    class: 'btn ja-step',
    'data-testid': 'ja-step-next',
    'data-id': row.id,
    title: label,
    'aria-label': `${label}: ${row.company}`,
    text: '▶',
    onclick: (e) => {
      e.stopPropagation();
      playNext(page, row);
    },
  });
}

/** One row or card that opens its application and can be carried. */
function item(page, tag, attrs, row, kids) {
  const el = h(
    tag,
    {
      ...attrs,
      class: `ja-item ${attrs.class}${row.open ? '' : ' ja-dim'}`,
      'data-id': row.id,
      tabindex: '0',
      onclick: (e) => {
        if (!e.target.closest('button, a')) page.openDetail(row.id);
      },
      onkeydown: (e) => {
        if (e.key !== 'Enter' || e.target !== e.currentTarget) return;
        e.preventDefault();
        page.openDetail(row.id);
      },
    },
    kids,
  );
  source(page, el, row);
  return el;
}

const number = (value) =>
  value == null
    ? '-'
    : new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 }).format(value);

function columns(page) {
  const scores = page.data.scores.map((s, i) => [
    `score:${s.key}`,
    s.label,
    i ? 'ja-wide' : 'ja-num',
    (r) => number(r.scores[s.key]),
  ]);
  return [
    ['rank', '#', 'ja-num', (r) => r.rank ?? ''],
    ['status', 'Stage', '', stageChip],
    [null, 'Materials', '', matChip],
    ['progress', 'Progress', 'ja-nowrap', (r) => [progressBar(r), stepButton(page, r)]],
    ['company', 'Company', 'ja-co', (r) => [h('span', { text: r.company }), chips(page, r)]],
    [null, 'Title', 'ja-title', (r) => h('span', { title: r.title, text: r.title })],
    ...scores,
    ['priority', 'Priority', 'ja-num', (r) => number(r.priority)],
    ['days_left', 'Due', 'ja-nowrap', dueChip],
    ['last_move', 'Last move', 'ja-nowrap', (r) => lastMoveText(lastMove(r), Date.now())],
    [null, 'Files', 'ja-wide ja-num', (r) => String(r.files.length)],
    [null, 'Tags', '', (r) => h('div', { class: 'ja-tags' }, tagChips(r))],
  ];
}

function headCell(page, [key, label, cls]) {
  const keys = parseSort(page.f.sort);
  const at = keys.findIndex((k) => k.key === key);
  const mark = at < 0 ? '' : (keys[at].dir > 0 ? ' ▲' : ' ▼') + (at ? '²' : '');
  const sorted = at === 0 ? (keys[0].dir > 0 ? 'ascending' : 'descending') : 'none';
  if (!key) return h('th', { class: cls.includes('ja-wide') ? 'ja-wide' : '', text: label });
  return h(
    'th',
    { class: cls.includes('ja-wide') ? 'ja-wide' : '', 'data-sort': key, 'aria-sort': sorted },
    h('button', {
      type: 'button',
      class: 'ja-sort',
      'data-testid': `ja-sort-${key}`,
      text: label + mark,
      onclick: (e) => page.setFilter({ sort: nextSort(page.f.sort, key, e.shiftKey) }),
    }),
  );
}

function table(page, rows) {
  const cols = columns(page);
  return h(
    'div',
    { class: 'ja-scroll' },
    h(
      'table',
      { class: 'ja-table' },
      h(
        'thead',
        {},
        h(
          'tr',
          {},
          cols.map((c) => headCell(page, c)),
        ),
      ),
      h(
        'tbody',
        {},
        rows.map((r) =>
          item(
            page,
            'tr',
            { class: 'ja-row', 'data-testid': 'ja-row' },
            r,
            cols.map(([, , cls, cell]) => h('td', { class: cls }, cell(r))),
          ),
        ),
      ),
    ),
  );
}

function card(page, row) {
  const score = page.data.scores[0];
  const files = row.files.length;
  return item(page, 'article', { class: 'ja-card', 'data-testid': 'ja-card' }, row, [
    h(
      'div',
      { class: 'ja-l1' },
      stageChip(row),
      h('b', { class: 'ja-co', text: row.company }),
      chips(page, row),
    ),
    h('div', { class: 'ja-l2', text: row.title }),
    h(
      'div',
      { class: 'ja-l3' },
      matChip(row),
      progressBar(row),
      stepButton(page, row),
      score && h('span', { text: `${score.label} ${number(row.scores[score.key])}` }),
      dueChip(row),
      h('span', { text: files ? `${files} file${files > 1 ? 's' : ''}` : 'no files' }),
    ),
    (row.tags.length > 0 || row.auto.length > 0) && h('div', { class: 'ja-tags' }, tagChips(row)),
  ]);
}

export const rowsView = (page, rows) =>
  isPhone()
    ? h(
        'div',
        { class: 'ja-cards' },
        rows.map((r) => card(page, r)),
      )
    : table(page, rows);

/** "Queue: best not started (n)", closed until asked for. */
export function fold(page, rows) {
  return h(
    'section',
    { class: 'ja-more' },
    button(
      `${page.queueOpen ? '▾' : '▸'} Queue: best not started (${rows.length})`,
      () => {
        page.queueOpen = !page.queueOpen;
        page.draw();
      },
      { class: 'ja-fold', 'data-testid': 'ja-queue', 'aria-expanded': String(page.queueOpen) },
    ),
    page.queueOpen && rowsView(page, rows),
  );
}
