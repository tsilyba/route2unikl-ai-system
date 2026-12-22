# Route2UniKL — Staging and Production Readiness Runbook (M5-2)

Status (16 Dec 2026): **accepted and committed (M5-2); prepared and verified locally only.** No staging project exists and nothing has been deployed.
Production Firebase was contacted once, strictly read-only, for the M6-1 inspection on 16 Dec 2026 (section 9). M6-2 (16 Dec 2026, uncommitted): legacy compatibility, the cloud-capable catalogue release tool (production apply locked), registration protection and the cutover procedure (sections 10-13) are prepared and rehearsed on a disposable emulator only; no cloud contact. M6-2 completion patch (16 Dec 2026, committed as `213dcf9` with M6-2): strict frontend environment isolation (section 1), a reliable disposable integration runner (section 14), the legacy-archive review (section 15) and the minimal staging checklist (section 13). M6-3B/M6-3C (17 Dec 2026 MYT, uncommitted): the owner created `route2unikl-staging` and three impersonated identities; a read-only, owner-authorised staging preflight verified it empty and least-privileged; the staging seeder and credential compatibility fixes were tested on a disposable emulator; and the owner-approved fictional seed was applied to staging and verified (section 16.9). No migration, backfill or rules deploy. M6-3C committed as `2d6f32c`. M6-3D (17 Dec 2026 MYT, uncommitted): hosting preparation — Cloud Run container, keyless attached runtime identity, Firebase Hosting configuration with a deploy guard, frontend App Check, cost assessment and the safe staging deployment sequence (section 17); nothing provisioned or deployed. Conditionally accepted after a targeted review (two fixes, including the Cloud Build source-upload allowlist; section 17.13); next manual step: billing (17.14). Every step below that touches a cloud project needs the
owner's explicit approval at the time (CLAUDE.md, "Actions that require explicit owner approval").

**M6-4 P0A (22 Dec 2026 MYT; implemented and verified locally; UNCOMMITTED; nothing deployed or migrated):** the
immediate FYP demonstration release keeps production registration CLOSED and may enable only structured
recommendations in production. Its dependencies and order are in **section 19**, which takes precedence over the
production registration steps of sections 2, 4, 9.2, 9.3, 10.10, 10.11 and 11 for that release only.

## 1. Environments

| | Emulator (development) | Staging (`route2unikl-staging`, M6-3B) | Production (`route2unikl`) |
|---|---|---|---|
| Backend `ROUTE2UNIKL_FIREBASE_MODE` | `emulator` | `staging` | `production` |
| Firebase project | `demo-route2unikl` (demo-) | `ROUTE2UNIKL_STAGING_PROJECT_ID` — never `route2unikl`, never `demo-…` | exactly `route2unikl` (checked against the key) |
| Credentials | none (emulator) | `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH`, absolute, outside the repository: a staging key, or (M6-3C) an impersonated-service-account ADC file of the staging project (no delegation chain, no foreign quota project); hosted (M6-3D): the Cloud Run service's ATTACHED runtime account, verified through the metadata server (`ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE=attached`) | `backend/serviceAccountKey.json` (not committed; a key only) |
| Emulator settings | required (loopback) | refused | refused |
| CORS (`ROUTE2UNIKL_CORS_ORIGINS`) | optional; default `http://localhost:5173`, `http://127.0.0.1:5173` | **required**, exact `https://` origins | **required**, exact `https://` origins; local production (M6-4 P0A, `ROUTE2UNIKL_LOCAL_PRODUCTION=enabled`): exact loopback origins with a port |
| Gated workflows | all (recommendations also need `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled`) | **none** unless listed in `ROUTE2UNIKL_STAGING_CAPABILITIES` | **none** by default; M6-4 P0A: only `structured_recommendations`, when listed in `ROUTE2UNIKL_PRODUCTION_CAPABILITIES` AND the flag is `enabled` |
| Frontend `VITE_ROUTE2UNIKL_ENV` | `emulator` (dev server only; builds refused) | `staging` (`--mode staging` build) | `production` build; local production (M6-4 P0A): dev server only with `VITE_ROUTE2UNIKL_LOCAL_PRODUCTION=true` (builds refused) |
| Frontend API (`VITE_ROUTE2UNIKL_API_BASE_URL`) | optional; default `http://localhost:8000` | **required** `https://` origin | **required** `https://` origin; local production: a loopback origin with a port (`http://127.0.0.1:8002`) |
| Frontend Firebase config | fixed demo config | the six `VITE_STAGING_FIREBASE_*` + `VITE_ROUTE2UNIKL_STAGING_PROJECT_ID` | the six `VITE_FIREBASE_*` (from `frontend/.env`) |

**Strict frontend isolation (M6-2 completion; `frontend/src/utils/browserEnvironment.js`).** Vite loads `frontend/.env`
(the production web configuration) in every mode. Vite therefore exposes NO variable to the browser by itself
(`envPrefix` matches nothing); `vite.config.js` validates the complete environment in Node (selector, missing values,
mixed or mismatched project, foreign variables, staging values repeating production ones) and hands the browser only
the selected environment's variables through one compile-time constant:

| Selected | The browser receives | Never |
|---|---|---|
| `emulator` (dev server) | `VITE_ROUTE2UNIKL_ENV`, `VITE_USE_FIREBASE_EMULATORS`, optional loopback `VITE_ROUTE2UNIKL_API_BASE_URL` | any Firebase value (the demo configuration is fixed in code) |
| `staging` | the selector, the API address, `VITE_ROUTE2UNIKL_STAGING_PROJECT_ID`, the six `VITE_STAGING_FIREBASE_*` | any `VITE_FIREBASE_*` (production) value |
| `production` | the selector, the API address, the six `VITE_FIREBASE_*`, and (dev server only, M6-4 P0A) `VITE_ROUTE2UNIKL_LOCAL_PRODUCTION` | any staging or emulator variable |

Production is now checked for project consistency like staging (own auth domain and bucket, web app ID of the same
project number). A refused configuration fails the build; in the dev server it exposes no variable and the browser shows
the "cannot start" page with the reason. Evidence: PROJECT_STATUS.md section 8 AY.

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

**Production (M6-4 P0A, uncommitted):** `ROUTE2UNIKL_PRODUCTION_CAPABILITIES` may list ONLY `structured_recommendations`
(which also needs `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled`); any other, unknown, empty or duplicated entry
disables the whole list. Admin catalogue writes, account actions, registration, self-deletion and the development tools
can never be enabled in production. Emulator and staging modes refuse the variable.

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

