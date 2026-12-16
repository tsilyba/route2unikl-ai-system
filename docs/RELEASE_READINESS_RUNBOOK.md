# Route2UniKL — Staging and Production Readiness Runbook (M5-2)

Status (16 Dec 2026): **accepted and committed (M5-2); prepared and verified locally only.** No staging project exists and nothing has been deployed.
Production Firebase was contacted once, strictly read-only, for the M6-1 inspection on 16 Dec 2026 (section 9). M6-2 (16 Dec 2026, uncommitted): legacy compatibility, the cloud-capable catalogue release tool (production apply locked), registration protection and the cutover procedure (sections 10-13) are prepared and rehearsed on a disposable emulator only; no cloud contact. M6-2 completion patch (16 Dec 2026, committed as `213dcf9` with M6-2): strict frontend environment isolation (section 1), a reliable disposable integration runner (section 14), the legacy-archive review (section 15) and the minimal staging checklist (section 13). M6-3B/M6-3C (17 Dec 2026 MYT, uncommitted): the owner created `route2unikl-staging` and three impersonated identities; a read-only, owner-authorised staging preflight verified it empty and least-privileged; the staging seeder and credential compatibility fixes were tested on a disposable emulator; and the owner-approved fictional seed was applied to staging and verified (section 16.9). No migration, backfill or rules deploy. Every step below that touches a cloud project needs the
owner's explicit approval at the time (CLAUDE.md, "Actions that require explicit owner approval").

## 1. Environments

| | Emulator (development) | Staging (`route2unikl-staging`, M6-3B) | Production (`route2unikl`) |
|---|---|---|---|
| Backend `ROUTE2UNIKL_FIREBASE_MODE` | `emulator` | `staging` | `production` |
| Firebase project | `demo-route2unikl` (demo-) | `ROUTE2UNIKL_STAGING_PROJECT_ID` — never `route2unikl`, never `demo-…` | exactly `route2unikl` (checked against the key) |
| Credentials | none (emulator) | `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH`, absolute, outside the repository: a staging key, or (M6-3C) an impersonated-service-account ADC file of the staging project (no delegation chain, no foreign quota project) | `backend/serviceAccountKey.json` (not committed; a key only) |
| Emulator settings | required (loopback) | refused | refused |
| CORS (`ROUTE2UNIKL_CORS_ORIGINS`) | optional; default `http://localhost:5173`, `http://127.0.0.1:5173` | **required**, exact `https://` origins | **required**, exact `https://` origins |
| Gated workflows | all (recommendations also need `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled`) | **none** unless listed in `ROUTE2UNIKL_STAGING_CAPABILITIES` | **none** (blocked pending an authorised release) |
| Frontend `VITE_ROUTE2UNIKL_ENV` | `emulator` (dev server only; builds refused) | `staging` (`--mode staging` build) | `production` build |
| Frontend API (`VITE_ROUTE2UNIKL_API_BASE_URL`) | optional; default `http://localhost:8000` | **required** `https://` origin | **required** `https://` origin |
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
| `production` | the selector, the API address, the six `VITE_FIREBASE_*` | any staging or emulator variable |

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
| A separate migration service account (to be created by the owner, release window only) | `catalogue_2027_release.py apply`, `account_access_backfill.py --apply` | Cloud Datastore User (Firestore read/write) and Firebase Authentication Viewer (the backfill reads Auth); no IAM, rules or export roles. Credentials via impersonation (no key file) or a key stored outside the repository and deleted after the release. |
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
  rollback are refused. The release change sets it, in a reviewed commit, to `{"id": <release ID>,
  "plan_fingerprint": <the reviewed production plan>, "backup_sha256": <filled after the apply, for a rollback>}`.
- Apply (migration identity): `apply --mode production --project route2unikl --database "(default)" --credentials
  <file> --plan <plan> --approve-plan-fingerprint <fp> --confirm-project route2unikl --confirm-database "(default)"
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

### 10.11 Smoke tests (owner's accounts and one fictional test account created for the purpose, deleted after)

Sign-in (administrator and a student), student data pages, a profile-less account completing its profile, a legacy
student reconfirming results, the dashboard statistics (legacy counts visible, nothing counted as completed that is
legacy), programme listing (34), recommendations and preparation plan, disable / enable of the test account,
registration (rate limit and App Check), sign-out. Record the evidence (FIRESTORE_BASELINE.md).

### 10.12 Targeted rollback (per step; never a whole-database import)

| Step | Rollback |
|---|---|
| Catalogue migration | `catalogue_2027_release.py rollback` with the apply backup and its SHA-256 (production: with the release authorisation): only while the catalogue is still exactly the migrated one; restores each changed field (added fields removed, M101 title restored). After later edits: a reviewed, targeted correction instead. Last resort: `gcloud firestore import --collection-ids=programs` of the pre-release export — it overwrites every programme document, so any later catalogue edit is lost; owner decision only. |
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
  usage beyond it; reCAPTCHA v3 is free), register the site key, and decide enforcement. The frontend attaches a token
  only when a token provider is configured (none today). **Release blocker:** the frontend does not yet initialise
  App Check (`firebase/app-check`), so registration cannot succeed in staging or production until a separate change
  adds it (its public site-key variable must then be added to the browser selection in `browserEnvironment.js`).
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
