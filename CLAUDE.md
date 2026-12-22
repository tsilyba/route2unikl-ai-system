# CLAUDE.md — Route2UniKL

Permanent instructions for Claude Code and developers working in this repository.
Before starting any milestone, read:

- [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) — current baseline, known issues, roadmap and next milestone.
- [docs/FIRESTORE_BASELINE.md](docs/FIRESTORE_BASELINE.md) — Firestore security reference, deployment and rollback.

## Project

Route2UniKL is a major-selection support system for UniKL foundation programmes. Students
(SPM leavers or Form 4/5) register, enter SPM results manually (automatic OCR upload is temporarily
disabled), take an AI-generated assessment, and receive programme recommendations and a preparation plan.
An Admin module is being built one milestone at a time on `feature/admin-module`.

| Area | Technology / location |
|---|---|
| Frontend | React 19, Vite 8, Tailwind CSS 4, React Router 7, Firebase JS SDK 12 — `frontend/` |
| Backend API | FastAPI on Python 3.12 (venv `backend/.venv`), Firebase Admin SDK — `backend/` |
| Identity | Firebase Authentication, Email/Password. Admin = custom claim `admin: true` |
| Database | Cloud Firestore, project `route2unikl` — `firestore.rules`, `firebase.json` |
| RAG | Assessment retrieval (Student Batch 3): `services/programme_retrieval.py` — passages of the CURRENT active Firestore programmes (traceable passage IDs, content hashes); default deterministic lexical (BM25) retriever; optional isolated ChromaDB vector adapter (`ROUTE2UNIKL_ASSESSMENT_RETRIEVER=vector` + `ROUTE2UNIKL_RETRIEVAL_INDEX_PATH`, a separate development index; local cached MiniLM only, never downloaded; stale hits dropped). The legacy store `backend/chroma_db/` (built from the retired JSON) is protected and never opened at runtime (only `seed_chroma.py`, owner approval) |
| AI (backend) | Assessment (Student Batch 2): server-owned sessions `services/assessment_service.py`; exactly one provider from `ROUTE2UNIKL_ASSESSMENT_PROVIDER` + `ROUTE2UNIKL_ASSESSMENT_MODEL` (`services/assessment_providers.py`), **none by default**; no fallback chain or static questions; Gemini/Gemma via the Gemini API not permitted for students; `synthetic_demo` (labelled, emulator only). Questions are grounded in retrieved passages and must cite the retrieved programme IDs (`source_program_ids`). Keys only in `backend/.env` |
| AI (browser) | None. The browser never calls an OCR or AI provider; manual results entry always works |
| OCR (Student Batch 1B) | React → authenticated FastAPI (`routes/student_ocr.py`, `services/ocr_service.py`, `services/ocr_providers.py`), consent- and policy-gated. **Off for students and every cloud deployment:** no provider is permitted (Gemini's terms exclude under-18 use; the supervisor's provider decision and student consent do not change that). A local developer demonstration (`ROUTE2UNIKL_OCR_DEMO_MODE`, emulator mode only, listed developer uids, approved fictional fixtures only) is off by default. Needs Pillow from `backend/requirements-ocr.txt`. Developer harness `backend/scripts/ocr_dev/`: adults, fictional slips, owner-approved live runs only |
| Programme data | Firestore `programs` (authoritative; read by the backend). `frontend/src/assets/unikl_foundation_testplan.json` is no longer imported by the frontend (Student Batch 3); it remains a backend test fixture and the `seed_chroma.py` source |

## Responsibilities and trust boundaries

- **Firebase Auth** proves identity. Admin exists only as the custom claim `admin: true` (strict boolean).
- **Firestore (browser SDK)**: students access only their own `users`, `results` and `ai_assessments`
  documents, with exact payload shapes. `programs` is public read; no browser writes for anyone, Admin included.
  Since M5-2 the repository `firestore.rules` also require an active `account_access/{uid}` record (guard adopted;
  F-1), allow no browser `users` delete (F-3) and no browser `ai_assessments` write (F-2). **Not deployed**: the
  release needs the account-access backfill first (`docs/RELEASE_READINESS_RUNBOOK.md`).
