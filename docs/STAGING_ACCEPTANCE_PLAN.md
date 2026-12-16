# Route2UniKL — Real Staging Firebase: Migration Rehearsal (M6-3E) and CRUD Acceptance (M6-3F)

Status (17 Dec 2026 MYT): **prepared; nothing executed.** Every cloud write (catalogue apply/rollback, backfill apply,
rules deploy, App Check configuration, CRUD mutations) needs the owner's separate approval at the time. Staging stays on
the free **Spark** plan; no billing, Cloud Run, Cloud Build, Artifact Registry or Hosting is used. Production is never
contacted. Public hosting (RELEASE_READINESS_RUNBOOK.md section 17) is deferred.

## 1. Roadmap (owner decision, 17 Dec 2026)

| Milestone | Scope | State |
|---|---|---|
| M6-3C | Staging seed (66 documents, 11 fictional accounts) and keyless credentials | committed `2d6f32c` |
| M6-3D | Hosting preparation (Cloud Run container, attached identity, Hosting guard, App Check, CORS fix) | conditionally accepted; deployment deferred; uncommitted (checkpoint: section 2) |
| **M6-3E** | Real staging catalogue migration + rollback rehearsal; account-access backfill; rules inspection and (approved) hardened rules | **prepared (section 4)** |
| **M6-3F** | Local React + FastAPI connected to REAL staging Firebase; complete CRUD and security acceptance (section 6–9) | **prepared** |
| M7 | Live AI provider and RAG validation (assessment generation, OCR policy) | later |
| Production migration | RELEASE_READINESS_RUNBOOK.md sections 9–10, separately approved | later |
| Public hosting and billing | section 17 of the runbook | deferred until the application is ready |

## 2. Checkpoint strategy for the uncommitted M6-3D work (no commit, stash or discard without approval)

An exact snapshot of the M6-3D working tree was saved OUTSIDE the repository before any M6-3E/F change
(`m63d.patch`, 38 files, plus SHA-256 list; it applies cleanly to the committed index `2d6f32c`).

