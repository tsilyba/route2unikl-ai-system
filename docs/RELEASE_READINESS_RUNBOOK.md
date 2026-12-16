# Route2UniKL — Staging and Production Readiness Runbook (M5-2)

Status (16 Dec 2026): **accepted and committed (M5-2); prepared and verified locally only.** No staging project exists and nothing has been deployed.
Production Firebase was contacted once, strictly read-only, for the M6-1 inspection on 16 Dec 2026 (section 9). Every step below that touches a cloud project needs the
owner's explicit approval at the time (CLAUDE.md, "Actions that require explicit owner approval").

## 1. Environments

| | Emulator (development) | Staging (future, M3D-1) | Production (`route2unikl`) |
|---|---|---|---|
| Backend `ROUTE2UNIKL_FIREBASE_MODE` | `emulator` | `staging` | `production` |
| Firebase project | `demo-route2unikl` (demo-) | `ROUTE2UNIKL_STAGING_PROJECT_ID` — never `route2unikl`, never `demo-…` | exactly `route2unikl` (checked against the key) |
| Credentials | none (emulator) | `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH`, absolute, outside the repository | `backend/serviceAccountKey.json` (not committed) |
| Emulator settings | required (loopback) | refused | refused |
| CORS (`ROUTE2UNIKL_CORS_ORIGINS`) | optional; default `http://localhost:5173`, `http://127.0.0.1:5173` | **required**, exact `https://` origins | **required**, exact `https://` origins |
| Gated workflows | all (recommendations also need `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled`) | **none** unless listed in `ROUTE2UNIKL_STAGING_CAPABILITIES` | **none** (blocked pending an authorised release) |
| Frontend `VITE_ROUTE2UNIKL_ENV` | `emulator` (dev server only; builds refused) | `staging` (`--mode staging` build) | `production` build |
| Frontend API (`VITE_ROUTE2UNIKL_API_BASE_URL`) | optional; default `http://localhost:8000` | **required** `https://` origin | **required** `https://` origin |
| Frontend Firebase config | fixed demo config | the six `VITE_STAGING_FIREBASE_*` + `VITE_ROUTE2UNIKL_STAGING_PROJECT_ID` | the six `VITE_FIREBASE_*` (from `frontend/.env`) |

Placeholder examples: `docs/config-examples/`. Nothing silently defaults to production: a missing or invalid mode
initialises nothing (backend: 503 on every authenticated endpoint, no CORS origin; frontend: build refused, or the
"cannot start" page).

### Gated workflows (backend `core/environment_policy.py`)

| Capability | Routes | Staging list name |
|---|---|---|
| Recommendations and preparation plans | `GET /api/me/recommendations`, `/api/me/preparation-plan` | `structured_recommendations` (+ the flag) |
| Admin catalogue writes (programmes, drafts incl. publication, announcements) | admin write routers | `admin_catalogue_writes` |
| Admin account actions (disable, enable, delete) | `/api/admin/users/{uid}/…`, `/api/admin/account-operations/…` | `account_actions` |
| Trusted registration (creates the account-access record) | `POST /api/account/register` | `registration` |
| Student self-service deletion | `POST /api/account/delete` | `self_deletion` |
| OCR simulation, synthetic assessment, OCR demonstration | development tools | never (emulator only) |

An unknown, duplicated or development-only name in `ROUTE2UNIKL_STAGING_CAPABILITIES` disables the whole list. The
variable is refused by emulator and production modes. Every enabled capability also requires Firebase to be
initialised in the same mode (`firebase_ready_for`). The backend prints the mode, the enabled capabilities, the number
of allowed origins and every configuration problem at startup (names only, never values).

## 2. Security rules (F-1, F-2, F-3) — prepared, not deployed

`firestore.rules` now contains the account-access guard (`isActiveOwner`: an active, well-formed
`account_access/{uid}` record and a session newer than `sessionsValidAfter`), no browser delete of `users` (F-3) and no
browser write of `ai_assessments` (F-2). Tests: `firestore-tests/rules.test.mjs` (107 tests; negative controls in
section 18 and the inventory). The backend enforces the same account status on every student-data route in every mode
(F-4, `core/student_access.py`).

