import assert from 'node:assert/strict';
import { test } from 'node:test';

import * as T from '../../src/orberad_job_applications/static/logic/timeline.js';

const ACTIONS = [
  { id: 'improve', label: 'Improve the draft' },
  { id: 'submitted', label: 'Mark applied' },
  { id: 'withdraw', label: 'Withdraw' },
];

test('history and events merge newest first', () => {
  const got = T.timeline({
    history: [
      { at: '2030-03-01', status: 'prep', note: 'begun' },
      { at: '2030-03-03 12:00', status: 'review' },
      { at: 'unknown', status: 'new' },
    ],
    events: [
      { at: '2030-03-02T08:00:00+00:00', event: 'fetched', detail: 'posting' },
      { at: '2030-03-05', event: 'noted', detail: '' },
    ],
  });
  assert.deepEqual(
    got.map((e) => [e.kind, e.status, e.text]),
    [
      ['event', undefined, 'noted'],
      ['status', 'review', ''],
      ['event', undefined, 'fetched: posting'],
      ['status', 'prep', 'begun'],
      ['status', 'new', ''],
    ],
  );
  assert.deepEqual(T.timeline({}), []);
});

test('of two entries at one time the later listed is newer', () => {
  const at = '2030-03-01';
  const got = T.timeline({
    history: [
      { at, status: 'new' },
      { at, status: 'prep' },
    ],
  });
  assert.deepEqual(
    got.map((e) => e.status),
    ['prep', 'new'],
  );
});

test('file actions', () => {
  const preview = (name, mime = '') => T.fileActions({ name, mime }).preview;
  assert.equal(preview('Resume.PDF'), 'pdf');
  assert.equal(preview('resume', 'application/pdf'), 'pdf');
  for (const name of ['a.md', 'a.txt', 'a.csv', 'a.json', 'a.tex', 'a.yaml', 'a.YML']) {
    assert.equal(preview(name), 'text', name);
  }
  assert.equal(preview('posting', 'text/html'), 'text');
  assert.equal(preview('a.docx'), null);
  assert.equal(T.fileActions({ name: 'a.zip' }).download, true);
});

test('next label follows the live progress step', () => {
  assert.equal(T.nextLabel({ next: 'improve' }, ACTIONS), 'Improve the draft');
  assert.equal(T.nextLabel({ next: 'improve', progress: { next: null } }, ACTIONS), '');
  assert.equal(T.nextLabel({ next: null }, ACTIONS), '');
  assert.equal(T.nextLabel({ next: 'unknown' }, ACTIONS), '');
});

test('canMove: open, not queued or closed, before applied', () => {
  const row = { open: true, status: 'ready', order: 3 };
  assert.ok(T.canMove(row));
  for (const change of [
    { open: false },
    { queue: true },
    { closed: {} },
    { status: 'cancelled', order: 9 },
    { status: 'applied', order: 4 },
  ]) {
    assert.ok(!T.canMove({ ...row, ...change }), JSON.stringify(change));
  }
});

test('drop zones are enabled only for what the source allows', () => {
  const row = { next: 'improve', allowed: ['improve', 'withdraw'] };
  assert.deepEqual(
    T.zonesFor(row, ACTIONS).map((z) => [z.id, z.label, z.enabled]),
    [
      ['next', 'Improve the draft', true],
      ['submitted', 'Mark applied', false],
      ['withdraw', 'Withdraw', true],
      ['tags', 'Edit tags', true],
    ],
  );
  const bare = T.zonesFor({ allowed: ['submitted'] }, []);
  assert.deepEqual(
    bare.map((z) => z.enabled),
    [false, false, false, true],
  );
});
