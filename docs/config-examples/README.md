# Configuration examples (placeholders only)

M5-2. Every file here is an EXAMPLE with placeholders such as `<staging-project-id>`. None contains a real project
ID, key, path or address, and none may be edited to contain one: real values belong only in the terminal session of
the person running the service (or in the hosting platform's secret store), never in Git. Provider keys and service
account files never go in a `VITE_*` variable or a frontend build.

| File | Use |
|---|---|
| `backend-emulator.example.ps1` | Day-to-day local backend (emulators). Same as CLAUDE.md. |
| `backend-staging.example.ps1` | A future staging backend (separate Firebase project). Not usable until M3D-1 creates the project. |
| `backend-production.example.ps1` | The production backend. Owner-authorised only; no production feature is enabled by the policy. |
| `frontend-staging-build.example.ps1` | A staging frontend build. |
| `frontend-production-build.example.ps1` | A production frontend build. Owner-authorised only. |

Variable reference and the release sequence: `docs/RELEASE_READINESS_RUNBOOK.md`.