**Lock-out risk:** with these rules (and this backend), any account WITHOUT an active record loses access to its own
documents — including administrators' own `users` documents and every student registered through the old browser
registration. The backfill (section 3) must be applied and verified first.

**Coupled change:** production browser registration (`Register.jsx`, the `browserRegistration` capability) writes the
first `users` document from the browser; under the guard that create needs an account-access record that only the
backend can provision. The production release must therefore switch production to the backend registration (enable
the `registration` capability for production in a reviewed policy change) in the SAME release as the rules, or new
registrations will fail.

## 3. Account-access backfill (`backend/scripts/account_access_backfill.py`)

1. **Backup (owner).** Export Firestore (`gcloud firestore export` to a bucket the owner controls) and record the
   currently published rules outside Git (FIRESTORE_BASELINE.md §6). Nothing in the backfill deletes or overwrites.
2. **Dry run** (read-only), from `backend/` with the target project's backend environment:
   `python -m scripts.account_access_backfill --expect-project <project-id> --report <new file outside the repo>`
   It lists every Firebase Authentication account (paged), every `account_access` record and every `users` document,
   and reports counts by category: `create_missing_record`, `consistent`, `inconsistent_record`, `malformed_record`,
   `deletion_in_progress`, `record_without_auth_account`, `deleted_tombstone`, `profile_without_auth_account`.
   References are 12-character SHA-256 digests of uids (no email, name or token). Exit 0 = ready, 3 = not ready.
3. **Review** the report with the owner: inconsistent, malformed and orphaned items are never changed automatically.
   A record `active` while Auth is disabled can be downgraded with the existing downgrade-only reconciliation; a record
   `disabled` while Auth is enabled stays disabled until an administrator re-enables the account (no automatic
   reactivation); malformed records need a person.
4. **Apply** (owner-approved): add `--apply --confirm-project <project-id>`. Each missing record is created with one
   create-only write (`provision_access_record`), state from Firebase Authentication at that moment (`active` or
   `disabled`); no privilege is written; an existing record is never touched; a re-run creates nothing.
5. **Verify:** run the dry run again; it must report `ready_for_hardened_rules: true` (exit 0) before the rules or a
   backend with the F-4 check serve that project.
6. **Rollback:** the backfill only adds records, which have no effect until the hardened rules / backend are deployed.
   To undo it, delete exactly the records listed as created in the apply report (owner-approved, Admin SDK), or leave
   them (harmless). If the hardened rules were deployed and lock out legitimate users, redeploy the previous rules
   (FIRESTORE_BASELINE.md §6) and the previous backend, then fix the records and repeat.

Rehearsed on a disposable emulator (`integration_tests/test_account_access_backfill_emulator.py`): dry run writes
nothing; apply needs the exact confirmation; three records created (`active`, `disabled`, administrator `active`);
existing and inconsistent records unchanged; re-run creates nothing; browser access restored for the backfilled
student and administrator; readiness after the downgrade-only reconciliation.

## 4. Coordinated release sequence (staging first, then production)

1. Staging project created by the owner (M3D-1); fictional accounts only.
2. Staging Firestore seeded from the reviewed catalogue through the approved migration tooling (CATALOGUE_2027_MIGRATION.md).
3. Backend deployed to staging (HTTPS hosting; `ROUTE2UNIKL_CORS_ORIGINS` = the staging frontend origin;
   `ROUTE2UNIKL_STAGING_CAPABILITIES` as agreed; no assessment provider).
4. Backfill dry run → review → apply → verify (section 3) in staging.
5. Rules dry run and deploy to staging (`firebase deploy --only firestore:rules --project <staging> --dry-run`, then
   without `--dry-run`), run from outside the repository with `--config`.
