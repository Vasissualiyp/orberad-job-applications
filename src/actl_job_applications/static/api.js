// The plugin's routes and the sentences for their errors, in one place.
export const BASE = '/api/x/job-applications/';
const enc = encodeURIComponent;

/** The address of a material file; `inline` shows a PDF in the browser. */
export const fileUrl = (id, key, inline = false) =>
  `${BASE}apps/${enc(id)}/files/${enc(key)}${inline ? '?inline=1' : ''}`;

export const packetUrl = (id) => `${BASE}apps/${enc(id)}/packet`;

export function createClient(sdk) {
  const get = (path) => sdk.api.get(BASE + path);
  // a drop or a finger counts as a click
  const post = (path, body = {}, via) =>
    sdk.api.post(BASE + path, body, via ? { via: via === 'key' ? 'key' : 'click' } : {});
  const app = (id) => `apps/${enc(id)}`;
  return {
    list: () => get('list'),
    refresh: () => post('refresh'),
    app: (id) => get(app(id)),
    text: (id, key) => get(`${app(id)}/files/${enc(key)}/text`),
    notes: (id, body) => post(`${app(id)}/notes`, body),
    stepPreview: (id, body) => post(`${app(id)}/step/preview`, body),
    step: (id, body, via = 'click') => post(`${app(id)}/step`, { ...body, confirm: true }, via),
    batchPreview: (body) => post('batch/preview', body),
    batch: (body) => post('batch', { ...body, confirm: true }, 'click'),
    ask: (id, text) => post(`${app(id)}/ask`, { text, confirm: true }, 'click'),
    startPreview: (id, body) => post(`${app(id)}/start/preview`, body),
    start: (id, body) => post(`${app(id)}/start`, { ...body, confirm: true }, 'click'),
    hide: (ids) => post('hide-cancelled', { ids, confirm: true }, 'click'),
    restore: () => post('restore-hidden', { confirm: true }, 'click'),
    kinds: () => sdk.api.get('/api/new/choices'),
    /** Bytes of a file or of the zip: `{blob, name}`, the name from the answer's headers. */
    async download(url) {
      const reply = await sdk.api.raw('GET', url);
      const header = reply.headers.get('content-disposition') || '';
      const star = /filename\*=UTF-8''([^;]+)/.exec(header)?.[1];
      return { blob: await reply.blob(), name: star ? decodeURIComponent(star) : '' };
    },
  };
}

/** The sentence for a failed call. */
export function errText(error) {
  if (error?.code === 'viewer') return 'Applications are the owner’s.';
  if (error?.status === 429) return 'Wait a moment.';
  return error?.message || 'Something went wrong.';
}
