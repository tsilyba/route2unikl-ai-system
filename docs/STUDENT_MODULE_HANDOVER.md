# Student Module Handover (M4-4A to M4-4E)

| | |
|---|---|
| Date | 3 December 2026 (MYT); updated 4 December 2026 at the admin-module closure |
| Branch / checkpoint | `feature/admin-module`: Admin Batch 1 committed as `38a9e86`; Batches 2–3 and the UI refinement in the admin-closure commit |
| Handed over to | Student Module developer (project partner) |
| Owner of the admin module | Project owner (continues on Admin Batches) |

M4-4A (student academic profile) is **deferred to the Student Module developer**. It was stopped during
inspection: **no student-side code, rule or data was changed.** Everything marked **PROPOSED** below is a design
for you to review, change and get approved; it does not exist in the code. Everything marked **IMPLEMENTED**
exists and is tested.

Read first: [CLAUDE.md](../CLAUDE.md) (security rules, approvals, milestone workflow),
[PROJECT_STATUS.md](PROJECT_STATUS.md) sections 8 AA, AJ and AK, and
[ELIGIBILITY_ENGINE_DESIGN.md](ELIGIBILITY_ENGINE_DESIGN.md).

## 1. Shared eligibility and programme infrastructure (IMPLEMENTED)

| Component | File | Status | Use it for |
|---|---|---|---|
| Programme repository | `backend/services/program_repository.py` | Live | The only way to read `programs`. `list_programs(include_archived=False, level=None, include_eligibility=False)`, `get_program(id)`. Validates every document; no JSON fallback; `eligibility` only with `include_eligibility=True` |
| Public programme API | `backend/routes/programs.py` | Live, public, read-only | `GET /api/programs[?level=]`, `GET /api/programs/{id}`: active programmes only; never returns `eligibility` |
| SPM subject catalogue | `backend/data/subjects/spm_subject_catalogue.json`, `backend/services/subject_catalogue.py` | Standalone | Canonical subject IDs (95, from SPM 2021), approved aliases, grade scale and statuses (credit, pass, fail, absent `TH`, CEFR, invalid), `resolve_results` (one grade per subject) |
| Eligibility schema v1 | `backend/services/eligibility_schema.py`, `backend/data/eligibility/general_spm_policy.json` | Standalone | `validate_eligibility`, `rule_state`; only `verified`/`provisional` rules may support a positive claim |
| Eligibility evaluator | `backend/services/eligibility_evaluator.py` | Standalone | `prepare_student(raw)` (sealed profile) then `evaluate_programme(...)`; never accepts an assessment score |
| Structured recommendation | `backend/services/structured_recommendation.py` | **Inactive** (no route uses it) | `recommend(...)`: readiness states, intake matching, suitability index, assessment trust (`server_validated` only) |
| Firestore storage checks | `backend/services/firestore_storage.py` | Used by migration and admin writes | Nested arrays, sizes, field names. Run on anything you store |
| Live legacy recommender | `backend/services/recommendation_service.py`, `POST /api/assessment/recommend` | **Live** | Legacy criteria fields; findings E3/E4 still open |
| Admin programme management | `backend/services/program_admin_service.py`, `backend/routes/admin_programs.py`, `admin_programme_drafts.py`, `admin_overview.py`, `admin_system.py` | Accepted (admin module) | Admin-only; edits some programme fields; drafts; announcements (section 6) |

## 2. M4-4A inspection findings (IMPLEMENTED state of the student flow)

- `results/{uid}` is written **by the browser** (`ManualGradeEntry.jsx`, `UploadResults.jsx`) as a full overwrite:
  `userId, email, results[{subject, grade}], updatedAt, status, recordType, verificationMethod`; `firestore.rules`
  (`isValidResults`) checks only this shape and 1–20 entries, not the subjects or grades.
