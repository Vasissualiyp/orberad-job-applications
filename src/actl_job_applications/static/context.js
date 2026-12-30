// What every part of the page gets: the client, the page that is shown, and the service
// `job-applications.page` for other plugins. One per page load.
import { createClient } from './api.js';

export function makeCtx(sdk, route) {
  const ctx = { sdk, route, client: createClient(sdk), page: null };
  ctx.toast = (text, opts) => sdk.ui.toast(text, opts);
  ctx.error = (text) => ctx.toast(text, { tone: 'error' });
  /** The card of the agent with this sid, or null. */
  ctx.agentBySid = (sid) =>
    Object.values(sdk.state.get().fleet?.cards || {}).find((c) => c.sid === sid) || null;
  ctx.copy = async (text) => {
    if (await sdk.ui.copy(text)) ctx.toast('Copied');
    else ctx.toast('Copy is not available here', { tone: 'warn' });
  };
  ctx.service = {
    /** Open the detail of an application, on the page if it is not shown. */
    openDetail(id) {
      if (ctx.page?.el.isConnected) ctx.page.openDetail(id);
      else sdk.nav.go(`${route}?${new URLSearchParams({ id })}`);
    },
    refresh: () => ctx.page?.load({ fresh: true }) ?? Promise.resolve(),
    /** `{rows, payload}` of the shown page, or null. */
    current() {
      const payload = ctx.page?.el.isConnected ? ctx.page.data : null;
      return payload ? { rows: [...payload.apps, ...payload.queue], payload } : null;
    },
  };
  return ctx;
}