Recommended (on the owner's approval, two commits, nothing pushed):
1. **Commit A — M6-3D**: `git apply --cached <m63d.patch>` stages EXACTLY the M6-3D content into the index without touching
   the working tree; review `git diff --cached`; commit `feat(hosting): prepare staging hosting, keyless runtime and App Check`.
2. **Commit B — M6-3E/F preparation**: the remaining working-tree changes (local-staging mode, release-tool writer
   identity, this plan, documentation), staged by explicit paths after review.
Alternative (simpler): one combined commit after M6-3F acceptance. Not recommended: the hosting preparation would then
be reviewed together with unrelated test-run changes.

## 3. Staging baseline (re-verified read-only, inspector, 17 Dec 2026)

`route2unikl-staging` / `(default)` / `asia-southeast1` / Spark. Seeder `verify`: **verified, complete** — programs 35,
users 7, results 6, ai_assessments 11, assessment_sessions 5, spm_results 2, account_access 0 (66 documents); 11
fictional accounts, exactly one administrator; seed plan fingerprint `d7f11961…4072`; catalogue `9ba7d591…` (original).
Expected migrated catalogue: `b2c34399…` (34 active + 1 archived). Neither the migration nor the backfill is applied.

## 4. M6-3E — exact procedure (each numbered WRITE step separately approved)

Prerequisites: PowerShell in `backend/`; a NEW evidence folder outside the repository (`m63e-<UTC timestamp>`)
(the seed evidence folders are never written to). Every command runs with this clean environment:

```powershell
Remove-Item Env:GOOGLE_APPLICATION_CREDENTIALS, Env:GOOGLE_CLOUD_PROJECT, Env:GCLOUD_PROJECT, Env:FIREBASE_AUTH_EMULATOR_HOST, Env:FIRESTORE_EMULATOR_HOST, Env:FIREBASE_STORAGE_EMULATOR_HOST, Env:FIREBASE_DATABASE_EMULATOR_HOST, Env:ROUTE2UNIKL_FIREBASE_MODE, Env:ROUTE2UNIKL_EMULATOR_PROJECT_ID, Env:ROUTE2UNIKL_STAGING_PROJECT_ID, Env:ROUTE2UNIKL_SERVICE_ACCOUNT_PATH, Env:ROUTE2UNIKL_STAGING_CAPABILITIES, Env:ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE, Env:ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT, Env:ROUTE2UNIKL_LOCAL_STAGING -ErrorAction SilentlyContinue
$P = 'route2unikl-staging'; $Db = '(default)'
$Insp = '<absolute path to the INSPECTOR ADC file, outside the repository>'
$Mig  = '<absolute path to the MIGRATOR ADC file, outside the repository>'
$MigSA = 'staging-migrator@route2unikl-staging.iam.gserviceaccount.com'
$InspSA = 'staging-inspector@route2unikl-staging.iam.gserviceaccount.com'
$Ev = '<new m63e evidence folder>'
```

| # | Step | Command / action | Expected |
|---|---|---|---|
| 1 | Project and database identity (read) | preflight `inventory.py` and `permissions.py migrator` (copies of the M6-3C scripts in the evidence folder) | `(default)`, Native, `asia-southeast1`, delete protection on; migrator exact, no admin/rules/IAM permission |
| 2 | Seed baseline (read) | `python -m scripts.staging_seed verify --mode staging --project $P --database $Db --credentials $Insp --report $Ev\02-baseline.json` | `verified`, complete, catalogue `9ba7d591…` |
| 3 | External backup (read) | Spark has no managed export. The release tool writes a LOSSLESS backup, verified by read-back, before its commit (step 5); the plan file (step 4) records every source update time; the seed itself is reproducible from the pinned fixtures | — |
| 4 | Migration plan (read) | `python -m scripts.catalogue_2027_release plan --mode staging --project $P --database $Db --credentials $Insp --plan-out $Ev\04-plan-1.json` | `planned`; 35 documents, 34 updates + 1 archive; source `9ba7d591…` |
| 5 | **Apply** (WRITE, approval) | `python -m scripts.catalogue_2027_release apply --mode staging --project $P --database $Db --credentials $Mig --expect-service-account $MigSA --plan $Ev\04-plan-1.json --approve-plan-fingerprint <fp of step 4> --confirm-project $P --confirm-database $Db --backup-dir $Ev\05-backup-1` | `committed_verified`; backup file and its SHA-256 printed |
| 6 | Independent check (read) | `plan` again with `$Insp` (`--plan-out $Ev\06-check.json`) | `already_migrated` (content = accepted catalogue) |
| 7 | Nothing else changed (read) | seeder `verify` with `$Insp` (`--report $Ev\07-verify.json`) | `conflict` with EXACTLY 35 reasons, all "document in programs differs" (every other collection and all accounts unchanged) |
| 8 | **Rollback** (WRITE, approval) | `python -m scripts.catalogue_2027_release rollback --mode staging --project $P --database $Db --credentials $Mig --expect-service-account $MigSA --backup <backup file of step 5> --approve-backup-sha256 <SHA of step 5> --confirm-project $P --confirm-database $Db` | `rolled_back_verified` |
| 9 | Restoration (read) | seeder `verify` with `$Insp` (`--report $Ev\09-verify.json`) | `verified`, complete: the original catalogue `9ba7d591…` and the whole seed exactly |
| 10 | Fresh plan (read) | `plan` with `$Insp` (`--plan-out $Ev\10-plan-2.json`; new update times after the rollback) | `planned` |
| 11 | **Re-apply** (WRITE, approval) | as step 5 with `--plan $Ev\10-plan-2.json`, `--backup-dir $Ev\11-backup-2` | `committed_verified` |
| 12 | Final catalogue (read) | as steps 6 and 7 | `already_migrated`; only the 35 programmes differ from the seed |
| 13 | Backfill dry run (read) | `$env:ROUTE2UNIKL_FIREBASE_MODE='staging'; $env:ROUTE2UNIKL_STAGING_PROJECT_ID=$P; $env:ROUTE2UNIKL_SERVICE_ACCOUNT_PATH=$Insp;` `python -m scripts.account_access_backfill --expect-project $P --expect-service-account $InspSA --report $Ev\13-backfill-dry.json` | 11 × `create_missing_record` (all active, 1 administrator), no issue, not ready (exit 3) |
| 14 | **Backfill apply** (WRITE, approval; a new window with `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH=$Mig`) | `python -m scripts.account_access_backfill --expect-project $P --apply --confirm-project $P --expect-service-account $MigSA --report $Ev\14-backfill-apply.json` | created 11, failed 0 |
| 15–16 | Verify (read; inspector window) | dry run again (`--report $Ev\16-backfill-verify.json`) | 11 × `consistent`; `ready_for_hardened_rules: true` (exit 0) |
| 17 | Rules inspection and preservation (owner, console; section 5) | read and save the published rules | recorded outside the repository |
| 18 | **Hardened rules** (WRITE, approval; owner's Firebase CLI from OUTSIDE the repository) | `firebase deploy --only firestore:rules --project route2unikl-staging --config <absolute path>\firebase.json --dry-run`, then without `--dry-run` | console shows the repository rules (compare the SHA-256 of the published text with `firestore.rules`) |

Rollback: catalogue — step 8 itself (rehearsed); backfill — additive (delete only listed records if needed); rules —
republish the saved ruleset (console → Rules → history). `SHA256SUMS.txt` for the evidence folder at the end.

## 5. Firestore rules inspection (owner, console; the staging identities cannot read rules)

The inspector holds no `firebaserules.*` permission (tested read-only, 17 Dec 2026), and the owner's account is never
used silently. Console steps:
1. Firebase console → project **route2unikl-staging** (check the project ID) → **Firestore Database → Rules**.
2. Read the published rules and the publish date. **Unsafe** if any rule allows reads or writes to everyone (for example
   `allow read, write: if true;` or the test-mode date rule `request.time < timestamp.date(...)`).
3. Preserve: copy the full rules text into a new file outside the repository (e.g. the m63e evidence folder,
   `staging-rules-before.txt`) and note the date shown in the rules history. Change nothing.
4. Report: "open / test-mode", "deny-all (locked mode)" or "other". If open: approve publishing the repository's hardened
   rules only after backfill step 16 is ready; if the data must be protected sooner, a temporary deny-all ruleset (no
   browser access at all; the backend is unaffected) is the safe interim, as a separately approved change.

## 6. Local stack connected to REAL staging (M6-3F)

Ports (checked free, 17 Dec 2026): emulator frontend 5173 and backend 8000 (unchanged, running); **local-staging
frontend 5174, backend 8001**. Nothing in the emulator workflow changes; the two stacks share no environment variables
(separate PowerShell windows) and no Vite dependency cache (`node_modules/.vite-local-staging`).

Local staging mode (M6-3F code): backend `ROUTE2UNIKL_LOCAL_STAGING=enabled` (staging mode + a credential FILE + the
pinned runtime identity; changes ONLY the CORS rule to exact loopback origins with a port); frontend
`VITE_ROUTE2UNIKL_LOCAL_STAGING=true` (Vite dev server only — every build refuses it; changes ONLY the API address rule
to a loopback origin and enables the App Check debug provider when a debug token is configured). Hosted staging and
production keep https-only rules; emulator and production refuse both settings.

**Backend (new PowerShell window, `backend/`):**
```powershell
Remove-Item Env:GOOGLE_APPLICATION_CREDENTIALS, Env:GOOGLE_CLOUD_PROJECT, Env:GCLOUD_PROJECT, Env:FIREBASE_AUTH_EMULATOR_HOST, Env:FIRESTORE_EMULATOR_HOST, Env:ROUTE2UNIKL_EMULATOR_PROJECT_ID, Env:ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE, Env:ROUTE2UNIKL_ASSESSMENT_PROVIDER, Env:ROUTE2UNIKL_ASSESSMENT_MODEL, Env:ROUTE2UNIKL_ASSESSMENT_RETRIEVER, Env:ROUTE2UNIKL_RETRIEVAL_INDEX_PATH, Env:ROUTE2UNIKL_OCR_PROVIDER, Env:ROUTE2UNIKL_OCR_DEMO_MODE, Env:ROUTE2UNIKL_OCR_DEMO_FIXTURES, Env:ROUTE2UNIKL_OCR_DEMO_DEVELOPER_UIDS -ErrorAction SilentlyContinue
$env:ROUTE2UNIKL_FIREBASE_MODE = 'staging'
$env:ROUTE2UNIKL_STAGING_PROJECT_ID = 'route2unikl-staging'
$env:ROUTE2UNIKL_SERVICE_ACCOUNT_PATH = '<absolute path to the RUNTIME identity ADC file, outside the repository>'
$env:ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT = 'staging-runtime@route2unikl-staging.iam.gserviceaccount.com'
$env:ROUTE2UNIKL_LOCAL_STAGING = 'enabled'
$env:ROUTE2UNIKL_CORS_ORIGINS = 'http://localhost:5174,http://127.0.0.1:5174'
$env:ROUTE2UNIKL_REGISTRATION_BOT_PROTECTION = 'app_check'
$env:ROUTE2UNIKL_STAGING_CAPABILITIES = 'account_actions,admin_catalogue_writes,structured_recommendations,self_deletion'
$env:ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS = 'enabled'
.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8001
```
The startup lines must read `mode: staging (LOCAL STAGING …)`, `Allowed browser origins: 2`, the four capabilities and
`Firebase successfully connected!`. `registration` is added to the capability list only after App Check works (section 7);
profile completion belongs to the same capability.

**Frontend (new PowerShell window, `frontend/`):**
```powershell
Remove-Item Env:VITE_USE_FIREBASE_EMULATORS, Env:VITE_STAGING_APP_CHECK_SITE_KEY, Env:VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN -ErrorAction SilentlyContinue
$env:VITE_ROUTE2UNIKL_ENV = 'staging'
$env:VITE_ROUTE2UNIKL_LOCAL_STAGING = 'true'
$env:VITE_ROUTE2UNIKL_API_BASE_URL = 'http://127.0.0.1:8001'
$env:VITE_ROUTE2UNIKL_STAGING_PROJECT_ID = 'route2unikl-staging'
$env:VITE_STAGING_FIREBASE_PROJECT_ID = 'route2unikl-staging'
$env:VITE_STAGING_FIREBASE_AUTH_DOMAIN = '<staging auth domain>'
$env:VITE_STAGING_FIREBASE_STORAGE_BUCKET = '<staging storage bucket>'
$env:VITE_STAGING_FIREBASE_MESSAGING_SENDER_ID = '<staging project number>'
$env:VITE_STAGING_FIREBASE_APP_ID = '<staging web app ID>'
$env:VITE_STAGING_FIREBASE_API_KEY = '<staging web API key: type it in your own window>'
# Only after section 7 (App Check) is set up:
# $env:VITE_STAGING_APP_CHECK_SITE_KEY = '<reCAPTCHA Enterprise site key>'
# $env:VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN = '<App Check debug token, never shared>'
node .\node_modules\vite\bin\vite.js --host=127.0.0.1 --port=5174 --strictPort
```
Open **http://localhost:5174** (`localhost` is an authorised domain of the staging Auth configuration). Filled copies
with the real public values live outside Git (`m63c-staging-config-local`). `frontend/.env` and `frontend/dist` are not
used or changed; the dev server never delivers a production value.

## 7. App Check for local development (no billing)

reCAPTCHA cannot attest `localhost` (its key must never list localhost), so local registration uses Firebase's
official **debug provider**: the frontend sets the registered debug token only in local staging (dev server), the
App Check service exchanges it for a normal App Check token, and the backend verifies it with the Admin SDK exactly as in
production. There is no backend bypass.

Owner steps (separately approved; Spark is sufficient; App Check enforcement stays OFF):
1. Firebase console → route2unikl-staging → **App Check → Apps** → the web app → **reCAPTCHA Enterprise** → create / select
   a key with the domains `<staging-project-id>.web.app` and `<staging-project-id>.firebaseapp.com` (never localhost) → Save.
2. Same app → ⋮ → **Manage debug tokens → Add debug token**: name `local-staging-<your name>`, generate; copy the value
   into your local untracked frontend script only (never chat, Git, `frontend/.env` or a screenshot).
3. Set `VITE_STAGING_APP_CHECK_SITE_KEY` and `VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN` in the frontend window; add
   `registration` to the backend capability list; restart both.
4. Revoke after testing: App Check → Apps → ⋮ → Manage debug tokens → delete the token; remove it from the local script.

Until then registration and profile completion stay unavailable (the browser refuses to send without a token; the
backend requires `app_check`). Existing fictional accounts cover every other workflow.

## 8. Acceptance matrix (based on the implemented routes and pages)

Accounts: `admin` (administrator), `s1`–`s7` (students with profiles; `s1`, `s4`, `s6` hold legacy verified/OCR results;
`s3` owns the 5 legacy sessions), `n1`–`n3` (no profile); passwords in the passwords file outside the repository.
Disposable accounts for destructive tests: `r2u-staging-crud-<nn>@example.test`, created through registration once App
Check works. "Fb" = verification in the Firebase console (Firestore document / Authentication user) or with the
read-only inspector tools. Every row records: ID · module · operation · preconditions · steps · expected · actual ·
Firebase verification · pass/fail · evidence reference · cleanup.

**Preconditions for all rows:** M6-3E steps 1–16 done (migrated catalogue, 11 access records), hardened rules deployed
(step 18), local stack running (section 6).

### Student module

| ID | Operation (route / page) | Account | Steps | Expected | Fb verification | Cleanup |
|---|---|---|---|---|---|---|
| S-01 | Login (Auth + access probe `users/{uid}` get) | s1 | sign in at /login | dashboard; no error | Auth last sign-in updated | none |
| S-02 | Login without profile | n1 | sign in | prompt to complete the profile | no `users/n1` | none |
| S-03 | Profile completion `POST /api/account/complete-profile` | n1 | complete name + type (**needs App Check**) | 201; dashboard | `users/n1` created with Auth email | documented baseline change (n1 gets a profile) |
| S-04 | Registration `POST /api/account/register` | new disposable | register (**App Check**) | 201, login works | Auth user + `users` + `account_access` (active) created | delete via A-07 |
| S-05 | Profile read / update (Profile page; browser `users` get/update) | s2 | change the name, reload | persisted after refresh | `users/s2.name` changed; nothing else | restore the name |
| S-06 | Academic profile read `GET /api/me/academic-profile` | s1 | open academic profile | legacy results shown as needing reconfirmation | `results/s1` unchanged | none |
| S-07 | Academic profile create `PUT /api/me/academic-profile` | s5 (no results) | enter subjects, save, reload | saved, persisted | `results/s5` with `academicProfile` | documented change (s5 gains results) |
| S-08 | Academic profile update `PUT` | s5 | change one grade, reload | persisted; revision increases | `results/s5` updated | none |
| S-09 | Legacy reconfirmation `PUT` | s1 | confirm legacy results | current profile; original archived | `results/s1` current; `legacy_archive/s1` holds the original | documented change (fixture keeps the original) |
| S-10 | Subject reference `GET /api/me/academic-reference` | s2 | open subject list | subjects listed | none | none |
| S-11 | Catalogue `GET /api/programs`, `/{id}`; AllPrograms page (browser `programs` read) | s2 | list, open one | 34 active; archived absent | migrated `programs` | none |
| S-12 | Eligibility and recommendations `GET /api/me/recommendations` | s7 (current profile from S-07-like entry) or s5 | open recommendations | explained, ranked; no AI | reads only | none |
| S-13 | Preparation plan `GET /api/me/preparation-plan` (+ browser `users` progress update) | s5 | open plan, complete | plan shown; progress persisted | `users/s5.currentStep` | none |
| S-14 | Assessment `GET /api/assessment/current`, `POST /start` | s2 | open assessment | "not configured" (503); legacy sessions untouched | no new `assessment_sessions` | **live generation pending M7** |
| S-15 | OCR `GET /api/me/ocr/status` | s2 | open upload | OCR unavailable; manual entry works | none | **pending M7 / never for students** |
| S-16 | Announcements `GET /api/announcements` | s2 | dashboard | published only | — | none |
| S-17 | Self-deletion `POST /api/account/delete` | disposable (S-04) | delete own account | signed out; cannot log in | Auth user gone; `users`, `results`, `ai_assessments`, legacy sessions, `spm_results`, `legacy_archive` removed; `account_access` = `deleted` | none (tombstone kept) |

### Admin module

| ID | Operation (route) | Steps | Expected | Fb verification | Cleanup |
|---|---|---|---|---|---|
| A-01 | Admin login `GET /api/admin/verify`, `/api/auth/me` | sign in as admin | admin console | claim `admin: true` | none |
| A-02 | Dashboard `GET /api/admin/dashboard` | open | counts: 10 students, legacy sessions reported separately, legacy assessments as legacy | reads only | none |
| A-03/04 | Users `GET /api/admin/users`, `/{uid}`, `/{uid}/access` | list, open s1 | all fictional accounts; s1 detail with legacy notes | — | none |
| A-05 | Disable `POST /api/admin/users/{uid}/disable` | disable n3 | n3 cannot sign in or use the API | Auth disabled; `account_access/n3` disabled | A-06 |
| A-06 | Enable `POST /enable` | enable n3 | n3 signs in again | Auth enabled; record active (new session boundary) | documented change |
| A-07 | Delete `POST /api/admin/users/{uid}/delete`; `GET /api/admin/account-operations/incomplete-deletions` | delete a disposable account | removed; no incomplete deletion | Auth user and student documents gone; tombstone | none |
| A-08 | Catalogue admin `GET /api/admin/programs`, `/{id}`, `/reference-data`, `/api/admin/criteria`, `/api/admin/resources` | open | 35 (34 active, 1 archived) | — | none |
| A-09 | Draft create `POST /api/admin/programme-drafts` (+ `/template`) | create fictional draft `Z9x` | draft saved | `programme_drafts/{id}` + audit | A-12 or publish/archive |
| A-10 | Draft edit `PUT /{draft_id}`, `POST /eligibility-check` | edit, check | saved; check result | draft updated | — |
| A-11 | Publish `POST /{draft_id}/publish` | publish | new programme listed to students | new `programs` doc, code claim, audit | archive it (A-14) |
| A-12 | Withdraw `POST /{draft_id}/withdraw` | second fictional draft | withdrawn | draft state + audit | none |
| A-13 | Programme update `PATCH /details`, `PUT /intakes`, `/resources`, `/eligibility` (+ `/check`) | edit the published fictional programme | persisted after reload | `programs/{id}` + audit | none |
| A-14 | Archive `POST /archive`; A-15 reactivate `POST /reactivate` | archive, then reactivate, then archive again | hidden from students when archived | status + audit | leave the fictional programme archived |
| A-16 | Audit `GET /api/admin/programs/{id}/audit`, `/api/admin/audit` | open | every action above recorded | audit documents | none |
| A-17 | Announcement create `POST /api/admin/system/announcements` | create draft | saved, not public | document + audit | archive |
| A-18/19 | List `GET`, update `PUT /{id}` | edit | persisted | updated + audit | — |
| A-20 | Publish / archive `POST /{id}/{action}` | publish, check public list, archive | visible only while published | status + audit | archived |
| A-21 | System info `GET /api/admin/system/info` | open | environment staging, no secret | — | none |

### Security

| ID | Check | Expected |
|---|---|---|
| X-01 | No token on `/api/me/*`, `/api/admin/*` | 401 |
| X-02 | Student token on `/api/admin/*` | 403 |
| X-03 | Student reads another student: browser `users/{other}` get; `/api/admin/users/{other}` | denied / 403 |
| X-04 | Student changes `role`, writes `account_access` or a claim (browser) | denied (rules); no claim endpoint exists |
| X-05 | Disabled account (A-05) with a still-valid ID token | 403 on student data; refresh refused |
| X-06 | Deleted account (S-17 / A-07) | sign-in fails; old token refused |
| X-07 | Browser writes to `programs`, `account_access`, `ai_assessments`, `announcements`, `programme_drafts` | denied |
| X-08 | Missing access record: before backfill step 14, `GET /api/me/academic-profile` with s1's token (local backend only) | 403, fail closed |
| X-09 | Registration without / with an invalid App Check token | 403 `REGISTRATION_VERIFICATION_FAILED` |
| X-10 | Token of another project (an emulator-issued token) to the local staging backend | 401 |
| X-11 | Production unreachable: staging processes hold no production setting (startup lines; the frontend refuses production values) | confirmed |
| X-12 | CORS from another origin (e.g. http://localhost:5173 to port 8001) | refused |
| X-13 | Registration rate limit (6th attempt within an hour from one client) | 429; restart resets (per-process limit) |

**AI-dependent (pending M7):** assessment question generation and scoring of new sessions, OCR reading, RAG. Not tested
with synthetic outputs in cloud staging (the synthetic provider is emulator-only by policy).

## 9. Evidence, cleanup and quota

- Evidence: one sanitised record per row (ID, actual result, pass/fail, the Firestore document path or Auth user
  reference as a 12-character uid digest, screenshot names without personal data). No password, token, debug token or
  credential content. Store outside the repository with `SHA256SUMS.txt`.
- Cleanup: targeted only (disposable accounts deleted through the app; the fictional programme and announcement left
  archived). No bulk reset. Documented baseline changes: n1 profile (S-03), s5 results (S-07/08), s1 reconfirmed
  (S-09), s2 name restored (S-05), n3 disabled/enabled (A-05/06). The original seed stays reproducible from the pinned
  fixtures and evidence.
- Spark quota (50,000 reads, 20,000 writes, 20,000 deletes per day): M6-3E ≈ 1,300 reads (seeder verifications ≈ 135
  each incl. collection listings), ≈ 120 writes, 0 deletes. M6-3F ≈ 10,000–15,000 reads (the dashboard and catalogue
  pages read all 35 programmes; the admin dashboard reads every collection), ≈ 300 writes, ≈ 50 deletes;
  Authentication email/password operations are free. Spread M6-3F over two days if it is repeated, and avoid reloading
  the admin dashboard needlessly.