*M6-4 (22 Dec 2026):* the FYP demonstration release resolves this coupling differently: P0A removes browser
registration from production and enables no backend registration, so production registration is CLOSED and the rules
cannot break a registration path. Backend registration in production belongs to the future real-student release
(section 19).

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
4. **Apply** (owner-approved): add `--apply --confirm-project <project-id>` and, outside emulator mode (M6-3C),
   `--expect-service-account <writer service account>` (the initialised credential must be exactly that identity). Each missing record is created with one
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
   *M6-4: for the FYP demonstration release, production registration stays closed (no "production registration on the
   backend" step); use the order in section 19.*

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
   backend in the same release as the rules (section 2). *M6-4: not a blocker for the FYP demonstration release, which
   keeps production registration closed; it remains a blocker for the real-student release (section 19).*
5. **Backup prerequisites:** billing plan for exports, an export bucket, and decisions on PITR and delete protection.
6. **Catalogue verification:** T101, MIMET-2 and provisional rules stay as they are and are shown with their state.
7. **Live assessment provider and RAG** unverified; device testing outstanding.

**M6-2 update (16 Dec 2026, uncommitted):** blocker 1 (the cloud-capable catalogue tool) and blocker 2 (legacy session
handling) are implemented and rehearsed on a disposable emulator (sections 10.8, PROJECT_STATUS.md section 8 AX); the
registration protection is prepared (section 11). Still open: the owner's legacy-collection decisions, staging,
hosting/HTTPS/monitoring, App Check enablement, backup prerequisites, catalogue verification, live AI, devices.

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
   *M6-4: the FYP demonstration release replaces step 4 with a backend that keeps registration closed and may enable
   only structured recommendations; its order is in section 19.*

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

## 10. Production cutover procedure (M6-2, prepared; nothing executed)

Every step is executed or explicitly approved by the owner at the time. The M6-2 tooling was rehearsed only against a
disposable emulator reproducing the inspected production shapes (PROJECT_STATUS.md section 8 AX). The production
database is **upgraded in place**: it is never replaced by, or rebuilt from, an emulator export.

### 10.1 Identities and permissions

| Identity | Used for | Roles (least privilege) |
|---|---|---|
| `route2unikl-readonly-inspector@…` (M6-1) | read-only inventory and re-inspection | Firebase Authentication Viewer, Cloud Datastore Viewer. **It cannot back up, migrate, write, deploy rules or change IAM** (all 35 write permissions denied, M6-1); never grant it more. |
| Owner account | exports, rules deploy, App Check / hosting configuration, IAM | Owner / Editor (the owner's own session; never stored in the repository) |
| A separate migration service account (to be created by the owner, release window only) | `catalogue_2027_release.py apply`, `account_access_backfill.py --apply` | Cloud Datastore User (Firestore read/write) and Firebase Authentication Viewer (the backfill reads Auth); no IAM, rules or export roles. Credentials via impersonation (no key file) or a key stored outside the repository and deleted after the release. M6-4 P0B: the catalogue release accepts only the identity named as `writer_service_account` in the committed authorisation (section 10.8). For the FYP release (gate P1-ID): impersonation only, no key file; the grant is removed after P1. |
| Backend runtime service account | the deployed FastAPI | Cloud Datastore User, Firebase Authentication Admin (account workflows), App Check token verification |

### 10.2 Billing and managed export

- A managed Firestore export (`gcloud firestore export`) needs the **Blaze (pay-as-you-go) plan** and a Cloud Storage
  bucket. Cost: one read per exported document (about 70 today) plus storage; negligible at this size. Enabling billing
  is an owner decision; nothing in this repository enables it.
- Alternative without billing: none equivalent for a full, restorable backup. The release tool's own lossless
  `programs` backup (10.8) covers the catalogue step only; it is not a database backup.

### 10.3 Restricted backup storage

- A dedicated bucket in `asia-southeast1` (the database's region), uniform bucket-level access, public access
  prevention enforced, no public or project-wide readers, object versioning on, a retention policy for the release
  period. Only the owner (and the export service agent) may write; only the owner may read.
- The export contains **private student records** (names, emails, self-reported grades, assessment answers): it is
  never downloaded into the repository, never shared and deleted at the end of the agreed retention period.

### 10.4 Deployed rules preservation

- Before any rules deploy: copy the currently published ruleset (Firebase console, Firestore → Rules → history; or the
  Firebase Rules API `releases/cloud.firestore`) to a dated file outside the repository, with its SHA-256. The
  inspection identity cannot read rules (no `firebaserules.*` permission): the owner does this.
- Rules rollback = publish that saved ruleset again (FIRESTORE_BASELINE.md §6).

### 10.5 Firebase Authentication backup (separate from Firestore)

- A Firestore export does NOT contain Firebase Authentication accounts. No M6 step modifies Auth accounts (the backfill
  only reads Auth; profile completion creates a Firestore profile only), so the Auth state is preserved by not touching
  it. If the owner wants an Auth backup anyway: `firebase auth:export <file> --project route2unikl` (run from outside
  the repository, `--config` as in CLAUDE.md). The file contains password hashes and emails: encrypted storage outside
  the repository, restricted to the owner, deleted after the release. Never imported into another project.

### 10.6 Write quiescence (maintenance window)

- Announce a short maintenance window. During it no student or administrator writes: the production frontend is not
  yet hosted and production capabilities are off, so the only possible writers are the owner's own sessions and the
  legacy browser pages of a locally run production frontend — none may run during the window.
- The release tool does not depend on quiescence for safety (update-time preconditions refuse any concurrent change;
  M6-2 rehearsal test 03), but a quiet window avoids a refused run.

### 10.7 Fresh source inventory and fingerprints (read-only, inspection identity)

1. Re-run the M6-1 inspection scripts (evidence folder `m61-cloud-inspection-…/scripts`) with the read-only identity:
   counts must match M6-1 or every difference must be explained (new students since M6-1 are expected: see 10.13).
2. `python -m scripts.catalogue_2027_release plan --mode production --project route2unikl --database "(default)"
   --credentials <read-only credential file outside the repository> --plan-out <new file outside the repository>`
   (read-only): the outcome must be `planned` with source content fingerprint `9ba7d591…0f2d`; it records the 35
   update times. `divergent` stops the release (someone edited the catalogue: reviewed correction first).
3. `python -m scripts.account_access_backfill --expect-project route2unikl --report <file outside the repository>`
   (dry run; needs a backend production environment with read access): expect `create_missing_record` for every
   account (11 at M6-1) and nothing inconsistent.

### 10.8 Catalogue migration and verification

- `PRODUCTION_RELEASE_AUTHORISATION` in `backend/scripts/catalogue_2027_release.py` is `None`: production apply and
  rollback are refused. The release change sets it, in a reviewed commit, to EXACTLY (M6-4 P0B, tool `M6-4.1`;
  anything else keeps the lock closed) `{"id": <release ID>, "plan_fingerprint": <64-hex fingerprint of the reviewed
  production plan>, "writer_service_account": <the migration identity, @route2unikl.iam.gserviceaccount.com>,
  "expires_at": <YYYY-MM-DDTHH:MM:SSZ, 48 hours after the authorisation commit>}`.
  - The authorisation works only before `expires_at` and at most 48 hours ahead of it.
  - `--expect-service-account` and the credential file must be exactly `writer_service_account`.
  - `--release-authorisation` must repeat `id`, and the plan's fingerprint must be `plan_fingerprint`.
  - Production rollback is plan-bound: the same authorisation must name the plan recorded in the backup, the
    `--approve-backup-sha256` value is still required, and the backup's apply record must show a verified apply of
    that plan with that backup.
  - A separate re-lock commit (back to `None`) follows immediately after the release.
  - Emulator and staging modes refuse `--release-authorisation`.
- Apply (migration identity): `apply --mode production --project route2unikl --database "(default)" --credentials
  <file> --expect-service-account <migration identity> --plan <plan> --approve-plan-fingerprint <fp> --confirm-project route2unikl --confirm-database "(default)"
  --backup-dir <restricted directory outside the repository> --release-authorisation <release ID>`.
  Guarantees: re-read; exact source content AND update times; lossless backup verified by read-back; one atomic batch
  of 35 field-level updates with update-time preconditions; one commit, no retry; post-verification against the
  accepted catalogue (`b2c34399…9fd8`, 34 active + 1 archived, unique codes, valid rules, no T101); a record next to
  the backup. Exit 0 = `committed_verified` (or `already_migrated`), 1 = nothing applied, 2 = manual reconciliation.
- Verify independently: the read-only inspection shows 35 documents, `status` everywhere, 34 active / 1 archived, the
  2027 fields present; the backend `GET /api/programs` lists 34.

### 10.9 Account-access backfill and verification

Section 3: dry run → owner review → `--apply --confirm-project route2unikl --expect-service-account <migration
identity>` (migration identity) → dry run again:
`ready_for_hardened_rules: true` (every account, the administrator and profile-less accounts included, `consistent`).

### 10.10 Coordinated backend, rules and frontend release

In ONE window, in this order: (1) backend with the production policy change (registration and profile completion on
the backend, App Check required, rate limits set; section 11), HTTPS, `ROUTE2UNIKL_CORS_ORIGINS`; (2) rules deploy
(`firebase deploy --only firestore:rules --project route2unikl --config <absolute path>` from outside the repository,
dry run first); (3) frontend production build (`backendRegistration` replaces browser registration in the production
capabilities, in the same reviewed change) and hosting. Production capabilities stay blocked by policy until this
release is approved.
*M6-4: in the FYP demonstration release no registration is moved to the backend (production registration stays closed),
no hosting is used (local servers on `127.0.0.1`), and the order is the one in section 19.*

### 10.11 Smoke tests (owner's accounts and one fictional test account created for the purpose, deleted after)

Sign-in (administrator and a student), student data pages, a profile-less account completing its profile, a legacy
student reconfirming results, the dashboard statistics (legacy counts visible, nothing counted as completed that is
legacy), programme listing (34), recommendations and preparation plan, disable / enable of the test account,
registration (rate limit and App Check), sign-out. Record the evidence (FIRESTORE_BASELINE.md).
*M6-4: in the FYP demonstration release the registration smoke test checks that registration is CLOSED (login page
notice; `/register` refuses to submit) instead of creating an account.*

### 10.12 Targeted rollback (per step; never a whole-database import)

| Step | Rollback |
|---|---|
| Catalogue migration | `catalogue_2027_release.py rollback` with the apply backup and its SHA-256 (production: with the valid, unexpired release authorisation naming the backup's plan, the writer identity and the backup's apply record; M6-4 P0B): only while the catalogue is still exactly the migrated one; restores each changed field (added fields removed, M101 title restored). After later edits: a reviewed, targeted correction instead. Last resort: `gcloud firestore import --collection-ids=programs` of the pre-release export — it overwrites every programme document, so any later catalogue edit is lost; owner decision only. |
| Backfill | additive: leave the records, or delete exactly the records listed as created in the apply report. |
| Rules | republish the saved previous ruleset (10.4). |
| Backend / frontend | redeploy the previous versions; order: frontend, rules, backend. |
| Profile completion, legacy archive | per document; nothing is deleted by these workflows (archives only add copies). |

A whole-database `gcloud firestore import` is NOT a harmless rollback: it overwrites every exported document with its
export-time content (losing every later student change, registration, profile completion and assessment) and does not
delete documents created after the export. It is a disaster-recovery measure needing an explicit owner decision.

### 10.13 Records created after the migration

New registrations, profile completions, academic profiles and assessments after the release belong to the current
schema and are never touched by the release tooling: the catalogue tool writes only the 35 programme documents; the
backfill only creates missing access records (create-only; re-runs create nothing for existing records). A rollback of
a later step never deletes student records; records created between the export and a disaster-recovery import must be
reconciled by hand (owner decision).

## 11. Registration protection and profile completion (M6-2)

| Variable (backend) | Values | Default |
|---|---|---|
| `ROUTE2UNIKL_REGISTRATION_BOT_PROTECTION` | `none` (emulator only) or `app_check` | emulator `none`; staging / production: REQUIRED `app_check`, otherwise registration answers 503 `REGISTRATION_PROTECTION_NOT_CONFIGURED` |
| `ROUTE2UNIKL_REGISTRATION_MAX_PER_CLIENT_PER_HOUR` | 1–100 | 5 |
| `ROUTE2UNIKL_REGISTRATION_MAX_PER_HOUR` | 1–10000 | 30 |

- Rate limiting is in-memory per backend process (peer address, hashed; no `X-Forwarded-For` trusted). With several
  instances or a proxy in front, the effective limit changes: **owner infrastructure decision** (a shared limiter or the
  hosting platform's rate limiting, and how the client address is obtained behind the proxy).
- Bot protection: Firebase App Check token (`X-Firebase-AppCheck`) verified by the Admin SDK. **Owner decisions:**
  enable App Check for the web app, choose the attestation provider (reCAPTCHA Enterprise has a free tier and paid
  usage beyond it; reCAPTCHA v3 is free), register the site key, and decide enforcement. **M6-3D:** the frontend now
  initialises App Check (reCAPTCHA Enterprise) lazily for these two requests in staging (`VITE_STAGING_APP_CHECK_SITE_KEY`)
  and refuses to send them without a token; the backend CORS configuration now allows `X-Firebase-AppCheck` (section
  17.6). Production has no App Check key yet (production registration stays on its existing path; since M6-4 P0A,
  uncommitted, that path is CLOSED: production offers no registration, section 19).
- Profile completion: `GET /api/account/profile-status`, `POST /api/account/complete-profile` (same capability as
  backend registration; authenticated; active access record; 5 attempts per account per hour; administrators refused;
  the email comes from Firebase Authentication). Frontend: Dashboard prompt and `/complete-profile`.

## 12. Exclusion policy

Never migrated to staging or production: synthetic emulator accounts; the fictional draft Z98 and any other test
draft; UAT announcements; synthetic or demonstration assessment records; test academic profiles; emulator catalogue
edits not in the reviewed artefact (the accepted catalogue is the M4-3D5 content, reproduced by the release tool from
committed sources); any full emulator export. Production legacy records are preserved in place (section 9.1); the
3 orphaned `ai_assessments` and the 2 `spm_results` stay until a separate retention decision (PROJECT_STATUS.md
section 8 AX).

Owner retention decisions (M6-2 completion, 16 Dec 2026): preserve the 3 orphaned `ai_assessments`, the 5 legacy
(pre-Batch-2) assessment sessions and the obsolete `spm_results` records; account deletion removes that account's
private history (`legacy_archive`, its auto-ID legacy sessions) and its obsolete academic records (`spm_results`),
subject to applicable retention requirements. No bulk clean-up is implemented and no existing production record is
deleted by this release.

## 13. Minimal staging setup checklist (M3D-1; owner; nothing provisioned)

**M6-3B status (owner, 17 Dec 2026 MYT):** A1, A2, B1 (delete protection on, PITR off), B2, B3 and D are done:
`route2unikl-staging` on Spark; identities `staging-inspector`, `staging-migrator` (Datastore User and Firebase
Authentication **Admin**, which the seeder needs to create accounts) and `staging-runtime`, each by impersonation with
no key. E: done (M6-3C, owner-approved seed applied and verified, section 16.9). B4–B6, F and G remain open.

Purpose: rehearse the section 10 cutover (backfill, catalogue migration, rules, release, every rollback) on a real
Firebase project holding fictional data only, at the lowest cost suitable for an FYP. **M** = mandatory for that
rehearsal; **O** = optional. Costs are estimates from the public price lists at the time of writing: check the current
Firebase and Google Cloud pricing pages before enabling anything paid. Every step that creates, enables, deploys or
grants is the owner's action, separately approved (CLAUDE.md).

**A. Project and owner permissions**

| # | | Item |
|---|---|---|
| A1 | M | A new Firebase project, e.g. `route2unikl-staging-<suffix>` (valid ID; never `route2unikl`, never `demo-…`). Only the backend and the tools check it; it is the value of `ROUTE2UNIKL_STAGING_PROJECT_ID` / `VITE_ROUTE2UNIKL_STAGING_PROJECT_ID`. |
| A2 | M | The owner's Google account is Owner of that project (automatic for the creator). No other human member. |
| A3 | O | Billing Account User on a billing account, only if a Blaze-only item below is chosen (B4, B5, F2). Set a budget alert (e.g. USD 5/month) before anything else. |

**B. Firebase services**

| # | | Item | Plan / estimated cost |
|---|---|---|---|
| B1 | M | Cloud Firestore `(default)`, **Native mode, `asia-southeast1`** (same as production; the location cannot be changed later), Standard edition; delete protection on | Spark: free quota (1 GiB stored, 50k reads, 20k writes, 20k deletes per day) is far above the rehearsal (≈ 100 documents). USD 0 |
| B2 | M | Firebase Authentication: Email/Password only; email enumeration protection on; authorised domains: the staging hosting domain | Spark: USD 0 for email/password |
| B3 | M | One web app registered → the six public `VITE_STAGING_FIREBASE_*` values | USD 0 |
| B4 | O | Managed Firestore export to a private Cloud Storage bucket in `asia-southeast1` (rehearses the production backup step 10.2/10.3) | Blaze; a few cents at this size (export reads + KB of storage) |
| B5 | O | Point-in-time recovery | Blaze; storage of retained versions, negligible at this size. Not needed to rehearse the tools (they keep their own lossless backups) |
| B6 | M if registration is rehearsed, else O | App Check for the web app with **reCAPTCHA v3** (free) and `ROUTE2UNIKL_REGISTRATION_BOT_PROTECTION=app_check`. Blocked today: the frontend does not initialise App Check (section 11) | Spark: USD 0 |

**C. APIs** (most are enabled automatically by creating a Firebase project; verify, enable nothing else)

M: Firebase Management, Cloud Firestore (`firestore.googleapis.com`), Identity Toolkit (`identitytoolkit.googleapis.com`),
Firebase Rules (`firebaserules.googleapis.com`, rules deploy), Firebase Hosting (`firebasehosting.googleapis.com`),
IAM Service Account Credentials (`iamcredentials.googleapis.com`, impersonation). O: Firebase App Check (B6); Cloud Run
Admin, Artifact Registry, Cloud Build and Secret Manager (F2 only); Cloud Storage (B4).

**D. Service accounts** (created in the staging project only; never in `route2unikl`; no key in the repository)

| Account | Roles (minimum) | Credential |
|---|---|---|
| `r2u-staging-readonly` (M) | Cloud Datastore Viewer, Firebase Authentication Viewer | impersonation by the owner (Service Account Token Creator on this account), no key — as M6-1 |
| `r2u-staging-migration` (M) | Cloud Datastore User, Firebase Authentication Viewer | key file outside the repository (the release tool's `--credentials`, the backfill's staging mode); delete the key after the rehearsal |
| `r2u-staging-runtime` (M) | Cloud Datastore User, Firebase Authentication Admin (registration, account actions, claims) | key file at `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH` (staging mode requires one today); on Cloud Run mount it from Secret Manager |

The fictional administrator's `admin: true` claim and its account-access record are set once by the owner
(`provision_access_record`; RELEASE_READINESS section 6).

**E. Fictional, production-shaped seed data** (M)

The M6-1 shapes with fictional identities only (the disposable rehearsal fixtures are the reference): one administrator;
7 students with profiles; 3 without (profile completion); legacy `results` (including self-asserted verified/OCR
labels); browser-written `ai_assessments` (including 3 orphans); 5 auto-ID legacy `assessment_sessions`; 2
`spm_results`; the 35-programme legacy catalogue (no `status`; content fingerprint `9ba7d591…`). **Not built yet:** a
staging seeder that refuses `route2unikl` and any non-staging project is a prerequisite (small, separate change).
Never seed from an emulator export (section 12).

**F. Hosting (HTTPS) and environment variables**

| # | | Item | Estimated cost |
|---|---|---|---|
| F1 | M | Frontend on Firebase Hosting of the staging project (`https://<project>.web.app`): `VITE_ROUTE2UNIKL_ENV=staging`, `VITE_ROUTE2UNIKL_API_BASE_URL=https://<backend host>`, `VITE_ROUTE2UNIKL_STAGING_PROJECT_ID`, the six `VITE_STAGING_FIREBASE_*`; build with `--mode staging` (`docs/config-examples/frontend-staging-build.example.ps1`) | Spark: USD 0 |
| F2 | M (one of) | Backend on an HTTPS host. Lowest-cost managed option: Cloud Run, `asia-southeast1`, min instances 0, max 1, runtime key from Secret Manager (Blaze; within the monthly free tier at rehearsal traffic, expected ≈ USD 0–2/month incl. image storage; verify the region's pricing). A free PaaS tier is an alternative if it supports a secret file and HTTPS | ≈ USD 0–2/month |
| F3 | M | Backend variables: `ROUTE2UNIKL_FIREBASE_MODE=staging`, `ROUTE2UNIKL_STAGING_PROJECT_ID`, `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH`, `ROUTE2UNIKL_CORS_ORIGINS=https://<project>.web.app`, `ROUTE2UNIKL_STAGING_CAPABILITIES` (only what is rehearsed), `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled` if recommendations are rehearsed, `ROUTE2UNIKL_REGISTRATION_BOT_PROTECTION=app_check` if registration is rehearsed; no assessment provider (`docs/config-examples/backend-staging.example.ps1`) | — |
| F4 | O | Monitoring: Cloud Logging's free allotment and an uptime check | USD 0 |

**G. Rehearsal and rollback verification** (M; each step approved)

1. Read-only inventory with `r2u-staging-readonly`; confirm the seed matches section E.
2. Deploy `firestore.rules` to staging only (`firebase deploy --only firestore:rules --project <staging-id> --config <absolute path>`, run outside the repository) after the backfill (step 3), never before.
3. Account-access backfill: dry run, apply, verify (11 records expected for the M6-1 shape).
4. Catalogue: `catalogue_2027_release.py --mode staging` plan → apply (verified result `b2c34399…`) → rerun (no change) → rollback (source `9ba7d591…` restored) → re-apply; also a rollback refused after a deliberate later edit.
5. Backend and frontend release; smoke tests with the fictional accounts (section 10.11), profile completion, legacy
   results reconfirmation (original archived), a new assessment over legacy history, admin statistics, account deletion.
6. Targeted rollbacks of section 10.12, then record the evidence. Delete the migration key; keep the project for the
   production rehearsal or delete it.

Estimated total for an FYP rehearsal: **USD 0** on Spark with a free backend host, or **≈ USD 0–5/month** on Blaze with
Cloud Run, a managed export and a budget alert.

## 14. Disposable integration runner (M6-2 completion)

`backend/scripts/run_disposable_integration.py` replaces the scratch batch files. It runs each required
`integration_tests` module in its own interpreter against a disposable emulator pair and returns **0** only when every
required module ran at least one test and passed with nothing skipped; **1** when any module failed (failure, error, no
test, skipped test, crash or timeout); **2** when it refused before running (not a disposable emulator — day-to-day
ports 8080/9099 or a project other than `demo-route2unikl-disposable` —, an unclassified or missing module, bad
arguments). Every module is classified once (required, or excluded with a reason: `test_migrated_catalogue_emulator`
reads the main emulator by design), so a new module cannot be skipped silently. Per-module output is kept; a summary
table and an optional JSON report (`--report`, no test output) follow. Run it outside the repository:

```
firebase emulators:exec --only auth,firestore --project demo-route2unikl-disposable --config <disposable firebase.json>
  "<repo>\backend\.venv\Scripts\python.exe <repo>\backend\scripts\run_disposable_integration.py --report <file>"
```

The disposable `firebase.json` uses Firestore 8181, Auth 9199, hub 4410, logging 4510, UI disabled, and a copy of the
repository `firestore.rules`. The registration limits are raised for the run unless already set (setting
`ROUTE2UNIKL_REGISTRATION_MAX_PER_CLIENT_PER_HOUR=1` is the documented way to inject a failure).

## 15. Legacy archive safeguards (M6-2 completion review)

`legacy_archive/{uid}` (backend only): records are appended in the SAME atomic batch as the write that replaces the
original, with update-time preconditions on both documents (a concurrent change fails the whole batch; nothing is
archived or replaced). A record is archived only while its source is legacy; the replacing write makes the source
current, so a retry or a later workflow never archives it twice. Limits: at most 40 records and an estimated size of
at most 900,000 bytes (Firestore's document limit is 1 MiB); beyond either, or for an archive that cannot be understood,
the replacing workflow is refused and the original stays in place. An unreadable archive no longer hides the account
from the administrator (reported as unreadable). Account deletion removes it in the same batch as the other student
documents (at most 408 writes: 7 collections, ≤ 400 auto-ID legacy sessions, the access record; Firestore allows 500).
Browsers have no access (rules section 19).

## 16. Staging preflight and data preparation (M6-3B/M6-3C, 17 Dec 2026 MYT; fictional seed applied and verified)

### 16.1 Staging infrastructure (owner, M6-3B) and read-only verification (M6-3C)

The owner created `route2unikl-staging` (project number `<staging project number>`, Spark; real values only in the
local configuration and the external evidence). An owner-authorised, read-only preflight
(isolated `python -I` subprocesses; emulator, credential, project, gcloud-config and proxy variables removed; every
request allowlisted to Google endpoints, the staging project and non-mutating methods; the guard refused 23/23
forbidden requests per identity before sending) confirmed, with the inspector identity:

| Item | Verified |
|---|---|
| Project | `route2unikl-staging`, number `<staging project number>` (matches the owner's record), ACTIVE |
| Databases | exactly `(default)`: `FIRESTORE_NATIVE`, `asia-southeast1`, edition `STANDARD`, delete protection ENABLED, PITR DISABLED, free tier, pessimistic concurrency |
| Firestore content | 0 root collections, 0 composite indexes |
| Authentication | 0 accounts; Email/Password only (password required), no anonymous/phone/federated provider; email enumeration protection ON; MFA off; no blocking functions, sign-up quota or reCAPTCHA; authorised domains `localhost` and the project's two default Firebase domains |
| Not verifiable with these identities | billing plan (Spark: owner-attested), the registered web app's values (owner-supplied; the API key was not requested) |

Evidence (sanitised, outside the repository): `m63c-staging-preflight-20261216T172107Z` (scripts, `permissions_*.json`,
`inventory.json`, compatibility outputs, `SHA256SUMS.txt`). No write, IAM change, API enablement or production request.

### 16.2 Effective permissions (non-mutating `projects.testIamPermissions`)

| Identity (impersonated, no key) | Firestore read | Firestore data write | Auth accounts read / write | Auth configuration | Database admin, rules, IAM, APIs, hosting, storage |
|---|---|---|---|---|---|
| `staging-inspector@…` (Datastore Viewer, Firebase Auth Viewer) | all 8 | **none** | read only | read (`configs.get`) | **none** (`datastore.backups.list` is a read) |
| `staging-migrator@…` (Datastore User, Firebase Auth Admin) | all 8 | create / update / delete | read and write | **create / update / getHashConfig / getSecret** | **none** |
| `staging-runtime@…` (Datastore User, Firebase Auth Admin) | all 8 | create / update / delete | read and write | **create / update / getHashConfig / getSecret** | **none** |

All three also hold `resourcemanager.projects.get`, `firebase.projects.get` and `firebase.clients.list` (reads). None
holds any IAM administration (`setIamPolicy`, roles, service accounts, keys, `actAs`, token minting), rules release,
database create/update/delete/export/import, index, API, storage, hosting, App Check or Firebase management write.
Findings: (1) Firebase Authentication Admin includes Authentication CONFIGURATION changes (sign-in providers,
authorised domains) and read access to the password-hash parameters; acceptable for fictional staging, but for
production use a custom role limited to `firebaseauth.users.*` (+ `configs.get`), or Firebase Authentication Viewer
for the migration identity (the backfill only reads Auth; the seeder is staging-only). (2) Service-account-level
bindings (who may impersonate whom) could NOT be tested: the IAM API (`iam.googleapis.com`) is disabled in staging and
was not enabled; at project level none of the identities holds any impersonation permission.

### 16.3 Credential compatibility (impersonated ADC files)

| Tool | Before M6-3C | Now |
|---|---|---|
| `catalogue_2027_release.py` (`--credentials`) | compatible (google-auth loader; identity = target project) | unchanged; verified read-only against staging with the inspector (`plan`: 0 programmes, `divergent` as expected for an empty database) |
| Backend staging mode / `account_access_backfill.py` (`core/firebase.py`) | **incompatible**: staging accepted only `type: service_account` keys | staging also accepts an impersonated-service-account file whose target is `<name>@<staging project>.iam.gserviceaccount.com` (no delegation chain, no foreign quota project; identity read before any credential exists; the loaded credential must impersonate exactly that account; app created with the explicit project). Production unchanged (key only). Verified read-only: backfill dry run in staging mode as the inspector (0 accounts, ready) |
| `account_access_backfill.py --apply` | project confirmation only | outside emulator mode also `--expect-service-account` (exact writer identity); also accepted by dry runs |

An impersonated ADC file mints tokens from the owner's own Google login: it works only on the owner's machine. A
hosted staging backend (M6-3D) needs its platform's attached service account or a key; that path is not implemented.

### 16.4 Staging seeder (`backend/scripts/staging_seed.py`)

Fictional, deterministic seed reproducing the M6-1 production structure (every field set, field-type count and value
distribution matches the sanitised M6-1 inventory; cross-checked):

| Item | Seed |
|---|---|
| `programs` 35 | the ORIGINAL pre-2027 catalogue (retired JSON, no `status`), content fingerprint `9ba7d591…0f2d`; the migrated catalogue is NOT seeded |
| Auth 11 | `r2u-staging-<label>@example.test`, fixed fictional uids `r2uStagingFict…`; 1 administrator (`admin: true`, no profile), 7 students with profiles, 3 without; all enabled; 4 email-verified; passwords random |
| `users` 7 | 4 full profiles (one at step 3), 1 with legacy `interests` / `latestAssessmentId`, 1 minimal, 1 at step 2; 4 `spm_leaver` / 3 `form_4_5` |
| `results` 6 | legacy list only: 3 self-asserted `verified` / `AI_OCR_GEMINI`, 3 `manual_entry`; 1 without a profile; 33 entries |
| `ai_assessments` 11 | browser-written legacy records (`isDemoMode`, client `isCorrect`); 3 orphaned (no account), 2 of accounts without profile; 61 snapshot entries, 75 answers |
| `assessment_sessions` 5 | pre-Batch-2 schema, auto-style IDs, one owner (a student with an account); 4 `in_progress`, 1 `completed`; fictional model labels |
| `spm_results` 2 | obsolete, keyed by owner, 18 entries |
| `account_access` 0 | none (the backfill rehearsal creates them) |

Fixture fingerprint `7ab3244e…526d`; staging plan fingerprint
**`d7f119617f9567ef2991f76d0c5b55659ff7bc5db9bc3db83d006e6ef2014072`** (pinned in `tests/test_staging_seed.py`: any
change to the seed is a reviewed change of these values).

Safeguards: `plan` (dry run) is the default; `staging` mode accepts only `route2unikl-staging` / `(default)` and explicit
credential files outside the repository; production and the day-to-day emulator (`demo-route2unikl`, ports 8080/9099)
are refused in every mode; `GOOGLE_APPLICATION_CREDENTIALS`, emulator variables and a foreign `GOOGLE_CLOUD_PROJECT` are
refused; `plan`/`verify` accept the inspector or migrator, `apply` exactly the migrator; `apply` needs the plan
fingerprint, `--confirm-project`, `--confirm-database`, `--passwords-file` and a new `--report` outside the repository;
the target must be empty or a partial seed whose every item equals its fixture (any other account, document,
collection, changed field or subcollection: exit 3, nothing written); create-only writes; never updates or deletes.
Passwords are generated with `secrets`, written once (create-new) before any account exists, never printed or
reported. Reports hold counts, fingerprints and uid digests only.

### 16.5 Partial failure and recovery

Authentication and Firestore are separate systems. Order: passwords file → accounts one by one (fixed uids) →
administrator claim → ALL 66 documents in ONE atomic batch → re-read and verify. Any interruption leaves only planned,
unmodified items (exit 2, report lists what was created). **Recovery: run the same `apply` command again with the same
passwords file**; it re-reads, refuses anything unexpected, and creates only what is missing. Without that passwords
file, a resume is refused (new passwords would not match the existing accounts): the owner then deletes the listed
fictional staging accounts and re-runs with a new file. Rehearsed on a disposable emulator (interrupted account
creation, interrupted document batch, rerun, conflict).

### 16.6 Staging apply procedure (executed once, owner-approved: section 16.9)

1. New evidence folder outside the repository; a passwords folder outside the repository and outside the evidence folder
   (the file itself must not exist yet).
2. `plan` with the INSPECTOR (read-only): expect `outcome: planned`, `state: empty`, 11 accounts, 66 documents, plan
   fingerprint `d7f11961…4072`, catalogue `9ba7d591…0f2d` (executed read-only in M6-3C with exactly this result).
3. Owner approves the plan fingerprint.
4. `apply` with the MIGRATOR (`--approve-plan-fingerprint`, `--confirm-project route2unikl-staging`,
   `--confirm-database "(default)"`, `--passwords-file`, `--report`): expect `seeded_verified`, exit 0.
5. `verify` with the INSPECTOR: exit 0 (`verified`); re-run the preflight `inventory.py`: 6 collections, 11 accounts.
6. Catalogue release `plan --mode staging` with the inspector: expect `planned` (source state).
7. Backfill dry run in staging mode with the inspector: expect 11 × `create_missing_record`.
8. `SHA256SUMS.txt` for the evidence; the passwords file stays outside Git.
Commands: `docs/config-examples/staging-tools.example.ps1`. The migration rehearsal itself (section 13 G steps 2–6)
is a later, separately approved milestone.

### 16.7 Staging environment variables

| Backend (`ROUTE2UNIKL_FIREBASE_MODE=staging`) | Value |
|---|---|
| `ROUTE2UNIKL_STAGING_PROJECT_ID` | `route2unikl-staging` |
| `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH` | the RUNTIME identity's credential file (impersonated ADC locally; hosted: M6-3D) |
| `ROUTE2UNIKL_CORS_ORIGINS` | `https://<staging hosting origin>` (chosen in M6-3D) |
| `ROUTE2UNIKL_STAGING_CAPABILITIES` | only what is rehearsed; `registration` only after App Check (M6-3D) |
| `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS` | `enabled` if recommendations are rehearsed |
| `ROUTE2UNIKL_REGISTRATION_BOT_PROTECTION` | `app_check` (required for registration in staging) |
| unset | `GOOGLE_APPLICATION_CREDENTIALS`, `GOOGLE_CLOUD_PROJECT`/`GCLOUD_PROJECT` (or equal to staging), every emulator variable, assessment provider |

| Frontend build (`VITE_ROUTE2UNIKL_ENV=staging`, `--mode staging`) | Value |
|---|---|
| `VITE_ROUTE2UNIKL_API_BASE_URL` | the hosted backend's `https://` origin (M6-3D) |
| `VITE_ROUTE2UNIKL_STAGING_PROJECT_ID`, `VITE_STAGING_FIREBASE_PROJECT_ID` | `route2unikl-staging` |
| `VITE_STAGING_FIREBASE_AUTH_DOMAIN` / `_STORAGE_BUCKET` | `<staging auth domain>` / `<staging storage bucket>` (from the registered web app) |
| `VITE_STAGING_FIREBASE_MESSAGING_SENDER_ID` / `_APP_ID` | `<staging project number>` / `1:<staging project number>:web:<app hash>` |
| `VITE_STAGING_FIREBASE_API_KEY` | the public staging web API key (owner's session only; not in Git or `frontend/.env`) |
| unset | `VITE_USE_FIREBASE_EMULATORS`; never set `VITE_ROUTE2UNIKL_ENV` in `frontend/.env` |

These values pass the committed browser-selection validation (checked with a synthetic API key; an `http` API address,
a missing key and an app ID of another project number are refused). Placeholder templates:
`docs/config-examples/backend-staging.example.ps1`, `frontend-staging-build.example.ps1`, `staging-tools.example.ps1`;
filled local copies (no secret) outside the repository: `m63c-staging-config-local`. Building into `frontend/dist`
would replace the existing build: use `--outDir` outside the repository if it must be kept.

### 16.8 Remaining blockers (before the staging rehearsal and M6-3D)

Owner decisions recorded (M6-3C approval): the predefined Firebase Authentication Admin role is accepted TEMPORARILY
for staging only; the unverified service-account-level impersonation bindings are a recorded limitation (the IAM API
stays disabled; no role change in M6-3C); the hosted runtime identity is deferred to M6-3D.

Hosted backend credential path (attached service account or key; impersonated ADC is
owner-machine only); App Check in the frontend (registration); staging hosting, HTTPS and the backend origin; rules
deploy to staging only after the staging backfill; the IAM API is disabled, so service-account-level impersonation
bindings are unverified by tooling; Firebase Authentication Admin is broader than needed (custom role for
production); production items unchanged (billing/export, PITR, maintenance window, migration identity, rate-limit
infrastructure, assessment provider, T101 / MIMET-2 verification, device testing).

### 16.9 Staging seed execution record (owner-approved, 17 Dec 2026 MYT)

Approved: project `route2unikl-staging`, database `(default)`, plan fingerprint
`d7f119617f9567ef2991f76d0c5b55659ff7bc5db9bc3db83d006e6ef2014072`. Tool checksums at run time are recorded in the
evidence. The only cloud writes were the planned fictional accounts and documents.

| Step | Identity | Result |
|---|---|---|
| Final preflight | inspector, migrator | guard self-test 23/23 refused, 0 sent; migrator exact, data and account write granted, no database-admin, rules, IAM or infrastructure permission; inspector read-only; inventory empty (0 collections, 0 accounts) |
| Local refusals | — | production, `demo-route2unikl` on 8080/9099 and another project refused before any connection |
| `plan` | inspector | `planned`, `empty`, fingerprint equal to the approved one, catalogue `9ba7d591…`, 11 accounts / 66 documents to create |
| `apply` | **migrator** | `seeded_verified`, exit 0, uninterrupted: 11 accounts created, administrator claim set, 66 documents in one batch; passwords written once to a file outside the repository (never printed) |
| Independent check (guarded REST, not the seeder's code) | inspector | all checks passed (below) |
| `inventory.py` | inspector | 6 collections, 11 accounts, 0 indexes; Authentication configuration and database settings unchanged |
| `verify` | inspector | `verified`, `complete`, no problem (every item equals its fixture; catalogue fingerprint `9ba7d591…`) |
| Catalogue release `plan` (NOT applied) | inspector | `planned`: 35 documents, 34 updates + 1 archive, expected 34 active / 1 archived, expected post `b2c34399…`, source `9ba7d591…`, plan fingerprint `113cb8b8…e4` |
| Backfill dry run (NOT applied) | inspector | 11 accounts (1 administrator), 11 × `create_missing_record` (all active), no issue, `ready_for_hardened_rules: false` (exit 3) |

| Expected | Actual |
|---|---|
| programs 35, users 7, results 6, ai_assessments 11, assessment_sessions 5, spm_results 2 (66) | identical (66); exactly these six collections, no subcollection |
| account_access 0 | 0 (collection absent) |
| 11 accounts, 1 administrator (claim exactly `{"admin": true}`), 10 non-administrators, all enabled | identical; 1 account holds any claim; password provider only; 4 email-verified |
| 7 students with profiles, 3 without, administrator without profile | identical; no profile without an account |
| 3 orphaned ai_assessments | 3 |
| fictional only | every account email `r2u-staging-*@example.test`, every uid and owner document ID `r2uStagingFict…`, every document email `@example.test` |

Interruption handling (not needed in this run): accounts are created first (the administrator before the students),
the claim after all accounts, then the document batch. An interruption between account creation and claim assignment
leaves the administrator WITHOUT a claim (no privilege granted early); a re-run with the same passwords file sets the
claim, creates only missing items and never resets a password (rehearsed on the disposable emulator).

Cloud usage (approximate, this execution including verification): about 250 document reads, about 210
`listCollectionIds` calls, 66 document writes, 0 deletes; 11 account creations and 1 claim update; about 45 IAM
permission tests. Far below the Spark free quota (USD 0).

Evidence (sanitised, outside the repository): `m63c-staging-seed-20261216T175919Z` with `SHA256SUMS.txt`; the
passwords file is stored separately outside the repository and outside the evidence folder.

## 17. Staging hosting preparation (M6-3D, 17 Dec 2026 MYT; prepared and tested locally; nothing provisioned or deployed)

### 17.1 Architecture (selected)

| Part | Choice | Notes |
|---|---|---|
| Frontend | Firebase Hosting of the staging project (`https://<staging-project-id>.web.app`) | built with `--mode staging` into `frontend/dist-hosting` (git-ignored; `frontend/dist` is never used for Hosting) |
| Backend | Cloud Run service `route2unikl-api`, `asia-southeast1`, image built from `backend/Dockerfile` | the browser calls it directly (`VITE_ROUTE2UNIKL_API_BASE_URL` = the `*.run.app` https origin); exact CORS; no Hosting rewrite needed |
| Runtime identity | the staging **runtime** service account ATTACHED to the Cloud Run service | no key, no credential file, no local ADC in the image (17.4) |
| Data / auth | the existing staging Firestore and Firebase Authentication | unchanged |
| Registration protection | Firebase App Check (reCAPTCHA Enterprise) + the backend's per-process rate limit | 17.6, 17.7 |

A Hosting rewrite to Cloud Run (same origin) is possible but not needed: the cross-origin design with exact CORS
already exists and is tested. A free third-party PaaS is NOT recommended: it cannot use an attached Google identity,
so it would need a permanent service-account private key stored on that platform (a long-lived credential outside
Google's control, the exact thing the keyless design avoids).

### 17.2 Billing and cost (official pages read 17 Dec 2026; verify again before enabling anything)

- **Cloud Run needs a Cloud Billing account; linking one upgrades the Firebase project from Spark to Blaze**
  (firebase.google.com/docs/hosting/cloud-run). Budget alerts notify; they do NOT cap spending.
- Cloud Run (cloud.google.com/run/pricing), request-based billing: monthly free tier 180,000 vCPU-seconds, 360,000
  GiB-seconds and 2 million requests per billing account, applied as a discount at Tier 1 prices; Singapore
  (`asia-southeast1`) is a **Tier 2** region (the free tier covers somewhat less usage there). With minimum instances 0,
  idle instances are not charged. Outbound internet transfer: only 1 GiB/month free, within North America; Asia egress
  is charged at Google Cloud networking rates (small JSON responses: cents at most).
- Artifact Registry (cloud.google.com/artifact-registry/pricing): 0.5 GiB storage free, then about USD 0.10 per
  GiB-month; same-region transfer free. Keep only the last 2 images in `asia-southeast1`.
- Cloud Build (cloud.google.com/build/pricing): 2,500 free build-minutes per month per billing account (promotional,
  e2-standard-2, default pool).
- Secret Manager: **not needed** (no secret: attached identity, no provider key). Free tier exists (6 versions,
  10,000 accesses) if ever needed.
- Cloud Logging: first 50 GiB per project per month free.
- Firebase Hosting (firebase.google.com/pricing; /docs/hosting/usage-quotas-pricing): 10 GB storage free; transfer free
  up to 360 MB/day on the pricing page, but 10 GB/month on the quotas page (the two official pages differ: check the
  console Usage dashboard). On Spark, exceeding the transfer limit disables the site until the next month.
- reCAPTCHA Enterprise for App Check: 10,000 assessments per month free (per organisation); beyond that a billing
  instrument is required (Premium: USD 8 flat for 10,001–100,000). Works on Spark with 4 score levels.

**Estimate for a low-traffic FYP staging deployment: USD 0–2 per month** (mostly Artifact Registry storage above
0.5 GiB and Asia egress), with a **USD 5 budget alert**. Unexpected charges to watch: accumulated container images;
an Artifact Registry repository or build in another region (cross-region transfer); minimum instances above 0 (billed
while idle); verbose logging; reCAPTCHA assessments above 10,000 (e.g. automatic token refresh, which this frontend
disables); Cloud Build beyond the free minutes; Hosting transfer on Blaze beyond the free amount.

Not re-verified in this session (the `docs.cloud.google.com` pages could not be fetched here): Cloud Run's
service-identity, metadata-server and request-header documentation, its default request timeout and concurrency, and
how `X-Forwarded-For` is formed for direct `*.run.app` traffic. The design below does not depend on the last point.

### 17.3 Backend container (`backend/Dockerfile`, `.dockerignore`, `requirements.txt`)

- `python:3.12-slim`; `requirements.txt` pins the direct runtime dependencies (fastapi, uvicorn, firebase-admin,
  google-cloud-firestore, httpx, python-dotenv) and their complete closure (45 packages) exactly as tested in
  `backend/.venv`. Not installed: ChromaDB/ONNX, Pillow (OCR), any AI SDK. Checked locally: the app imports and starts
  (fails closed without configuration) with ChromaDB, ONNX, Pillow and every optional extra blocked.
- `.gcloudignore` (what leaves the machine for Cloud Build; 17.13) and `.dockerignore` are ALLOWLISTS: only
  `Dockerfile`, `requirements.txt`, `main.py`, `core/`, `routes/`, `services/`, `data/`
  (372 KB). Never in the image: `serviceAccountKey.json`, any `.env`, `chroma_db/`, `.cache/` (167 MB ONNX model),
  scripts, tests, emulator exports, evidence, passwords.
- Non-root user (uid 10001); `uvicorn main:app --host 0.0.0.0 --port $PORT --workers 1 --no-proxy-headers`.
- Probes: `GET /api/health` (liveness, no dependency) and `GET /api/health/ready` (200 only when Firebase is initialised
  for the configured mode and the environment still matches; 503 otherwise). Neither reveals configuration. The
  default Cloud Run TCP startup probe is sufficient; `/api/health/ready` is for the acceptance check.
- Retrieval: the hosted backend uses the default LEXICAL retriever over the current Firestore programmes (no vector
  store, nothing persisted locally). The optional ChromaDB vector adapter is not available in the image (by design;
  it needs a separately built local index). No assessment or OCR provider is configured (assessment answers 503
  "not configured"; OCR is off for every cloud deployment).
- Startup logging prints mode, origin count, enabled capabilities and configuration problems (names only); an SDK
  error is logged by its type only. Docker is not installed on this machine: the image was NOT built locally (17.12).

### 17.4 Hosted runtime credential (`core/firebase.py`, staging only)

`ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE=attached` + `ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT=<runtime email>`:
- the expected identity must be a service account of `ROUTE2UNIKL_STAGING_PROJECT_ID` and not a data-tool identity
  (a name ending in `-inspector` or `-migrator` is refused); `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH`,
  `GOOGLE_APPLICATION_CREDENTIALS`, emulator variables and a foreign `GOOGLE_CLOUD_PROJECT` are refused;
- before any credential object or app exists, the platform METADATA SERVER (plain HTTP to `metadata.google.internal`,
  `Metadata-Flavor: Google` header required in both directions, proxies ignored, 3 s timeout) must report exactly the
  staging project and exactly the expected service account; unreachable (not on Google Cloud) = refused;
- tokens come only from the metadata server (`google.auth.compute_engine.Credentials` for the verified `default` account): no
  `google.auth.default()` chain, so no key file or gcloud login can be picked up by accident;
- production refuses both variables (its key-only path is unchanged); emulator refuses them; the local impersonated
  ADC path (`file`, the default) is unchanged.

Roles: the runtime identity needs Firestore read/write (`roles/datastore.user`) and Authentication user management
(create for registration; get/update for disable, enable, revocation and claims; delete for account deletion). App
Check and ID-token verification need no IAM permission (public keys). It holds Firebase Authentication Admin, which
ALSO allows Authentication configuration changes and reading the password-hash parameters: **accepted temporarily for
staging only.** Proposed for production (no IAM change now): a custom role with `firebaseauth.users.create`, `.get`,
`.update`, `.delete` and `firebaseauth.configs.get`, plus `roles/datastore.user`; the migration identity with Firebase
Authentication Viewer only.

### 17.5 Firebase Hosting (`firebase.json`, `frontend/scripts/verify-hosting-deploy.mjs`)

- `hosting.public` = `frontend/dist-hosting`; SPA rewrite `** -> /index.html`; `Cache-Control: no-cache` for
  everything except the hashed `/assets/**` (`public, max-age=31536000, immutable`); `X-Content-Type-Options:
  nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: SAMEORIGIN`. No CSP yet (it would
  have to allow reCAPTCHA, the Firebase endpoints and the API origin; optional later hardening). Header precedence (the
  later `/assets/**` rule overriding `**`) must be confirmed with one request after the first deploy.
- Every build writes `route2unikl-build.json` (environment + public project ID; not uploaded). The Hosting PREDEPLOY
  hook refuses the deploy unless the build was made for the target project (`GCLOUD_PROJECT`, from `--project`), a
  staging build goes only to a non-production project, and production is LOCKED
  (`PRODUCTION_HOSTING_DEPLOY_AUTHORISED = false` in `frontend/src/utils/buildManifest.js`). Verified locally against a
  real build: matching target accepted; `route2unikl`, another staging project and a missing target refused (exit 1).
- The emulator configuration in `firebase.json` is unchanged; there is no `.firebaserc`; every command names
  `--project`. Bundles verified with placeholder values: staging bundle 0 production values; production bundle 0
  staging values or App Check key.

### 17.6 App Check (frontend `src/appCheckClient.js`, `src/utils/appCheck.js`)

Provider: **reCAPTCHA Enterprise** (Firebase recommends it for new integrations; reCAPTCHA v3 is supported but
Firebase advises upgrading). Score-based web key, no checkbox challenge, domains = the staging Hosting domains only
(**never `localhost`**). Token TTL default 1 hour.

- Required in staging and production; never in the emulator (no App Check code runs). Staging reads the PUBLIC site
  key `VITE_STAGING_APP_CHECK_SITE_KEY` (validated; refused in emulator and production builds). Production has no key
  yet, so a backend registration there would fail closed.
- Initialised LAZILY on the first registration or profile-completion request, with automatic refresh OFF (no
  background assessments; the reCAPTCHA script is not loaded on other pages). The token goes in `X-Firebase-AppCheck`,
  which the backend CORS configuration now allows (it did not before M6-3D: a cross-origin browser could never have
  sent it).
- Fail closed: where a token is required and none can be obtained, the request is NOT sent and the student sees
  "the security check could not be completed".
- No debug provider or debug token in our code (the SDK itself contains the code that reads
  `FIREBASE_APPCHECK_DEBUG_TOKEN`; nothing sets it). Local staging registration is therefore not supported; rehearse
  registration on the hosted staging site.
- Backend verification (unchanged code; real Admin SDK verification tested with locally signed tokens): missing,
  malformed, wrong-key, expired, other-project (including production), wrong-issuer, HS256 and wrong-type tokens are
  refused; a valid token is accepted; any verifier error refuses.
- Service ENFORCEMENT for Firestore/Authentication stays OFF until the owner approves it after verification;
  registering the web app with App Check does not block existing traffic.
- Privacy: reCAPTCHA evaluates browser and interaction signals and sends them to Google. The privacy notice shown to
  students should say that registration and profile completion are protected by reCAPTCHA, with Google's Privacy Policy
  and Terms; students may be under 18 — an owner/supervisor decision before production. Use is limited to those two
  actions.

### 17.7 Registration rate limiting (assessment; no code change)

The limiter (5 per client per hour, 30 per hour overall) is an in-memory sliding window per PROCESS: it resets on every
cold start, restart and new revision, and multiplies with workers and instances. The client key is the TCP peer
address; on Cloud Run that peer is Google's front end, not the student, so all clients most likely share ONE key (the
per-client limit then behaves like a second global limit: stricter, never spoofable). `X-Forwarded-For` is
client-supplied and is deliberately not trusted (uvicorn `--no-proxy-headers`).

Staging configuration (practical): one worker, `--max-instances 1`, App Check required (the main protection),
`ROUTE2UNIKL_REGISTRATION_MAX_PER_CLIENT_PER_HOUR=10`, `ROUTE2UNIKL_REGISTRATION_MAX_PER_HOUR=30`. This is NOT durable
or distributed protection. **Production blocker:** a durable shared limiter. Lowest-cost proposal (no new service): a
Firestore counter per hashed client key and hour window, incremented in a transaction by the registration route (about
2 operations per attempt), plus the client address from the right-most trusted `X-Forwarded-For` entry once the
platform's header behaviour is verified. No Redis or paid service.

### 17.8 Environment variables

| Kind | Where | Variables |
|---|---|---|
| Public browser configuration | the terminal of the build (never `frontend/.env`), `frontend-staging-build.example.ps1` | `VITE_ROUTE2UNIKL_ENV=staging`, `VITE_ROUTE2UNIKL_API_BASE_URL` (Cloud Run https origin), `VITE_ROUTE2UNIKL_STAGING_PROJECT_ID`, the six `VITE_STAGING_FIREBASE_*` (from the registered web app; the API key included: it is public) |
| Public App Check site key | the same terminal | `VITE_STAGING_APP_CHECK_SITE_KEY` (reCAPTCHA Enterprise site key; public) |
| Hosted backend configuration (not secret) | Cloud Run environment variables, `backend-cloud-run-staging.env.yaml.example` | `ROUTE2UNIKL_FIREBASE_MODE=staging`, `ROUTE2UNIKL_STAGING_PROJECT_ID`, `ROUTE2UNIKL_CORS_ORIGINS`, `ROUTE2UNIKL_REGISTRATION_*`, later `ROUTE2UNIKL_STAGING_CAPABILITIES` / `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS` |
| Runtime identity | Cloud Run `--service-account` + variables | `ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE=attached`, `ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT` |
| Local staging backend | the owner's terminal, `backend-staging.example.ps1` | `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH` = the runtime identity's impersonated ADC file (local only; never in an image) |
| Server-side secrets | none | no provider key, no service-account key; Secret Manager not used |

Where to place the owner-held values when available: the staging web API key and the App Check site key go ONLY into
the build terminal (or the local, untracked `m63c-staging-config-local\frontend-staging.local.ps1`), never into Git,
`frontend/.env` or chat.

### 17.9 Manual cloud steps for the owner (each separately approved; in this order)

1. Billing: link a Cloud Billing account to `<staging-project-id>` (the project becomes Blaze); create a budget of
   USD 5 with alerts at 50/90/100 %.
2. APIs (console, staging project only): Cloud Run Admin, Artifact Registry, Cloud Build, reCAPTCHA Enterprise,
   Firebase App Check. (IAM Service Account Credentials and the Firebase APIs are already on.)
3. Identity: confirm the owner may deploy as the runtime account (`iam.serviceAccounts.actAs`; Owner has it). Grant
   the build identity what `gcloud run deploy --source` asks for, if it asks (Cloud Build / Artifact Registry roles in
   the staging project only).
4. Deploy the backend (17.10 step 3) with `--allow-unauthenticated` (grants public invoke on the service; the API
   authenticates every protected route with Firebase ID tokens) — an IAM change on that service only.
5. reCAPTCHA Enterprise: create a WEB key, score-based, no checkbox, domains `<staging-project-id>.web.app` and
   `<staging-project-id>.firebaseapp.com` (not localhost). Firebase console → App Check → register the web app with
   reCAPTCHA Enterprise and that key; leave enforcement OFF.
6. Firestore rules in staging: look at the currently published rules (console → Firestore → Rules) BEFORE any
   frontend deploy; if they are test-mode (open), the hardened repository rules must be deployed first (17.10 step 6).
7. Authentication → Settings → Authorised domains: `<staging-project-id>.web.app` and `.firebaseapp.com` (present);
   no change needed for Cloud Run (it does not sign users in).

### 17.10 Safe staging deployment sequence (SUPERSEDED by the revised sequence in 17.13; kept for the reasoning)

The staging database holds the ORIGINAL pre-2027 catalogue (the current backend lists none of it) and NO
account_access records (the current backend denies every student-data request; the hardened rules would lock everyone
out). Order and why:

1. **Approvals and billing** (17.9 steps 1–2).
2. **Catalogue migration** (migrator, local tool; section 16 / 10.8): plan → apply → verify (`b2c34399…`, 34 active +
   1 archived). Done first so that no deployed backend ever serves the legacy catalogue. Rollback: the tool's
   `rollback` with its backup.
3. **Backend, dark**: Cloud Run with the attached runtime identity, NO capabilities, `max-instances 1`, CORS = the
   Hosting origins. Nothing gated exists; student data needs account_access records (none yet) → denied, never
   exposed. Verify `https://<run.app>/api/health` = 200 and `/api/health/ready` = 200 (identity and project verified by
   the metadata server), and a CORS preflight from the Hosting origin listing `x-firebase-appcheck`. Rollback: delete
   the service or route traffic to the previous revision (`gcloud run services update-traffic --to-revisions`).
4. **Account-access backfill**: dry run (inspector) → apply (migrator, `--expect-service-account`) → dry run again:
   `ready_for_hardened_rules: true` (11 accounts). Rollback: additive; delete only the listed records if needed.
5. **App Check registration** (17.9 step 5), enforcement OFF.
6. **Hardened Firestore rules** (`firebase deploy --only firestore:rules --project <staging-project-id> --config
   <absolute path>`, from outside the repository, after a `--dry-run`). Only after step 4 is ready, so nobody is locked
   out; before any frontend exists, so no open rules are ever reachable from a deployed app. Rollback: republish the
   previous ruleset from the console history.
7. **Frontend**: staging build with the web configuration, the Cloud Run origin and the App Check site key into
   `frontend/dist-hosting`; `firebase deploy --only hosting --project <staging-project-id>` (the predeploy hook checks
   the build). Rollback: Hosting console → Release history → roll back, or `firebase hosting:disable --project
   <staging-project-id>` to take the site offline.
8. **Capabilities**, one at a time, by a new Cloud Run revision: `account_actions`, `self_deletion`,
   `admin_catalogue_writes`, `structured_recommendations` (+ flag), then `registration` last (App Check verified).
   Rollback: remove the name (new revision) — the route disappears.
9. **Acceptance tests** with the fictional accounts (passwords file outside the repository): sign-in (administrator,
   students, profile-less accounts → profile completion with App Check), legacy results reconfirmation, programmes
   (34), recommendations and plans, admin statistics, disable/enable, deletion of one fictional student, registration
   (App Check token accepted; without token 403; rate limit 429), sign-out; response headers of `index.html` and
   `/assets/*`.
10. **App Check enforcement** for Firestore/Authentication only after the metrics show verified requests, and only with
    the owner's approval.

Production remains locked throughout: catalogue apply/rollback (`PRODUCTION_RELEASE_AUTHORISATION`), Hosting deploys
(`PRODUCTION_HOSTING_DEPLOY_AUTHORISED`), the attached-identity mode (staging only) and the production policy (no gated
workflow).

### 17.11 Remaining blockers

Owner approvals and billing (17.9); the staging rules currently published are unknown to the tooling (inspector cannot
read rules) — check before any frontend deploy; the image has not been built (Docker unavailable locally; the first
`gcloud run deploy --source` is the first build); Hosting header precedence and Cloud Run `X-Forwarded-For` behaviour to
confirm after the first deploy; per-process rate limiting (production blocker: durable limiter); Firebase
Authentication Admin broader than needed (staging accepted; production custom role); service-account-level
impersonation bindings unverified (IAM API disabled); privacy notice for reCAPTCHA and under-18 users; no assessment
provider; production items of sections 9–13.

### 17.12 Local verification (M6-3D)

See PROJECT_STATUS.md section 8 BA for the results (backend unit, frontend unit, lint, disposable emulator suite,
placeholder builds, bundle scan, predeploy hook, container dependency check). Not executed: a Docker image build and
container start (Docker is not installed), any cloud command, the Firestore rules tests (rules unchanged).

### 17.13 Conditional acceptance and final deployment readiness (M6-3D review, 17 Dec 2026 MYT)

**Approved by the owner:** Firebase Hosting; Cloud Run `asia-southeast1`; the attached `staging-runtime` account
(keyless); App Check with reCAPTCHA Enterprise; direct HTTPS with exact CORS; one worker, max 1 instance, min 0
instances; the keyword (lexical) retrieval for staging; no additional infrastructure. **Not yet authorised:** billing,
APIs, provisioning, deployment. M6-3D local work is CONDITIONALLY accepted.

**Defects found in the targeted review (fixed):**
1. **Cloud Build source upload (critical).** `gcloud builds submit` / `gcloud run deploy --source` upload the source
   folder to a Cloud Storage bucket according to `.gcloudignore`, NOT `.dockerignore`. Without one, the upload of
   `backend/` would have contained 15,703 files including `serviceAccountKey.json` (the production key), `backend/.env`,
   `.venv/`, `chroma_db/` and `.cache/`. `backend/.gcloudignore` is now an allowlist; checked offline with
   `gcloud meta list-files-for-upload backend` (isolated empty gcloud configuration): exactly 53 files (Dockerfile,
   `.dockerignore`, `requirements.txt`, `main.py`, `core/`, `routes/`, `services/`, `data/`).
2. **Token source of the attached identity (hardening).** Tokens are now requested for the metadata server's `default`
   account (the alias every Google Cloud runtime serves), which `_create_app` has just verified to be exactly the
   expected runtime account; previously the explicit e-mail path was used, which was not verified for Cloud Run.

**Confirmed without change:** `python:3.12-slim` (= the tested 3.12); the image holds exactly the 51 runtime files
(started locally from a copy of that layout: fails closed unconfigured and off Google Cloud; health 200, ready 503,
data 503, protected routes 401); non-root user; `$PORT`; no credential, `.env`, database, password or evidence can
enter the upload or the image; all 45 pins resolve for Linux CPython 3.12 (`pip --dry-run --only-binary`,
manylinux wheels for the 8 native packages, identical closure); the attached identity verifies the exact project and
account before any credential exists, with no fallback; App Check verification uses the app's explicit project;
registration and profile completion send `X-Firebase-AppCheck`, which the CORS preflight allows; no token = no request;
other-project tokens refused; no debug token; registration without `app_check` stays unavailable (503); keyword
retrieval and structured recommendations work with ChromaDB, ONNX and Pillow absent (9 + 209 tests).

**Mandatory acceptance gates (not verifiable locally; Docker is not installed and not needed):** the first Cloud Build
must succeed; the deployed revision must answer `/api/health` 200 AND `/api/health/ready` 200 (the readiness check
proves the metadata server reported the staging project and the runtime account); otherwise stop and roll back.

**Limitations recorded:** the registration limiter is per process — one worker and one instance reduce but do not remove
its limits; every restart or new revision resets the counters; the client address seen behind Cloud Run must be
verified after deployment; App Check is an additional layer, not a guarantee against all automated abuse; a durable
shared limiter remains a PRODUCTION blocker. The hosted backend supports only lexical retrieval (no vector retrieval;
the local vector adapter is unchanged); real AI question generation and retrieval-augmented generation are validated
in M7. reCAPTCHA sends browser and interaction signals to Google: the student privacy notice must disclose it (Google
Privacy Policy and Terms), and use by students under 18 needs the owner's and supervisor's decision before production;
it runs only on registration and profile completion.

**Costs (final):** Cloud Run requires a Cloud Billing account (the Firebase project becomes Blaze). Free allowances are
per BILLING ACCOUNT (Cloud Run, Cloud Build, Artifact Registry) or per organisation (reCAPTCHA) and are shared with any
other project on that account; Singapore is a Tier 2 Cloud Run region. The two Hosting figures (360 MB/day on the
pricing page, 10 GB/month on the quotas page) are of the same order (about 10–11 GB/month), far above FYP use.
Artifact Registry: each image is roughly 0.2–0.3 GB, so more than two stored images can exceed the 0.5 GB free
storage (about USD 0.10 per GB-month). Practical estimate: **USD 0–2 per month (about MYR 0–9; at roughly MYR 4.5 per
USD — check the current rate)**; one-off builds within the 2,500 free build-minutes. **Budget alert: USD 5 (about
MYR 23).** Budget alerts are NOT spending caps; max instances = 1 limits but does not guarantee zero cost; external AI
provider costs are excluded (none configured).

**Revised deployment sequence (each step separately approved; replaces 17.10):**

| Step | What | Who / tool | Why here |
|---|---|---|---|
| A | Link billing; USD 5 budget scoped to the staging project | owner, console | prerequisite of Cloud Run |
| B | Enable APIs: Cloud Run Admin, Artifact Registry, Cloud Build, reCAPTCHA Enterprise, Firebase App Check | owner, console | |
| C | **Read the currently published staging Firestore rules** (Firestore → Rules; read-only) | owner, console | If they are test-mode/open, propose publishing a temporary DENY-ALL ruleset (browsers get nothing; the backend's Admin SDK is unaffected; nobody can be locked out of anything they need, since no frontend exists) as a separate approved rules change |
| D | Runtime identity and deploy permissions: owner `actAs` on the runtime account (Owner has it); grant the build identity only what the first build asks for | owner | |
| E | App Check: reCAPTCHA Enterprise web key (score-based, domains = the two staging Hosting domains, never localhost); register the web app in App Check; enforcement OFF | owner, console | no traffic effect; needed before L and N |
| F | Image: list upload files (53) → create the Artifact Registry repository → `gcloud builds submit` → image listed | owner, gcloud | acceptance gate 1 |
| G | Catalogue migration REHEARSAL: plan (inspector) → apply (migrator) → verify `b2c34399…` → rollback → verify source `9ba7d591…` → re-apply → verify; new evidence folders (the seed evidence is never overwritten) | migrator, local tool | before any backend serves the catalogue |
| H | Account-access backfill: dry run → apply (`--expect-service-account` migrator) → dry run `ready_for_hardened_rules: true` | migrator, local tool | before the rules |
| I | Hardened rules: `--dry-run`, then deploy to staging (outside the repository, `--config`) | owner, Firebase CLI | only after H is ready |
| J | Cloud Run PRIVATE (`--no-allow-unauthenticated`), attached runtime account, NO capabilities, min 0 / max 1 | owner, gcloud | never publicly exposed before verified |
| K | With the owner's identity token: health 200, ready 200 (acceptance gate 2), CORS preflight from the Hosting origin allows `x-firebase-appcheck`; then grant public invoke (`allUsers` → `roles/run.invoker`, this service only) | owner | public only once correct |
| L | Hosting: staging build (web configuration, Cloud Run origin, App Check site key) into `frontend/dist-hosting` → `firebase deploy --only hosting --project <staging>` (predeploy guard); check `index.html` / `/assets/*` headers | owner | after I and K: safe rules, ready API |
| M | Capabilities one at a time by `--no-traffic --tag candidate` revisions (verify, then migrate traffic): `account_actions`, `self_deletion`, `admin_catalogue_writes`, `structured_recommendations` (+ flag); acceptance tests with the fictional accounts | owner | |
| N | `registration` last: registration with a real App Check token accepted, without token 403, rate limit 429; App Check metrics reviewed; enforcement for Firestore/Auth only by a later explicit decision | owner | after verified App Check |

Rollback per step: G — the tool's rollback (rehearsed in G itself); H — additive (delete listed records only); I —
republish the previous ruleset; J/K/M — `update-traffic --to-revisions=<previous>=100`, remove a capability (new
revision), or remove the `allUsers` binding; L — Hosting release history roll back or `firebase hosting:disable`.
Production is untouched throughout (catalogue and Hosting production locks; attached mode staging-only).

**Exact next manual step: A (billing and budget), owner, console — RELEASE_READINESS_RUNBOOK.md section 17.14.**

### 17.14 Manual step A — link billing to the staging project and set a USD 5 budget (owner; nothing else)

Before you start: have a payment method for a Google payments profile (Malaysia address; credit/debit card; a small
temporary verification charge may appear). The billing account's currency is fixed when it is created (MYR is fine;
then enter the budget as about MYR 23).

1. Open **https://console.firebase.google.com/project/route2unikl-staging/usage/details** (Firebase console → project
   **Route2UniKL Staging** → gear icon → *Usage and billing* → *Details & settings*).
2. Confirm the project: the page header shows **Route2UniKL Staging**; *Project settings* shows Project ID
   **route2unikl-staging** and the staging project number. If it says **route2unikl** (no "-staging"), STOP: that is
   production.
3. Click **Modify plan** → **Blaze (pay as you go)** → choose an existing Cloud Billing account or **Create a Cloud
   Billing account** and enter the payment profile. When the flow offers a budget alert, you may set it here; otherwise
   continue with step 5.
4. Do not change anything in the production project, and do not link the production project to billing in this step.
5. Budget: open **https://console.cloud.google.com/billing** → select the billing account you just used → **Budgets &
   alerts** → **Create budget**:
   - Name: `route2unikl-staging-monthly`.
   - Scope → *Projects*: select ONLY **route2unikl-staging** (clear every other project); *Services*: all.
   - Amount: *Specified amount*, **USD 5** (or about MYR 23 if the account is in MYR).
   - Actions: alert thresholds **50 %, 90 %, 100 % of actual** and **100 % of forecasted** spend; e-mail to billing
     admins and users. Save. (This notifies; it does not stop spending.)
6. Verify:
   - Firebase console → Route2UniKL Staging → *Usage and billing*: plan = **Blaze**.
   - **https://console.cloud.google.com/billing/linkedaccount?project=route2unikl-staging**: shows your billing account.
   - The billing account's *Account management* page lists **route2unikl-staging**; it should NOT list **route2unikl**
     unless production was already linked before.
   - The budget appears under *Budgets & alerts* with scope "1 project".
7. Report back: plan shown, billing account linked (name only), budget created. Do not enable APIs yet.

**Later steps (one at a time, each after approval):**
- B: APIs & Services → Enable: Cloud Run Admin API, Artifact Registry API, Cloud Build API, reCAPTCHA Enterprise API,
  Firebase App Check API (staging project only).
- C: Firestore → Rules → read the published rules and the date; report (do not publish anything).
- D: IAM → confirm you are Owner; nothing to grant unless the first build reports a missing permission.
- E: Security → reCAPTCHA (Enterprise) → Create key: *Website*, domains `<staging-project-id>.web.app` and
  `<staging-project-id>.firebaseapp.com`, no checkbox challenge; then Firebase → App Check → Apps → register the web app
  with reCAPTCHA Enterprise and the site key; leave every API's enforcement *Unenforced*.

## 18. Revised roadmap: real staging Firebase before hosting (17 Dec 2026 MYT)

The owner postponed public hosting, Cloud Run and billing (section 17 stays prepared and conditionally accepted). Staging
stays on Spark. Order: **M6-3E** real staging catalogue migration + rollback rehearsal, account-access backfill, rules
inspection and (approved) hardened rules → **M6-3F** local React (port 5174) and FastAPI (port 8001) connected to the
REAL staging Firebase with complete CRUD and security acceptance → **M7** live AI and RAG → production migration
(separately approved) → hosting and billing. Exact procedures, commands, App Check debug-provider steps, the rules
inspection procedure, the acceptance matrix and quota estimates: **docs/STAGING_ACCEPTANCE_PLAN.md**.

M6-3E/F preparation changes (uncommitted): local-staging mode (backend `ROUTE2UNIKL_LOCAL_STAGING=enabled`: loopback CORS
only, credential file + pinned runtime identity required, refused with the attached identity, in emulator and production;
frontend `VITE_ROUTE2UNIKL_LOCAL_STAGING=true`: Vite dev server only, loopback API, App Check debug token
`VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN` only there, every build refuses both, separate Vite cache); the runtime
identity can be pinned with a credential file (`ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT`); the catalogue release tool's
`apply` and `rollback` require `--expect-service-account` outside emulator mode (finding: any writing account of the
project, e.g. the runtime account, was accepted). The staging identities cannot read Firestore rules (tested): the rules are
inspected by the owner in the console (plan section 5).

## 19. M6-4 FYP demonstration release (production `route2unikl`; 22 Dec 2026 MYT)

Status: **P0A code implemented and verified locally, UNCOMMITTED; nothing deployed, migrated or written; production and
staging Firebase not contacted by P0A or this documentation update.** Every step below needs the owner's explicit
approval at the time. Every existing rollback, verification, approval and deployment restriction of this runbook and of
CLAUDE.md still applies.

### 19.1 Three different things

- **Immediate FYP demonstration release:** production registration is **CLOSED**: no browser and no backend
  registration; the login page says new registration is unavailable and `/register` refuses to submit. Local servers on
  the owner's machine (no hosting). The backend may enable only `structured_recommendations` (both
  `ROUTE2UNIKL_PRODUCTION_CAPABILITIES=structured_recommendations` and `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled`).
  No AI assessment provider, OCR, account actions, self-deletion or catalogue writes.
- **Existing fictional production accounts** (11 Auth accounts including 1 administrator, M6-1): sign-in is permitted
  only under the applicable access checks. Students pass the login access probe, and every backend student-data route
  requires an active `account_access/{uid}` record. Administrators pass `require_admin` (enabled account, live
  `admin: true` claim, active access record). Without the backfill (19.2 step 2) the backend refuses all of them,
  administrators included.
- **Future real-student release (separate; not approved):** backend registration with App Check, rate limiting (shared
  limiter decision, section 11), consent and age-policy controls (students may be under 18; no AI provider is approved
  for them) and a security acceptance, each a separate requirement and approval. Hosting (section 17) belongs there too.
- **Limitation:** registration is closed in the APPLICATION only. Firebase Authentication's own sign-up API stays enabled
  at project level and P0A does not change it. An account created through it receives no access record: the backend
  refuses it, and so do the hardened rules once deployed; under the deployed M1.5B rules it could still create its own
  profile documents. Disabling sign-up in Firebase Authentication is a separate, owner-approved production configuration
  change.

### 19.2 Production deployment dependencies (in this order; each a separately approved gate)

1. **Production 2027 catalogue readiness.** The 2027 catalogue release (`backend/scripts/catalogue_2027_release.py`, section
   10.8). Its production apply stays LOCKED in code; unlocking it is its own reviewed and approved gate. Until then
   production `programs` holds the legacy pre-2027 catalogue, no programme has established requirements, and
   recommendations come back empty (`requirements_not_established`).
   *M6-4 P0B (22 Dec 2026, uncommitted):* the authorisation is now strict, bound to the writer identity, and expires
   after at most 48 hours; production rollback is plan-bound (section 10.8). The lock is still `None`. The later gates
   are below; each needs the owner's separate approval, and none has started:
   - **P1-ID:** the owner creates the migration identity (Cloud Datastore User, impersonation only, no key file).
   - **P1a:** read-only production dry run with the read-only inspector; the plan is reviewed.
   - **P1b:** authorisation commit (plan fingerprint, writer identity, `expires_at` 48 hours ahead).
   - **P1c:** apply.
   - **P1d:** independent read-only verification (`b2c34399…`, 34 active / 1 archived, the other collections
     unchanged).
   - **P1e:** re-lock commit, and removal of the writer grant.
2. **Production `account_access` backfill.** Dry run, owner review, apply with `--expect-service-account`, then a second
   dry run reporting `ready_for_hardened_rules: true` (sections 3 and 10.9). It must cover every account, the administrator
   included.
3. **Backend/frontend compatibility.** The P0A backend and frontend (local servers, 19.4) against production data and the
   currently deployed M1.5B rules: sign-in, the student pages and the administrator pages must work before and after the
   hardened rules. Open item: the deployed rules still use the legacy two-value `recordType` convention for browser
   writes (PROJECT_STATUS.md section 5, S2; FIRESTORE_BASELINE.md); reconcile it before cutover.
4. **Hardened-rules deployment.** Only after step 2 is verified (19.3). Dry run first, from outside the repository with
   `--config` (CLAUDE.md). The preserved copy of the deployed M1.5B rules (owner-held, outside Git) is the rollback.
5. **Browser smoke tests and UAT.** Registration closed (login notice; `/register` refuses to submit); student and
   administrator sign-in; recommendations and preparation plan if enabled; sign-out. Evidence outside Git.

The 2027 catalogue tools and every production Firebase write (catalogue, backfill, rules) remain LOCKED until their own
separately approved gates.

### 19.3 Preventing a lock-out

- The hardened rules refuse every account without an active access record. Deploy them only after the backfill is
  verified `ready_for_hardened_rules: true` for every account, and re-run the backfill dry run immediately before the
  rules deploy: an account created since (for example through the Auth sign-up API) would otherwise be locked out and
  needs an owner decision first.
- The P0A backend refuses student data to accounts without a record in every mode. Do not offer the local production
  servers to users before step 2 (the refusal is a 403, not data loss).
- No application registration path exists in production, so the application cannot create an account without a record.
- Rollback: republish the preserved M1.5B rules (section 10.4; FIRESTORE_BASELINE.md section 6); stop the local servers.
  The backfill records can stay (they have no effect under the M1.5B rules).

### 19.4 Local production servers (not run yet; owner approval for every run)

Backend `127.0.0.1:8002` and frontend `127.0.0.1:5175`, as in CLAUDE.md ("Local production") and
`docs/config-examples/backend-production.example.ps1`:

- Backend from `backend/`: `ROUTE2UNIKL_FIREBASE_MODE=production`, `ROUTE2UNIKL_LOCAL_PRODUCTION=enabled`,
  `ROUTE2UNIKL_CORS_ORIGINS=http://localhost:5175,http://127.0.0.1:5175`, then
  `.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8002`.
- Frontend from `frontend/`: `VITE_ROUTE2UNIKL_ENV=production`, `VITE_ROUTE2UNIKL_LOCAL_PRODUCTION=true`,
  `VITE_ROUTE2UNIKL_API_BASE_URL=http://127.0.0.1:8002`, then
  `node .\node_modules\vite\bin\vite.js --host=127.0.0.1 --port=5175 --strictPort` (dev server only; a build refuses
  the flag).
- Bind EXACTLY `127.0.0.1`: never `0.0.0.0`, a LAN or a public interface. CORS limits browser origins, not network
  reachability. Never use `backend/Dockerfile` for this: it binds `0.0.0.0`, and a locally run container does not
  guarantee the hosted-runtime guard.
- `ROUTE2UNIKL_ASSESSMENT_PROVIDER` must be unset both in the window and in `backend/.env` (read without overriding the
  shell). Check the variable name only; never print the file.
