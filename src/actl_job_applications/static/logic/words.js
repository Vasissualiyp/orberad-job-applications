/**
 * The words the page shows for stages, scopes and automatic tags: a person reads words, never the
 * ids the plugin and its sources use. Pure.
 */

import { statusOf } from './stages.js';

const STAGE = {
  new: 'not started',
  prep: 'in progress',
  review: 'to review',
  ready: 'ready',
  applied: 'applied',
  interview: 'interview',
  offer: 'offer',
  rejected: 'rejected',
  withdrawn: 'withdrawn',
  cancelled: 'cancelled',
};

export const SCOPE_WORDS = {
  active: 'Active',
  review: 'To review',
  submitted: 'Submitted',
  queue: 'Queue',
  closed: 'Closed',
  all: 'All',
};

const AUTO = { 'due-7d': 'due soon', 'no-letter': 'no letter' };

export const stageWord = (status) => STAGE[statusOf(status).status];
export const tagWord = (tag) => AUTO[tag] ?? tag;

/** A company and title as one label that cannot read as a reference like `@agent:`. */
export const plainLabel = (row) =>
  `${row.company}, ${row.title}`.replace(/@(?=[a-z][a-z0-9-]{0,39}:)/g, '@ ');
