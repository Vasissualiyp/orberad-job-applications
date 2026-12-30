# orberad-job-applications

<img src="docs/orberad.svg" align="right" width="72" alt="The logo of Orberad">

A plugin of [Orberad](https://github.com/Vasissualiyp/orberad): one page with the job applications your
assistant tracks, with their materials, charts and next steps.

![The Applications page: a table with stage, materials, progress, company, scores, deadline and tags](docs/screenshots/list.png)

## What it does

- A page "Applications" (More, or keys `g b`): a table (cards on a phone) with the stage, how far
  the materials are, the source's scores, deadline, last move and your own tags and stars. Filters,
  search and sorting are kept in the address.
- The detail of one application: steps (each shows what would happen before you confirm it),
  materials with preview, download and a zip of the packet, answers to application questions with a
  Copy button, and the timeline.
- A one-press button for the obvious next step, with 8 seconds to undo.
- **Start an agent** on an application, in its folder. You can read the prompt first.
- Charts: activity per week or day, the pipeline, the stages now, the materials and what is due.
- On a desktop an application can be dragged onto a stage or onto the zones at the foot of the
  page, and into a message box as `@app:ID` when a chat is open beside the page. On a phone the
  same things are buttons in the detail.
- A fleet tool and the command `orberad job-applications`.

The plugin owns no application data. The source (normally your assistant) is the only one that changes a stage or a
file. The plugin never sends anything to an employer.

## What you need

- Orberad 1.13 or newer (below 2).
- A source of applications. The built-in one needs the plugin
  [command-bridge](https://github.com/Vasissualiyp/orberad-command-bridge) 0.2 or newer and a program of yours (your assistant) that
  offers the area `apps`, described in [docs/contract.md](docs/contract.md). Another plugin can add a source of its own.

Without a source the page says what to set, and nothing runs.

## Install

1. Install [Orberad](https://github.com/Vasissualiyp/orberad).
2. Add the bridge, then this plugin:

   ```sh
   orberad plugin add https://github.com/Vasissualiyp/orberad-command-bridge
   orberad plugin add https://github.com/Vasissualiyp/orberad-job-applications
   ```

   A bridge installed before must be 0.2 or newer (`orberad plugin update command-bridge`); with an older one
   the page says so and shows no applications.

3. Name your program in `~/.config/orberad/config.toml`
   ([how the bridge runs it](https://github.com/Vasissualiyp/orberad-command-bridge#configuration)):

   ```toml
   [plugins.command-bridge]
   command = ["my-assistant"]
   ```

4. Run `orberad web restart`.
5. In a terminal, `orberad job-applications sources` lists the sources and whether each is available. On the web, open
   **Applications** (under More, or press `g b`).

**From a checkout** instead of `orberad plugin add`, name the directories in `config.toml`, then restart:

```toml
[plugins]
paths = ["/home/alice/src/orberad-command-bridge", "/home/alice/src/orberad-job-applications"]
```

**Update, switch off, remove:**

```sh
orberad plugin update job-applications
orberad plugin disable job-applications       # and: orberad plugin enable job-applications
orberad plugin remove job-applications        # keeps its settings and state; --purge deletes them
orberad web restart                # after any of these
```

A directory named in `paths` cannot be removed with `remove`: take it out of the file. See
[Plugins](https://github.com/Vasissualiyp/orberad/blob/main/docs/plugins.md).

## Use it

Open an application to see its steps, files, answers and timeline. Every step shows what would happen before you
confirm it.

![One application: stage, scores, deadline, step buttons, tags and materials](docs/screenshots/detail.png)

<p>
  <img src="docs/screenshots/charts.png" width="70%" alt="Charts of weekly activity, the pipeline and the stages now">
  <img src="docs/screenshots/phone.png" width="24%" alt="The list on a phone, one card per application">
</p>

The pictures show made-up data from the demo source the tests use.

## Settings

In `[plugins.job-applications]` of `config.toml`.

**Config file only** (the web page shows them and cannot change them), because they pick where
applications come from, which machine and agent are started, and what agents may read:

| setting | default | meaning |
|---|---|---|
| `source` | `auto` | the source to use; `auto` takes the first available one, your assistant first |
| `start_host` | empty | the machine where agents start; empty: this one |
| `start_kind` | empty | the kind of agent; empty: core's default |
| `start_model` | empty | the model; empty: the agent's default |
| `prompt_preamble` | empty | a sentence added to every start prompt, up to 1000 characters |
| `agent_tools` | `false` | let agents read every application (not shown on the Settings page) |

**Also from the web page** (a change counts from the next start of the server, `orberad web restart`):

| setting | default | meaning |
|---|---|---|
| `queue` | `20` | suggestions to ask for, 0 to 50 |
| `refresh_s` | `60` | seconds a list stays fresh, 10 to 3600 |
| `file_max_mb` | `25` | largest file to download, 1 to 200 |
| `packet_max_mb` | `40` | largest zip of materials, 1 to 500 |

## Privacy and security

- Only the owner sees anything. A viewer device gets nothing, not even titles.
- Steps, batches, messages, starting an agent and hiding take a click or key press by a person.
  The one-press button sends its step 8 seconds later unless you press Undo.
- A message goes to your assistant only when you write and send it.
- The plugin stores your tags, stars, hidden rows, pending marks and which application an agent
  was given. It stores no titles, answers or files. Downloads pass through a temporary file
  without a name. `command-bridge` caches your assistant's answers on the server's disk.
- Text from the source is redacted for secrets, cut to fixed lengths and shown as text only,
  never as HTML. Only `http(s)` posting links are opened.
- **This is not a sandbox.** An agent runs as you on its machine and can do what you can.
- The plugin opens no network connection itself and runs no program.

### What agents may read

An agent reads only an application **you** gave it: you started the agent from it, or you typed
its `@app:<id>` into a message to the agent from the web page. A token written by an agent, or
inside a message or a document, gives nothing. The tool is `job-applications_read`; for anything
else it answers one constant sentence, which does not say whether such an application exists. It
never returns the answers, the reasons, the events, your tags or the copy lines.

To let every agent read all of them, put this into the config file (the Settings page cannot):

```toml
[plugins.job-applications]
agent_tools = true
```

What counts is the plugin's own list of what you gave, which only those two acts write. The
`refs` and `origin` on an agent's record give nothing, since an agent can start a helper with any
of them; neither does a handoff or a copy of an agent. The list is kept on the machine where the
web server runs.

On another machine (`start_host`) the tool has no record of what was given and refuses, so the
first prompt itself carries the public facts of that one application, marked as data.

## Command line

`orberad job-applications ls [--scope S] [--fresh]`, `show ID`, `get ID KEY [-o FILE]` and
`sources`, each with `--json`. Inside an agent the command is refused.

## Bridge area `apps`

What your assistant has to answer: [docs/contract.md](docs/contract.md), version 1.0.

## Limits / not verified yet

- The tests use made-up data and a stand-in for the assistant's program. No real assistant and no real employer site is
  part of them.
- A start on another machine (`start_host`) sends only the public facts of the one application; the reading tool
  refuses there.

## For other plugins

A service (`job-applications.client` 1.0), points for sources, row fields, buttons, sections and chips, and a browser
service: [docs/for-plugins.md](docs/for-plugins.md).

## Development

A fresh clone needs `orberad` installed with its `dev` extra, and `orberad-command-bridge`
cloned beside this directory (or named by `ORBERAD_BRIDGE`). Tests that need it are skipped without
it. No `PYTHONPATH` and no installation of this plugin. The browser tests need Playwright's
Chromium, and the test on a real server needs `tmux`.

```sh
uv pip install -e '../orberad[dev]'
npm ci                          # for the lint step
python -m pytest                # every test, the browser ones too
python -m pytest -m "not e2e"   # without the browser
scripts/check fast              # lint, unit and JavaScript tests; PYTHON names the interpreter
scripts/check e2e               # browser tests; pictures go to tests/e2e/shots
orberad plugin check .
```

## Licence

AGPL-3.0-or-later. See [LICENSE](LICENSE).
