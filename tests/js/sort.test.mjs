import assert from 'node:assert/strict';
import { test } from 'node:test';

import * as S from '../../src/orberad_job_applications/static/logic/sort.js';

const ids = (rows) => rows.map((r) => r.id);

const ROWS = [
  { id: 'a', company: 'Demo', priority: 10, days_left: 5, scores: { fit: 1 }, order: 2 },
  { id: 'b', company: 'Alder', priority: null, days_left: null, scores: { fit: null }, order: 4 },
  { id: 'c', company: 'beta', priority: 30, days_left: -1, scores: { fit: 9 }, order: 1 },
  { id: 'd', company: 'Cairn', priority: 30, days_left: 5, order: 0 },
];

test('parseSort keeps at most two known keys', () => {
  assert.deepEqual(S.parseSort('-priority,company,rank'), [
    { key: 'priority', dir: -1 },
    { key: 'company', dir: 1 },
  ]);
  assert.deepEqual(S.parseSort('-score:fit,bogus,score:Bad'), [{ key: 'score:fit', dir: -1 }]);
  assert.deepEqual(S.parseSort('rank,-rank'), [{ key: 'rank', dir: 1 }]);
  assert.deepEqual(S.parseSort(undefined), []);
});

test('missing values go last in both directions', () => {
  assert.deepEqual(ids(S.sortRows(ROWS, 'days_left')), ['c', 'd', 'a', 'b']);
  assert.deepEqual(ids(S.sortRows(ROWS, '-days_left')), ['d', 'a', 'c', 'b']);
  assert.deepEqual(ids(S.sortRows(ROWS, 'score:fit')), ['a', 'c', 'd', 'b']);
  assert.deepEqual(ids(S.sortRows(ROWS, '-score:fit')), ['c', 'a', 'd', 'b']);
});

test('ties go by priority and then company', () => {
  assert.deepEqual(ids(S.sortRows(ROWS, '-priority')), ['c', 'd', 'a', 'b']);
  const tied = [
    { id: 'x', company: 'b', priority: 1, star: 2 },
    { id: 'y', company: 'a', priority: 1, star: 2 },
    { id: 'z', company: 'c', priority: 5, star: 2 },
  ];
  assert.deepEqual(ids(S.sortRows(tied, '-star')), ['z', 'y', 'x']);
});

test('a second key orders inside the first', () => {
  assert.deepEqual(ids(S.sortRows(ROWS, 'days_left,company')), ['c', 'd', 'a', 'b']);
  assert.deepEqual(ids(S.sortRows(ROWS, 'days_left,-company')), ['c', 'a', 'd', 'b']);
});

test('company, status, progress and last move', () => {
  assert.deepEqual(ids(S.sortRows(ROWS, 'company')), ['b', 'c', 'd', 'a']);
  assert.deepEqual(ids(S.sortRows(ROWS, 'status')), ['d', 'c', 'a', 'b']);
  const rows = [
    { id: 'none' },
    { id: 'old', history: [{ at: '2030-01-01' }] },
    { id: 'new', history: [{ at: '2030-01-01' }, { at: '2030-03-01 10:00' }] },
    { id: 'mid', applied_at: '2030-02-01', progress: { pct: 100 } },
  ];
  assert.deepEqual(ids(S.sortRows(rows, '-last_move')), ['new', 'mid', 'old', 'none']);
  assert.equal(ids(S.sortRows(rows, 'progress'))[0], 'mid');
});

test('the input is not reordered and a bad sort means -priority', () => {
  const before = ids(ROWS);
  assert.deepEqual(ids(S.sortRows(ROWS, 'nonsense')), ['c', 'd', 'a', 'b']);
  assert.deepEqual(ids(ROWS), before);
});

test('header clicks', () => {
  assert.equal(S.nextSort('-priority', 'company', false), 'company');
  assert.equal(S.nextSort('company', 'company', false), '-company');
  assert.equal(S.nextSort('company', 'score:fit', false), '-score:fit');
  assert.equal(S.nextSort('-priority', 'company', true), '-priority,company');
  assert.equal(S.nextSort('-priority,company', 'company', true), '-priority,-company');
  assert.equal(S.nextSort('-priority,company', 'star', true), '-priority,-star');
  assert.equal(S.nextSort('-priority,company', 'priority', true), 'priority');
});
