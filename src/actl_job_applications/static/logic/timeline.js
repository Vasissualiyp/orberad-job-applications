/**
 * What the detail sheet and the drag strip offer for one application: the merged timeline, what can
 * be done with a file, the next step and the drop zones. Pure.
 */

import { parseWhen } from './format.js';
import { APPLIED } from './stages.js';

/** Stage history and source events merged, newest first; unreadable times go last. */
export function timeline(detail) {
  const entries = [
    ...(detail.history ?? []).map((h) => ({
      at: h.at,
      kind: 'status',
      status: h.status,
      text: h.note ?? '',
    })),
    ...(detail.events ?? []).map((e) => ({
      at: e.at,
      kind: 'event',
      text: e.detail ? `${e.event}: ${e.detail}` : e.event,
    })),
  ];
  const time = (entry) => {
    const at = parseWhen(entry.at);
    return Number.isNaN(at) ? -Number.MAX_VALUE : at;
  };
  // reversed first: of two entries with one time, the one listed later is the newer
  return entries.reverse().sort((a, b) => time(b) - time(a));
}

const TEXT_NAME = /\.(md|txt|csv|json|tex|yaml|yml)$/i;

export function fileActions(file) {
  const name = String(file.name ?? '');
  const mime = String(file.mime ?? '').toLowerCase();
  let preview = null;
  if (mime === 'application/pdf' || /\.pdf$/i.test(name)) preview = 'pdf';
  else if (mime.startsWith('text/') || TEXT_NAME.test(name)) preview = 'text';
  return { preview, download: true };
}

/** The action id the one-click button sends, or null. A finished row has none. */
const nextOf = (row) => (row.progress ? row.progress.next : row.next) ?? null;

/** The label of the next step, '' when the next move is the person's. */
export function nextLabel(row, actions) {
  const id = nextOf(row);
  return actions.find((a) => a.id === id)?.label ?? '';
}

/** Open and not yet sent: it can still be marked applied or withdrawn. */
export const canMove = (row) =>
  Boolean(row.open) &&
  !row.queue &&
  !row.closed &&
  row.status !== 'cancelled' &&
  row.order < APPLIED;

/** The drop zones of the drag strip; `next` stands for the row's own next action. */
export function zonesFor(row, actions) {
  const next = nextLabel(row, actions);
  const zone = (id, fallback) => {
    const action = actions.find((a) => a.id === id);
    const enabled = Boolean(action) && (row.allowed ?? []).includes(id);
    return { id, label: action?.label ?? fallback, enabled };
  };
  return [
    { id: 'next', label: next || 'Next step', enabled: Boolean(next) },
    zone('submitted', 'Mark applied'),
    zone('withdraw', 'Withdraw'),
    { id: 'tags', label: 'Edit tags', enabled: true },
  ];
}
