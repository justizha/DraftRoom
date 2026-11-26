# Contributing to DraftRoom

DraftRoom is an internal analytics tool for Mobile Legends: Bang Bang (MLBB) coaches and analysts. This guide gets you from a fresh clone to a merged pull request. Most work happens in `backend/` (Python), so that's where this guide spends its time.

## Ground rules

- **Internal project.** The repo is private and the tool isn't meant for public release. Don't share the code, the data or screenshots outside the team.
- **The data is unofficial.** Everything comes from the community-run [Rone Arena API](https://github.com/ridwaanhall/rone-arena-api), which scrapes Moonton's public services. It can change shape or disappear without notice. Game data and assets belong to Moonton.
- **Be gentle with the API.** It's run by one person. Don't add parallel requests, don't lower the built-in delays, and don't loop over endpoints "just to see". If you need more speed, talk to the maintainer first.
- **No secrets in the repo.** The project doesn't use any keys, so there should never be any to commit.
- **Never commit data.** `backend/data/` and `frontend/public/data/` are gitignored. Keep it that way.

## Setup

You need [uv](https://docs.astral.sh/uv/) with Python 3.13 for the backend, and [Bun](https://bun.sh/) for the frontend (CI uses Bun 1.4.6).

```bash
git clone <repo-url>
cd DraftRoom

# backend
cd backend
uv sync
uv run pytest
uv run ruff check .
```

Both commands should finish clean. Tests run fully offline: they use fixtures and a fake HTTP transport, so you don't need any data yet.

```bash
# frontend (only if you work on it)
cd ../frontend
bun install
bun run test
bun run build
```

The frontend pins TypeScript to 6.x because `vue-tsc` doesn't work with TypeScript 7 yet. Don't upgrade it.

On Windows, run one-line Python snippets with `python -X utf8 -c "..."`, otherwise non-ASCII hero and team names can break on the default encoding.

## Getting data (only when you need it)

Anything that touches the database needs real data. Either:

- run `uv run mlbb-stats daily` from `backend/` (a few minutes, fetches everything except the slow per-hero datasets), or
- ask the maintainer for a copy of `mlbb.db` and put it at `backend/data/mlbb.db`.

Per-hero datasets (`hero_counters`, `hero_compat`, `hero_trends`) are about 133 requests each, with a deliberate pause between them, so a single filter combination takes a couple of minutes. Run them only when you need them.

## How the backend works

```
Rone Arena API
      |  client.py   (retries, backoff, Retry-After, pagination)
      v
raw snapshot     data/raw/*.json.gz         <- source of truth, never edited
      |  rank.py / heroes.py / esports.py   (pure parsers: pages -> dataclasses)
      v
SQLite           data/mlbb.db               <- history, rebuildable
      |  api.py + queries.py
      v
FastAPI          `uv run mlbb-stats serve`  (127.0.0.1 only)
```

Key points:

- **Raw responses are saved first, parsed second.** If a parser has a bug, fix it and rebuild from the raw files. Nothing is lost.
- **The database can be deleted and rebuilt** with `import-raw` and `sync-matches`. The one exception is the `drafts` table (saved drafts), which exists only in the database. Back it up with `uv run mlbb-stats backup`.
- **Datasets are described once**, in `datasets.py`: endpoint, filter grid, parser and flags. The runner, CLI and importer are generic, so a new dataset needs no new plumbing.
- **Esports endpoints have no season parameter.** They only show the current season, so history exists only if we capture it while it's live.

### Modules

| File | What it does |
|---|---|
| `client.py` | HTTP client: retries, backoff, `Retry-After`, `paginate()`, `IncompleteFetch` |
| `datasets.py` | The dataset registry |
| `runner.py` | Fetches a dataset (one filter combination, a whole grid, or per hero), saves raw, writes output and DB rows |
| `rank.py`, `heroes.py`, `esports.py` | Parsers (pure functions) |
| `models.py` | Dataclasses for parsed rows |
| `storage.py` | Raw snapshots, JSON exports, per-hero partial cache, match cache |
| `db.py` | SQLite layer: snapshots, generic tables, backup |
| `importer.py` | Loads saved raw snapshots into the database |
| `matches.py`, `pro_stats.py` | Pro match sync and aggregates |
| `drafts.py` | Saved drafts storage |
| `queries.py`, `api.py` | Read helpers and the FastAPI app |
| `daily.py` | The scheduled run, with lock file |
| `cli.py` | All the `mlbb-stats` commands |

`scripts/` holds helpers: `probe.py` (fetch one sample of every endpoint), `shape.py` (print a response's structure), `scan_matches.py`, `check_heroes.py`, `run_daily.ps1`.

### Commands

```bash
uv run mlbb-stats export hero_rank --days 7 --rank mythic   # one filter combination
uv run mlbb-stats export-all --dataset hero_rank            # a whole grid
uv run mlbb-stats sync-matches --league id                  # fetch new finished pro matches
uv run mlbb-stats import-raw                                # raw files -> database
uv run mlbb-stats db-info                                   # what's in the database
uv run mlbb-stats daily                                     # everything except per-hero
uv run mlbb-stats backup                                    # copy the database
uv run mlbb-stats serve                                     # local API on http://127.0.0.1:8000
```

The interactive API docs are at `http://127.0.0.1:8000/docs` while `serve` is running.

## Recipe: add a dataset

This is the most common task, and it follows the same steps each time.

1. **Look at the real response.** Add the endpoint to `PATHS` in `scripts/probe.py`, run it, and use `scripts/shape.py` to see the structure. Check the endpoint's parameters in the API's `openapi.json`.
2. **Save a small real sample** as `backend/tests/fixtures/<name>_sample.json`. Trim it to a few records, and remove anything that looks like a token or a signed URL (links containing `X-Amz-Signature` expire and shouldn't be stored or committed).
3. **Write the model and the parser.** Add a frozen dataclass in `models.py`. Add a pure parser (pages in, dataclasses out) in the matching module. Parse defensively: fields can be missing or `null`.
4. **Register a `Dataset` in `datasets.py`.** Set the path (`{league}` and `{hero_id}` are filled in from the grid or the roster), the filter grid, and the flags: `paginated`, `per_hero`, `capture_only`. A `capture_only` dataset saves raw responses and skips parsing. That's useful when you want history now and the parser later.
5. **Write tests** (see below): exact-value tests with synthetic data, plus a contract test against your real sample.
6. **Run it for real**: `uv run mlbb-stats export <name>`, then `db-info` to see the new tables.
7. **Add an API endpoint** if the frontend needs it, with tests in `tests/test_api.py`.

Conventions the existing parsers follow:

- Rates are stored as percentages (the API's 0.6 becomes 60.0), rounded to 4 decimals.
- Store ids, not signed image URLs.
- Don't drop unknown values: keep the raw name and add a normalised key next to it.

## Testing

```bash
uv run pytest            # everything
uv run pytest -x -v      # stop at the first failure, verbose
uv run pytest -rs        # show why tests were skipped
```

- **No real network in tests.** Use the `make_client` fixture (a fake transport; sleeps are recorded, not performed).
- **No touching real data.** Use `data_dirs` (redirects all output to a temp folder) and `conn` (an in-memory database).
- **Build synthetic responses** with the helpers in `tests/factories.py`.
- **Contract tests** run the parser on a real sample so an API change shows up as a failing test. Load samples with the `load_sample` fixture; the test skips when the fixture file is missing, so commit your fixtures and check the skipped count stays at 0.
- Every behaviour change needs a test, and every bug fix gets a test that fails without the fix.

## Code style

- Python 3.13, type hints on function signatures.
- `uv run ruff check .` must pass. CI runs it.
- Always pass `encoding="utf-8"` when opening text files.
- Keep modules small and parsers pure (no I/O inside them).
- Ask before large changes to the core files (`db.py`, `runner.py`, `client.py`): other work depends on them.

## Workflow

1. Pick an issue, or agree on a task with the maintainer first.
2. Create a branch from `main`: `git switch -c feature/<short-name>`.
3. Keep the change focused on one task. Don't reformat or rename files you aren't working on.
4. Before pushing: `uv run ruff check .` and `uv run pytest` (plus `bun run test` and `bun run build` if you touched the frontend).
5. Open a pull request into `main`. Describe what changed, why, and how you tested it. CI must be green.
6. Don't push directly to `main`, and don't force-push shared branches.

Commit messages: a short imperative title, then a body for anything non-trivial (what and why, not a list of files).

## Known gaps

Worth knowing before you build on them:

- **`increase_win_rate`** (synergy, counters, compat) is stored as given. Its exact meaning isn't verified.
- **How many partners** the counters and compat endpoints return per hero isn't verified; it may be a top-N list.
- **Match details** exist only for the `id` and `my` leagues. `ph` uses a slug and `kh` has no endpoint.
- **The API has no authentication.** It binds to `127.0.0.1` and is meant for one machine. Never expose it to a network without adding auth first.
- **Old snapshots are never pruned**, and there's no refresh endpoint yet.
- The `frontend/public/data/` JSON exports are a leftover from the first static frontend and will go away once the frontend reads the API everywhere.

## Questions

If something here is wrong or unclear, or the code doesn't behave the way this guide says, tell the maintainer and fix this file in the same pull request.