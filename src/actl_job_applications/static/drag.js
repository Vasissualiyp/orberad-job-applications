// What a carried application can be dropped on: a strip of zones at the foot of the page (the next
// step, mark applied, withdraw, edit tags) and the stage chips of the filter bar. A finger does not
// drag here; every one of these is a button in the detail of the application.
import { h } from './dom.js';
import { stageWord, plainLabel } from './logic/words.js';
import { canMove, zonesFor } from './logic/timeline.js';

export const KIND = 'app';

export function registerDrags(ctx) {
  const { sdk } = ctx;
  sdk.points.contribute('core.drag_kinds', {
    id: KIND,
    token: '@app:',
    preview: (payload) => payload.label ?? payload.id,
  });
  sdk.points.contribute('core.drop_targets', {
    id: 'job-applications.zone',
    accepts: (kind) => kind === KIND,
    zone: '[data-ja-zone]:not(.ja-off)',
    drop: (payload, at) => ctx.page?.dropOn(payload.id, at.el.getAttribute('data-ja-zone')),
  });
  sdk.points.contribute('core.drop_targets', {
    id: 'job-applications.stage',
    accepts: (kind) => kind === KIND,
    zone: '[data-ja-drop]',
    drop: (payload, at) => ctx.page?.dropOnStage(payload.id, at.el.getAttribute('data-ja-drop')),
  });
}

/** The action a drop on the chip of `status` asks for: null when the source offers none. */
export function stageDrop(row, status) {
  if (status === row.status) return null;
  if (status === 'cancelled') return canMove(row) && allows(row, 'withdraw') ? 'withdraw' : null;
  return allows(row, 'status') ? 'status' : null;
}

const allows = (row, action) => (row.allowed ?? []).includes(action);

/** Put the zones for this row into the strip and mark the stage chips that take it. */
export function offer(page, row) {
  const zones = zonesFor(row, page.data.actions).map((zone) =>
    h('div', {
      class:
        zone.enabled && (zone.id === 'tags' || page.can('steps')) ? 'ja-zone' : 'ja-zone ja-off',
      'data-ja-zone': zone.id,
      text: zone.label,
    }),
  );
  page.strip.replaceChildren(...zones);
  for (const chip of document.querySelectorAll('[data-ja-status]')) {
    const status = chip.getAttribute('data-ja-status');
    if (page.can('steps') && stageDrop(row, status)) chip.setAttribute('data-ja-drop', status);
    else chip.removeAttribute('data-ja-drop');
  }
}

/** Make a row or card a source of the drag; a click still opens it. */
export function source(page, el, row) {
  el.addEventListener('pointerdown', (event) => {
    if (event.pointerType === 'touch' || event.button > 0) return;
    if (event.target.closest('button, a, input, select')) return;
    offer(page, row);
    const label = plainLabel(row);
    const ghost = () =>
      h('div', { class: 'ja-ghost', text: `${stageWord(row.status)}: ${row.company}` });
    page.ctx.sdk.dnd.start(KIND, { id: row.id, label }, event, { ghost });
  });
}
