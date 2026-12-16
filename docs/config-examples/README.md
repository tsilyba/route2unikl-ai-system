# Configuration examples (placeholders only)

M5-2. Every file here is an EXAMPLE with placeholders such as `<staging-project-id>`. None contains a real project
ID, key, path or address, and none may be edited to contain one: real values belong only in the terminal session of
the person running the service (or in the hosting platform's secret store), never in Git. Provider keys and service
account files never go in a `VITE_*` variable or a frontend build.

| File | Use |
|---|---|
| `backend-emulator.example.ps1` | Day-to-day local backend (emulators). Same as CLAUDE.md. |
| `backend-staging.example.ps1` | A staging backend (separate Firebase project; a key or, since M6-3C, an impersonated runtime ADC file). Starting it is a separately approved step (M6-3D). |
| `backend-cloud-run-staging.env.yaml.example` | M6-3D: the hosted staging backend's Cloud Run variables (gcloud `--env-vars-file`, YAML; attached runtime identity, CORS, capabilities, registration protection). No secret. |
| `staging-hosting-deploy.example.ps1` | M6-3D: the staging Cloud Run and Firebase Hosting commands (placeholders; every step owner-approved). |
| `staging-tools.example.ps1` | M6-3C staging data tools: seeder plan / apply / verify, catalogue release plan, backfill dry run / apply. Writes are separately approved. |
| `backend-production.example.ps1` | The production backend. Owner-authorised only; no production feature is enabled by the policy. |
| `frontend-staging-build.example.ps1` | A staging frontend build. |
| `frontend-production-build.example.ps1` | A production frontend build. Owner-authorised only. |

Variable reference and the release sequence: `docs/RELEASE_READINESS_RUNBOOK.md`.
