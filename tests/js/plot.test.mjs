import assert from 'node:assert/strict';
import { test } from 'node:test';

import * as P from '../../src/orberad_job_applications/static/logic/plot.js';

/** The box of a primitive, with the text size the layouts assume. */
function box(p) {
  if (p.t !== 'text') return [p.x, p.y, p.x + p.w, p.y + (p.h ?? 0)];
  const w = p.text.length * P.CHAR_W;
  const left = p.anchor === 'middle' ? p.x - w / 2 : p.x;
  return [left, p.y - P.TEXT_H, left + w, p.y];
}

function assertInside(layout) {
  for (const p of layout.prims) {
    const [x0, y0, x1, y1] = box(p);
    const where = JSON.stringify(p);
    assert.ok(x0 >= 0 && y0 >= 0 && x1 <= layout.width && y1 <= layout.height, where);
  }
}

function assertApart(prims) {
  const boxes = prims.filter((p) => p.t === 'text').map((p) => [p.text, box(p)]);
  boxes.forEach(([a, [ax0, ay0, ax1, ay1]], i) => {
    for (const [b, [bx0, by0, bx1, by1]] of boxes.slice(i + 1)) {
      const overlap = ax0 < bx1 && bx0 < ax1 && ay0 < by1 && by0 < ay1;
      assert.ok(!overlap, `${a} overlaps ${b}`);
    }
  });
}

const buckets = (n, value, label) =>
  Array.from({ length: n }, (_, i) => ({
    key: `k${i}`,
    label: label(i),
    drafted: value,
    applied: value,
    current: i === n - 1,
  }));

const week = (i) => `W${String(i + 1).padStart(2, '0')}`;
const day = (i) => String(i + 1).padStart(2, '0');

test('activity fits and labels stay apart at every size', () => {
  for (const width of [280, 500, 720]) {
    for (const n of [1, 12, 30]) {
      for (const value of [1, 7, 125]) {
        for (const label of [week, day]) {
          const layout = P.activityLayout(buckets(n, value, label), width);
          assertInside(layout);
          assertApart(layout.prims);
        }
      }
    }
  }
});

test('activity: thinned labels, a title on every column, the current bucket marked', () => {
  const layout = P.activityLayout(buckets(30, 2, day), 280);
  const labels = layout.prims.filter((p) => p.cls === 'ja-pl-lab');
  assert.ok(labels.length > 3 && labels.length < 30);
  assert.equal(labels.at(-1).text, '30', 'the current bucket keeps its label');
  const rects = layout.prims.filter((p) => p.t === 'rect');
  assert.equal(rects.length, 60);
  assert.ok(rects.every((r) => r.title && r.w > 0));
  assert.deepEqual(
    rects.filter((r) => r.cls.includes('ja-cur')).map((r) => r.title),
    ['k29: 2 drafted', 'k29: 2 applied'],
  );
});

test('activity: columns are proportional and counts show when they fit', () => {
  const data = [{ key: 'a', label: 'W01', drafted: 4, applied: 2, current: true }];
  const layout = P.activityLayout(data, 720);
  const [drafted, applied] = layout.prims.filter((p) => p.t === 'rect');
  assert.equal(drafted.h, applied.h * 2);
  assert.deepEqual(
    layout.prims.filter((p) => p.cls === 'ja-pl-val').map((p) => p.text),
    ['4', '2'],
  );
});

test('widths are held between 280 and 720', () => {
  const data = buckets(12, 1, week);
  assert.equal(P.activityLayout(data, 100).width, 280);
  assert.equal(P.activityLayout(data, 4000).width, 720);
  assert.equal(P.barLayout([], NaN).width, 280);
});

test('empty data is one line of text', () => {
  for (const layout of [
    P.activityLayout([], 280),
    P.activityLayout(buckets(12, 0, week), 280),
    P.funnelLayout([{ label: 'Tracked', n: 0, pct: null }], 280),
    P.barLayout([], 280),
    P.barLayout([{ key: 'a', label: 'a', n: 0 }], 280),
  ]) {
    assert.deepEqual(
      layout.prims.map((p) => [p.t, p.text]),
      [['text', 'Nothing in this window']],
    );
    assertInside(layout);
  }
});

test('funnel: seven bars with numbers, inside 280', () => {
  const steps = ['Tracked', 'Started', 'Drafted', 'Ready', 'Applied', 'Interview', 'Offer'].map(
    (label, i) => ({
      label,
      n: i === 6 ? 0 : 2000 >> i,
      pct: i ? 100 : null,
      key: label,
      tone: 'x',
    }),
  );
  const layout = P.funnelLayout(steps, 280);
  assertInside(layout);
  assertApart(layout.prims);
  const bars = layout.prims.filter((p) => p.t === 'rect');
  assert.equal(bars.length, 7);
  assert.ok(bars[0].w > bars[1].w && bars[1].w > bars[2].w);
  assert.equal(bars[6].w, 0);
  assert.equal(bars[1].title, 'Started: 1000 (100% of previous)');
  assert.ok(layout.prims.some((p) => p.text === '1000 · 100%'));
});

test('bar: segments fill the width, keyed, cancelled hatched', () => {
  const segments = [
    { key: 'review', label: 'awaiting your review', tone: 'active', n: 500 },
    { key: 'offer', label: 'offer', tone: 'good', n: 1 },
    { key: 'none', label: 'none', tone: 'good', n: 0 },
    { key: 'cancelled', label: 'cancelled', tone: 'neutral', n: 1 },
  ];
  const layout = P.barLayout(segments, 280);
  assertInside(layout);
  assertApart(layout.prims);
  const rects = layout.prims.filter((p) => p.t === 'rect');
  assert.deepEqual(
    rects.map((r) => r.key),
    ['review', 'offer', 'cancelled'],
  );
  rects.slice(1).forEach((r, i) => assert.equal(r.x, rects[i].x + rects[i].w));
  assert.equal(rects.at(-1).x + rects.at(-1).w, layout.width - 4);
  assert.ok(rects.every((r) => r.w >= 2 && r.title));
  assert.ok(rects[2].cls.includes('ja-closed'));
});
