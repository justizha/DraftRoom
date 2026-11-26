# DraftRoom

DraftRoom is an MLBB analytics workspace for coaches and data analysts. It fetches hero and pro-league data, stores snapshots locally, and presents meta, draft, synergy, and professional-play views through a Vue 3 frontend.

> **Status:** In active development. Hero meta data, the FastAPI backend, local SQLite storage, saved drafts, and the professional statistics page are implemented. The draft maker and synergy pages are still under development.

## Features

- Hero meta scatter chart and sortable pick/win/ban table
- Rank and time-window filtering for hero statistics
- Pro-league statistics for Indonesia, Philippines, Malaysia, and Cambodia
- Separate hero, team, and player views for professional matches
- Saved draft CRUD through the local API
- Gzipped raw-response storage and SQLite snapshot history
- CLI tools for data export, match syncing, charts, backups, and scheduled runs

## Data source and credits

All game data in this project comes from the **Rone Arena API**, an unofficial, community-maintained data API for Mobile Legends: Bang Bang.

- API maintainer: [ridwaanahall / RoneAI](https://github.com/ridwaaanhall)
- Repository: <https://github.com/ridwaaanhall/rone-arena-api>
- Website: <https://arena.rone.dev>
- API documentation: <https://arena.rone.dev/api/docs>

The API is maintained separately under its own BSD 3-Clause license and terms. Game data and in-game assets belong to Moonton. Before using the data publicly or commercially, review the [Rone Arena API repository](https://github.com/ridwaaanhall/rone-arena-api) and its hosted API terms.

Suggested attribution:

> Powered by Rone Arena API. Game data © Moonton (Mobile Legends: Bang Bang). Esports data from the official MPL Indonesia, Philippines, Malaysia, and Cambodia sites. API maintained by ridwaanahall / RoneAI. Unofficial project, not affiliated with or endorsed by Moonton.

## Stack

- **Backend:** Python 3.13, FastAPI, Uvicorn, httpx, pandas, Plotly, SQLite
- **Frontend:** Vue 3, TypeScript, Vite, Pinia, Vue Router, Vue ECharts, Reka UI, Tailwind CSS
- **Tooling:** uv, Bun, pytest, Ruff, Vitest

## Project structure

```text
DraftRoom/
├── backend/
│   ├── src/mlbb_stats/
│   │   ├── api.py          # FastAPI application and REST endpoints
│   │   ├── cli.py          # mlbb-stats command-line entry point
│   │   ├── client.py       # Rone Arena API client
│   │   ├── datasets.py     # Dataset definitions and filter grids
│   │   ├── db.py           # SQLite schema and snapshot storage
│   │   ├── storage.py      # Raw snapshots, exports, and backups
│   │   └── ...             # Parsing, match sync, drafts, charts, and runners
│   ├── scripts/            # Manual and scheduled data utilities
│   └── tests/              # API, database, importer, parser, and CLI tests
└── frontend/
    ├── src/
    │   ├── pages/          # Meta, Draft, Synergy, and Pro views
    │   ├── components/     # Reusable tables and UI components
    │   ├── data/           # API client, schemas, and constants
    │   ├── stores/         # Pinia state
    │   └── router/         # Hash-based Vue routes
    └── public/             # Static assets
```

## Requirements

- Python 3.13
- [uv](https://docs.astral.sh/uv/) for backend dependencies
- [Bun](https://bun.sh/) for frontend dependencies

## Backend setup

```powershell
cd backend
uv sync --locked --dev
```

### Export data

Fetch all standard dataset combinations and rebuild the frontend manifest:

```powershell
uv run mlbb-stats export-all
```

Per-hero datasets are intentionally excluded by default because they make many API requests:

```powershell
uv run mlbb-stats export-all --with-per-hero
```

Useful maintenance commands:

```powershell
uv run mlbb-stats db-info
uv run mlbb-stats sync-matches --league id
uv run mlbb-stats backup --keep 10
uv run mlbb-stats daily
```

Open the meta chart directly in a browser:

```powershell
uv run mlbb-stats chart --days 7 --rank all --min-pick 0.5
```

Start the local API:

```powershell
uv run mlbb-stats serve --host 127.0.0.1 --port 8000
```

The API exposes health, dataset, hero, esports, and saved-draft endpoints under `/api`.

## Frontend setup

In a separate terminal:

```powershell
cd frontend
bun install --frozen-lockfile
bun run dev
```

Open the Vite URL shown in the terminal, normally <http://localhost:5173>.

The frontend currently reads exported JSON from `frontend/public/data` and calls the FastAPI backend for health and professional statistics. Set `VITE_API_URL` to override the backend base URL. The default is `http://127.0.0.1:8000`.

For a production-style build:

```powershell
bun run build
bun run preview
```

## Tests and CI

Run backend checks:

```powershell
cd backend
uv sync --locked --dev
uv run ruff check .
uv run pytest
```

Run frontend checks:

```powershell
cd frontend
bun install --frozen-lockfile
bun run test
bun run build
```

GitHub Actions runs both backend and frontend jobs on pushes and pull requests to `main`.

## Disclaimer

This project is unofficial and is not affiliated with, endorsed by, sponsored by, or associated with Shanghai Moonton Technology Co., Ltd.

“Mobile Legends: Bang Bang,” “MLBB,” and all related names, marks, logos, and in-game assets are trademarks of their respective owners. Data is provided for informational, educational, and analytical purposes only.

## License

The DraftRoom source code is released under the [BSD 3-Clause License](LICENSE).

This license covers the source code in this repository. Game data and assets belong to Moonton, and the Rone Arena API is covered by its own license and terms.
