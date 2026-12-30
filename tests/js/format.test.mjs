import assert from 'node:assert/strict';
import { test } from 'node:test';

import * as T from '../../src/orberad_job_applications/static/logic/format.js';

const due = (days_left, extra = {}) => ({
  deadline: '2030-03-20',
  days_left,
  open: true,
  order: 2,
  ...extra,
});

test('deadlines', () => {
  assert.equal(T.dueText({ deadline: null }, 'en-US'), 'rolling');
  assert.equal(T.dueText(due(5), 'en-US'), 'Mar 20 · 5d');
  assert.equal(T.dueText(due(0), 'en-US'), 'Mar 20 · 0d');
  assert.equal(T.dueText(due(-3), 'en-US'), '3d overdue');
  assert.equal(T.dueText(due(null), 'en-US'), 'Mar 20');
  assert.equal(T.dueText(due(-3, { order: 4 }), 'en-US'), 'Mar 20', 'applied is not overdue');
  assert.equal(T.dueText(due(-3, { open: false }), 'en-US'), 'Mar 20');
});

test('deadline tone', () => {
  assert.deepEqual(
    [-1, 0, 7, 8, null].map((n) => T.dueTone(due(n))),
    ['over', 'soon', 'soon', '', ''],
  );
  assert.equal(T.dueTone(due(-1, { order: 4 })), '');
  assert.equal(T.dueTone({ deadline: null, days_left: 2 }), '');
});

test('last move is relative inside a week', () => {
  const now = new Date(2030, 2, 15, 17, 40).getTime();
  const text = (at) => T.lastMoveText(at, now, 'en-US');
  assert.equal(text('2030-03-15 17:39'), '1m');
  assert.equal(text('2030-03-15 13:40'), '4h');
  assert.equal(text('2030-03-13 16:40'), '2d');
  assert.equal(text('2030-03-08 15:00'), 'Mar 8');
  assert.equal(text('2030-03-16 17:40'), 'Mar 16', 'a future stamp is a date');
  assert.equal(text('2030-03-15'), 'today');
  assert.equal(text('2030-03-13'), '2d');
  assert.equal(text('2030-03-01'), 'Mar 1');
  assert.equal(text(new Date(now - 5 * 3600_000).toISOString()), '5h', 'zoned stamps');
  assert.equal(text(''), '');
  assert.equal(text('soon'), '');
});

test('parseWhen reads zones and rejects junk', () => {
  assert.equal(T.parseWhen('2030-03-15T09:00:00+02:00'), Date.UTC(2030, 2, 15, 7));
  assert.equal(T.parseWhen('2030-03-15 09:00Z'), Date.UTC(2030, 2, 15, 9));
  assert.ok(Number.isNaN(T.parseWhen('yesterday')));
});

test('last move falls back from history to applied to first seen', () => {
  const row = { history: [{ at: 'h1' }, { at: 'h2' }], applied_at: 'a', first_seen: 'f' };
  assert.equal(T.lastMove(row), 'h2');
  assert.equal(T.lastMove({ ...row, history: [] }), 'a');
  assert.equal(T.lastMove({ first_seen: 'f' }), 'f');
  assert.equal(T.lastMove({}), '');
});

test('sizes, stars, progress, as of', () => {
  assert.equal(T.fmtSize(0, 'en-US'), '0 B');
  assert.equal(T.fmtSize(1023, 'en-US'), '1,023 B');
  assert.equal(T.fmtSize(1536, 'en-US'), '2 KB');
  assert.equal(T.fmtSize(2.5 * 1048576, 'en-US'), '2.5 MB');
  assert.deepEqual([0, 2, 9, undefined].map(T.starText), ['', '★★', '★★★', '']);
  assert.equal(T.progressText({ label: 'materials drafted', pct: 50 }), 'materials drafted · 50%');
  assert.equal(T.progressText({}), '');
  assert.equal(T.asOfText('2030-03-15 09:05', 'en-GB'), 'as of 09:05');
  assert.equal(T.asOfText('', 'en-GB'), '');
});
