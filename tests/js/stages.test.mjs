import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import * as S from '../../src/orberad_job_applications/static/logic/stages.js';

const fixture = JSON.parse(
  readFileSync(new URL('../fixtures/stages.json', import.meta.url), 'utf8'),
);
const tuples = (items, ...keys) => items.map((item) => keys.map((key) => item[key]));

test('the constants equal the parity file', () => {
  assert.deepEqual(tuples(S.STATUSES, 'status', 'label', 'glyph', 'tone'), fixture.STATUSES);
  assert.deepEqual(tuples(S.MATERIALS, 'stage', 'label', 'glyph', 'tone'), fixture.MATERIAL_STAGES);
  for (const name of [
    'ORDER',
    'APPLIED',
    'PROGRESS',
    'AUTO_TAGS',
    'SCOPES',
    'HIDDEN_IN_ACTIVE',
    'FUNNEL',
    'MAX_TAGS',
  ]) {
    assert.deepEqual(S[name], fixture[name], name);
  }
  assert.equal(S.TAG_RE.source, fixture.TAG_RE);
  assert.equal(S.ID_RE.source, fixture.ID_RE);
});

test('cleanTag agrees with the samples the server is checked against', () => {
  assert.ok(fixture.TAG_SAMPLES.length > 10);
  for (const [typed, stored] of fixture.TAG_SAMPLES) assert.equal(S.cleanTag(typed), stored, typed);
  assert.equal(S.cleanTag(undefined), '');
});

test('lookups fall back to the first entry', () => {
  assert.equal(S.statusOf('offer').glyph, '★');
  assert.equal(S.statusOf('nonsense').status, 'new');
  assert.equal(S.materialOf('verified').tone, 'good');
  assert.equal(S.materialOf(undefined).stage, 'not_written');
});
