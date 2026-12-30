import assert from 'node:assert/strict';
import { test } from 'node:test';

import * as F from '../../src/orberad_job_applications/static/logic/filters.js';
import { ORDER } from '../../src/orberad_job_applications/static/logic/stages.js';

const row = (id, status, extra = {}) => ({
  id,
  status,
  order: ORDER[status],
  open: !['rejected', 'withdrawn', 'cancelled'].includes(status),
  company: 'Example Software',
  title: 'Data Steward',
  kind: 'full-time',
  tags: [],
  auto: [],
  materials: { stage: 'written' },
  ...extra,
});

const ROWS = [
  row('new-1', 'new'),
  row('prep-1', 'prep'),
  row('rev-1', 'review'),
  row('rdy-1', 'ready'),
  row('app-1', 'applied'),
  row('int-1', 'interview'),
  row('off-1', 'offer'),
  row('rej-1', 'rejected'),
  row('wd-1', 'withdrawn'),
  row('can-1', 'cancelled', { closed: { reason: 'position filled' } }),
  row('dis-1', 'review', { open: false, dismissed: true }),
  row('q-1', 'new', { queue: true }),
];

const filter = (query = '') => F.filterFromParams(new URLSearchParams(query));
const ids = (rows) => rows.map((r) => r.id);
const shown = (f) => ids(ROWS.filter((r) => F.matches(r, f)));

test('scopes', () => {
  const inScope = (scope) => ids(ROWS.filter((r) => F.inScope(r, scope)));
  assert.deepEqual(inScope('active'), ['prep-1', 'rev-1', 'rdy-1', 'app-1', 'int-1', 'off-1']);
  assert.deepEqual(inScope('review'), ['rev-1', 'dis-1']);
  assert.deepEqual(inScope('submitted'), ['app-1', 'int-1', 'off-1', 'rej-1']);
  assert.deepEqual(inScope('queue'), ['new-1', 'q-1']);
  assert.deepEqual(inScope('closed'), ['rej-1', 'wd-1', 'can-1', 'dis-1']);
  assert.equal(inScope('all').length, ROWS.length);
});

test('submitted stages start hidden in the active scope only', () => {
  assert.deepEqual(shown(filter()), ['prep-1', 'rev-1', 'rdy-1']);
  assert.equal(F.chipState(filter(), 'applied'), 3);
  assert.equal(F.chipState(filter('scope=all'), 'applied'), 1);
  assert.ok(shown(filter('scope=submitted')).includes('app-1'));
});

test('chips have three states: shown, only, hidden', () => {
  assert.deepEqual([1, 2, 3].map(F.nextChipState), [2, 3, 1]);
  let f = filter();
  f = F.withChipState(f, 'applied', 1);
  assert.deepEqual(f.show, ['applied']);
  assert.deepEqual(shown(f), ['prep-1', 'rev-1', 'rdy-1', 'app-1']);
  f = F.withChipState(f, 'review', 2);
  assert.deepEqual(shown(f), ['rev-1']);
  f = F.withChipState(f, 'prep', 2);
  assert.deepEqual(shown(f), ['prep-1', 'rev-1']);
  f = F.withChipState(F.withChipState(f, 'prep', 1), 'review', 3);
  assert.deepEqual([f.st, f.no], [[], ['review']]);
  assert.deepEqual(shown(f), ['prep-1', 'rdy-1', 'app-1']);
});

test('a chip set back to its default is not stored', () => {
  const f = F.withChipState(F.withChipState(filter(), 'applied', 1), 'applied', 3);
  assert.equal(F.paramsFromFilter(f).toString(), '');
});

test('filters combine with AND, tags over own and automatic ones', () => {
  const rows = [
    row('a', 'review', { tags: ['remote-ok'], auto: ['due-7d'] }),
    row('b', 'review', { tags: ['remote-ok'], materials: { stage: 'verified' } }),
    row('c', 'review', { auto: ['due-7d'], kind: 'contract' }),
  ];
  const pick = (query) => ids(rows.filter((r) => F.matches(r, filter(query))));
  assert.deepEqual(pick('tag=remote-ok'), ['a', 'b']);
  assert.deepEqual(pick('tag=remote-ok,due-7d'), ['a']);
  assert.deepEqual(pick('tag=due-7d&kind=contract'), ['c']);
  assert.deepEqual(pick('mat=verified'), ['b']);
  assert.deepEqual(pick('mat=verified&tag=due-7d'), []);
});

test('search: company, title, tags, and an id prefix of three or more', () => {
  const r = row('ex-014', 'review', { tags: ['remote-ok'], company: 'Demo Cloud' });
  const found = (q) => F.matchesSubset(r, { ...filter(), q });
  for (const q of ['demo c', 'STEWARD', 'remote', 'ex-', 'EX-01']) assert.ok(found(q), q);
  assert.ok(!found('ex'), 'two characters are no id prefix');
  assert.ok(!found('-01'), 'only a prefix of the id');
  assert.ok(!found('bank'));
});

test('matchesSubset ignores scope and stage', () => {
  const r = row('a', 'rejected');
  assert.ok(!F.matches(r, filter()));
  assert.ok(F.matchesSubset(r, filter('st=offer&mat=verified')));
});

test('parameters round trip and defaults are omitted', () => {
  assert.deepEqual(filter(), {
    scope: 'active',
    st: [],
    no: [],
    show: [],
    mat: '',
    tag: [],
    kind: '',
    q: '',
    sort: '-priority',
    tab: '',
    id: '',
  });
  assert.equal(F.paramsFromFilter(filter()).toString(), '');
  const query =
    'scope=all&st=review%2Cprep&no=offer&show=applied&tag=remote-ok%2Cdue-7d' +
    '&mat=written&kind=part-time&q=a+b&tab=charts&id=ex-001&sort=-score%3Afit%2Ccompany';
  const f = filter(query);
  assert.deepEqual(f.st, ['review', 'prep']);
  assert.equal(f.sort, '-score:fit,company');
  assert.deepEqual(filter(F.paramsFromFilter(f).toString()), f);
});

test('bad parameter values fall back', () => {
  const f = filter('scope=x&st=nope,review&mat=x&tag=Bad%20Tag&sort=zzz&tab=x&id=..');
  assert.deepEqual(
    [f.scope, f.st, f.mat, f.tag, f.sort, f.tab, f.id],
    ['active', ['review'], '', [], '-priority', '', ''],
  );
  assert.equal(filter('id=bad%20id').id, '');
  assert.equal(filter('st=constructor').st.length, 0);
});

test('counting and collecting', () => {
  assert.equal(F.activeFilterCount(filter()), 0);
  assert.equal(F.activeFilterCount(filter('sort=company&tab=charts&id=a')), 0);
  assert.equal(F.activeFilterCount(filter('scope=all&no=prep&st=new&mat=written&q=x')), 4);
  assert.equal(F.activeFilterCount(filter('tag=a&kind=b')), 2);
  const rows = [
    { kind: 'b', tags: ['z'], auto: ['check'] },
    { kind: '', tags: ['a', 'z'] },
    { kind: 'a' },
  ];
  assert.deepEqual(F.kindsOf(rows), ['a', 'b']);
  assert.deepEqual(F.tagsOf(rows), ['a', 'check', 'z']);
});