- Subject names are **free text**; the fixed rows are `BAHASA MELAYU`, `BAHASA INGGERIS`, `MATEMATIK`, `SEJARAH`
  (`frontend/src/utils/gradeEntry.js`). Grades are `VALID_GRADES` (A+ … G); `TH` (absent) cannot be entered.
- **Missing for the structured path:** qualification type, SPM exam year, intended intake and an explicit
  profile-completeness confirmation. Neither `results` documents nor the rules have these fields.
- `status: "verified"` with `AI_OCR_GEMINI` is still accepted by the rules but is **self-asserted** by the browser;
  OCR is disabled (M1.5C deferred).
- `Recommendation.jsx` reads `users`, `results`, `ai_assessments` in the browser, sends a default score of 85 when
  none exists, and keeps a client-side JSON fallback. `PreparationPlan.jsx` and `Recommendation.jsx` import
  `unikl_foundation_testplan.json`; `rag_orchestrator.py` reads programme IDs from the JSON.
- `POST /api/assessment/recommend` uses `ensure_same_user` and the verified uid, but trusts client-supplied
  interests, grades and score when present (E3/E4).

## 3. `academicProfile` and `ocrDraft` storage (IMPLEMENTED in Student Batch 1, committed)

Implemented as below with these differences (authoritative contract: PROJECT_STATUS.md section 8 AQ):
`profileComplete` is `declarationComplete` (the student's declaration; completeness is computed as `readiness` on
every read, not stored); `issues` are not stored (invalid input is refused with 422 instead); results entries are
`{subjectId, grade}` (the original text is kept only in the draft entries `{text, grade}`). The legacy fields are
rewritten on every save, so `user_admin_service.py` needed no change.

UAT corrections (PROJECT_STATUS.md section 8 AQ): `evidenceType` (`actual_spm` | `current_school_grades`, set by the
server from `users/{uid}.role`, never from the request); `intendedIntake` may be `NOT_YET_LISTED`; responses add
`readiness.intake` (feasibility, separate from completeness) and `readiness.assessment` (`allowed`, `reason`), which
`POST /api/assessment/generate-questions` also enforces (409 `ACADEMIC_PROFILE_NOT_READY`). For Batch 2: the
assessment's provider labels, single-neighbour programme match and JSON/ChromaDB data are documented there.

The original proposal:

Recommended: keep `results/{uid}` as the container, make it **server-written only** (FastAPI + Admin SDK), and
add two maps. Needs owner approval and the [FIRESTORE_BASELINE.md](FIRESTORE_BASELINE.md) rules-change
procedure with rules tests.

```text
results/{uid}
  academicProfile:                        # the only input to eligibility
    schemaVersion: 1
    qualification: "SPM"                  # only SPM is evaluated (from exam year 2021)
    examYear: 2025
    intendedIntake: "2027-JUL"            # a token of the manifest intake_convention
    results: [{subjectId: "MATEMATIK", grade: "A", enteredAs: "Matematik"}]
    source: "manual_entry" | "ocr_confirmed"
    profileComplete: true                 # student's explicit confirmation, re-checked by the server
    issues: [...]                         # server-computed: unknown subjects, duplicates, conflicts
    revision: 3
    updatedAt: <server timestamp>
  ocrDraft:                               # never used for eligibility or recommendations
    status: "ocr_unconfirmed"
    extracted: [{text, grade, suggestedSubjectId}]
    createdAt, expiresAt
```

- Grades are validated with the subject catalogue and `eligibility_evaluator.prepare_student` (the same code for
  manual entry and OCR). Unknown subjects, conflicting duplicates and invalid grades are reported, never dropped.
- An OCR draft becomes `academicProfile` only when the student confirms it; no browser-written `verified` status.
- Existing legacy fields (`results`, `status`, `recordType`, `verificationMethod`) stay readable until migrated;
  `services/user_admin_service.py` reads them for the admin summary and must be updated with them.
- Alternative (also acceptable): a separate server-only collection `academic_profiles/{uid}`. Decide before M4-4A.

