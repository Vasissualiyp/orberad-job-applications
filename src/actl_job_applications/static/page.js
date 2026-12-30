// The Applications page: the owner's job applications from their source, one table (cards on a
// phone), a detail sheet, charts. Nothing here changes an application by itself: every step is the
// person's press, and the source is the one that does it.
import { errText } from './api.js';
import { button, clear, h, keepFocus, PHONE } from './dom.js';
import { openDetail } from './detail.js';
import { stageDrop } from './drag.js';
import { createFilterBar } from './filterbar.js';
import { asOfText } from './logic/format.js';
import { activeFilterCount, filterFromParams, matches, paramsFromFilter } from './logic/filters.js';
import { sortRows } from './logic/sort.js';
import { fold, rowsView } from './list.js';
import { canPlay, playNext, stepSheet } from './steps.js';
import { summaryLine } from './summary.js';

const POLL_MS = 60000;

function loadText(error) {
  if (error?.code === 'viewer') return 'Applications are the owner’s.';
  if (error?.status === 404) return 'Applications are switched off.';
  if (error?.status === 429) return 'Too many refreshes, wait a moment.';
  return `Cannot load the applications: ${errText(error)}`;
}

/** What a redraw depends on: a poll that changes none of it leaves the page alone. */
const seen = (d) => JSON.stringify([d.rev, d.stale, d.error, d.source?.id, d.features]);

class Page {
  constructor(ctx, params) {
    this.ctx = ctx;
    this.f = filterFromParams(params);
    this.data = null;
    this.failed = '';
    this.unit = 'week';
    this.asked = new Set(); // ids whose next step was just asked for: out of the table at once
    this.queueOpen = false;
    this.cur = 0;
    this.seq = 0;
    this.batchN = {};
    this.detail = null;
    this.dirty = false; // the address was written on a history entry that a sheet will pop
    this.build();
  }

  build() {
    this.asof = h('span', { class: 'ja-asof', 'data-testid': 'ja-asof' });
    this.tabs = ['', 'charts'].map((tab) =>
      button(tab ? 'Charts' : 'List', () => this.setFilter({ tab }), {
        class: 'ja-tab',
        'data-testid': `ja-tab-${tab || 'list'}`,
      }),
    );
    this.again = button('Refresh', () => this.load({ fresh: true }), {
      title: 'Ask the source now',
      'data-testid': 'ja-refresh',
    });
    this.seg = h('div', { class: 'ja-seg', role: 'group', 'aria-label': 'View' }, this.tabs);
    this.head = h(
      'header',
      { class: 'ja-head' },
      h('h1', { text: 'Applications' }),
      this.asof,
      h('span', { class: 'ja-spacer' }),
      this.seg,
      this.again,
    );
    this.banner = h('div');
    this.summary = h('div');
    this.bar = createFilterBar(this);
    this.body = h('div', { class: 'ja-body' });
    this.strip = h('div', { class: 'ja-zones', 'data-testid': 'ja-zones' });
    this.el = h(
      'section',
      { class: 'ja-page', 'data-testid': 'ja-page' },
      this.head,
      this.banner,
      this.summary,
      this.bar.el,
      this.body,
      this.strip,
    );
    this.paintTabs();
  }

  /** List, Charts and Refresh only where there is a list to show. */
  showControls(on) {
    this.seg.hidden = !on;
    this.again.hidden = !on;
  }

  start() {
    clear(this.body, h('p', { class: 'ja-muted', text: 'Loading…' }));
    this.bar.el.hidden = true;
    this.showControls(false);
    this.timer = setInterval(() => this.poll(), POLL_MS);
    this.onVisible = () => this.poll();
    document.addEventListener('visibilitychange', this.onVisible);
    this.media = matchMedia(PHONE);
    this.relayout = () => this.draw();
    this.media.addEventListener('change', this.relayout);
    this.load().then(() => this.openFromAddress());
  }

