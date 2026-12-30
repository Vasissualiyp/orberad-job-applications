// The sheets besides the detail: start an agent (the prompt can be seen first), a message to the
// assistant, the text of a file; and saving a download.
import { errText } from './api.js';
import { button, clear, h } from './dom.js';

const field = (label, control) =>
  h('label', { class: 'ja-field' }, h('span', { text: label }), control);

const backButton = (page, id, close) =>
  button('Back to the application', () => {
    close();
    page.openDetail(id);
  });

/** The prompt under the form: `preview` asks for it, `forget` takes an old one away. */
function previewer(page, id, body, out) {
  let seq = 0;
  const forget = () => {
    seq++; // a preview of other choices is not left under these
    out.hidden = true;
    out.textContent = '';
  };
  const preview = async () => {
    forget();
    const mine = seq;
    out.hidden = false;
    out.textContent = 'Asking…';
    try {
      const d = await page.ctx.client.startPreview(id, body());
      if (mine !== seq) return;
      out.textContent =
        `${d.kind}${d.model ? ` ${d.model}` : ''} on ${d.host || 'this machine'}\n` +
        `${d.cwd}\n\n${d.prompt}`;
    } catch (error) {
      if (mine === seq) out.textContent = errText(error);
    }
  };
  return { forget, preview };
}

export function startSheet(page, app) {
  const kind = h(
    'select',
    { 'data-testid': 'ja-start-kind' },
    h('option', { value: '', text: 'Default agent' }),
  );
  const model = h('input', { type: 'text', autocomplete: 'off', 'data-testid': 'ja-start-model' });
  model.placeholder = 'default';
  const task = h('textarea', {
    rows: '3',
    maxlength: '2000',
    placeholder: 'Review the materials against the posting and list concrete improvements.',
    'data-testid': 'ja-start-task',
  });
  const out = h('pre', { class: 'ja-pre', 'data-testid': 'ja-start-prompt', hidden: true });
  const body = () => ({
    ...(kind.value ? { kind: kind.value } : {}),
    ...(model.value.trim() ? { model: model.value.trim() } : {}),
    ...(task.value.trim() ? { task: task.value.trim() } : {}),
  });
  const { forget, preview } = previewer(page, app.id, body, out);
  for (const control of [kind, model, task]) control.addEventListener('input', forget);
  const go = button(
    'Start',
    async () => {
      go.disabled = true;
      try {
        const d = await page.ctx.client.start(app.id, body());
        sheet.close();
        page.ctx.toast('Agent started');
        if (d.link_error) page.ctx.toast(d.link_error, { tone: 'warn' });
        page.load();
        page.ctx.sdk.nav.go(page.ctx.sdk.nav.agent(d.agent.ref));
      } catch (error) {
        page.ctx.error(`Not started: ${errText(error)}`);
        go.disabled = false;
      }
    },
    { class: 'primary', 'data-testid': 'ja-start-go' },
  );
  const sheet = page.ctx.sdk.ui.sheet(
    'Start an agent',
    h(
      'div',
      { class: 'ja-sheet' },
      h('p', {
        class: 'ja-muted',
        text:
          `${app.company}, ${app.title}: the agent starts in this application’s folder and is ` +
          'told not to submit or change anything.',
      }),
      field('Agent', kind),
      field('Model (optional)', model),
      field('Task (optional)', task),
      out,
      h(
        'div',
        { class: 'ja-actions' },
        backButton(page, app.id, () => sheet.close()),
        button('Preview the prompt', preview, { 'data-testid': 'ja-start-preview' }),
        go,
      ),
    ),
    { wide: true },
  );
  page.ctx.client.kinds().then(
    (choices) => {
      for (const k of choices.kinds || []) kind.append(h('option', { value: k.id, text: k.label }));
    },
    () => {
      // the default stays: the server takes it
    },
  );
}

export function messageSheet(page, app) {
  const text = h('textarea', { rows: '4', maxlength: '2000', 'data-testid': 'ja-ask-text' });
  const send = button(
    'Send',
    async () => {
      if (!text.value.trim()) return;
      send.disabled = true;
      try {
        await page.ctx.client.ask(app.id, text.value.trim());
        sheet.close();
        page.ctx.toast('Sent to your assistant');
        page.openDetail(app.id);
      } catch (error) {
        page.ctx.error(`Not sent: ${errText(error)}`);
        send.disabled = false;
      }
    },
    { class: 'primary', 'data-testid': 'ja-ask-send' },
  );
  const sheet = page.ctx.sdk.ui.sheet(
    'Message your assistant',
    h(
      'div',
      { class: 'ja-sheet' },
      h('p', { class: 'ja-muted', text: `About ${app.company}, ${app.title}.` }),
      field('Message', text),
      h(
        'div',
        { class: 'ja-actions' },
        backButton(page, app.id, () => sheet.close()),
        send,
      ),
    ),
  );
}

export function textSheet(page, id, file) {
  const body = h(
    'div',
    { class: 'ja-sheet', 'data-testid': 'ja-text-preview' },
    h('p', { class: 'ja-muted', text: 'Loading…' }),
  );
  const sheet = page.ctx.sdk.ui.sheet(file.name, body, { wide: true });
  const back = () => backButton(page, id, () => sheet.close());
  const load = async () => {
    try {
      const d = await page.ctx.client.text(id, file.key);
      clear(
        body,
        h('pre', { class: 'ja-pre', text: d.text }),
        d.truncated && h('p', { class: 'ja-muted', text: 'Cut here. Download it for the rest.' }),
        back(),
      );
    } catch (error) {
      clear(
        body,
        h('p', { class: 'ja-empty', text: `Cannot show it: ${errText(error)}` }),
        button('Try again', load),
        back(),
      );
    }
  };
  load();
}

/** Fetch the bytes and hand them to the browser to save, so that a refusal can be said. */
export async function download(page, url, name) {
  try {
    const got = await page.ctx.client.download(url);
    const href = URL.createObjectURL(got.blob);
    const link = h('a', { href, download: got.name || name });
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(href), 60000);
  } catch (error) {
    page.ctx.error(`Not downloaded: ${errText(error)}`);
  }
}
