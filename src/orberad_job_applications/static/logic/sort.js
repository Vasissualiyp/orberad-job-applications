/**
 * The sort keys of the list: parsing the `sort` parameter, what a header click does, and the order
 * of rows. Missing values go last in both directions. Pure.
 */

import { lastMove, parseWhen } from './format.js';

export const DEFAULT_SORT = '-priority';

/** The fixed keys; a score column sorts by `score:<key>`. */
export const SORT_KEYS = [
  'rank',
  'priority',
  'star',
  'days_left',
  'last_move',
  'company',
  'status',
  'progress',
];

const SCORE_RE = /^score:[a-z][a-z0-9_]{0,15}$/;
const validKey = (key) => SORT_KEYS.includes(key) || SCORE_RE.test(key);
const HIGH_FIRST = ['priority', 'star', 'last_move'];

/** `-priority,company` as [{key, dir}], at most two, unknown and repeated keys dropped. */
export function parseSort(text) {
  const keys = [];
  for (const part of String(text ?? '').split(',')) {
    const token = part.trim();
    const key = token.replace(/^-/, '');
    if (validKey(key) && !keys.some((k) => k.key === key)) {
      keys.push({ key, dir: token.startsWith('-') ? -1 : 1 });
    }
  }
  return keys.slice(0, 2);
}

const formatSort = (keys) => keys.map((k) => (k.dir < 0 ? '-' : '') + k.key).join(',');

/**
 * What the sort becomes when the header of `key` is clicked. Without shift that key is the only
 * one, reversed if it was first before. With shift it goes behind the first key, or reverses there.
 */
export function nextSort(sort, key, shift) {
  const current = parseSort(sort);
  const first = HIGH_FIRST.includes(key) || key.startsWith('score:') ? -1 : 1;
  const flip = (old) => ({ key, dir: old ? -old.dir : first });
  if (shift && current.length && current[0].key !== key) {
    const second = current[1]?.key === key ? current[1] : null;
    return formatSort([current[0], flip(second)]);
  }
  return formatSort([flip(current[0]?.key === key ? current[0] : null)]);
}

function valueOf(row, key) {
  if (key.startsWith('score:')) return row.scores?.[key.slice(6)] ?? null;
  if (key === 'status') return row.order ?? null;
  if (key === 'company') return String(row.company ?? '').toLowerCase() || null;
  if (key === 'progress') return row.progress?.pct ?? null;
  if (key === 'last_move') {
    const at = parseWhen(lastMove(row));
    return Number.isNaN(at) ? null : at;
  }
  return row[key] ?? null;
}

function compare(a, b, { key, dir }) {
  const x = valueOf(a, key);
  const y = valueOf(b, key);
  if (x === null || y === null) return (x === null) - (y === null);
  const order = typeof x === 'string' ? x.localeCompare(y) : x - y;
  return Math.sign(order) * dir;
}

/** A sorted copy. Ties go by priority (high first), then company, then the incoming order. */
export function sortRows(rows, sort) {
  const chosen = parseSort(sort);
  const keys = [
    ...(chosen.length ? chosen : parseSort(DEFAULT_SORT)),
    { key: 'priority', dir: -1 },
    { key: 'company', dir: 1 },
  ];
  return [...rows].sort((a, b) => {
    for (const k of keys) {
      const order = compare(a, b, k);
      if (order) return order;
    }
    return 0;
  });
}