  destroy() {
    this.seq++;
    const open = this.detail;
    this.detail = null; // so that closing it does not write this page's address over the next
    open?.close();
    clearInterval(this.timer);
    document.removeEventListener('visibilitychange', this.onVisible);
    this.media.removeEventListener('change', this.relayout);
    this.bar.destroy();
    this.el.remove();
  }

  poll() {
    if (document.visibilityState === 'visible' && this.el.isConnected) this.load({ quiet: true });
  }

  /** Ask for the list. `quiet`: a poll, which keeps what is shown when it fails. */
  async load({ quiet = false, fresh = false } = {}) {
    const mine = ++this.seq;
    this.again.disabled = fresh;
    try {
      const d = fresh ? await this.ctx.client.refresh() : await this.ctx.client.list();
      if (mine !== this.seq) return;
      const changed = !this.data || seen(d) !== seen(this.data) || this.failed;
      this.data = d;
      this.failed = '';
      if (changed || !quiet) this.draw();
      if (changed) this.detail?.update();
    } catch (error) {
      if (mine !== this.seq || (quiet && this.data)) return;
      if (this.data) this.ctx.error(loadText(error));
      else {
        this.failed = loadText(error);
        this.draw();
      }
    } finally {
      if (fresh) this.again.disabled = false;
    }
  }

  /** A change of notes or of what is hidden answers with the new list. */
  adopt(d) {
    this.seq++;
    this.data = d;
    this.draw();
    this.detail?.update();
  }

  can(feature) {
    return Boolean(this.data?.features.includes(feature));
  }

  // ---- what is shown ----

  all() {
    return this.data ? [...this.data.apps, ...this.data.queue] : [];
  }

  row(id) {
    return this.all().find((r) => r.id === id) ?? null;
  }

  isPending(row) {
    return row.pending || this.asked.has(row.id);
  }

  rows() {
    const shown = this.all().filter(
      (r) => matches(r, this.f) && (this.f.scope === 'all' || !this.isPending(r)),
    );
    return sortRows(shown, this.f.sort);
  }

  pendingRows() {
    if (this.f.scope === 'all') return [];
    const found = this.all().filter((r) => this.isPending(r) && matches(r, this.f));
    return sortRows(found, this.f.sort);
  }

  setFilter(patch) {
    this.f = { ...this.f, ...patch };
    if ('tab' in patch) this.paintTabs();
    this.write();
    this.draw();
  }

  /** The filter in the address, so that a reload or a copied link shows the same. */
  write() {
    if (!this.el.isConnected) return;
    const query = paramsFromFilter(this.f).toString();
    history.replaceState(history.state, '', this.ctx.route + (query ? `?${query}` : ''));
    this.dirty = Boolean(history.state?.overlay);
  }

  /** The address changed: by the person, or because a sheet of a phone gave back its entry. */
  navigate(route) {
    if (this.dirty) {
      this.write();
      return;
    }
    const next = filterFromParams(new URLSearchParams(route.query));
    const same = paramsFromFilter(next).toString() === paramsFromFilter(this.f).toString();
    if (same) return;
    this.f = next;
    this.paintTabs();
    this.draw();
    this.openFromAddress();
  }

  openFromAddress() {
    if (this.data && this.f.id && this.detail?.id !== this.f.id) this.openDetail(this.f.id);
  }

  openDetail(id) {
    openDetail(this, id);
  }

  paintTabs() {
    this.tabs.forEach((tab, i) =>
      tab.setAttribute('aria-pressed', String(Boolean(this.f.tab) === Boolean(i))),
    );
  }

  draw() {
    if (this.failed) return this.drawFailed(this.failed);
    const d = this.data;
    if (!d) return;
    this.asof.textContent = d.as_of ? asOfText(d.as_of) : '';
    clear(this.banner, d.stale && this.staleBanner(d.stale));
    if (d.error) return this.drawFailed(d.error.text, d.error.code);
    this.showControls(true);
    this.bar.el.hidden = false;
    this.bar.update();
    const charts = this.f.tab === 'charts';
    keepFocus(this.summary, () => clear(this.summary, !charts && summaryLine(this)));
    if (charts) this.drawCharts();
    else this.drawList();
  }

