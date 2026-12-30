/**
 * The stages of an application, the stages of its materials and the small grammar rules the page
 * shares with the server. The Python module `stages` holds the same values;
 * `tests/fixtures/stages.json` keeps the two sides equal. Pure: no DOM, no network, no clock.
 */

export const STATUSES = [
  ['new', 'not started', '○', 'neutral'],
  ['prep', 'in progress', '◐', 'active'],
  ['review', 'awaiting your review', '◉', 'active'],
  ['ready', 'ready to send', '✓', 'active'],
  ['applied', 'applied', '➤', 'good'],
  ['interview', 'interviewing', '☎', 'good'],
  ['offer', 'offer', '★', 'good'],
  ['rejected', 'rejected', '✗', 'bad'],
  ['withdrawn', 'withdrawn', '–', 'neutral'],
  ['cancelled', 'cancelled: closed before you applied', '⊘', 'neutral'],
].map(([status, label, glyph, tone]) => ({ status, label, glyph, tone }));

export const ORDER = Object.fromEntries(STATUSES.map((s, i) => [s.status, i]));
export const APPLIED = ORDER.applied;

export const MATERIALS = [
  ['not_written', 'not written', '□', 'neutral'],
  ['written', 'written', '✎', 'active'],
  ['improved', 'improved', '✦', 'active'],
  ['verified', 'verified by you', '✔', 'good'],
].map(([stage, label, glyph, tone]) => ({ stage, label, glyph, tone }));

export const PROGRESS = [
  ['obtained', 'posting obtained', 0],
  ['verified', 'posting read', 25],
  ['drafted', 'materials drafted', 50],
  ['improved', 'materials improved', 75],
  ['applied', 'application sent', 100],
];

export const AUTO_TAGS = [
  'due-7d',
  'overdue',
  'flags',
  'later',
  'no-letter',
  'unseen',
  'check',
  'advice',
];
export const SCOPES = ['active', 'review', 'submitted', 'queue', 'closed', 'all'];
export const HIDDEN_IN_ACTIVE = ['applied', 'interview', 'offer'];
export const FUNNEL = [
  ['Tracked', 0],
  ['Started', 1],
  ['Drafted', 2],
  ['Ready', 3],
  ['Applied', 4],
  ['Interview', 5],
  ['Offer', 6],
];

export const ID_RE = /^[A-Za-z0-9_.-]{1,64}$/;
export const TAG_RE = /^[a-z0-9][a-z0-9+_-]{0,23}$/;
export const MAX_TAGS = 8;

/** The table entry of a status; an unknown one reads as `new`. */
export const statusOf = (status) => STATUSES[ORDER[status] ?? 0];

/** The table entry of a materials stage; an unknown one reads as `not_written`. */
export const materialOf = (stage) => MATERIALS.find((m) => m.stage === stage) ?? MATERIALS[0];

/** A tag as it is stored (trimmed, lowercase), or '' when it is invalid or an automatic tag. */
export function cleanTag(text) {
  const tag = String(text ?? '')
    .trim()
    .toLowerCase();
  return TAG_RE.test(tag) && !AUTO_TAGS.includes(tag) ? tag : '';
}
