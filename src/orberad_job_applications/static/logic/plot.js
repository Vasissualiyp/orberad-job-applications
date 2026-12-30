/**
 * Chart layouts as plain primitives ({t: 'rect'|'text'|'line', x, y, w, h, cls, text, title, key,
 * anchor}) inside `viewBox` 0 0 width height. Colours and fonts belong to the style sheet; text is
 * assumed to be at most CHAR_W units per character and TEXT_H tall. Pure: drawing is done elsewhere.
 */

export const CHAR_W = 7;
export const TEXT_H = 11;

const MIN_W = 280;
const MAX_W = 720;

const widthOf = (width) => Math.min(MAX_W, Math.max(MIN_W, Math.floor(width) || MIN_W));
const textW = (text) => String(text).length * CHAR_W;

function empty(width) {
  const text = 'Nothing in this window';
  const prim = { t: 'text', x: width / 2, y: 24, cls: 'ja-pl-empty', text, anchor: 'middle' };
  return { width, height: 40, prims: [prim] };
}

const SERIES = ['drafted', 'applied'];

/** Two columns per bucket, a count above a column when it fits, bucket labels thinned. */
export function activityLayout(buckets, width) {
  const W = widthOf(width);
  const max = Math.max(0, ...buckets.flatMap((b) => SERIES.map((s) => b[s])));
  if (!max) return empty(W);
  const height = 170;
  const base = height - 22;
  const top = 18;
  const pad = 12;
  const slot = (W - 2 * pad) / buckets.length;
  const bar = Math.min(18, (slot - 1) / 2);
  const widest = Math.max(...buckets.map((b) => textW(b.label)));
  const every = Math.max(1, Math.ceil((widest + 4) / slot));
  const prims = [];
  buckets.forEach((bucket, i) => {
    const left = pad + i * slot + (slot - 2 * bar) / 2;
    SERIES.forEach((series, j) => {
      const n = bucket[series];
      if (!n) return;
      const h = Math.max(1, Math.round((n / max) * (base - top)));
      const x = left + j * bar;
      const cls = `ja-c-${series}` + (bucket.current ? ' ja-cur' : '');
      const title = `${bucket.key}: ${n} ${series}`;
      prims.push({ t: 'rect', x, y: base - h, w: bar, h, cls, title });
      if (textW(n) <= bar) {
        const at = { x: x + bar / 2, y: base - h - 3, anchor: 'middle' };
        prims.push({ t: 'text', ...at, cls: 'ja-pl-val', text: String(n) });
      }
    });
    // counted from the end, so the current bucket always has its label
    if ((buckets.length - 1 - i) % every === 0) {
      const at = { x: pad + i * slot + slot / 2, y: height - 6, anchor: 'middle' };
      prims.push({ t: 'text', ...at, cls: 'ja-pl-lab', text: bucket.label });
    }
  });
  prims.push({ t: 'line', x: pad, y: base, w: W - 2 * pad, h: 0, cls: 'ja-pl-base' });
  return { width: W, height, prims };
}

/** One horizontal bar per funnel step, with `n · p% of previous` after it. */
export function funnelLayout(steps, width) {
  const W = widthOf(width);
  const max = Math.max(0, ...steps.map((s) => s.n));
  if (!max) return empty(W);
  const row = 26;
  const labels = 76;
  const texts = steps.map((s) => (s.pct === null ? String(s.n) : `${s.n} · ${s.pct}%`));
  const room = W - labels - Math.max(...texts.map(textW)) - 10;
  const prims = [];
  steps.forEach((step, i) => {
    const y = i * row + 4;
    const w = step.n ? Math.max(2, Math.round((room * step.n) / max)) : 0;
    const title =
      `${step.label}: ${step.n}` + (step.pct === null ? '' : ` (${step.pct}% of previous)`);
    const cls = `ja-tone-${step.tone} ja-seg-${step.key}`;
    prims.push({ t: 'text', x: 4, y: y + 14, cls: 'ja-pl-lab', text: step.label });
    prims.push({ t: 'rect', x: labels, y, w, h: 18, cls, title });
    prims.push({ t: 'text', x: labels + w + 6, y: y + 14, cls: 'ja-pl-val', text: texts[i] });
  });
  return { width: W, height: steps.length * row + 6, prims };
}

/** Splits the width among the segments. A segment keeps its `key`, so a click on it can filter. */
export function barLayout(segments, width) {
  const W = widthOf(width);
  const shown = segments.filter((s) => s.n > 0);
  const total = shown.reduce((sum, s) => sum + s.n, 0);
  if (!total) return empty(W);
  const full = W - 8;
  const spare = full - 2 * shown.length;
  const prims = [];
  let x = 4;
  shown.forEach((segment, i) => {
    const w = i === shown.length - 1 ? 4 + full - x : 2 + Math.floor((spare * segment.n) / total);
    const closed = segment.key === 'cancelled' ? ' ja-closed' : '';
    const cls = `ja-tone-${segment.tone} ja-seg-${segment.key}${closed}`;
    const title = `${segment.label}: ${segment.n}`;
    prims.push({ t: 'rect', x, y: 4, w, h: 20, cls, title, key: segment.key });
    if (textW(segment.n) + 4 <= w) {
      const at = { x: x + w / 2, y: 18, anchor: 'middle' };
      prims.push({ t: 'text', ...at, cls: 'ja-pl-in', text: String(segment.n), key: segment.key });
    }
    x += w;
  });
  return { width: W, height: 30, prims };
}
