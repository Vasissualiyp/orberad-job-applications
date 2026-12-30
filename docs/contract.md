# Bridge area `apps`, version 1.0

What an assistant has to answer so that the Applications page can show and change job
applications. It is an area of the command-bridge contract
(`docs/contract.md` of orberad-command-bridge, section 9): how a verb is called, how answers, errors
and downloads travel, is written there. A program that offers the area lists `"apps": "1.0"` in
`describe.areas`.

A plugin can provide applications without a bridge too: see "For other plugins" in the README.
The shapes are the same.

## Verbs

| verb | | needed |
|---|---|---|
| `apps.list` | read | yes |
| `apps.show` | read | yes |
| `apps.file` | read, `"output": "bytes"` | no: without it there are no downloads |
| `apps.step` | write, supports dry run | no: without it there are no step buttons |
| `apps.batch` | write, supports dry run | no: without it there are no batch buttons |

A message about an application ("Message your assistant") is the contract's own verb `ask` with
`detach: true`.

The source owns the applications. The plugin changes nothing by itself: it sends the step a person
confirmed, and the source decides what happens. The plugin keeps only the person's tags, stars and
hidden rows.

## `apps.list`

Parameters: `{"queue": 0..50}`, how many suggestions to send along.

| key | type | rule |
|---|---|---|
| `as_of` | ISO time | when the data was true |
| `today` | `YYYY-MM-DD` | the person's date; optional |
| `scores` | `[{"key", "label"}]`, at most 3 | key `[a-z][a-z0-9_]{0,15}`, label at most 24; optional |
| `actions` | `[ACTION]`, at most 12 | optional |
| `batches` | `[BATCH]`, at most 6 | optional |
| `apps` | `[ROW]`, at most 2000 | every tracked application |
| `queue` | `[ROW]`, at most 50 | suggestions not started yet; optional |

## ROW

Unknown keys are ignored. Longer text is cut.

| key | type | rule |
|---|---|---|
| `id` | string | `[A-Za-z0-9_.-]{1,64}`, not `.` or `..`; required |
| `company`, `title` | string, at most 200 | not empty; required |
| `kind` | string, at most 40 | free, for example "full-time" |
| `url` | string, at most 500 | only `http://` or `https://` |
| `locations` | up to 5 strings of 80 | |
| `status` | one of the ten below | missing: `new`; unknown: the row is dropped |
| `history` | `[{"at", "status", "note"}]`, at most 30, oldest first | `at` is an ISO time or `YYYY-MM-DD[ HH:MM]`; note at most 200 |
| `applied_at`, `first_seen`, `deadline` | `YYYY-MM-DD` or null | |
| `days_left` | integer or null | worked out from `deadline` and `today` when absent |
| `scores` | `{key: integer or null}` | keys of `scores` of the list only |
| `priority` | number or null | the source's ranking, higher first; another type drops the row |
| `why` | string, at most 300 | why it is on the list |
| `warning` | string, at most 200, or null | something to check |
| `advice` | `{"text" (200), "by" (40)}` or null | the source suggests something; nothing happens by it |
| `closed` | `{"reason" (40), "at", "by" (40)}` or null | the posting closed |
| `dismissed`, `deferred` | boolean | |
| `reviewed_at` | ISO time or null | the person has looked at the draft |
| `materials` | `{"stage", "label" (40), "revision": integer, "flags": integer, "letter": boolean}` | `stage`: `not_written`, `written`, `improved` or `verified` |
| `has_workdir` | boolean | the source has a folder for it |
| `files` | `[FILE]`, at most 60 | |
| `allowed` | action ids | what the source accepts for this row now |
| `next` | action id or null | the obvious next step; must be in `allowed` |
| `rev` | string, at most 80 | optional; sent back as `if_rev` with a step |

Statuses, in order: `new`, `prep`, `review`, `ready`, `applied`, `interview`, `offer`,
`rejected`, `withdrawn`, `cancelled`. An application whose posting closed before it reached
`applied` is shown as cancelled.

## FILE

`{"key", "name" (120), "size", "mtime"?, "group", "role", "mime" (80), "packet": boolean}`

- `key`: `[A-Za-z0-9][A-Za-z0-9._:-]{0,79}` without `..`; a file with another key is left out.
- `group`: `materials`, `final`, `posting`, `notes` or `other`.
- `role`: `resume`, `letter`, `answers`, `posting`, `notes` or `other`.
- `packet`: part of what is sent off. "Download all" zips these, or, when none is marked, the
  resume, the letter and the answers.

## ACTION and BATCH

ACTION: `{"id", "label" (40), "note": "none"|"optional"|"required", "note_max": 1..2000,
"options": [{"id", "label"}] (at most 6), "danger": boolean}`. Ids match `[a-z][a-z0-9_-]{0,23}`.
Three ids have a meaning the page relies on: `submitted` (the person sent the application),
`withdraw` (the person gives it up) and `status` (the parameters carry `to`, a status). All others
are yours.

A one-press button (with Undo) is offered for the `next` action only when it takes no note and has
no options; every other step shows the source's preview first.

BATCH: `{"kind", "label" (40), "max": 1..50, "options": [{"id", "label"}]}`. An `N` in the label
is replaced by the number the person chose.

## `apps.show`

Parameters `{"id"}`. Answer `{"app": ROW + DETAIL}`; `not_found` for an unknown id. DETAIL:

| key | type |
|---|---|
| `events` | `[{"at", "event" (80), "detail" (300)}]`, at most 100 |
| `answers` | `[{"q" (500), "a" (6000)}]`, at most 30: answers to application questions |
| `must_haves` | up to 12 strings of 120 |
| `copy` | `[{"label" (40), "text" (600, one line)}]`, at most 4: lines the person may want to copy |
| `workdir` | string (300) or null: an absolute or `~/` folder where agents for it should start |

## `apps.file`

Parameters `{"id", "key"}`. A download of the command-bridge contract: a first line
`{"ok": true, "bytes", "name", "mime", "sha256"}`, then the bytes. `not_found` for an unknown id,
key or a missing file.

## `apps.step`

Parameters `{"id", "action", "to"?, "note"?, "option"?}`, with `if_rev` when the row has `rev`.

- Dry run: `{"ok": true, "dry_run": true, "preview": "what would happen"}` (at most 4000).
- Real: `{"ok": true, "app"?: ROW, "warnings"?: [string]}`.
- Refusals: `forbidden` (not allowed now; say why in `error`), `lock` (changed since `if_rev`),
  `usage`, `not_found`.

## `apps.batch`

Parameters `{"kind", "n", "option"?}`, answered like `apps.step` without `app`.

## The message to the assistant

The verb `ask` with `{"text", "new": false, "detach": true, "source": "plugin:job-applications",
"context": [{"kind": "ref", "label": "@app:<id> <company>, <title>", "text": <one line>}]}`.
