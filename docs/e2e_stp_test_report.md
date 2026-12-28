# Route2UniKL — Playwright End-to-End (E2E) STP Test Report

**Project:** Route2UniKL AI Academic Pathway System (FYP2)  
**Reference STP:** `ISB49804` Software Test Plan v1.0 (signed `5/6/2026`) + 7 Expanded FYP2 Use Cases  
**Branch:** `test/db-migration`  
**Target Environment:** Local Production against `route2unikl` Firebase (`http://localhost:5175` + `http://127.0.0.1:8002`)  
**Execution Date:** 2026-12-29  
**Browser & Runner:** Playwright `1.59.1` · Chromium (headless) · `workers: 1` · `retries: 0`  
**HTML Report:** `e2e/playwright-report/index.html` (open via `cd e2e && npm run report`)

---

## 1. Executive Summary

| Metric | Result |
| --- | --- |
| **Total Automated E2E Specs Executed** | **36** (Batch 1: 19 · Batch 2: 17) |
| **Passed** | **36 / 36 (100.0%)** |
| **Failed** | **0** |
| **Retries Used** | **0** (`retries: 0`) |
| **Total Execution Time** | **3m 10s** (sequential, `workers: 1`) |
| **Optional `@live` Smoke Tests** | **2** (`LIVE-01`, `LIVE-02`) — skipped by default unless triggered with `--grep @live` |
| **Paid AI / OCR API Calls During Run** | **0** (all AI & OCR routes intercepted via `page.route()`) |
| **Post-Run Cleanup Verification** | **Passed** — 4 disposable `e2e-*@route2unikl.test` accounts + all test Firestore docs & `[E2E]` announcements deleted; **5** original Auth accounts untouched |

---

## 2. Batch 1 — STP High-Risk Sequences 01–12 (`e2e/tests/batch1-high-risk.spec.mjs`)

| # | STP Test Case ID(s) | Use Case | Test Scenario | Duration | Status |
| --- | --- | --- | --- | ---: | :---: |
| 1 | `TC002.1` | `UC_002` Sign In | Valid student login redirects to `/dashboard` | 2.7 s | **PASS** |
| 2 | `TC002.2` | `UC_002` Sign In | Invalid password displays error alert and stays on `/login` | 1.6 s | **PASS** |
| 3 | `TC002.3` | `UC_002` Sign In | Empty login fields prevent submission (HTML5 validation) | 0.5 s | **PASS** |
| 4 | `TC006.1` | `UC_006` Select Student Type | SPM Leaver accesses `/upload-results` with OCR reader panel | 5.5 s | **PASS** |
| 5 | `TC006.2` | `UC_006` Select Student Type | Form 4/5 student accesses `/manual-grade-entry` without OCR panel | 5.3 s | **PASS** |
| 6 | `TC006.3` | `UC_006` Select Student Type | Form 4/5 student is denied access to SPM `/upload-results` | 2.8 s | **PASS** |
| 7 | `TC007.2` | `UC_007` Upload SPM Result | Unsupported file format (`.docx`) rejected before upload | 6.4 s | **PASS** |
| 8 | `TC007.3` | `UC_007` Upload SPM Result | Low-resolution / blurry slip returns clear validation error | 3.9 s | **PASS** |
| 9 | `TC008.2` | `UC_008` OCR Extraction | Unclear OCR grade highlights unresolved row & blocks confirmation until corrected | 3.7 s | **PASS** |
| 10 | `TC008.3` | `UC_008` OCR Extraction | OCR service failure (`503`) shows fallback error while manual entry remains usable | 3.4 s | **PASS** |
| 11 | `TC007.1`, `TC008.1`, `TC009.1`, `TC009.2`, `TC009.3` | `UC_007`–`UC_009` Upload, OCR & Confirm | Upload valid PNG slip, extract grades, enforce completeness declaration, edit grade & confirm | 3.9 s | **PASS** |
| 12 | `TC010.2` | `UC_010` Enter Latest Exam Grades | Form 4/5 empty manual grade submission shows validation errors | 5.3 s | **PASS** |
| 13 | `TC010.1`, `TC010.3` | `UC_010` Enter Latest Exam Grades | Form 4/5 enters valid school grades + compatible intake and saves | 5.1 s | **PASS** |
| 14 | `TC011.1`, `TC011.2` | `UC_011` Complete AI Assessment | Mocked 10-question AI assessment enforces answer selection and completes | 6.4 s | **PASS** |
| 15 | `TC011.3` | `UC_011` Complete AI Assessment | Offline fallback questions load with clear notice when AI provider fails | 2.9 s | **PASS** |
| 16 | `TC012.1`, `TC013.1`, `TC014.1` | `UC_012`–`UC_014` Recommendations & Matching | Qualified SPM student receives structured UniKL recommendations with score breakdown & requirements | 6.4 s | **PASS** |
| 17 | `TC013.2` | `UC_013` View Recommendations | Form 4/5 student receives predictive guidance instead of SPM eligibility | 5.7 s | **PASS** |
| 18 | `TC014.2` | `UC_014` Check Programme Requirements | Student with no saved results sees clear guidance on `/recommendation` | 5.5 s | **PASS** |
| 19 | `TC019.1`, `TC019.2` | `UC_019` Manage Recommendation Criteria | Admin views and filters Programme Criteria table (including empty search state) | 5.7 s | **PASS** |

