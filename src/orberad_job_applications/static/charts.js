// The Applications charts: the layouts of logic/plot.js drawn into an <svg viewBox> with
// createElementNS and textContent (no markup strings), their legends and hidden tables, and what is
// due soon. Loaded on the first view of the tab.
import { button, clear, h } from './dom.js';
import { dueText, dueTone } from './logic/format.js';
import { bucketize, dueSoon, funnel, mix } from './logic/buckets.js';
import { matchesSubset } from './logic/filters.js';
import { activityLayout, barLayout, funnelLayout } from './logic/plot.js';
import { materialOf, ORDER, statusOf } from './logic/stages.js';
import { stageWord } from './logic/words.js';

const NS = 'http://www.w3.org/2000/svg';

/** Put the primitives into SVG. `onKey(key)` is called for a press on one that has a key. */
function plot(svg, layout, onKey) {
  clear(svg);
  svg.setAttribute('viewBox', `0 0 ${layout.width} ${layout.height}`);
  svg.setAttribute('preserveAspectRatio', 'xMinYMin meet');
  for (const p of layout.prims) {
    const el = document.createElementNS(
      NS,
      p.t === 'text' ? 'text' : p.t === 'line' ? 'line' : 'rect',
    );
    if (p.cls) el.setAttribute('class', p.cls);
    if (p.t === 'text') {
      el.setAttribute('x', p.x);
      el.setAttribute('y', p.y);
      if (p.anchor) el.setAttribute('text-anchor', p.anchor);
      el.textContent = p.text;
    } else if (p.t === 'line') {
      el.setAttribute('x1', p.x);
      el.setAttribute('y1', p.y);
      el.setAttribute('x2', p.x + p.w);
      el.setAttribute('y2', p.y);
    } else {
      el.setAttribute('x', p.x);
      el.setAttribute('y', p.y);
      el.setAttribute('width', p.w);
      el.setAttribute('height', p.h);
    }
    if (p.title) {
      const title = document.createElementNS(NS, 'title');
      title.textContent = p.title;
      el.append(title);
    }
    if (p.key && onKey) {
      el.setAttribute('data-key', p.key);
      el.addEventListener('click', () => onKey(p.key));
    }
    svg.append(el);
  }
  return svg;
}

function table(columns, rows) {
  return h(
    'table',
    { class: 'ja-sr' },
    h(
      'thead',
      {},
      h(
        'tr',
        {},
        columns.map((c) => h('th', { text: c })),
      ),
    ),
    h(
      'tbody',
      {},
      rows.map((r) =>
        h(
          'tr',
          {},
          r.map((c) => h('td', { text: String(c) })),
        ),
      ),
    ),
  );
}

function section(name, layout, onKey, extra) {
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('class', 'ja-plot');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', name);
  plot(svg, layout, onKey);
  return h('section', { class: 'ja-chart' }, h('h2', { text: name }), svg, extra);
}

const legend = (segments, look, pick) =>
  h(
    'div',
    { class: 'ja-legend' },
    segments.map((s) =>
      button(`${look(s.key)} ${s.label} ${s.n}`, () => pick(s.key), {
        class: `ja-key ja-tone-${s.tone} ja-seg-${s.key}`,
      }),
    ),
  );

const statusGlyph = (key) => statusOf(key).glyph;

function activity(page, rows, width) {
  const n = page.unit === 'week' ? 12 : 30;
  const buckets = bucketize(rows, page.unit, n, page.data.today);
  const toggle = h(
    'div',
    { class: 'ja-seg', role: 'group', 'aria-label': 'Unit' },
    ['week', 'day'].map((unit) =>
      button(
        unit === 'week' ? 'Week' : 'Day',
        () => {
          page.unit = unit;
          page.drawCharts();
        },
        { 'data-testid': `ja-unit-${unit}`, 'aria-pressed': String(page.unit === unit) },
      ),
    ),
  );
  const keys = h(
    'p',
    { class: 'ja-muted ja-legend' },
    h('span', { class: 'ja-swatch ja-c-drafted' }),
    'Drafted',
    h('span', { class: 'ja-swatch ja-c-applied' }),
    'Applied',
  );
  const sr = table(
    ['When', 'Drafted', 'Applied'],
    buckets.map((b) => [b.key, b.drafted, b.applied]),
  );
  const found = section('Activity', activityLayout(buckets, width), null, [keys, sr]);
  found.querySelector('h2').append(toggle);
  return found;
}

function dueList(page, rows) {
  const due = dueSoon(rows);
  return h(
    'section',
    { class: 'ja-chart', 'data-testid': 'ja-duesoon' },
    h('h2', { text: 'Due in 30 days' }),
    due.length
      ? h(
          'ul',
          { class: 'ja-duelist' },
          due.map((r) =>
            h(
              'li',
              {},
              button(`${r.company}, ${r.title}`, () => page.openDetail(r.id), { class: 'ja-link' }),
              h('span', { class: `ja-due ja-due-${dueTone(r)}`, text: dueText(r) }),
            ),
          ),
        )
      : h('p', { class: 'ja-muted', text: 'Nothing due soon.' }),
  );
}

export function draw(page, box) {
  const rows = page.data.apps.filter((r) => matchesSubset(r, page.f));
  const all = [...rows, ...page.data.queue.filter((r) => matchesSubset(r, page.f))];
  const width = Math.max(280, Math.min(720, box.clientWidth || 320));
  const toList = (patch) =>
    page.setFilter({ tab: '', st: [], no: [], show: [], mat: '', ...patch });
  const pickStage = (key) => toList({ scope: 'all', st: [key] });
  const pickMaterials = (key) => toList({ scope: 'all', mat: key });
  const steps = funnel(rows);
  const mixed = mix(all);
  const named = mixed.status.map((s) => ({
    ...s,
    label: s.key in ORDER ? stageWord(s.key) : s.label,
  }));
  clear(
    box,
    activity(page, rows, width),
    section(
      'Pipeline',
      funnelLayout(steps, width),
      null,
      table(
        ['Step', 'Applications', '% of the step before'],
        steps.map((s) => [s.label, s.n, s.pct ?? '']),
      ),
    ),
    section('Stage now', barLayout(named, width), pickStage, [
      legend(named, statusGlyph, pickStage),
      table(
        ['Stage', 'Applications'],
        named.map((s) => [s.label, s.n]),
      ),
    ]),
    section('Materials', barLayout(mixed.materials, width), pickMaterials, [
      h('p', { class: 'ja-muted', text: 'Applications in progress and the queue.' }),
      legend(mixed.materials, (key) => materialOf(key).glyph, pickMaterials),
      table(
        ['Materials', 'Applications'],
        mixed.materials.map((s) => [s.label, s.n]),
      ),
    ]),
    dueList(page, rows),
  );
}
