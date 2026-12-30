// The detail of one application: where it stands, what can be asked of the source, tags and stars,
// the materials, the answers, the timeline and why it is on the list.
import { errText, fileUrl, packetUrl } from './api.js';
import { button, clear, h, openLink } from './dom.js';
import { fmtSize, parseWhen, starText } from './logic/format.js';
import { statusOf } from './logic/stages.js';
import { fileActions, nextLabel, timeline } from './logic/timeline.js';
import { plainLabel, stageWord } from './logic/words.js';
import {
  adviceChip,
  closedChip,
  dueChip,
  extCtx,
  matChip,
  progressBar,
  stageChip,
} from './list.js';
import { notesEditor } from './notes-editor.js';
import { download, messageSheet, startSheet, textSheet } from './sheets.js';
import { stepSheet } from './steps.js';

const title3 = (text) => h('h3', { text });

function when(at) {
  const ms = parseWhen(at);
  if (Number.isNaN(ms)) return String(at ?? '');
  const time = String(at).length > 10 ? { timeStyle: 'short', hourCycle: 'h23' } : {};
  const style = { dateStyle: 'medium', ...time };
  return new Intl.DateTimeFormat(undefined, style).format(ms);
}

class Detail {
  constructor(page, id) {
    this.page = page;
    this.id = id;
    this.app = null; // the answer of the source about this one
    this.failed = '';
    this.mounted = [];
    this.parts = Object.fromEntries(
      ['head', 'steps', 'actions', 'ext', 'notes', 'materials', 'answers', 'timeline', 'why'].map(
        (name) => [name, h('div', { class: `ja-part ja-${name}` })],
      ),
    );
    this.el = h('div', { class: 'ja-sheet ja-detail', 'data-testid': 'ja-detail' });
    this.el.append(...Object.values(this.parts));
    this.notes = null;
  }

  /** The row of the list is newer than a detail answer that arrived late. */
  view() {
    const row = this.page.row(this.id);
    if (!this.app) return row;
    if (!row) return this.app;
    return { ...this.app, ...row, has_workdir: this.app.has_workdir || row.has_workdir };
  }

  async fetch() {
    try {
      const answer = await this.page.ctx.client.app(this.id);
      this.app = answer.app;
      this.failed = '';
    } catch (error) {
      this.failed =
        error.status === 404 ? 'No such application.' : `Cannot load it: ${errText(error)}`;
    }
    if (this.el.isConnected) this.update();
  }

  update() {
    const app = this.view();
    const p = this.parts;
    if (!app) {
      clear(p.head, h('p', { class: 'ja-empty', text: this.failed || 'Loading…' }));
      if (this.failed) clear(p.steps, this.retry());
      return;
    }
    this.head(app);
    this.steps(app);
    this.actions(app);
    this.materials(app);
    this.rest(app);
    if (!this.notes && this.page.row(this.id)) {
      this.notes = notesEditor(this.page, this.id);
      clear(p.notes, title3('Tags and stars'), this.notes.el);
    }
    this.notes?.update();
    this.extensions(app);
  }

  retry() {
    return button('Try again', () => {
      this.failed = '';
      this.update();
      this.fetch();
    });
  }

  head(app) {
    const scores = this.page.data.scores
      .filter((s) => app.scores[s.key] != null)
      .map((s) => `${s.label} ${app.scores[s.key]}`);
    const facts = [
      ...scores,
      app.priority != null && `priority ${app.priority}`,
      app.rank && `rank #${app.rank}`,
      app.kind,
      app.locations.join(', '),
    ].filter(Boolean);
    clear(
      this.parts.head,
      h('h3', { class: 'ja-name', text: app.company }),
      h('p', { class: 'ja-subtitle', text: app.title }),
      h(
        'div',
        { class: 'ja-l1' },
        stageChip(app),
        matChip(app),
        closedChip(app),
        adviceChip(app),
        app.star > 0 && h('span', { class: 'ja-star', text: starText(app.star) }),
      ),
      app.advice &&
        app.open &&
        h('p', {
          class: 'ja-banner',
          text: `${app.advice.by || 'The source'} says: ${app.advice.text}`,
        }),
      h('p', { class: 'ja-muted', text: facts.join(' · ') }),
      h(
        'div',
        { class: 'ja-l1' },
        h('span', { class: 'ja-muted', text: 'Progress' }),
        progressBar(app),
        h('span', { class: 'ja-muted', text: app.progress?.label || '' }),
      ),
      h(
        'div',
        { class: 'ja-l1' },
        h('span', { class: 'ja-muted', text: 'Deadline' }),
        dueChip(app),
      ),
      app.warning && h('p', { class: 'ja-banner', text: app.warning }),
    );
  }