- **FastAPI** verifies the Firebase ID token on every protected route (`backend/core/auth.py`:
  `get_current_user`, `require_admin`, `ensure_same_user`). The Admin SDK **bypasses Firestore rules**,
  so every backend route must authorize the caller itself. Every student-data route also uses
  `require_student_data_access` (`core/student_access.py`), which enforces the account-access record in EVERY mode
  since M5-2 (F-4; a missing record denies; an unreadable one answers 503). `require_admin` also reads the CURRENT
  status on every request (M5-2): the Auth account exists, is enabled and still holds `admin: true`, and its
  account-access record is active. Administrators therefore need an access record (provision it with the backfill
  or `provision_access_record`); removing the claim takes effect on the next request.
- **Environment policy** (`backend/core/environment_policy.py`, M5-2): which gated workflows exist per mode
  (recommendations/plans, admin catalogue writes incl. draft publication, account actions, registration,
  self-deletion; emulator: all; staging: only those listed in `ROUTE2UNIKL_STAGING_CAPABILITIES`; production: NONE
  by default) and the CORS allowlist (`ROUTE2UNIKL_CORS_ORIGINS`; required https origins in staging/production; never
  a wildcard). Development tools (OCR simulation, synthetic assessment, OCR demo) stay emulator-only.
  **Production (M6-4 P0A, FYP demonstration; uncommitted until the owner commits it):** the ONLY capability production
  may enable is `structured_recommendations`, and only when BOTH `ROUTE2UNIKL_PRODUCTION_CAPABILITIES` lists it AND
  `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled` (any other, unknown, empty or duplicated entry disables the whole
  list). Registration, account actions, self-deletion, admin catalogue writes and the development tools (OCR
  simulation, synthetic assessment, OCR demo) stay disabled in production whatever is configured. Emulator and
  staging modes refuse both production-only settings. `ROUTE2UNIKL_LOCAL_PRODUCTION=enabled` (exact value; production
  mode only; refused when a hosted-runtime variable such as `K_SERVICE`, `CLOUD_RUN_JOB` or `GAE_SERVICE` is present)
  marks the reviewed LOCAL production configuration: the CORS origins must then be exact loopback origins with a port.
- **AI providers** (OpenAI, Gemini, Ollama Cloud) are called only by FastAPI. Ollama Cloud uses
  `OLLAMA_API_KEY` from `backend/.env` as a Bearer token. The browser never calls a provider directly.
- **Frontend guards** (`ProtectedAdminRoute`, `hasAdminClaim`) are UX only, never authorization.
- **Recommendations** (Student Batch 3): `GET /api/me/recommendations` (`services/structured_recommendation.py`) and
  `GET /api/me/preparation-plan` (`services/preparation_plan.py`) are the only recommendation path, used by
  `Recommendation.jsx` / `PreparationPlan.jsx`; both need `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled` in every
  mode, plus, per mode: emulator nothing more; staging `structured_recommendations` listed in
  `ROUTE2UNIKL_STAGING_CAPABILITIES`; production (M6-4 P0A) `structured_recommendations` listed in
  `ROUTE2UNIKL_PRODUCTION_CAPABILITIES`; a missing or invalid mode never (404 otherwise; no fallback). The legacy `POST /api/assessment/recommend` is retired (410); the unrouted
  `services/recommendation_service.py` remains only as a test regression harness. Generative AI never decides
  eligibility, ranking or scores.
- **Assessment**: questions without answer keys reach the browser; the server scores submitted option indices once.
  Sessions record the provider and the model that answered; a provider failure is reported, never replaced. A synthetic
  demonstration score counts only in the local demonstration workflow (emulator mode and `synthetic_demo` configured),
  enforced on the server; an assessment taken for other interests is `stale` and not used.
- Client-supplied grades, `status: "verified"` and assessment answers/scores are self-asserted. Never treat them as trusted.

## Commands

