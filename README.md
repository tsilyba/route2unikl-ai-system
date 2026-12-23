# Route2UniKL

A major-selection support system for UniKL foundation programmes: students enter their SPM results, choose their
interests, take an assessment and receive programme recommendations and a preparation plan. An admin module manages
the programme catalogue and accounts.

> **UI/UX teammate? Start here: [UIUX_START_HERE.md](UIUX_START_HERE.md)** — Mode A: the real staging project (student
> journeys, admin view only); Mode B: the local Firebase emulator kit in `tools/uiux-emulator/` (full admin testing with
> fictional local data). Docker is not needed.

| Folder | What it is |
|---|---|
| `frontend/` | React + Vite web app (student and admin interfaces) |
| `backend/` | FastAPI server (recommendations, academic profile, admin APIs) |
| `firestore.rules`, `firestore-tests/` | Firestore security rules and their tests |
| `docs/` | Project status, runbooks and design records |
| `scripts/` | Legacy data tools (disabled seeders, catalogue-build inputs) |
| `tools/uiux-emulator/` | Local emulator kit for UI/UX admin testing (fictional data, emulator only) |

Developer guidance (environments, security rules, commands, milestone workflow): [CLAUDE.md](CLAUDE.md).
Current project status: [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md).

No secrets belong in this repository: `.env` files, service-account keys and passwords are never committed.