6. Frontend staging build (`npm run build -- --mode staging`, values from `docs/config-examples/`) deployed to staging
   hosting.
7. Staging verification: the M5-1/M5-2 integration matrix with fictional accounts (sign-in, disabled/re-enabled and
   deleted accounts, recommendations, preparation plans, admin edits, publication, announcements).
8. Production (each step owner-authorised): Firestore export and rules backup → catalogue migration (approved plan) →
   backfill dry run, review, apply, verify → backend with the production policy change (production registration on
   the backend) → rules deploy → frontend production build → smoke tests → FIRESTORE_BASELINE.md evidence.
   Rollback order: frontend, rules (previous version), backend; the backfill records may stay.

## 5. Prerequisites for a read-only inspection of a cloud Firebase project

Only with the owner's explicit approval, for a named project, at a named time:
- the project ID and who approved the inspection; a service-account key for THAT project with read-only roles
  (`Firebase Authentication Viewer`, `Cloud Datastore Viewer`) stored outside the repository;
- the backend environment for that mode (staging: `ROUTE2UNIKL_STAGING_PROJECT_ID` + `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH`;
  production: `backend/serviceAccountKey.json`), no emulator variables, no `GOOGLE_APPLICATION_CREDENTIALS`;
- only the backfill dry run (`--expect-project <id>`, no `--apply`) with `--report` outside the repository; the report
  contains counts and uid digests only;
- no backend server started for students, no rules deploy, no writes.

## 6. Administrator provisioning and privilege removal (M5-2, finding F-4)

Every administrator request (`require_admin`, `backend/core/auth.py`) checks, on EVERY request and without caching:
a valid, non-revoked ID token carrying `admin: true`; the Firebase Authentication account still exists (else 401)
and is enabled (else 403); the account STILL holds `admin: true` now (else 403); an active, well-formed
`account_access/{uid}` record (missing, malformed, disabled → 403; deleting/deleted → 403 `ACCOUNT_DELETED`; a session
older than `sessionsValidAfter` → 401 `SESSION_TOO_OLD`). Status that cannot be read → 503 (`AUTH_SERVICE_UNAVAILABLE`
or `ACCOUNT_STATUS_UNAVAILABLE`), never allowed. The Firestore rules give the admin claim no browser privilege.

**Provisioning an administrator** (owner-approved; Admin SDK, outside the browser):
1. Create (or choose) the Firebase Authentication account; it must be enabled.
2. Create its account-access record with the create-only service: run the backfill dry run, then
   `--apply --confirm-project <id>` (or `services.account_access_service.provision_access_record(uid)` from an approved
   script). Never write the record by hand.
3. Set the custom claim exactly `{"admin": true}` (a strict boolean) with the Admin SDK.
4. The person signs out and in again, so their new ID token carries the claim.
5. Verify: `GET /api/admin/verify` answers 200; the backfill dry run reports the account as consistent.

**Removing administrator privileges** (immediate since M5-2):
1. Remove the claim (`set_custom_user_claims(uid, {})` or without `admin`). The next admin request is refused (403),
   even with an earlier, unexpired token that still carries `admin: true`.
2. Revoke refresh tokens (`revoke_refresh_tokens(uid)`) so no new token is issued from the old session.
3. If the person must lose all access: disable the Firebase Authentication account (immediate 403 on every endpoint),
   and, for student-data and browser access, the account-access record follows through the normal workflows.
   Administrators cannot disable or delete other administrators through the student account-management workflow
   (`ADMIN_TARGET_FORBIDDEN`); that is done by the owner with the Admin SDK or the Firebase Console.
4. Record the change (who, when, why) outside the application.

**Release dependency:** every administrator account needs an active account-access record BEFORE a backend with this
check serves that project (the backfill provisions it). The local emulator's administrator was backfilled on
11 Dec 2026 (`m52-backfill-evidence-20261211T182516`).

## 7. Migration data exclusions

