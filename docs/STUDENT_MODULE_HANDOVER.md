# Student Module Handover (M4-4A to M4-4E)

| | |
|---|---|
| Date | 3 December 2026 (MYT) |
| Branch / checkpoint | `feature/admin-module` at `f33b5b3` (14 commits ahead of `origin`), plus the uncommitted Admin Batch 1 |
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
| Admin programme management | `backend/services/program_admin_service.py`, `backend/routes/admin_programs.py` | New (Admin Batch 1, uncommitted) | Admin-only; edits some programme fields (section 6) |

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

## 3. Proposed `academicProfile` and `ocrDraft` storage (PROPOSED — NOT IMPLEMENTED)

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

## 5. Remaining tasks (PROPOSED order; each step separately approved)

| Step | Scope |
|---|---|
| **M4-4A** Academic profile (backend first) | Storage decision (section 3); `GET`/`PUT /api/me/academic-profile` (or `/me/results`); server validation with the subject catalogue; completeness computed server-side; rules change (browser no longer writes `results`, or `isValidResults` extended); unit and rules tests |
| **M4-4B** Frontend entry | Reuse `ManualGradeEntry.jsx` / `gradeEntry.js`: canonical subject picker (backend subject list), grade drop-down, duplicate prevention; qualification, exam year and intake selectors; interests kept as canonical categories |
| **M4-4C** Recommendation endpoint | `POST /api/me/recommendations` behind a disabled flag; server reads the caller's stored profile and interests; `structured_recommendation.recommend()`; `other_routes` and an admissions-review section; ranking decisions 1–10 (section 7); assessment `not_used` |
| **M4-4D** Frontend states | `Recommendation.jsx` and `PreparationPlan.jsx` use the endpoint and `/api/programs`; states final, preliminary, unavailable, unranked, conditional, admissions review; remove the JSON imports and fallback; `AllPrograms.jsx` uses `/api/programs` |
| **M4-4E** Cut-over | `routes/assessment.py` and `rag_orchestrator.py` through the repository; E3/E4 resolved; ChromaDB re-index from Firestore (approved run); legacy recommender retired after owner verification |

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
- `backend/tests/test_isolation.py` counts test modules (now 30: 22 unit, 8 emulator integration). Each new test
  module changes the count; coordinate to avoid merge conflicts. Shared files likely to conflict: `backend/main.py`,
  `frontend/src/App.jsx`, `docs/PROJECT_STATUS.md`.
- T101 stays blocked; it needs the legacy-recommender exclusion that M4-4E removes.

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

- The local Firestore emulator holds the migrated catalogue (35 documents: 34 active, 1 archived; T101 absent) **in
  memory only**: it is lost when the emulators stop. No export or `--import` is configured.
- Snapshot (outside the repository): `migration-evidence/M4-3D5-SNAPSHOT/programs-migrated-snapshot-20261203T051449982195Z.json`,
  SHA-256 `d11a7ff015db4ebc159ec109e12c2a72202ac8e5cabd04642d679008b6904726`, content fingerprint `b2c34399…9fd8`.
  A restore reproduces the content but **not** the recorded update-time fingerprint `d78bb545…a82b` (restored
  documents get new update times). Restore and export need owner approval (CATALOGUE_2027_MIGRATION.md section 4.14).
- `integration_tests/test_migrated_catalogue_emulator.py` asserts both fingerprints, so it fails after a restore or
  after any admin write (Admin Batch 1) by design. Use synthetic fixtures or a separate, disposable emulator for
  write tests.