## 4. Authentication, API and Firestore security requirements (binding)

- Identity only from the verified Firebase ID token (`get_current_user`); never from a client `userId`. Use `/me/...`
  routes, or `ensure_same_user` where a path names a user.
- In emulator mode, student routes must also use `core/student_access.py` (refuses accounts being deleted).
- The Admin SDK bypasses `firestore.rules`: every route authorises the caller itself.
- No mock or fallback data to hide an auth or authorisation failure; 401/403/503 stay visible.
- Client-supplied grades, scores and answers are self-asserted; never treat them as verified.
- No provider keys in `VITE_*`; AI and OCR only through FastAPI (OCR needs the provider-terms and privacy review).
- Live AI calls, seeders, `seed_chroma.py`, production or staging starts, and deployments need owner approval each time.
- Rules changes: FIRESTORE_BASELINE procedure, emulator rules tests, run the Firebase CLI from outside the repository.
- OCR (Student Batch 1B, PROJECT_STATUS.md section 8 AR): only through `/api/me/ocr/*`. Consent is recorded server-side
  in `ocr_consents/{uid}` and is never sufficient on its own. Upload stays off until a provider in
  `services/ocr_providers.POLICIES` is permitted for students; none is. The developer harness in
  `backend/scripts/ocr_dev/` is for adults and fictional slips only.
  Since AR.1:
  - uploads are decoded with Pillow (`backend/requirements-ocr.txt`; without it reading stays off) and re-encoded
    without metadata;
  - unclear or missing grades are stored as `gradeUnresolved` and must be chosen by the student before confirming;
  - `ocr_consents` is deleted with the account.

  Setup: from `backend/`, run `.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt` (also in any future
  deployment).

  AR.2, live benchmark v2 (6 Dec 2026, `gemini-3.5-flash-lite`, prompt `spm-slip-v2-2026-12-06`):
  - 5/5 requests; 40/40 subjects; 37/37 readable grades; 3/3 ambiguous grades left unresolved; no identifiers;
    mean 1,945 ms.
  - This is accuracy on five **synthetic fictional slips** only, not real-world OCR accuracy on actual SPM slips,
    which has not been measured.
  - Reports stay outside the repository (`%USERPROFILE%\route2unikl-ocr-dev\`), never committed.
  - Gemini remains blocked for students.

  AR.3 (7 Dec 2026):
  - Owner and supervisor kept Google AI Studio (Gemini) as the provider. That decision does not resolve Gemini's
    under-18 terms, so live OCR stays off for real students and cloud deployments.
  - A local developer demonstration exists, off by default. It needs all of: emulator mode, a uid listed in
    `ROUTE2UNIKL_OCR_DEMO_DEVELOPER_UIDS`, a verified fixture folder, and the key in the server environment only.
    Only byte-identical fictional fixtures are sent to Gemini; everything else in the pipeline is unchanged.

  AR.4 (10 Dec 2026, accepted and committed):
  - Owner live browser UAT of the demonstration passed: consent modal; a fictional slip read by
    `gemini-3.5-flash-lite`; all six subjects recognised; all three ambiguous grades highlighted and left unresolved;
    manual correction and confirmation; the profile persisted after a refresh. One synthetic slip, not a real-world
    accuracy measure.
  - Consent notice v3 (`ocr-consent-2026-12-10-v3`): no longer promises that grades are "never guessed"; it says the
    reading can be wrong and must be checked. v2 consents are outdated.
  - Gemini stays limited to the local fictional-slip demonstration; real students and cloud deployments stay blocked.

  Student Batch 2 (10 Dec 2026, accepted after owner browser UAT and committed, not pushed; PROJECT_STATUS.md section 8 AS):
  - Assessment: `POST /api/assessment/start` / `submit`, `GET /api/assessment/current`; server-owned
    `assessment_sessions/{uid}`, server scoring, no answer keys in the browser, one submission; one configured provider
    (`ROUTE2UNIKL_ASSESSMENT_PROVIDER` + `ROUTE2UNIKL_ASSESSMENT_MODEL`, none by default), no fallback; Gemini not
    permitted; `synthetic_demo` for the emulator. `/generate-questions` and `rag_orchestrator.py` were removed.
  - `GET /api/me/recommendations` (contract v3) behind `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled`, emulator only.
    Batch 3 (M4-4D/E) switches `Recommendation.jsx` / `PreparationPlan.jsx` to it and retires `/recommend`.
  - UAT corrections (section 8 AS.1): autosave/resume through `PUT /api/assessment/progress` (revision-checked; a stale
    tab never overwrites newer progress); result page shows per-area percentages only; only programmes in the selected
    interests are ranked, other eligible ones are in `explore_other_programmes`; assessment comparability is judged
    within that group; demonstration evidence is flagged; `ranking.status` may be `all_tied`.
  - Owner UAT (section 8 AS.2): assessment flow, autosave recovery, results page and the Sejarah TH synthetic student
    (200, ready, final, no_candidates, 0 positive, 31 excluded, 3 requirements not established) passed. Backend
    1129/1129, frontend 317/317, build PASS, disposable emulator 100/100; the migrated-catalogue module refuses the
    disposable project by design; 17 pre-existing legacy lint problems remain.

  Student Batch 3 (11 Dec 2026, committed; PROJECT_STATUS.md section 8 AT):
  - `Recommendation.jsx` / `PreparationPlan.jsx` use only `GET /api/me/recommendations` and the new
    `GET /api/me/preparation-plan?programId=` (same flag, emulator only). No JSON import; `/api/assessment/recommend` is
    retired (410).
  - RAG: `services/programme_retrieval.py` (current Firestore passages, BM25 default, isolated vector adapter);
    questions cite retrieved programme IDs; retrieval provenance stored in the session. Live RAG not yet verified.
  - Demonstration scores count only in the local demonstration workflow; assessments for other interests are `stale`.
  - Pathway flag `review_only` (MIMET-2 representation); R03/R04 records unchanged pending source verification.
  - Browser UAT corrections (PROJECT_STATUS.md section 8 AT.1): student-facing wording (no revision numbers,
    "Programme matching score", one provisional explanation, evidence-aware ranking text, "July 2027" intake names);
    top-score ties shown prominently with the shared score breakdown; "View preparation plan" / "View preparation
    guidance" buttons; plan contract v2 (`standing.requirements`, one `assessment.insight`, `assessment.used`; a
    demonstration score is described only when it applies to the programme's field); compact mobile menu and
    "Step X of 5" stepper (desktop unchanged); no horizontal overflow at 320–1280 px in headless Chrome.
  - **Accepted and committed (11 Dec 2026, PROJECT_STATUS.md section 8 AT.2):** owner browser UAT passed. Known
    limitations: 9 pre-existing lint problems in untouched legacy files; mobile verified only in device emulation and
    headless Chrome (no real device); live RAG generation unverified (no approved provider).

## 5. Remaining tasks (PROPOSED order; each step separately approved)

| Step | Scope |
|---|---|
| **M4-4A** Academic profile (backend first) — **IMPLEMENTED (Student Batch 1, committed)** | Storage decision (section 3); `GET`/`PUT /api/me/academic-profile` (or `/me/results`); server validation with the subject catalogue; completeness computed server-side; rules change (browser no longer writes `results`, or `isValidResults` extended); unit and rules tests |
| **M4-4B** Frontend entry — **IMPLEMENTED (Student Batch 1, committed)** | Reuse `ManualGradeEntry.jsx` / `gradeEntry.js`: canonical subject picker (backend subject list), grade drop-down, duplicate prevention; qualification, exam year and intake selectors; interests kept as canonical categories |
| **M4-4C** Recommendation endpoint — **DONE (Student Batch 2, accepted and committed; disabled by default)** | `GET /api/me/recommendations` behind a disabled flag; server reads the caller's stored profile, interests and server-scored assessment; `structured_recommendation.recommend()`; ranking limited to the selected interests (others in `explore_other_programmes`); `other_routes` and an admissions-review section; ranking decisions 1–10 (section 7); field-specific assessment within the interest-matched group. Assessment autosave/resume (`PUT /api/assessment/progress`) and the approved result design (PROJECT_STATUS 8 AS.1) |
| **M4-4D** Frontend states — **DONE (Student Batch 3, committed)** | `Recommendation.jsx` and `PreparationPlan.jsx` on the structured API; states final, preliminary, unavailable, ranked / all tied / tied at top / unranked, conditional, admissions review, predictive; JSON imports and fallback removed. `AllPrograms.jsx` already reads Firestore `programs` (public read) and was not changed |
| **M4-4E** Cut-over — **DONE (Student Batch 3, committed)** | Legacy `/recommend` retired (410); assessment retrieval from current Firestore programmes (`programme_retrieval.py`); E3/E4 resolved on the structured path. Not done: re-indexing the protected `backend/chroma_db` (not needed: the vector adapter uses a separate development index) and live RAG verification (needs an approved provider) |

## 6. Shared dependencies with the admin module

- **Programme document contract** (`program_repository.normalize_program`) is shared. Do not rename or retype the
  18 legacy fields, `status` or the catalogue metadata; coordinate any change.
- **Admin Batch 1 can change, in the emulator:** `short_description`, `knowledge_context`, `campuses`, `link`,
  `preparatory_guideline`, `application_intakes` (+ `source_document`, `source_as_at`), `eligibility` (revision
  incremented by the server) and `status` (archive/reactivate). It also adds `updated_at` and writes
  `programme_audit/{operationId}`. It never changes IDs, titles, levels, categories, codes, institutes,
  alternatives or the legacy criteria, and never creates or deletes programmes.
- Your code must therefore read programmes at request time (no caching), treat `archived` as absent, and expect
  `eligibility` revisions and intakes to change.
- Intake tokens come from `backend/data/catalogue/unikl_catalogue_2027_manifest.json` (`intake_convention`:
  `2027-JAN-FEB`, `2027-JUL`, `2027-OCT`); use them for `intendedIntake`.
- `backend/tests/test_isolation.py` counts test modules (now 33: 24 unit, 9 emulator integration). Each new test
  module changes the count; coordinate to avoid merge conflicts. Shared files likely to conflict: `backend/main.py`,
  `frontend/src/App.jsx`, `docs/PROJECT_STATUS.md`.
- **Admin Batch 2 additions:** programme drafts live in `programme_drafts` (never in `programs`; never read by
  student code; publication gated until M4-4E). Published announcements are available from the public
  `GET /api/announcements` (`announcement_id`, `title`, `body`, `published_at`); showing them on student pages is
  yours to schedule. `announcements`, `announcement_audit`, `programme_drafts` and `programme_audit` are denied to
  browsers by the catch-all rule; keep it that way.
- T101 stays blocked; it needs the legacy-recommender exclusion that M4-4E removes.

**M5-1 integration verification (11 Dec 2026, accepted and committed; PROJECT_STATUS.md section 8 AU / AU.1):** admin changes (details, eligibility,
intakes, resources, archive/reactivate, drafts, announcements, disable/enable/delete) verified end to end against the
student endpoints in the disposable emulator (`integration_tests/test_admin_student_integration_emulator.py`).
Corrected: All Programmes and the Dashboard now hide archived programmes (`utils/programmeCatalogue.js`); admin status
texts no longer describe the retired minimum-grade recommendations as current. Open: announcements are not shown to
students; repository rules lack the account-access guard; `ai_assessments` is still browser-writable.
Owner browser UAT passed (archived programme hidden, admin texts corrected). Still open: draft publication, findings F-1
to F-4, staging and production configuration, live AI question generation, five legacy lint problems.

**M5-2 release readiness (accepted and committed 16 Dec 2026; PROJECT_STATUS.md section 8 AV / AV.3, docs/RELEASE_READINESS_RUNBOOK.md):**
- Every student-data route now enforces the account-access record in EVERY mode (F-4): unit tests that are not about
  account status patch `core.student_access.read_record_or_refuse` with `tests.test_auth.ACTIVE_ACCESS_LOOKUP`.
- Repository `firestore.rules` adopt the account-access guard, forbid browser `users` deletes and browser
  `ai_assessments` writes (F-1, F-3, F-2; not deployed). The student pages already used only allowed writes.
- The frontend API address comes from `VITE_ROUTE2UNIKL_API_BASE_URL` (emulator default `http://localhost:8000`).
- The Dashboard shows published announcements (`components/student/StudentAnnouncements.jsx`, public API).
- Admin assessment summaries use the server-owned `assessment_sessions`; legacy `ai_assessments` records are
  "unverified".
- `require_admin` checks the current Auth account, the live admin claim and an active account-access record on every
  request; admin unit tests that are not about that status patch `core.auth.verify_current_admin`
  (`tests.test_auth.CURRENT_ADMIN_PATCH`), and emulator fixtures provision administrators' access records.
- Announcements: the Dashboard shows the three latest published announcements; `/announcements`
  (`pages/user/Announcements.jsx`, in both navigations) lists all of them with "Load more"
  (`GET /api/announcements?offset=&limit=`; `utils/announcementsApi.js`).

**M6-2 legacy compatibility and migration readiness (16 Dec 2026, uncommitted; PROJECT_STATUS.md section 8 AX):**
- `services/legacy_records.py` decides what is CURRENT: a session counts (resume, save, submit, display, statistics,
  recommendation and preparation-plan evidence) only if `is_current_session` holds (schemaVersion 1, uid = document
  ID, session ID, known status, provider provenance, complete question set). Pre-Batch-2 sessions (production has 5
  under auto IDs) are history only. Test fixtures that seed a session must use the full current schema.
- Nothing legacy is silently destroyed: starting an assessment over a legacy session at `assessment_sessions/{uid}`,
  writing the server mirror over a browser-written `ai_assessments/{uid}`, and the first confirmed academic profile
  over legacy `results` fields each copy the original verbatim into `legacy_archive/{uid}` in the SAME atomic batch
  (update-time preconditions on both documents). The mirror now carries provenance (`source`, `sessionId`,
  `schemaVersion`); only marked mirrors (or records of a counted submitted session) are not "legacy".
- Account deletion also removes `legacy_archive/{uid}`, `spm_results/{uid}` and the student's auto-ID legacy sessions
  in the same fenced batch. Orphaned records of already-deleted accounts are NOT cleaned up (retention decision).
- Accounts without a profile: `GET /api/account/profile-status`, `POST /api/account/complete-profile` (backend; the
  email comes from Firebase Authentication; administrators refused), Dashboard prompt and `/complete-profile`.
- Registration protection: per-client and global rate limits and App Check verification
  (`core/registration_protection.py`; required outside the emulator). Integration runs that register many accounts set
  the two `ROUTE2UNIKL_REGISTRATION_MAX_*` variables high; `backend/scripts/run_disposable_integration.py` does that
  and is the way to run the disposable integration modules (exit 0 only when every required module passes;
  RELEASE_READINESS_RUNBOOK.md section 14). A new integration module must be classified in that script.
- The archive is also limited to 900,000 estimated bytes (beyond: refused, nothing replaced).
- Frontend configuration (M6-2 completion): never read `import.meta.env.VITE_*` in a module. Browser variables come only
  from the per-environment selection in `src/utils/browserEnvironment.js` (via `firebase.js`).

## 6a. Admin module status for the student developer (3 Dec 2026)

- Complete and owner-tested (local emulators): Manage Users and account actions, Manage Programmes (details, intakes,
  resources, structured rules with a form editor, archive/reactivate), programme drafts (publishing not available),
  Programme Criteria and Preparatory Resources overviews, Change History, dashboard statistics, System Information and
  announcements. See PROJECT_STATUS.md sections 8 AL–AO.
- What the admin can change that your pages will read once they use the programme API: descriptions, campuses,
  links, intakes, resources, structured eligibility (revisioned) and archive status. Your pages currently read the
  bundled JSON, so these edits are not visible to students until M4-4D.
- Local startup and reset: PROJECT_STATUS.md sections 8 AN (startup, persistence) and 8 AO (safe reset). Use the
  emulators only; the demo administrator is local and synthetic.
- Remaining student work (M4-4A to M4-4E) stays with you; nothing in the admin module implements it.

## 7. Ranking and admissions-review limitations (decided, NOT implemented)

- Owner ranking decisions 1–10 (PROJECT_STATUS section 8 AK) are mandatory before activation: no alphabetical
  "personalised" Top 3, an explicit **unranked** state, canonical interest categories with an explainable mapping,
  replacement of the STEM keyword crossover, eligibility as a hard gate, no invented assessment score, only
  `server_validated` assessments rank, a student-wide score never presented as programme-specific, and
  admissions-review and conditional candidates kept out of the Top 3.
- **MIMET-2:** schema v1 has no review-only pathway; an R03/R04 Mathematics-bridging applicant gets *not met*.
  Proposed (separately approved): `admissions_review_only` pathways, a `non_exhaustive` group flag and an
  `admissions_review` response list. `other_routes` is not in the recommendation response yet.
- All 34 active programmes' rules are `provisional` (31) or `incomplete` (3); nothing is `verified`, and 2027
  applicability is unconfirmed. Results must be labelled provisional.

## 8. Migrated emulator catalogue and snapshot recovery limitations

- **Update (Admin Batch 3):** the migrated catalogue was restored to the local emulator (content fingerprint unchanged)
  and native persistence is configured outside the repository: start the emulators with `--import` / `--export-on-exit`
  as in PROJECT_STATUS.md section 8 AN; `route2unikl-emulator-dataaseline-2026-12-03` is the pristine reset point.
- Snapshot (outside the repository): `migration-evidence/M4-3D5-SNAPSHOT/programs-migrated-snapshot-20261203T051449982195Z.json`,
  SHA-256 `d11a7ff015db4ebc159ec109e12c2a72202ac8e5cabd04642d679008b6904726`, content fingerprint `b2c34399…9fd8`.
  A restore reproduces the content but **not** the recorded update-time fingerprint `d78bb545…a82b` (restored
  documents get new update times). Restore and export need owner approval (CATALOGUE_2027_MIGRATION.md section 4.14).
- `integration_tests/test_migrated_catalogue_emulator.py` asserts both fingerprints, so it fails after a restore or
  after any admin write (Admin Batch 1) by design. Use synthetic fixtures or a separate, disposable emulator for
  write tests.

## 9. Reproducible development database (for the student developer)

Nothing here is in Git: emulator data and evidence stay outside the repository. `<repo>` is your clone, `<workspace>`
the folder that contains it. Requirements: Node.js, Java (for the Firestore emulator), the Firebase CLI, the backend
virtual environment. Never use the real project `route2unikl` or production/staging modes.

1. Create `<workspace>\route2unikl-emulator-run` (Firebase CLI working directory; never run the CLI from `<repo>`) and
   `<workspace>\route2unikl-emulator-data`.
2. **Option A — copy of the owner's clean export (fastest).** Ask the owner for the `baseline-2026-12-03` export folder
   (shared privately, never committed) and copy it to `<workspace>\route2unikl-emulator-data\current`. It holds the
   restored catalogue and one synthetic local administrator; ask the owner for its sign-in privately, or create your own
   administrator (step 4).
3. **Option B — rebuild from the accepted snapshot.** Ask the owner for `programs-migrated-snapshot-20261203T051449982195Z.json`
   (SHA-256 `d11a7ff015db4ebc159ec109e12c2a72202ac8e5cabd04642d679008b6904726`). Start the emulators without `--import`
   (keep `--export-on-exit`), then from `<repo>\backend` with the emulator variables set:
   `python -m scripts.restore_programs_snapshot_emulator --snapshot <file> --expected-sha256 <hash>` (dry run), then add
   `--apply --confirm-project demo-route2unikl --evidence-dir <an existing folder outside the repository>`. It refuses a
   non-empty `programs` collection and requires the exact content fingerprint `b2c34399…9fd8`.
4. **Local administrator (if needed).** With the Auth emulator running, create a synthetic account and give it the claim
   (PROJECT_STATUS.md section 8 K, "Running locally"): `accounts:signUp` on `http://127.0.0.1:9099` with an
   `@example.test` address and a test password of your choice, then `accounts:update` with
   `customAttributes = '{"admin":true}'` and `Authorization: Bearer owner`. Never reuse real credentials.
5. Start everything as in PROJECT_STATUS.md section 8 AP ("Local startup"); stop the emulators with Ctrl+C so the
   data is saved to `current`.
6. Verify (read-only): `python -m unittest integration_tests.test_migrated_catalogue_emulator` from `<repo>\backend`
   with `GCLOUD_PROJECT=demo-route2unikl`, `ROUTE2UNIKL_CATALOGUE_STATE=restored_snapshot` and
   `ROUTE2UNIKL_RESTORE_EVIDENCE=<your restore evidence file>` (Option B) or the owner's evidence file (Option A):
   15/15. The default mode checks the original migration's update times and fails after any restore, by design.

## 10. Shared contracts and your priorities (summary)

- **Read programmes only** through `program_repository` or `GET /api/programs[/{id}]` (active, valid programmes; no
  `eligibility`); intake tokens `2027-JAN-FEB`, `2027-JUL`, `2027-OCT` (manifest); eligibility schema v1 with server-set
  revisions. Treat archived programmes as absent; read at request time (admins change descriptions, intakes,
  resources, rules and status).
- **Public announcements:** `GET /api/announcements` (published only: `announcement_id`, `title`, `body`,
  `published_at`), ready for a student-facing display.
- **Admin-only collections** (`programme_drafts`, `programme_code_claims`, `programme_audit`, `announcements`,
  `announcement_audit`, `account_*`) are denied to browsers by the catch-all rule; never read them from student code
  or widen the rules for them.
- **Priorities:** M4-4A (academic profile, server-side validation, rules change) → M4-4B (canonical subject entry) →
  M4-4C (authenticated structured recommendations behind a flag, ranking decisions 1–10) → M4-4D (frontend states;
  remove the bundled JSON) → M4-4E (cut-over, E3/E4, ChromaDB re-index, legacy retirement). After M4-4E the owner can
  enable draft publication and T101 creation (separately approved).
- **Restrictions you inherit:** no production or staging access, no deployments, no live AI calls or ChromaDB indexing
  without the owner's approval each time (CLAUDE.md).
- **Registration and profile completion in cloud environments (M6-3D):** both requests carry a Firebase App Check token
  (`X-Firebase-AppCheck`, reCAPTCHA Enterprise; `src/appCheckClient.js`, `src/utils/appCheck.js`) outside the emulator,
  and are NOT sent when no token can be obtained. Pass the `appCheck` object from `appCheckClient.js` to
  `registerThroughBackend` / `completeProfile`; never add a debug token or initialise App Check elsewhere. The emulator
  workflow is unchanged (no App Check). Hosted staging plan: RELEASE_READINESS_RUNBOOK.md section 17.