- The fictional programme draft **Z98** (created in the local emulator during M5-2 UAT, never published) and every
  other fictional or test record (synthetic students, test announcements, disposable-emulator fixtures) must never be
  included in staging or production migration data. Cloud catalogues are seeded only from the reviewed catalogue
  through the approved migration tooling, never from an emulator export.
- The local working emulator data is `route2unikl-emulator-data/current-m52-20261212T000736`; the older `current`
  directory is a 4 Dec snapshot and must not be imported.

## 8. Remaining blockers (see PROJECT_STATUS.md section 8 AV / AV.3)

At M5-2 acceptance (16 Dec 2026): cloud staging not established; production capability activation blocked; cloud
account-access backfill not executed; production registration safeguards and a coordinated release needed; hosting,
HTTPS and monitoring outstanding; live assessment provider and RAG generation unverified; catalogue source
verification, T101 and MIMET-2 unresolved; physical-device testing outstanding; fictional Z98 (withdrawn), synthetic
accounts, test announcements (archived) and all other UAT records excluded from cloud migration.


No staging project; no approved assessment provider and live RAG unverified; provisional/incomplete catalogue rules,
T101 and R03/R04 (MIMET-2) source verification; production policy decisions (which workflows production enables, and
backend registration with rate limiting and bot protection); hosting, HTTPS and monitoring; real-device testing.

## 9. Production inspection findings and migration plan (M6-1, 16 Dec 2026)

Read-only inspection of `route2unikl` with a dedicated impersonated read-only service account
(PROJECT_STATUS.md section 8 AW; sanitised evidence in `m61-cloud-inspection-20261216T125832Z`, outside the
repository). Counts only; nothing was written.

### 9.1 Production state that the release must handle

| Item | Production state | Required treatment |
|---|---|---|
| `programs` (35) | Legacy pre-2027 catalogue, identical to the retired JSON; no `status` or 2027 fields; all 35 invalid for the current backend | The approved catalogue migration BEFORE any current backend serves production. It adds 7 fields to 34 programmes, renames M101 and archives Science and Arts; T101 stays out. Its result must equal the accepted catalogue (M4-3D5 content). |
| Firebase Authentication (11; 1 administrator) | All enabled; no claim anomalies | Unchanged. Not exported into or out of any environment. |
| `account_access` | None | Backfill (section 3): 11 records, all `active`, the administrator included; nothing inconsistent or orphaned |
| `users` (7) | Compatible. 1 document has legacy `interests` / `latestAssessmentId`. 4 accounts (the administrator and 3 others) have no profile | Preserve unchanged. Verify in staging how the current app treats a signed-in account without a profile. |
| `results` (6) | Legacy only (no `academicProfile`); 3 carry self-asserted `verified`/OCR values (S2); 1 without a profile | Preserve unchanged. Never back-filled or trusted. Students confirm their results through the academic-profile page. |
| `ai_assessments` (11) | Legacy browser records (`isDemoMode`, client `isCorrect`); 3 orphaned (owners deleted, S4) | Preserve as `legacy_unverified` (never scored or used). Owner decision on the 3 orphans (delete after backup, per the deletion policy). |
| `assessment_sessions` (5) | Pre-Batch-2 schema (auto IDs, no `schemaVersion`, Gemini-generated); the current dashboard would miscount them | Code change first: count only current-schema sessions (`schemaVersion` 1, ID = uid) and report legacy ones separately. Owner decision: keep, quarantine or delete after backup (privacy review: Gemini-generated content). |
| `spm_results` (2) | Obsolete; no code reads it; browser access denied | Owner decision: keep (inaccessible) or delete after backup. Never migrated. |
| Database protection | PITR off, delete protection off, no composite indexes | Owner decision before the first write: enable delete protection and PITR (7 days), and confirm the billing plan for managed exports. |
| Auth safeguards | Email/Password; enumeration protection on; no reCAPTCHA, sign-up quota, blocking functions or MFA | Registration safeguards (rate limiting or bot protection) before production registration; MFA for the administrator recommended |

