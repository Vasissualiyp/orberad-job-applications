/**
 * Which rows the list shows: scopes, the three-state stage chips, the materials, tag, kind and search
 * filters, and the mapping between a filter and the query string of the page. Pure.
 */

import { HIDDEN_IN_ACTIVE, ID_RE, MATERIALS, ORDER, SCOPES, TAG_RE } from './stages.js';
import { DEFAULT_SORT, parseSort } from './sort.js';

/** Chip states: shown with the others, only these, hidden. */
const SHOWN = 1;
const ONLY = 2;
const HIDDEN = 3;

const list = (value) => [
  ...new Set(
    String(value ?? '')
      .split(',')
      .map((x) => x.trim())
      .filter(Boolean),
  ),
];
const statuses = (value) => list(value).filter((x) => Object.hasOwn(ORDER, x));
const validId = (id) => ID_RE.test(id) && id !== '.' && id !== '..';

export function filterFromParams(params) {
  const get = (key) => params.get(key) ?? '';
  return {
    scope: SCOPES.includes(get('scope')) ? get('scope') : 'active',
    st: statuses(get('st')),
    no: statuses(get('no')),
    show: statuses(get('show')),
    mat: MATERIALS.some((m) => m.stage === get('mat')) ? get('mat') : '',
    tag: list(get('tag')).filter((t) => TAG_RE.test(t)),
    kind: get('kind'),
    q: get('q'),
    sort: parseSort(get('sort')).length ? get('sort') : DEFAULT_SORT,
    tab: get('tab') === 'charts' ? 'charts' : '',
    id: validId(get('id')) ? get('id') : '',
  };
}

/** The query string of a filter; values equal to the default are left out. */
export function paramsFromFilter(f) {
  const params = new URLSearchParams();
  if (f.scope && f.scope !== 'active') params.set('scope', f.scope);
  for (const key of ['st', 'no', 'show', 'tag']) {
    if (f[key]?.length) params.set(key, f[key].join(','));
  }
  for (const key of ['mat', 'kind', 'q', 'tab', 'id']) {
    if (f[key]) params.set(key, f[key]);
  }
  if (f.sort && f.sort !== DEFAULT_SORT) params.set('sort', f.sort);
  return params;
}

const defaultState = (scope, status) =>
  scope === 'active' && HIDDEN_IN_ACTIVE.includes(status) ? HIDDEN : SHOWN;

export function chipState(f, status) {
  if (f.st.includes(status)) return ONLY;
  if (f.no.includes(status)) return HIDDEN;
  if (f.show.includes(status)) return SHOWN;
  return defaultState(f.scope, status);
}

/** The filter with the chip of `status` in `state`; a state equal to the default is not stored. */
export function withChipState(f, status, state) {
  const without = (values) => values.filter((x) => x !== status);
  const next = { ...f, st: without(f.st), no: without(f.no), show: without(f.show) };
  if (state === ONLY) next.st.push(status);
  else if (state !== defaultState(f.scope, status)) {
    (state === HIDDEN ? next.no : next.show).push(status);
  }
  return next;
}

/** A click cycles shown, only, hidden. */
export const nextChipState = (state) => (state % 3) + 1;

export function inScope(row, scope) {
  const status = row.status;
  if (scope === 'all') return true;
  if (scope === 'queue') return Boolean(row.queue) || status === 'new';
  if (row.queue) return false;
  if (scope === 'active') {
    return Boolean(row.open) && ORDER[status] >= ORDER.prep && ORDER[status] <= ORDER.offer;
  }
  if (scope === 'review') return status === 'review';
  if (scope === 'submitted') return ['applied', 'interview', 'offer', 'rejected'].includes(status);
  return (
    Boolean(row.closed) ||
    Boolean(row.dismissed) ||
    ['rejected', 'withdrawn', 'cancelled'].includes(status)
  );
}

const tagsAndAuto = (row) => [...(row.tags ?? []), ...(row.auto ?? [])];

function matchesSearch(row, q) {
  const needle = String(q ?? '')
    .trim()
    .toLowerCase();
  if (!needle) return true;
  if (needle.length >= 3 && String(row.id).toLowerCase().startsWith(needle)) return true;
  return [row.company, row.title, ...tagsAndAuto(row)].some((x) =>
    String(x ?? '')
      .toLowerCase()
      .includes(needle),
  );
}

/** The tag, kind and search filters alone: what the charts apply. */
export function matchesSubset(row, f) {
  if (f.kind && row.kind !== f.kind) return false;
  const have = tagsAndAuto(row);
  if (!f.tag.every((t) => have.includes(t))) return false;
  return matchesSearch(row, f.q);
}

export function matches(row, f) {
  if (!inScope(row, f.scope)) return false;
  const state = chipState(f, row.status);
  const anyOnly = Object.keys(ORDER).some((status) => chipState(f, status) === ONLY);
  if (anyOnly ? state !== ONLY : state === HIDDEN) return false;
  if (f.mat && row.materials?.stage !== f.mat) return false;
  return matchesSubset(row, f);
}

/** How many filters differ from the default, for the "Filters (n)" button. */
export function activeFilterCount(f) {
  return [
    f.scope !== 'active',
    f.st.length + f.no.length + f.show.length > 0,
    Boolean(f.mat),
    f.tag.length > 0,
    Boolean(f.kind),
    Boolean(f.q),
  ].filter(Boolean).length;
}

const distinct = (values) => [...new Set(values.filter(Boolean))].sort();

export const kindsOf = (rows) => distinct(rows.map((r) => r.kind));
export const tagsOf = (rows) => distinct(rows.flatMap(tagsAndAuto));
