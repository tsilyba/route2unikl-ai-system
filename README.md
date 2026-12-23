# Route2UniKL

A major-selection support system for UniKL foundation programmes: students enter their SPM results, choose their
interests, take an assessment and receive programme recommendations and a preparation plan. An admin module manages
the programme catalogue and accounts.

> **UI/UX teammate? Start here: [UIUX_START_HERE.md](UIUX_START_HERE.md)** — full staging setup (website + backend,
> student and admin). The Firebase Emulator and Docker are **not** needed for that; the emulator commands in CLAUDE.md
> are for isolated developer tests only.

| Folder | What it is |
|---|---|
| `frontend/` | React + Vite web app (student and admin interfaces) |
| `backend/` | FastAPI server (recommendations, academic profile, admin APIs) |
| `firestore.rules`, `firestore-tests/` | Firestore security rules and their tests |
| `docs/` | Project status, runbooks and design records |
| `scripts/` | Legacy data tools (disabled seeders, catalogue-build inputs) |

Developer guidance (environments, security rules, commands, milestone workflow): [CLAUDE.md](CLAUDE.md).
Current project status: [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md).

No secrets belong in this repository: `.env` files, service-account keys and passwords are never committed.