**Excluded from every cloud migration:**
- the fictional draft Z98;
- synthetic student and administrator accounts, test announcements, synthetic assessments and test academic profiles;
- disposable-emulator fixtures;
- emulator catalogue edits made after the M4-3D5 snapshot;
- any emulator export.

The cloud migration touches only `programs` (approved tooling, reviewed artefact) and creates `account_access` records
from production's own Authentication accounts. Production is never replaced with an emulator export.

### 9.2 Blockers

1. **A cloud-capable catalogue executor (staging/production modes).** Bound to the inspected cloud update times, with a
   read-only post-check against the accepted content. The existing executor is emulator-only.
2. **Admin dashboard handling of legacy `assessment_sessions`**, plus owner decisions on the legacy collections
   (orphaned `ai_assessments`, `assessment_sessions`, `spm_results`).
3. **Staging project, hosting, HTTPS and monitoring.**
4. **Production registration safeguards**, and the reviewed policy change that moves production registration to the
   backend in the same release as the rules (section 2).
5. **Backup prerequisites:** billing plan for exports, an export bucket, and decisions on PITR and delete protection.
6. **Catalogue verification:** T101, MIMET-2 and provisional rules stay as they are and are shown with their state.
7. **Live assessment provider and RAG** unverified; device testing outstanding.

### 9.3 Recommended sequence (each step separately approved)

1. **M6-2 (code, emulator-tested):**
   - the cloud-capable catalogue executor (dry run by default; exact project confirmation; update-time preconditions;
     T101 excluded; post-check);
   - legacy-session handling in the dashboard;
   - optional, owner-approved clean-up tooling for the legacy collections (create-only reports, delete only listed IDs).
2. **Staging (M3D-1):**
   - a separate project in `asia-southeast1`; Email/Password only; separate service accounts (a read-only inspector and
     a backend runtime account);
   - fictional accounts and fictional records reproducing every production shape (legacy programmes, users with legacy
     fields, legacy results, ai_assessments, pre-Batch-2 sessions, spm_results, accounts without profiles, one
     administrator);
   - seed the legacy catalogue with the approved importer, then rehearse the full production sequence below end to end,
     including rollback.
3. **Production (owner-executed or owner-approved, in this order):**
   1. backups (9.4);
   2. catalogue migration dry run, review, apply and post-check (compatible with the existing browser readers: they
      ignore the new fields);
   3. backfill dry run, review, apply and verify `ready_for_hardened_rules: true`;
   4. backend with the production policy change (backend registration);
   5. rules deploy (same release);
   6. frontend production build and hosting;
   7. smoke tests with the owner's accounts only;
   8. FIRESTORE_BASELINE.md evidence;
   9. read-only re-inspection (M6-1 scripts) to confirm the expected counts.
   Capability activation in production stays blocked until steps 1–9 and the registration safeguards are verified.

### 9.4 Backup and rollback

- **Before the first production write (owner):**
  - managed Firestore export of the whole database
    (`gcloud firestore export gs://<restricted bucket in asia-southeast1>/<timestamp> --project route2unikl`). It
    contains private student data: restricted access, no public access, never copied into the repository;
  - record the deployed rules (Rules history in the console);
  - record a read-only fingerprint of `programs` (IDs, update times, content);
  - optionally enable PITR (7-day recovery) and delete protection.
  - Firebase Authentication is not modified by any step, so no password-hash export is needed. If one is ever made,
    it is sensitive and stored encrypted outside the repository.
- **Rollback:**
  - **Catalogue:** the executor's recorded before-state, or `gcloud firestore import --collection-ids=programs` from the
    export. The legacy browser readers keep working either way.
  - **Backfill:** additive; delete only the records listed as created, or leave them.
  - **Rules:** redeploy the previous release.
  - **Backend and frontend:** redeploy the previous versions. Order: frontend, rules, backend.
  - **Clean-up of legacy collections:** only after a verified export; restore from that export if needed.
