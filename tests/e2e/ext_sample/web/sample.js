// A test plugin that extends the Applications page.
export function register(sdk) {
  sdk.points.contribute('job-applications.row_chips', {
    id: 'sample',
    render: (row) => (row.id === 'ex-007' ? { text: 'sample chip', tone: 'good' } : null),
  });
  sdk.points.contribute('job-applications.detail_actions', {
    id: 'sample',
    label: 'Sample action',
    applies: (app) => app.id === 'ex-007',
    run: (app) => sdk.ui.toast(`sample ran for ${app.company}`),
  });
  sdk.points.contribute('job-applications.detail_sections', {
    id: 'sample',
    title: 'Sample section',
    applies: () => true,
    mount(el, app) {
      el.append(`section of ${app.company}`);
      return { update() {}, destroy() {} };
    },
  });
  sdk.points.contribute('job-applications.detail_sections', {
    id: 'broken',
    title: 'Broken section',
    applies: () => true,
    mount() {
      throw new Error('this section is broken on purpose');
    },
  });
}
