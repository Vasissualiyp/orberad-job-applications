import assert from 'node:assert/strict';
import { test } from 'node:test';

import * as B from '../../src/orberad_job_applications/static/logic/buckets.js';
import { ORDER } from '../../src/orberad_job_applications/static/logic/stages.js';

const row = (status, extra = {}) => ({
  status,
  order: ORDER[status],
  open: !['rejected', 'withdrawn', 'cancelled'].includes(status),
  materials: { stage: 'not_written' },
  ...extra,
});

test('week numbers where one year ends and the next begins', () => {
  assert.equal(B.weekStart('2033-01-02'), '2032-12-27');
  assert.equal(B.weekKey('2032-12-30'), '2032-W53');
  assert.equal(B.weekKey('2033-01-02'), '2032-W53');
  assert.equal(B.weekKey('2033-01-03'), '2033-W01');
  assert.equal(B.weekKey('2029-12-31'), '2030-W01');
  assert.equal(B.weekKey('2030-03-15'), '2030-W11');
  assert.equal(B.dayKey('2030-03-15T09:00:00+00:00'), '2030-03-15');
  assert.deepEqual([B.weekStart('x'), B.weekKey(''), B.dayKey(null)], ['', '', '']);
});

test('weekly buckets count entries and mark the current one', () => {
  const rows = [
    row('applied', {
      history: [
        { at: '2030-03-07 16:45', status: 'review' },
        { at: '2030-03-12', status: 'applied' },
      ],
      applied_at: '2030-03-01',
    }),
    row('applied', { applied_at: '2030-03-06' }),
    row('review', { history: [{ at: '2029-06-17', status: 'review' }] }),
    row('new', { queue: true, applied_at: '2030-03-06' }),
  ];
  const got = B.bucketize(rows, 'week', 3, '2030-03-15');
  assert.deepEqual(
    got.map((b) => [b.key, b.label, b.drafted, b.applied, b.current]),
    [
      ['2030-W09', 'W09', 0, 0, false],
      // the fallback to applied_at only for the row without an applied entry
      ['2030-W10', 'W10', 1, 1, false],
      ['2030-W11', 'W11', 0, 1, true],
    ],
  );
});

test('daily buckets cross a month, a bad today gives nothing', () => {
  const got = B.bucketize([row('applied', { applied_at: '2030-03-01' })], 'day', 3, '2030-03-02');
  assert.deepEqual(
    got.map((b) => [b.key, b.label, b.applied]),
    [
      ['2030-02-28', '28', 0],
      ['2030-03-01', '01', 1],
      ['2030-03-02', '02', 0],
    ],
  );
  assert.equal(B.bucketize([], 'week', 12, '2030-03-15').length, 12);
  assert.deepEqual(B.bucketize([], 'day', 30, ''), []);
});

test('funnel uses the furthest stage reached', () => {
  const rows = [
    row('new'),
    row('review'),
    row('rejected', { history: [{ status: 'interview' }] }),
    row('withdrawn'),
    row('cancelled'),
    row('rejected', { applied_at: '2030-01-01' }),
    row('offer'),
    row('new', { queue: true }),
  ];
  const got = B.funnel(rows);
  assert.deepEqual(
    got.map((s) => [s.label, s.n, s.pct]),
    [
      ['Tracked', 7, null],
      ['Started', 4, 57],
      ['Drafted', 4, 100],
      ['Ready', 3, 75],
      ['Applied', 3, 100],
      ['Interview', 2, 67],
      ['Offer', 1, 50],
    ],
  );
  assert.deepEqual([got[0].key, got[6].key, got[6].tone], ['new', 'offer', 'good']);
  assert.equal(B.funnel([])[1].pct, 0);
});

test('mix: one segment per stage that sums to the rows, materials cover work in hand and the queue', () => {
  const written = { materials: { stage: 'written' } };
  const rows = [
    row('review', written),
    row('prep'),
    row('cancelled', { closed: {}, ...written }),
    row('applied', written),
    row('ready', { open: false, ...written }),
    row('new', { queue: true }),
  ];
  const got = B.mix(rows);
  assert.deepEqual(
    got.status.map((s) => [s.key, s.n, s.tone]),
    [
      ['prep', 1, 'active'],
      ['review', 1, 'active'],
      ['ready', 1, 'active'],
      ['applied', 1, 'good'],
      ['cancelled', 1, 'neutral'],
    ],
  );
  const tracked = rows.filter((r) => !r.queue).length;
  assert.equal(
    got.status.reduce((sum, s) => sum + s.n, 0),
    tracked,
  );
  assert.deepEqual(
    got.materials.map((s) => [s.key, s.n]),
    [
      ['not_written', 2],
      ['written', 1],
    ],
  );
  assert.deepEqual(B.mix([]), { status: [], materials: [] });
});

test('due soon: open, not queued, within the window, soonest first', () => {
  const rows = [
    row('prep', { id: 'late', days_left: 30 }),
    row('prep', { id: 'far', days_left: 31 }),
    row('prep', { id: 'low', days_left: 2, priority: 1 }),
    row('prep', { id: 'high', days_left: 2, priority: 9 }),
    row('prep', { id: 'today', days_left: 0 }),
    row('prep', { id: 'over', days_left: -1 }),
    row('prep', { id: 'none', days_left: null }),
    row('rejected', { id: 'shut', days_left: 3 }),
    row('new', { id: 'queued', days_left: 3, queue: true }),
  ];
  assert.deepEqual(
    B.dueSoon(rows).map((r) => r.id),
    ['today', 'high', 'low', 'late'],
  );
  assert.deepEqual(
    B.dueSoon(rows, 1).map((r) => r.id),
    ['today'],
  );
});