  steps(app) {
    const listed = this.page.row(this.id);
    const actions = this.page.can('steps') && listed ? this.page.data.actions : [];
    const next = app.progress?.next;
    const offered = actions.filter((a) => app.allowed.includes(a.id));
    offered.sort((a, b) => (b.id === next) - (a.id === next));
    const back = () => this.page.openDetail(this.id);
    clear(
      this.parts.steps,
      offered.length > 0 &&
        h(
          'div',
          { class: 'ja-actions' },
          offered.map((a) =>
            button(
              a.id === next ? `▶ ${nextLabel(app, actions)}` : a.label,
              () => stepSheet(this.page, app, a.id, undefined, back),
              {
                // a danger stays quiet here; its confirmation is the loud one
                class: a.id === next ? 'primary' : a.danger ? 'ja-danger' : '',
                'data-testid': `ja-action-${a.id}`,
              },
            ),
          ),
        ),
    );
  }

  actions(app) {
    const { page } = this;
    const ctx = page.ctx;
    const ask = page.can('ask') && page.data.source?.id === 'assistant';
    clear(
      this.parts.actions,
      h(
        'div',
        { class: 'ja-actions' },
        openLink(app.url, 'Open posting', { 'data-testid': 'ja-posting' }),
        (this.app?.copy ?? []).map((c) =>
          button(c.label, () => ctx.copy(c.text), { 'data-testid': 'ja-copy' }),
        ),
        button('Copy id', () => ctx.copy(app.id), { 'data-testid': 'ja-copy' }),
        button('Copy @app token', () => ctx.copy(`@app:${app.id}`), {
          'data-testid': 'ja-copy-token',
        }),
        ask &&
          button('Message your assistant…', () => messageSheet(page, app), {
            'data-testid': 'ja-ask',
          }),
        button(
          app.agent ? 'Start another agent…' : 'Start an agent on this…',
          () => startSheet(page, app),
          { class: 'primary', 'data-testid': 'ja-start' },
        ),
      ),
    );
  }

  materials(app) {
    const files = app.files || [];
    const has = this.page.can('files');
    const save = (url, name) => download(this.page, url, name);
    clear(
      this.parts.materials,
      title3('Materials'),
      has &&
        files.length > 1 &&
        button('Download all (.zip)', () => save(packetUrl(app.id), 'application.zip'), {
          'data-testid': 'ja-packet',
        }),
      files.length === 0 && h('p', { class: 'ja-muted', text: 'No materials yet.' }),
      h(
        'ul',
        { class: 'ja-files' },
        files.map((file) => this.fileLine(app, file, has, save)),
      ),
    );
  }

  fileLine(app, file, has, save) {
    const { preview } = fileActions(file);
    const show =
      preview === 'pdf'
        ? h('a', {
            class: 'btn',
            href: fileUrl(app.id, file.key, true),
            target: '_blank',
            rel: 'noopener',
            text: 'Preview',
            'data-testid': 'ja-preview',
          })
        : preview === 'text' &&
          button('Preview', () => textSheet(this.page, app.id, file), {
            'data-testid': 'ja-preview',
          });
    return h(
      'li',
      { class: 'ja-file', 'data-key': file.key },
      h(
        'div',
        {},
        h('b', { text: file.name }),
        h('small', { text: `${fmtSize(file.size)} · ${file.group}` }),
      ),
      has && show,
      has &&
        button('Download', () => save(fileUrl(app.id, file.key), file.name), {
          'data-testid': 'ja-download',
        }),
    );
  }

