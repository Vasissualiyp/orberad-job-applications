import assert from 'node:assert/strict';
import { test } from 'node:test';

import { SCOPES, STATUSES } from '../../src/orberad_job_applications/static/logic/stages.js';
import {
  plainLabel,
  SCOPE_WORDS,
  stageWord,
  tagWord,
} from '../../src/orberad_job_applications/static/logic/words.js';

test('every stage and scope has words, never an id alone', () => {
  for (const { status } of STATUSES) assert.ok(stageWord(status));
  assert.equal(stageWord('prep'), 'in progress');
  for (const scope of SCOPES) assert.ok(SCOPE_WORDS[scope]);
});

test('automatic tags read as words and own tags stay', () => {
  assert.equal(tagWord('due-7d'), 'due soon');
  assert.equal(tagWord('weekend-read'), 'weekend-read');
});

test('a label cannot read as a reference', () => {
  const row = { company: '@agent:abc', title: 'Tester' };
  assert.equal(plainLabel(row), '@ agent:abc, Tester');
});
