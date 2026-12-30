// Job applications in the browser: the page, its keys, the drag kind `@app:`, the drop places of
// the drag strip, and the points and the service other plugins extend the page with.
import { makeCtx } from './context.js';
import { registerDrags } from './drag.js';

export const ROUTE = '/app/x/job-applications';

// What the keys do on the page: id, key, label.
export const COMMANDS = [
  ['down', 'j', 'Next application'],
  ['up', 'k', 'Previous application'],
  ['search', '/', 'Search applications'],
  ['charts', 'c', 'List or charts'],
  ['refresh', 'r', 'Refresh applications'],
];

const POINTS = [
  ['job-applications.detail_actions', 'Buttons in the detail of an application.'],
  ['job-applications.detail_sections', 'Sections in the detail of an application.'],
  ['job-applications.row_chips', 'Chips on the rows of the list.'],
];

export function register(sdk) {
  const ctx = makeCtx(sdk, ROUTE);
  for (const [name, doc] of POINTS) sdk.points.define(name, { key: 'id', doc });
  sdk.services.provide('job-applications.page', ctx.service, '1.0');
  sdk.points.contribute('core.pages', {
    id: 'job-applications',
    title: 'Applications',
    icon: 'file',
    key: 'g b',
    route: ROUTE,
    section: 'more',
    ownHeader: true,
    gate: (session) => session.role === 'owner',
    load: () => import('./page.js').then((m) => m.createPage(ctx)),
  });
  sdk.points.contribute('core.commands', {
    id: 'go.job-applications',
    label: 'Go to Applications',
    keys: ['g b'],
    scope: 'global',
    palette: 'applications',
    group: 'Go to',
    when: () => sdk.state.get().session?.role === 'owner',
    run: () => sdk.nav.go(ROUTE),
  });
  for (const [id, key, label] of COMMANDS)
    sdk.points.contribute('core.commands', {
      id: `job-applications.${id}`,
      label,
      keys: [key],
      scope: 'page:job-applications',
      group: 'Applications',
      when: () => Boolean(ctx.page?.el.isConnected),
      run: () => ctx.page?.run(key),
    });
  registerDrags(ctx);
}