  /** What only the source's answer about this one knows. */
  rest(app) {
    const p = this.parts;
    if (!this.app) {
      clear(
        p.answers,
        h('p', { class: 'ja-muted', text: this.failed || 'Loading the details…' }),
        this.failed && this.retry(),
      );
      clear(p.timeline);
      clear(p.why);
      return;
    }
    const { answers = [], must_haves: musts = [] } = this.app;
    const open = [...p.answers.querySelectorAll('details')].map((d) => d.open);
    clear(
      p.answers,
      answers.length > 0 && title3('Answers'),
      answers.map((x, i) =>
        h(
          'details',
          { class: 'ja-answer', 'data-testid': 'ja-answer', open: open[i] ?? i === 0 },
          h('summary', { text: x.q || `Question ${i + 1}` }),
          h('pre', { class: 'ja-pre', text: x.a }),
          button('Copy', () => this.page.ctx.copy(x.a), { 'data-testid': 'ja-copy' }),
        ),
      ),
    );
    const entries = timeline({ history: app.history, events: this.app.events });
    clear(
      p.timeline,
      entries.length > 0 && title3('Timeline'),
      h(
        'ol',
        { class: 'ja-tl', 'data-testid': 'ja-timeline' },
        entries.map((t) =>
          h(
            'li',
            {},
            h('span', { class: 'ja-muted', text: when(t.at) }),
            h('span', {
              class: t.status ? `ja-tone-${statusOf(t.status).tone} ja-chip` : 'ja-muted',
              text: t.status ? stageWord(t.status) : '',
            }),
            h('span', { text: t.text }),
          ),
        ),
      ),
    );
    clear(
      p.why,
      (app.why || musts.length > 0) && title3('Why and must-haves'),
      app.why && h('p', { text: app.why }),
      musts.length > 0 &&
        h(
          'ul',
          {},
          musts.map((m) => h('li', { text: m })),
        ),
    );
  }

  /** Buttons and sections of other plugins, added once, when the details are there. */
  extensions(app) {
    if (!this.app) return;
    const ctx = extCtx(this.page);
    for (const view of this.mounted) view.update?.(app);
    if (this.extended) return;
    this.extended = true;
    const { sdk } = this.page.ctx;
    const sorted = (name) =>
      [...sdk.points.items(name)].sort((a, b) => (a.order ?? 100) - (b.order ?? 100));
    const buttons = h('div', { class: 'ja-actions' });
    for (const item of sorted('job-applications.detail_actions'))
      tryItem(item, () => {
        if (!item.applies(app, ctx)) return;
        buttons.append(
          button(item.label, () => item.run(this.view(), ctx), {
            class: item.primary ? 'primary' : '',
            'data-testid': `ja-ext-${item.id}`,
          }),
        );
      });
    const sections = [];
    for (const item of sorted('job-applications.detail_sections'))
      tryItem(item, () => {
        if (!item.applies(app, ctx)) return;
        const body = h('div');
        const view = item.mount(body, app, ctx);
        if (view) this.mounted.push(view);
        sections.push(h('section', {}, title3(item.title), body));
      });
    clear(this.parts.ext, buttons.childElementCount > 0 && buttons, sections);
  }

  destroy() {
    for (const view of this.mounted)
      try {
        view.destroy?.();
      } catch (error) {
        console.warn('a detail section failed to close', error);
      }
    this.mounted = [];
  }
}

function tryItem(item, run) {
  try {
    run();
  } catch (error) {
    console.warn(`detail item ${item.id} failed`, error);
  }
}

export function openDetail(page, id) {
  const detail = new Detail(page, id);
  const row = page.row(id);
  const sheet = page.ctx.sdk.ui.sheet(row ? plainLabel(row) : 'Application', detail.el, {
    wide: true,
    onClose: () => {
      detail.destroy();
      if (page.detail !== handle) return;
      page.detail = null;
      page.f = { ...page.f, id: '' };
      page.write();
    },
  });
  const handle = { id, update: () => detail.update(), close: () => sheet.close() };
  page.detail = handle;
  page.f = { ...page.f, id };
  page.write();
  detail.update();
  detail.fetch();
}
