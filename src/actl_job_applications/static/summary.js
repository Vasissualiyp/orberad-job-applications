// The line above the list: counts per stage and materials, what is due soon, the batch buttons the
// source declares, and hiding the applications whose posting closed before they were sent.
import { errText } from './api.js';
import { button, h } from './dom.js';
import { MATERIALS, STATUSES } from './logic/stages.js';
import { stageWord } from './logic/words.js';
import { batchSheet } from './steps.js';

export function summaryLine(page) {
  const d = page.data;
  const counts = STATUSES.map((s) => [s.status, d.counts[s.status]]).filter(([, n]) => n);
  const soon = d.apps.filter((r) => r.open && r.auto.includes('due-7d')).length;
  return h(
    'div',
    { class: 'ja-summary', 'data-testid': 'ja-summary' },
    counts.map(([status, n]) => h('span', { text: `${stageWord(status)} ${n}` })),
    h('span', { class: 'ja-sep', text: 'Materials:' }),
    MATERIALS.map((m) =>
      h('span', { title: m.label, text: `${m.glyph} ${m.label} ${d.materials[m.stage] || 0}` }),
    ),
    soon > 0 && h('span', { class: 'ja-soon', text: `due in 7 days: ${soon}` }),
    d.dropped > 0 && h('span', { class: 'ja-soon', text: `${d.dropped} unreadable, not shown` }),
    batches(page),
    cleanBar(page),
  );
}

function batches(page) {
  if (!page.can('batches') || !page.data.batches.length) return null;
  return h(
    'div',
    { class: 'ja-batches' },
    page.data.batches.map((batch) => {
      // an N in the source's label is the number in the box
      const label = (number) => batch.label.replace(/\bN\b/, number || 'N');
      const first = page.batchN[batch.kind] ?? String(Math.min(3, batch.max));
      let go = null;
      const n = h('input', {
        type: 'text',
        inputmode: 'numeric',
        autocomplete: 'off',
        maxlength: '2',
        class: 'ja-batchn',
        value: first,
        'aria-label': `How many: ${batch.label}`,
        'data-testid': `ja-batch-n-${batch.kind}`,
        oninput: (e) => {
          e.target.value = e.target.value.replace(/\D/g, '');
          page.batchN[batch.kind] = e.target.value;
          go.textContent = label(e.target.value);
        },
      });
      go = button(label(first), () => batchSheet(page, batch, Number(n.value)), {
        'data-testid': `ja-batch-${batch.kind}`,
      });
      return h('span', { class: 'ja-batch' }, go, n);
    }),
  );
}

function cleanBar(page) {
  const ids = page.data.apps.filter((r) => r.status === 'cancelled').map((r) => r.id);
  const gone = page.data.hidden;
  if (!ids.length && !gone) return null;
  return h(
    'div',
    { class: 'ja-batches' },
    ids.length > 0 &&
      button(`Hide ${ids.length} cancelled`, () => hideCancelled(page, ids), {
        title: 'Their posting closed before you applied. The source keeps them.',
        'data-testid': 'ja-hide-cancelled',
      }),
    gone > 0 &&
      button(`Show ${gone} hidden`, () => restoreHidden(page), {
        'data-testid': 'ja-restore-hidden',
      }),
  );
}

async function hideCancelled(page, ids) {
  const names = ids.map((id) => page.row(id)?.company).filter(Boolean);
  const more = names.length > 6 ? ` and ${names.length - 6} more` : '';
  const ok = await page.ctx.sdk.ui.confirm({
    title: `Hide ${ids.length} cancelled?`,
    body:
      `Their posting closed before you applied: ${names.slice(0, 6).join(', ')}${more}. ` +
      'They leave this page and its charts. The source is not told, and you can show them again.',
    confirmLabel: 'Hide',
  });
  if (!ok) return;
  try {
    const d = await page.ctx.client.hide(ids);
    page.adopt(d);
    page.ctx.toast(`Hidden: ${d.changed}`, {
      action: { label: 'Undo', run: () => restoreHidden(page) },
    });
  } catch (error) {
    page.ctx.error(`Not hidden: ${errText(error)}`);
  }
}

async function restoreHidden(page) {
  try {
    const d = await page.ctx.client.restore();
    page.adopt(d);
    page.ctx.toast(`Shown again: ${d.changed}`);
  } catch (error) {
    page.ctx.error(`Not shown: ${errText(error)}`);
  }
}