---

## 3. Batch 2 — STP Sequences 13–25 + 7 New FYP2 Use Cases (`e2e/tests/batch2-core-and-new-ucs.spec.mjs`)

| # | STP / FYP2 ID(s) | Use Case | Test Scenario | Duration | Status |
| --- | --- | --- | --- | ---: | :---: |
| 20 | `TC001.3` | `UC_001` Register Account | Registration rejects mismatched passwords and empty fields | 0.6 s | **PASS** |
| 21 | `TC001.1` | `UC_001` Register Account | Valid student registration creates account and redirects to `/login` (mocked to avoid headless App Check block) | 1.1 s | **PASS** |
| 22 | `TC001.2` | `UC_001` Register Account | Duplicate email registration shows error alert | 1.6 s | **PASS** |
| 23 | `TC003.1`, `TC003.2` | `UC_003` Reset Password | Forgot password validates empty input and sends reset link for valid email | 2.2 s | **PASS** |
| 24 | `TC004.1` | `UC_004` View Student Dashboard | Student dashboard displays 5-step journey and active UniKL programmes | 2.6 s | **PASS** |
| 25 | `NEW-UC-04` | **New UC:** Update Student Profile | Student updates display name (persisted to Firestore) and selects avatar persona on `/profile` | 3.7 s | **PASS** |
| 26 | `NEW-UC-01` | **New UC:** Select Programme Interests | Student selects up to 2 programme interest clusters on `/profile-ingestion` and proceeds | 3.7 s | **PASS** |
| 27 | `NEW-UC-02` | **New UC:** Enter Academic Results Manually | SPM Leaver enters academic results manually without OCR and saves | 7.2 s | **PASS** |
| 28 | `NEW-UC-03` | **New UC:** Skip AI Assessment | Student clicks "Skip for now" on `/ai-assessment` and navigates directly to `/recommendation` | 5.5 s | **PASS** |
| 29 | `TC015.1`, `TC016.1` | `UC_015`–`UC_016` Prep Plan & Resources | Preparation plan displays standing, entry requirements, and learning resources | 4.9 s | **PASS** |
| 30 | `TC015.2` | `UC_015` View Preparation Plan | Preparation plan without `programId` shows recovery alert | 2.8 s | **PASS** |
| 31 | `TC005.1` | `UC_005` Sign Out | Signing out ends session and redirects protected routes (`/profile`) to `/login` | 2.6 s | **PASS** |
| 32 | `TC017.1`, `TC017.2`, `NEW-UC-07` | `UC_017` + **New UC:** Manage Account Access | Admin searches users (incl. empty state), disables & re-enables disposable student account | 24.0 s | **PASS** |
| 33 | `TC018.1` | `UC_018` Manage Programme Data | Admin views Programme Catalogue summary and filters programmes | 5.7 s | **PASS** |
| 34 | `TC020.1` | `UC_020` Manage Learning Resources | Admin views and searches Preparatory Resources catalogue | 4.1 s | **PASS** |
| 35 | `NEW-UC-05` | **New UC:** Manage Programme Drafts | Admin opens `/admin/programme-drafts` and launches New Programme Draft form | 6.4 s | **PASS** |
| 36 | `TC021.1`, `NEW-UC-06` | `UC_021` + **New UC:** Manage Announcements | Admin views System Info and creates, publishes & archives an announcement | 9.6 s | **PASS** |

---

## 4. Optional `@live` Smoke Tests (Skipped by Default)

| ID | Tag | Purpose | Command to Run | Default Status |
| --- | --- | --- | --- | :---: |
| `LIVE-01` | `@live` | Verifies live OpenAI `gpt-6-luna` 10-question generation | `cd e2e && npm run test:live` | **SKIPPED** (opt-in) |
| `LIVE-02` | `@live` | Verifies live Google Cloud Vision OCR endpoint readiness | `cd e2e && npm run test:live` | **SKIPPED** (opt-in) |

---

## 5. Notes for FYP2 Thesis Alignment

- **STP vs. FYP2 Implementation Notes:**
  - `TC007.1` in the FYP1 STP mentions `spm_result.pdf`, whereas the production OCR pipeline (`student_ocr.py`) enforces **JPEG, PNG, and WebP images only** (max 5 MB, 300–8000 px) to protect image quality and privacy; `.docx` and unsupported formats are rejected (`TC007.2`).
  - `TC011.2` in the FYP1 STP references "10 out of 15 questions", whereas the finalized FYP2 AI Assessment generates **10 scenario-based questions** aligned to MQF Level 3–4 and enforces answering every question before submission.
  - Production registration (`POST /api/account/register`) is protected by **Firebase App Check (reCAPTCHA Enterprise)**, which blocks automated headless browsers in production as designed; `TC001.1` and `TC001.2` therefore mock `/api/account/register` via `page.route()` to validate the UI workflow cleanly without tripping bot protection or IP rate limits.
