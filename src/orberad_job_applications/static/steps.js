// Asking the source for a step: the one press with Undo, the confirm sheet that shows what would
// happen first, and the batches.
import { errText } from './api.js';
import { button, debounce, h } from './dom.js';
import { nextLabel } from './logic/timeline.js';
import { STATUSES } from './logic/stages.js';
import { stageWord } from './logic/words.js';

export const UNDO_MS = 8000;

/** Whether the row's next action can go without a question: nothing to write, nothing to choose. */
export function canPlay(page, row) {
  if (!page.can('steps') || page.asked.has(row.id)) return false;
  const action = page.data.actions.find((a) => a.id === row.progress?.next);
  return Boolean(action) && action.note === 'none' && !action.options.length;
}

/** The ▶ press: no confirmation. The row leaves the table at once, and the step is sent when the
 * Undo toast runs out. */
export function playNext(page, row) {
  if (page.asked.has(row.id)) return;
  const action = row.progress.next;
  const label = nextLabel(row, page.data.actions);
  page.asked.add(row.id);
  page.draw();
  const send = async () => {
    try {
      await page.ctx.client.step(row.id, { action });
      page.ctx.toast(`${row.company}: asked for “${label}”`);
    } catch (error) {
      page.ctx.error(`${row.company}: not started. ${errText(error)}`);
    }
    await page.load();
    page.asked.delete(row.id);
    page.draw();
  };
  const timer = setTimeout(send, UNDO_MS);
  page.ctx.toast(`${row.company}: ${label} in ${UNDO_MS / 1000} s`, {
    timeout: UNDO_MS,
    action: {
      label: 'Undo',
      run: () => {
        clearTimeout(timer);
        page.asked.delete(row.id);
        page.draw();
      },
    },
  });
}

const field = (label, control) =>
  h('label', { class: 'ja-field' }, h('span', { text: label }), control);

/** A sheet that shows the source's preview of what is in `read()` and sends it when confirmed. */
function confirmSheet(page, { title, intro, controls, read, preview, send, danger, done, back }) {
  const out = h('pre', { class: 'ja-pre', 'data-testid': 'ja-confirm-preview' });
  const go = button('Confirm', () => confirm(), {
    class: danger ? 'danger' : 'primary',
    disabled: true,
    'data-testid': 'ja-confirm-go',
  });
  let seq = 0;
  async function ask() {
    const mine = ++seq;
    go.disabled = true;
    out.textContent = 'Asking what would happen…';
    try {
      const answer = await preview(read());
      if (mine !== seq) return;
      out.textContent = answer.preview || 'The source says nothing about it.';
      go.disabled = false;
    } catch (error) {
      if (mine === seq) out.textContent = errText(error);
    }
  }
  async function confirm() {
    go.disabled = true;
    try {
      const answer = await send(read());
      sheet.close();
      page.ctx.toast(done);
      for (const warning of answer.warnings || []) page.ctx.toast(warning, { tone: 'warn' });
      await page.load();
      back?.();
    } catch (error) {
      page.ctx.error(`Not done: ${errText(error)}`);
      if (error.status === 409) await page.load();
      if (sheet.el.isConnected) ask();
    }
  }
  const later = debounce(ask, 500);
  const stale = () => {
    seq++; // a preview of the old choice is not left under the new one
    go.disabled = true;
    out.textContent = 'Asking what would happen…';
    later();
  };
  for (const control of controls.filter(Boolean)) control.input.addEventListener('input', stale);
  const sheet = page.ctx.sdk.ui.sheet(
    title,
    h(
      'div',
      { class: 'ja-sheet' },
      intro && h('p', { class: 'ja-muted', text: intro }),
      controls.filter(Boolean).map((c) => field(c.label, c.input)),
      out,
      h(
        'div',
        { class: 'ja-actions' },
        button('Cancel', () => {
          sheet.close();
          back?.();
        }),
        go,
      ),
    ),
    { onClose: () => later.cancel() },
  );
  ask();
}

const optionSelect = (options) =>
  options.length > 0 && {
    label: 'How',
    input: h(
      'select',
      { 'data-testid': 'ja-option' },
      h('option', { value: '', text: 'Source’s choice' }),
      options.map((o) => h('option', { value: o.id, text: o.label })),
    ),
  };

/** Confirm a step of one application: its note, its option, and for a change of stage the stage.
 * `back` opens what the person came from. */
export function stepSheet(page, row, id = row.progress?.next, to = undefined, back = undefined) {
  const action = page.data.actions.find((a) => a.id === id);
  if (!action) return;
  const note = action.note !== 'none' && {
    label: action.note === 'required' ? 'Note' : 'Note (optional)',
    input: h('textarea', { rows: '3', maxlength: action.note_max, 'data-testid': 'ja-note' }),
  };
  const option = optionSelect(action.options);
  const stage = action.id === 'status' && {
    label: 'New stage',
    input: h(
      'select',
      { 'data-testid': 'ja-to' },
      STATUSES.filter((s) => s.status !== row.status).map((s) =>
        h('option', { value: s.status, selected: s.status === to, text: stageWord(s.status) }),
      ),
    ),
  };
  const read = () => ({
    action: action.id,
    ...(stage ? { to: stage.input.value } : {}),
    ...(note && note.input.value.trim() ? { note: note.input.value } : {}),
    ...(option && option.input.value ? { option: option.input.value } : {}),
  });
  confirmSheet(page, {
    title: `${action.label}: ${row.company}?`,
    intro: row.title,
    controls: [stage, option, note],
    read,
    preview: (body) => page.ctx.client.stepPreview(row.id, body),
    send: (body) => page.ctx.client.step(row.id, body),
    danger: action.danger,
    done: `${row.company}: asked for “${action.label}”`,
    back,
  });
}

export function batchSheet(page, batch, n) {
  if (!Number.isInteger(n) || n < 1 || n > batch.max) {
    page.ctx.toast(`Choose 1 to ${batch.max}`, { tone: 'warn' });
    return;
  }
  const option = optionSelect(batch.options);
  const read = () => ({
    kind: batch.kind,
    n,
    ...(option && option.input.value ? { option: option.input.value } : {}),
  });
  confirmSheet(page, {
    title: `${batch.label.replace(/\bN\b/, n)}?`,
    intro: 'The source picks the applications.',
    controls: [option],
    read,
    preview: (body) => page.ctx.client.batchPreview(body),
    send: (body) => page.ctx.client.batch(body),
    done: 'Started',
  });
}
