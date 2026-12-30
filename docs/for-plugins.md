# orberad-job-applications for other plugins

**Service** `job-applications.client` 1.0 (`Error` with `status`, `code`, `message`):

| call | answers |
|---|---|
| `available()` | whether there is a source |
| `rows(cached_only=True)` | the rows, the queue included |
| `get(id)` | one row with `events`, `answers`, `must_haves`, `copy`, `workdir` |
| `order(status)`, `STATUSES`, `APPLIED`, `is_live(row)` | the order of stages; whether it is still worth working on |
| `files(id, roles=())`, `open_file(id, key)` | the files; `(file, size, name)`, which you close |
| `workdir(id)` | its folder when it exists on this machine, else `None` |
| `step(id, action, to=None, note=None, option=None, dry_run=False)` | only an action in the row's `allowed` |
| `ask(id, text)` | a message to the assistant about it |

**Server points**

- `job-applications.sources`: `orberad_job_applications.sources.Source(id, label, list, show,
  available, features, fetch, step, batch, ask, cached_list, why)`; the answers have the shapes of
  [contract.md](contract.md), and errors are `SourceError(kind, message)`.
- `job-applications.row_fields`: `RowField(id, fn, budget_ms=50)`; `fn(rows)` returns
  `{app_id: small dict}`, which lands in `row.x[id]`.

**Browser points** (`ctx = {sdk, phone, refresh(), openDetail(id), closeDetail()}`; an item that
throws is left out)

- `job-applications.detail_actions`: `{id, label, order?, primary?, applies(app, ctx),
  run(app, ctx)}`
- `job-applications.detail_sections`: `{id, title, order?, applies(app, ctx),
  mount(el, app, ctx) => {update(app), destroy()}}`
- `job-applications.row_chips`: `{id, order?, render(row) => {text, tone?, title?, onClick?} |
  null}`, `tone` of `neutral`, `active`, `good`, `bad`

**Browser service** `job-applications.page` 1.0: `openDetail(id)`, `refresh()`, `current()`
(`{rows, payload}`, or `null` while the page is not shown).

Agents started with `refs = {"job-applications": <id>}` get the agent chip on that row. The
refs do not give the agent any access.
