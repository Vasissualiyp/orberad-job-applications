// Tags and stars, saved at once with the revision they were made against. They are the person's
// own notes: the source never sees them.
import { errText } from './api.js';
import { clear, h } from './dom.js';
import { cleanTag, MAX_TAGS } from './logic/stages.js';

async function save(page, id, patch) {
  const post = (rev) => page.ctx.client.notes(id, { ...patch, expect_rev: rev });
  try {
    page.adopt(await post(page.data.notes_rev));
  } catch (error) {
    if (error.status !== 409) {
      page.ctx.error(`Not saved: ${errText(error)}`);
      return;
    }
    try {
      const fresh = await page.ctx.client.list();
      page.adopt(await post(fresh.notes_rev));
      page.ctx.toast('Changed elsewhere, reapplied');
    } catch (again) {
      page.ctx.error(`Not saved: ${errText(again)}`);
    }
  }
}

export function notesEditor(page, id) {
  const row = () => page.row(id);
  const chips = h('div', { class: 'ja-tagrow' });
  const known = h('datalist', { id: 'ja-known-tags' });
  const stars = h('div', { class: 'ja-stars', role: 'group', 'aria-label': 'Star' });
  const input = h('input', {
    type: 'text',
    class: 'ja-tagin',
    list: 'ja-known-tags',
    autocapitalize: 'off',
    'aria-label': 'Add a tag',
    'data-testid': 'ja-tag-input',
    onkeydown: (e) => {
      if (e.key === 'Enter' || e.key === ',') {
        e.preventDefault();
        add();
      } else if (e.key === 'Backspace' && !input.value && row()?.tags.length) {
        save(page, id, { tags: row().tags.slice(0, -1) });
      }
    },
    onblur: () => input.value.trim() && add(),
  });
  function add() {
    const tag = cleanTag(input.value);
    input.value = '';
    const tags = row()?.tags ?? [];
    if (!tag) page.ctx.toast('Tags are a to z, 0 to 9, + _ - (up to 24)', { tone: 'warn' });
    else if (!tags.includes(tag) && tags.length < MAX_TAGS)
      save(page, id, { tags: [...tags, tag] });
  }
  function update() {
    const current = row();
    if (!current) return;
    const full = current.tags.length >= MAX_TAGS;
    input.disabled = full;
    input.placeholder = full ? `at most ${MAX_TAGS} tags` : 'add a tag';
    clear(
      chips,
      current.tags.map((t) =>
        h(
          'span',
          { class: 'ja-tag' },
          t,
          h('button', {
            type: 'button',
            class: 'ja-tagx',
            'aria-label': `Remove tag ${t}`,
            text: '×',
            onclick: () => save(page, id, { tags: current.tags.filter((x) => x !== t) }),
          }),
        ),
      ),
    );
    clear(
      known,
      page.data.tags.filter((t) => !current.tags.includes(t)).map((t) => h('option', { value: t })),
    );
    const had = document.activeElement?.getAttribute('data-testid');
    clear(
      stars,
      [1, 2, 3].map((n) =>
        h('button', {
          type: 'button',
          class: current.star >= n ? 'btn ja-starb ja-on' : 'btn ja-starb',
          'data-testid': `ja-star-${n}`,
          'aria-pressed': String(current.star >= n),
          'aria-label': `${n} star${n > 1 ? 's' : ''}`,
          text: current.star >= n ? '★' : '☆',
          onclick: () => save(page, id, { star: current.star === n ? 0 : n }),
        }),
      ),
    );
    if (had?.startsWith('ja-star-')) stars.querySelector(`[data-testid="${had}"]`)?.focus();
  }
  const el = h('div', { class: 'ja-notesbox' }, chips, input, known, stars);
  return { el, update };
}
