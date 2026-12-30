/**
 * The numbers behind the charts: activity per ISO week or day, the pipeline funnel, the stage and
 * materials mix and what is due soon. Dates are plain `YYYY-MM-DD` and "today" is an argument. Pure.
 */

import { APPLIED, FUNNEL, MATERIALS, ORDER, STATUSES } from './stages.js';

const DAY = 86_400_000;

function utcOf(dateStr) {
  const m = /^(\d{4})-(\d\d)-(\d\d)/.exec(String(dateStr ?? ''));
  return m ? Date.UTC(+m[1], +m[2] - 1, +m[3]) : NaN;
}

const ymd = (ms) => new Date(ms).toISOString().slice(0, 10);
const mondayOf = (ms) => ms - ((new Date(ms).getUTCDay() + 6) % 7) * DAY;

/** The Monday of the week of a date, '' for a bad date. */
export function weekStart(dateStr) {
  const ms = utcOf(dateStr);
  return Number.isNaN(ms) ? '' : ymd(mondayOf(ms));
}

/** ISO week `YYYY-Www`: the year is that of the week's Thursday. */
export function weekKey(dateStr) {
  const ms = utcOf(dateStr);
  if (Number.isNaN(ms)) return '';
  const monday = mondayOf(ms);
  const year = new Date(monday + 3 * DAY).getUTCFullYear();
  const first = mondayOf(Date.UTC(year, 0, 4));
  const week = Math.round((monday - first) / (7 * DAY)) + 1;
  return `${year}-W${String(week).padStart(2, '0')}`;
}

export function dayKey(dateStr) {
  const ms = utcOf(dateStr);
  return Number.isNaN(ms) ? '' : ymd(ms);
}

/**
 * The last `n` weeks or days up to `today`, oldest first. `drafted` counts history entries entering
 * review; `applied` counts entries entering applied, else `applied_at`. The last bucket is current.
 */
export function bucketize(rows, unit, n, today) {
  const end = utcOf(today);
  if (Number.isNaN(end)) return [];
  const weekly = unit !== 'day';
  const keyOf = weekly ? weekKey : dayKey;
  const buckets = [];
  for (let back = n - 1; back >= 0; back--) {
    const key = keyOf(ymd(end - back * (weekly ? 7 : 1) * DAY));
    const label = key.slice(weekly ? 5 : 8);
    buckets.push({ key, label, drafted: 0, applied: 0, current: back === 0 });
  }
  const byKey = new Map(buckets.map((b) => [b.key, b]));
  const count = (at, series) => {
    const bucket = byKey.get(keyOf(at));
    if (bucket) bucket[series] += 1;
  };
  for (const row of rows.filter((r) => !r.queue)) {
    let entered = false;
    for (const h of row.history ?? []) {
      if (h.status === 'review') count(h.at, 'drafted');
      if (h.status === 'applied') {
        count(h.at, 'applied');
        entered = true;
      }
    }
    if (!entered && row.applied_at) count(row.applied_at, 'applied');
  }
  return buckets;
}

/** The furthest stage a row ever got to, up to an offer; ending stages do not count. */
function reached(row) {
  const seen = [row.status, ...(row.history ?? []).map((h) => h.status)].map((s) => ORDER[s]);
  if (row.applied_at) seen.push(APPLIED);
  return Math.max(0, ...seen.filter((order) => order <= ORDER.offer));
}

/** Each step counts rows that got at least that far; `pct` is of the step before. */
export function funnel(rows) {
  const furthest = rows.filter((r) => !r.queue).map(reached);
  let previous = null;
  return FUNNEL.map(([label, min]) => {
    const n = furthest.filter((order) => order >= min).length;
    const pct = previous === null ? null : previous ? Math.round((100 * n) / previous) : 0;
    previous = n;
    const { status, tone } = STATUSES[min];
    return { label, n, pct, key: status, tone };
  });
}

const BEING_PREPARED = ['prep', 'review', 'ready'];

/** Non-empty segments of the stage bar (one per stage, so they sum to the rows) and of the
 * materials bar. */
export function mix(rows) {
  const apps = rows.filter((r) => !r.queue);
  const status = STATUSES.map((s) => ({
    key: s.status,
    label: s.label,
    tone: s.tone,
    n: apps.filter((r) => r.status === s.status).length,
  }));
  const working = rows.filter((r) => r.queue || (r.open && BEING_PREPARED.includes(r.status)));
  const materials = MATERIALS.map((m) => ({
    key: m.stage,
    label: m.label,
    tone: m.tone,
    n: working.filter((r) => r.materials?.stage === m.stage).length,
  }));
  return { status: status.filter((s) => s.n), materials: materials.filter((s) => s.n) };
}

/** Open applications due within `days` days, soonest first. */
export function dueSoon(rows, days = 30) {
  return rows
    .filter((r) => r.open && !r.queue && (r.days_left ?? -1) >= 0 && r.days_left <= days)
    .sort((a, b) => a.days_left - b.days_left || (b.priority ?? 0) - (a.priority ?? 0));
}