| Task | Directory | Command |
|---|---|---|
| Frontend dev server, day-to-day (local emulators; the backend's CORS allows only port 5173) | `frontend/` | Set `VITE_ROUTE2UNIKL_ENV=emulator` (and `VITE_USE_FIREBASE_EMULATORS=true`), then `node .\node_modules\vite\bin\vite.js --host=127.0.0.1 --port=5173 --strictPort` (see "Frontend Firebase environment" below) |
| Frontend lint / build | `frontend/` | `npm run lint` · `npm run build` (M5-2: the build validates its configuration first and REFUSES to build without a valid `staging` or `production` configuration, including `VITE_ROUTE2UNIKL_API_BASE_URL`; emulator mode is dev-server only; examples in `docs/config-examples/`) |
| Frontend unit tests (Node test runner; no browser, Firebase or network) | `frontend/` | `node --test "src/**/*.test.js"` |
| Backend server, day-to-day (local emulators; frontend expects port 8000) | `backend/` (venv active) | Set `ROUTE2UNIKL_FIREBASE_MODE=emulator` and the emulator variables, then `python -m uvicorn main:app --host 127.0.0.1 --port 8000` (see "Backend Firebase mode" below) |
| Backend OCR dependency (Pillow; without it OCR reports itself unavailable and the OCR tests fail) | `backend/` | `.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt` |
| Backend tests (mocked: no network, AI or ChromaDB) | `backend/` | `python -m unittest discover -s tests -t . -v` |
| Firestore rules tests (local emulator, `demo-route2unikl`) | OUTSIDE the repository | `firebase emulators:exec --only firestore --project demo-route2unikl --config <repo>\firebase.json "node --test --test-reporter=spec <repo>\firestore-tests\rules.test.mjs"` (the `npm test` script does the same from `firestore-tests/`, which holds a log; use a config with another port while the day-to-day emulator runs on 8080) |
| Disposable integration tests (exit 0 only when every required module passes; 1 on any failure; 2 refused) | OUTSIDE the repository | `firebase emulators:exec --only auth,firestore --project demo-route2unikl-disposable --config <disposable firebase.json: Firestore 8181, Auth 9199, hub 4410> "<repo>\backend\.venv\Scripts\python.exe <repo>\backend\scripts\run_disposable_integration.py --report <file>"` (never the day-to-day emulator; `docs/RELEASE_READINESS_RUNBOOK.md` section 14) |
| Local staging (M6-3F; real staging Firebase; owner-approved runs only) | `backend/` + `frontend/` | Backend `--host 127.0.0.1 --port 8001` with `ROUTE2UNIKL_LOCAL_STAGING=enabled`; frontend dev server `--port=5174` with `VITE_ROUTE2UNIKL_LOCAL_STAGING=true` (never a build). Exact commands: docs/STAGING_ACCEPTANCE_PLAN.md section 6. Never on 8000/5173 |
| Local production (M6-4 P0A; REAL production Firebase `route2unikl`; not run yet; every run needs the owner's separate approval) | `backend/` + `frontend/` | Backend `python -m uvicorn main:app --host 127.0.0.1 --port 8002` with `ROUTE2UNIKL_FIREBASE_MODE=production`, `ROUTE2UNIKL_LOCAL_PRODUCTION=enabled` and `ROUTE2UNIKL_CORS_ORIGINS=http://localhost:5175,http://127.0.0.1:5175`; frontend dev server `node .\node_modules\vite\bin\vite.js --host=127.0.0.1 --port=5175 --strictPort` with `VITE_ROUTE2UNIKL_ENV=production`, `VITE_ROUTE2UNIKL_LOCAL_PRODUCTION=true`, `VITE_ROUTE2UNIKL_API_BASE_URL=http://127.0.0.1:8002` (never a build). Bind EXACTLY `127.0.0.1`: never `0.0.0.0`, a LAN or a public interface, and never `backend/Dockerfile`. Examples: `docs/config-examples/backend-production.example.ps1`. Never on 8000/5173/8001/5174 |
| Account-access backfill (dry run; `--apply` needs owner approval outside disposable emulators) | `backend/` | `python -m scripts.account_access_backfill --expect-project <id> [--report <file outside the repo>]` |

Rules tests need the Firebase CLI and Java. Keep `@firebase/rules-unit-testing` on 5.x while using Node 22.
Calling the assessment endpoint on a running backend consumes live AI quota.

### Backend Firebase mode (required since M3D-0A.2)

`ROUTE2UNIKL_FIREBASE_MODE` must be set explicitly; there is **no default**. A missing, blank or invalid value
(including different capitalisation or surrounding spaces) fails closed: the backend starts but does not
initialise Firebase, nothing connects, and every authenticated endpoint returns 503.

| Mode | Use | Requirements |
|---|---|---|
| `emulator` | **Day-to-day development and testing** (local Firebase emulators) | `ROUTE2UNIKL_EMULATOR_PROJECT_ID=demo-route2unikl`; `FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099`; `FIRESTORE_EMULATOR_HOST=127.0.0.1:8080`; `GOOGLE_APPLICATION_CREDENTIALS` unset; `GOOGLE_CLOUD_PROJECT` / `GCLOUD_PROJECT` unset or `demo-route2unikl`. Bind to `127.0.0.1`, never `0.0.0.0` |
| `staging` | The separate real Firebase project `route2unikl-staging` (M6-3B; fictional accounts only). **No staging backend deployed yet** (M6-3D prepared Cloud Run: `backend/Dockerfile`) | `ROUTE2UNIKL_STAGING_PROJECT_ID` (a valid project ID, never `route2unikl`, never `demo-…`) and EITHER `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH` (local; absolute, outside this repository: a staging service-account key or, since M6-3C, an impersonated-service-account ADC file whose target belongs to the staging project) OR, hosted (M6-3D), `ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE=attached` + `ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT` (the Cloud Run service's attached account, verified through the metadata server; never the inspector or migrator). Production accepts only its key and refuses both hosted settings; no emulator settings; no `GOOGLE_APPLICATION_CREDENTIALS`; `ROUTE2UNIKL_CORS_ORIGINS` required. Enables only the workflows listed in `ROUTE2UNIKL_STAGING_CAPABILITIES` (none by default) |
| `production` | The existing real project `route2unikl`. **Owner-authorized only; never the default development command** | `backend/serviceAccountKey.json`, whose `project_id` must be `route2unikl` (checked before initialisation); no emulator or staging settings; `ROUTE2UNIKL_CORS_ORIGINS` required (https origins; in local production exact loopback origins with a port). Enables NO gated workflow by default (M5-2 policy). M6-4 P0A optional settings: `ROUTE2UNIKL_PRODUCTION_CAPABILITIES` (may list only `structured_recommendations`, which also needs `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled`) and `ROUTE2UNIKL_LOCAL_PRODUCTION=enabled` (the owner's machine only, bound to `127.0.0.1`; refused on a hosted runtime). Registration, account actions, self-deletion and catalogue writes stay disabled |

Day-to-day backend start (emulator mode):

```powershell
# From backend/, in a NEW PowerShell window (values set with $env: persist for the whole session)
$env:ROUTE2UNIKL_FIREBASE_MODE = 'emulator'
$env:ROUTE2UNIKL_EMULATOR_PROJECT_ID = 'demo-route2unikl'
$env:FIREBASE_AUTH_EMULATOR_HOST = '127.0.0.1:9099'
$env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8080'
.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

The production start command is in [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) section 8 N and needs the owner's
approval each time. The local, untracked `HANDOFF.md` (section 6.2a) repeats it with handoff details.

### Frontend Firebase environment (required since M3D-0B.1)

`VITE_ROUTE2UNIKL_ENV` must be set explicitly; there is **no default**. It is validated before Firebase is initialised.
A missing, empty or invalid value (exact match only: no trimming, no case-folding) fails closed: the browser shows a
"Route2UniKL cannot start" page, Firebase is not initialised, and nothing falls back to another project. A Firebase
SDK failure after validation shows the same page with a generic message.

| Mode | Use | Requirements |
|---|---|---|
| `emulator` | **Day-to-day development** (local emulators, `demo-route2unikl`) | Vite dev server only, never a build. `VITE_USE_FIREBASE_EMULATORS` unset or exactly `true`; no staging variables. The production values in `frontend/.env` are ignored and never delivered to the browser |
| `staging` | The separate real Firebase project `route2unikl-staging`. **No staging build deployed yet** (M6-3D prepared Firebase Hosting: build into `frontend/dist-hosting`, never `frontend/dist`) | `VITE_ROUTE2UNIKL_STAGING_PROJECT_ID` (never `route2unikl`, never `demo-…`) and all six `VITE_STAGING_FIREBASE_*` values of that project, never filled from `VITE_FIREBASE_*`; optional public App Check site key `VITE_STAGING_APP_CHECK_SITE_KEY` (M6-3D; without it registration and profile completion fail closed); `VITE_USE_FIREBASE_EMULATORS` unset; `VITE_ROUTE2UNIKL_API_BASE_URL` (https origin) required. The UI offers the backend-managed account workflows; the backend's staging policy decides |
| `production` | The existing real project `route2unikl`. **Owner-authorized only; never the default development command** | The six `VITE_FIREBASE_*` values from `frontend/.env`, with the project exactly `route2unikl`; `VITE_ROUTE2UNIKL_API_BASE_URL` (https origin) required; `VITE_USE_FIREBASE_EMULATORS` and every staging variable unset. M6-4 P0A: NO registration path (the login page says new registration is unavailable; `/register` refuses to submit); existing accounts still sign in, students through the login access probe. This closes registration in the application only: Firebase Authentication's own sign-up API is a project setting that P0A does not change. Optional `VITE_ROUTE2UNIKL_LOCAL_PRODUCTION=true` (exact value): Vite dev server only (every build refuses it); the API address must then be a loopback origin with a port, e.g. `http://127.0.0.1:8002` |

Day-to-day frontend start (emulator mode):

```powershell
# From frontend/, in a NEW PowerShell window
$env:VITE_ROUTE2UNIKL_ENV = 'emulator'
$env:VITE_USE_FIREBASE_EMULATORS = 'true'
node .\node_modules\vite\bin\vite.js --host=127.0.0.1 --port=5173 --strictPort
```

Then open `http://127.0.0.1:5173`; the Firebase SDK's "Running in emulator mode" banner must appear.

- `$env:` values belong to that PowerShell window and the processes started from it after they were set. Vite reads
  them only when it starts: after changing one, stop the dev server and start it again. A server that is already
  running, or that was started in another window, keeps its old values.
- `--strictPort` stops Vite from silently moving to another port; the backend's CORS allows only port 5173.
- Set the selector in the terminal. **Never set `VITE_ROUTE2UNIKL_ENV` in `frontend/.env`**: that file is loaded in
  every mode, so the value would become a silent default.
- Finding L-B is resolved (M5-2): `vite build` validates the configuration before bundling and fails with the reason
  when the selector, the API address or any Firebase value is missing, invalid or emulator; the browser repeats the
  same validation. `VITE_ROUTE2UNIKL_API_BASE_URL` defaults to `http://localhost:8000` in emulator mode only.

The production frontend start command is in [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) section 8 O and needs
the owner's approval each time. Staging (`route2unikl-staging`, M6-3C) has placeholder start
commands in `docs/config-examples/`; starting a staging backend or build needs the owner's approval (M6-3D).

## Security rules (non-negotiable)

- Never authorize by email address or by the Firestore `role` field (it stores the student type `spm_leaver` / `form_4_5`).
- Admin features go through FastAPI endpoints protected by `require_admin`. Never give the Admin claim
  browser access to student collections or programme writes in `firestore.rules`.
- Identity comes from the verified token, never from a client-supplied user ID.
- Never return mock or fallback data to disguise an authentication or authorization failure.
- Never print, copy or commit credentials: `.env` files, `backend/serviceAccountKey.json`, API keys,
  tokens or user records. Documentation names environment variables, never their values.
- Never place provider credentials or other secrets in `VITE_*` variables. Since the M6-2 completion patch Vite exposes
  no variable by itself (`envPrefix` matches nothing): `vite.config.js` validates the complete environment in Node and
  hands the browser only the selected environment's variables (`frontend/src/utils/browserEnvironment.js`), so a staging
  bundle holds no production value and vice versa. Whatever is selected still reaches the browser: a new browser
  variable must be added to that selection deliberately, and must never be a secret. Provider keys belong only in
  `backend/.env`.
- The Firebase web configuration (`VITE_FIREBASE_*`, and the future `VITE_STAGING_FIREBASE_*`) is intentionally public. It identifies the Firebase
  project and is not a provider secret; access is controlled by Firebase Auth, `firestore.rules` and
  API-key restrictions. The App Check reCAPTCHA Enterprise SITE key (`VITE_STAGING_APP_CHECK_SITE_KEY`) is public too;
  App Check DEBUG tokens are never used in code, builds or Git (M6-3D).
- Hosted backend images (`backend/Dockerfile`) contain no credential: `backend/.gcloudignore` (what Cloud Build UPLOADS;
  `.dockerignore` does not govern the upload) and `.dockerignore` are allowlists, the runtime uses
  the attached service account, and no local ADC file, key or `.env` is ever copied into an image. Firebase Hosting
  deploys pass the predeploy guard (`frontend/scripts/verify-hosting-deploy.mjs`): a build deploys only to the project it
  was built for, and production Hosting deploys are locked in code.
- Any `firestore.rules` change follows the change procedure in [docs/FIRESTORE_BASELINE.md](docs/FIRESTORE_BASELINE.md).
- Local production (M6-4 P0A) binds both servers to EXACTLY `127.0.0.1` (backend `--host 127.0.0.1 --port 8002`,
  frontend `--host=127.0.0.1 --port=5175 --strictPort`). Never bind it to `0.0.0.0`, a LAN interface or a public
  interface: the CORS allowlist limits browser origins, not who can reach the API on the network. Never run local
  production from `backend/Dockerfile`: that image binds `0.0.0.0`, and a locally run container does not carry the
  hosted-runtime variables, so the reviewed hosted-runtime guard is not guaranteed there.

## Actions that require explicit owner approval every time

- Any deployment: `firebase deploy` (always with `--project route2unikl`; there is no `.firebaserc`), hosting, backend.
- Seeders and data scripts: `npm run seed`, `scripts/seedPrograms.js`, `scripts/uploadPrograms.js`,
  `backend/seed_chroma.py`, `scripts/build_master_json.py`, `backend/scripts/account_access_backfill.py` and
  `backend/scripts/catalogue_2027_release.py` and `backend/scripts/staging_seed.py` (M6-3C; `apply` writes fictional
  accounts and records to staging) against any project other than a disposable emulator (their dry runs
  against a cloud project count as cloud access too; the catalogue tool's production apply is locked in code).
- Live AI provider calls (the backend assessment endpoint and any future OCR endpoint).
- Starting the backend with `ROUTE2UNIKL_FIREBASE_MODE=production` or `staging` (it connects to real Firebase),
  including local production (M6-4 P0A).
- Starting the frontend with `VITE_ROUTE2UNIKL_ENV=production` or `staging` (the browser connects to real Firebase),
  including local production (M6-4 P0A).
- Registering or using an App Check debug token (local staging only; stored outside Git; revoked after testing).
- Admin SDK writes to production, setting custom claims, creating or deleting accounts.
- Signing in as, or impersonating, any account with privileged credentials or custom tokens.
- Destructive Git commands: `reset --hard`, `clean`, force-push, amending published commits.

## Milestone workflow

Work on one milestone at a time, in this order:

1. Inspect and plan.
2. Obtain owner approval of the plan. STOP until it is given.
3. Implement within the approved scope only.
4. Run the appropriate automated tests and report the results.
5. Obtain owner manual verification of the affected application behaviour, where applicable.
   Automated test results never replace owner verification. For documentation-only changes, the
   owner's review of the documents and the staged diff serves as manual verification.
6. Present the staged diff and the relevant Git status for final review. STOP.
7. Commit and push only after the owner replies with the exact phrase `VERIFIED — COMMIT THIS MILESTONE`.

Git rules:

- Stage explicit paths only. Never `git add .` or `git add -A`.
- Commit message style: `feat(admin): …`, `security(<area>): …`, `docs: …`.
- Never add `Co-Authored-By`, `Signed-off-by` or any AI-attribution trailer.
- Normal push only. No force-push, amend of published commits, merge or pull request without explicit permission.

## Preserve unrelated work

Never modify, stage, revert or delete: local changes to `.gitignore`, `backend/chroma_db/`,
`backend/.cache/`, any `.env` file, or service-account keys. Never modify or delete the local `scripts/node_modules/`
directory or its contents.
`backend/chroma_db/` and `backend/.cache/` are listed in `.gitignore` but already tracked, so Git still reports
their changes. Leave them unstaged. `scripts/node_modules/` was intentionally removed from the Git index by the
owner-approved cleanup C2A (`git rm -r --cached`, local files kept); it is now untracked and ignored, so it must not be
added back. It can be reinstalled with `npm ci` in `scripts/` from the tracked `scripts/package.json` and
`scripts/package-lock.json` (its scripts are disabled legacy seeders; running any of them still needs the owner's
approval).

## Windows environment notes

- PowerShell 5.1 `Set-Content -Encoding UTF8` writes a BOM that breaks `firestore.rules`. Write files with
  `[System.IO.File]::WriteAllText(path, text, (New-Object System.Text.UTF8Encoding($false)))`.
- `firebase emulators:exec` can leave the Firestore emulator (Java, port 8080) running. Stop it only after
  confirming its command line contains `cloud-firestore-emulator` and `demo-`.
- PowerShell 5.1 mangles quotes in native-command arguments: pass commit messages with `git commit -F <file>`.
- The Firebase CLI writes `firebase-debug.log` (and the Firestore emulator `firestore-debug.log`) in its working
  directory and deletes `firebase-debug.log` after a clean exit, destroying any existing log of that name (an untracked
  repository log was lost this way on 3 Dec 2026). Run every Firebase CLI command, even `--version` or `--help`, from a
  working directory outside the repository that holds no log to preserve. Where project configuration is needed, pass
  `--config <absolute path to firebase.json>` after verifying that path. This includes the rules tests: instead of
  `npm test` inside `firestore-tests/` (which holds a log), run the same `emulators:exec` command from an external
  directory with absolute `--config` and test-file paths. Never recreate or fabricate a lost log.