  staleBanner(stale) {
    const at = asOfText(stale.since).replace(/^as of /, '');
    const text = at ? `Out of date since ${at}` : 'Out of date';
    return h('p', { class: 'ja-banner', role: 'status', 'data-testid': 'ja-stale', text });
  }

  drawFailed(text, code = '') {
    this.bar.el.hidden = true;
    this.showControls(false);
    if (code === 'not_configured') this.asof.textContent = '';
    clear(this.summary);
    const retry =
      code !== 'not_configured' && button('Try again', () => this.load({ fresh: Boolean(code) }));
    clear(
      this.body,
      h('p', { class: 'ja-empty', 'data-testid': 'ja-error', text }),
      retry && h('div', { class: 'ja-center' }, retry),
    );
  }

  drawList() {
    const rows = this.rows();
    const pending = this.pendingRows();
    const queue = !['queue', 'all'].includes(this.f.scope) ? this.data.queue : [];
    const none = activeFilterCount(this.f)
      ? 'No applications match.'
      : 'No applications in this scope.';
    keepFocus(this.body, () =>
      clear(
        this.body,
        rows.length ? rowsView(this, rows) : h('p', { class: 'ja-empty', text: none }),
        pending.length > 0 &&
          h(
            'section',
            { class: 'ja-more', 'data-testid': 'ja-pending' },
            h('h2', { text: `Asked for the next step (${pending.length})` }),
            rowsView(this, pending),
          ),
        queue.length > 0 && fold(this, queue),
      ),
    );
  }

  async drawCharts() {
    const box = h(
      'div',
      { class: 'ja-charts', 'data-testid': 'ja-charts' },
      h('p', { class: 'ja-muted', text: 'Loading…' }),
    );
    const scroll = this.el.scrollTop;
    clear(this.body, box);
    try {
      const charts = await import('./charts.js');
      if (box.isConnected) charts.draw(this, box);
      this.el.scrollTop = scroll;
    } catch {
      if (box.isConnected)
        clear(box, h('p', { class: 'ja-empty', text: 'Could not load the charts.' }));
    }
  }

  // ---- keys and drops ----

  run(key) {
    if (key === 'r') return this.load({ fresh: true });
    if (key === 'c') return this.setFilter({ tab: this.f.tab ? '' : 'charts' });
    if (key === '/') return this.bar.search();
    const items = [...this.body.querySelectorAll('.ja-item')];
    if (!items.length) return;
    const at = items.indexOf(document.activeElement);
    const next = at < 0 ? this.cur : at + (key === 'j' ? 1 : -1);
    this.cur = Math.max(0, Math.min(items.length - 1, next));
    items[this.cur].focus();
  }

  dropOn(id, zone) {
    const row = this.row(id);
    if (!row) return;
    if (zone === 'tags') return this.openDetail(id);
    if (zone === 'next') return canPlay(this, row) ? playNext(this, row) : stepSheet(this, row);
    stepSheet(this, row, zone);
  }

  dropOnStage(id, status) {
    const row = this.row(id);
    const action = row && stageDrop(row, status);
    if (action) stepSheet(this, row, action, action === 'status' ? status : undefined);
  }
}

/** The ViewFactory of the page. */
export const createPage =
  (ctx) =>
  (root, state = {}) => {
    const params = new URLSearchParams(state.route?.query ?? {});
    const page = new Page(ctx, params);
    root.append(page.el);
    ctx.page = page;
    page.start();
    return {
      update(next) {
        if (next?.route) page.navigate(next.route);
      },
      focus: () => page.el.focus({ preventScroll: true }),
      destroy() {
        page.destroy();
        if (ctx.page === page) ctx.page = null;
      },
    };
  };
