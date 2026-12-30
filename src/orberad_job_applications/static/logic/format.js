/**
 * Short texts of the list and the detail sheet: deadlines, last move, sizes, stars, progress and the
 * "as of" time, in the person's locale. "Now" is always an argument. Pure.
 */

import { APPLIED } from './stages.js';

const WHEN_RE =
  /^(\d{4})-(\d\d)-(\d\d)(?:[ T](\d\d):(\d\d)(?::(\d\d)(?:\.\d+)?)?)?(Z|[+-]\d\d:?\d\d)?$/;

/** Milliseconds of a date or time stamp, NaN when unreadable. Without a zone it is local time. */
export function parseWhen(text) {
  const m = WHEN_RE.exec(String(text ?? ''));
  if (!m) return NaN;
  if (m[7]) return Date.parse(String(text).replace(' ', 'T'));
  const [, y, month, day, h = 0, min = 0, s = 0] = m;
  return new Date(+y, month - 1, +day, +h, +min, +s).getTime();
}

/** When the application last moved: the newest history entry, else applied, else first seen. */
export const lastMove = (row) => row.history?.at(-1)?.at || row.applied_at || row.first_seen || '';

const shortDate = (ms, locale) =>
  new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'short' }).format(ms);

const isOverdue = (row) => row.days_left < 0 && Boolean(row.open) && row.order < APPLIED;

/** "rolling", "<date> · <n>d" or "<n>d overdue"; a past date that no longer matters stands alone. */
export function dueText(row, locale) {
  if (!row.deadline) return 'rolling';
  const days = row.days_left ?? null;
  if (days !== null && isOverdue(row)) return `${-days}d overdue`;
  const at = parseWhen(row.deadline);
  const date = Number.isNaN(at) ? row.deadline : shortDate(at, locale);
  return days === null || days < 0 ? date : `${date} · ${days}d`;
}

export function dueTone(row) {
  const days = row.days_left ?? null;
  if (!row.deadline || days === null) return '';
  if (days < 0) return isOverdue(row) ? 'over' : '';
  return days <= 7 ? 'soon' : '';
}

const HOUR = 3600_000;
const DAY = 24 * HOUR;

const startOfDay = (ms) => new Date(ms).setHours(0, 0, 0, 0);

/** `5m`, `3h`, `2d` within a week, else a short date. A bare date counts in whole days. */
export function lastMoveText(at, nowMs, locale) {
  const then = parseWhen(at);
  if (Number.isNaN(then)) return '';
  if (String(at).length === 10) {
    const days = Math.round((startOfDay(nowMs) - then) / DAY);
    if (days === 0) return 'today';
    return days > 0 && days < 7 ? `${days}d` : shortDate(then, locale);
  }
  const age = nowMs - then;
  if (age < 0 || age >= 7 * DAY) return shortDate(then, locale);
  if (age < HOUR) return `${Math.max(1, Math.floor(age / 60_000))}m`;
  return age < DAY ? `${Math.floor(age / HOUR)}h` : `${Math.floor(age / DAY)}d`;
}

export function fmtSize(n, locale) {
  const [value, unit, digits] =
    n >= 1048576 ? [n / 1048576, 'MB', 1] : n >= 1024 ? [n / 1024, 'KB', 0] : [n, 'B', 0];
  const format = new Intl.NumberFormat(locale, { maximumFractionDigits: digits });
  return `${format.format(value)} ${unit}`;
}

export const starText = (n) => '★'.repeat(Math.min(3, Math.max(0, n || 0)));

export const progressText = (p) => (p?.label ? `${p.label} · ${p.pct}%` : '');

export function asOfText(iso, locale) {
  const at = parseWhen(iso);
  if (Number.isNaN(at)) return '';
  // 24 hours, as core and the other plugins write it
  const time = new Intl.DateTimeFormat(locale, {
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  });
  return `as of ${time.format(at)}`;
}
