# Route2UniKL — Automated Unit Test Execution Report

- **Project:** Route2UniKL: Program Selection and Online Course Recommendation System
- **Branch:** `test/db-migration` (Target Firebase Project: `route2unikl`)
- **Execution Date:** 29 December 2026 (MYT)
- **Test Runners:** Node.js built-in test runner (`node --test`) for Frontend; Python `unittest` (`backend\.venv`) for Backend

---

## 1. Executive Summary

| Suite | Modules Tested | Total Tests | Passed | Failed | Skipped | Pass Rate | Total Execution Time |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Frontend Unit Tests** (`frontend/src/**/*.test.js`) | 33 | 443 | 443 | 0 | 0 | 100.0% | 4.55 s |
| **Backend Core Unit Tests** (`policy, OCR, AI assessment, auth`) | 4 | 158 | 158 | 0 | 0 | 100.0% | 6.34 s |
| **Combined Total** | **37** | **601** | **601** | **0** | **0** | **100.0%** | **10.89 s** |

> **Verification Status:** **PASS** — All 601 executed unit tests passed with **0 failures** and **0 skipped tests**, confirming full production capability alignment (Student & Admin workflows, Firebase App Check, OpenAI `gpt-6-luna` AI Assessment with STP `TC011.3` offline fallback, and Google Cloud Vision + `gpt-6-luna` SPM-only OCR).

---

## 2. Backend Unit Test Breakdown (`158 / 158 Passed`)

| # | Test Module | Focus Area / STP Traceability | Tests | Passed | Failed | Execution Time | Status |
|---:|---|---|---:|---:|---:|---:|---|
| 1 | `backend/tests/test_environment_policy.py` | Production/Staging/Emulator capability gating & CORS allowlist (Security NFR) | 26 | 26 | 0 | 1.550 s | PASS |
| 2 | `backend/tests/test_student_ocr.py` | SPM-leaver-only OCR pipeline, consent, validation, PII filtering, Google Cloud Vision policy (`UC_007`–`UC_009`) | 62 | 62 | 0 | 3.237 s | PASS |
| 3 | `backend/tests/test_assessment_service.py` | Server-scored AI assessment, blueprint validation, OpenAI `gpt-6-luna` & `TC011.3` fallback bank (`UC_011`) | 45 | 45 | 0 | 0.924 s | PASS |
| 4 | `backend/tests/test_auth.py` | Firebase ID token verification, `require_admin`, route protection & fallback wiring (`UC_002`, `UC_005`, Security NFR) | 25 | 25 | 0 | 0.629 s | PASS |
| | **Backend Subtotal** | | **158** | **158** | **0** | **6.340 s** | **PASS** |

---

## 3. Frontend Unit Test Breakdown (`443 / 443 Passed`)

| # | Test Module | Tests | Passed | Failed | Execution Time | Status |
|---:|---|---:|---:|---:|---:|---|
| 1 | `src/components/admin/adminNavigation.test.js` | 10 | 10 | 0 | 143.64 ms | PASS |
| 2 | `src/components/FirebaseConfigurationError.test.js` | 4 | 4 | 0 | 152.58 ms | PASS |
| 3 | `src/pages/user/progressWrites.test.js` | 8 | 8 | 0 | 218.42 ms | PASS |
| 4 | `src/utils/academicProfile.test.js` | 17 | 17 | 0 | 111.53 ms | PASS |
| 5 | `src/utils/accountAccess.test.js` | 6 | 6 | 0 | 99.69 ms | PASS |
| 6 | `src/utils/adminAccountActions.test.js` | 38 | 38 | 0 | 179.15 ms | PASS |
| 7 | `src/utils/adminLabels.test.js` | 3 | 3 | 0 | 101.18 ms | PASS |
| 8 | `src/utils/adminProgrammes.test.js` | 13 | 13 | 0 | 152.74 ms | PASS |
| 9 | `src/utils/adminStatistics.test.js` | 12 | 12 | 0 | 101.72 ms | PASS |
| 10 | `src/utils/adminUsers.test.js` | 24 | 24 | 0 | 149.11 ms | PASS |
| 11 | `src/utils/adminVerification.test.js` | 13 | 13 | 0 | 103.37 ms | PASS |
| 12 | `src/utils/announcementsApi.test.js` | 5 | 5 | 0 | 98.19 ms | PASS |
| 13 | `src/utils/apiBaseUrl.test.js` | 4 | 4 | 0 | 97.52 ms | PASS |
| 14 | `src/utils/apiErrors.test.js` | 5 | 5 | 0 | 99.29 ms | PASS |
| 15 | `src/utils/appCheck.test.js` | 9 | 9 | 0 | 165.64 ms | PASS |
| 16 | `src/utils/assessment.test.js` | 9 | 9 | 0 | 98.15 ms | PASS |
| 17 | `src/utils/browserEnvironment.test.js` | 9 | 9 | 0 | 188.08 ms | PASS |
| 18 | `src/utils/buildManifest.test.js` | 6 | 6 | 0 | 168.30 ms | PASS |
| 19 | `src/utils/eligibilityForm.test.js` | 9 | 9 | 0 | 140.37 ms | PASS |
| 20 | `src/utils/environmentCapabilities.test.js` | 25 | 25 | 0 | 260.26 ms | PASS |
| 21 | `src/utils/firebaseEmulator.test.js` | 3 | 3 | 0 | 123.69 ms | PASS |
| 22 | `src/utils/firebaseEnvironment.test.js` | 57 | 57 | 0 | 282.58 ms | PASS |
| 23 | `src/utils/gradeEntry.test.js` | 18 | 18 | 0 | 118.49 ms | PASS |
| 24 | `src/utils/journeyProgress.test.js` | 24 | 24 | 0 | 136.71 ms | PASS |
| 25 | `src/utils/localProduction.test.js` | 9 | 9 | 0 | 123.49 ms | PASS |
| 26 | `src/utils/ocr.test.js` | 4 | 4 | 0 | 120.65 ms | PASS |
| 27 | `src/utils/profileCompletionApi.test.js` | 5 | 5 | 0 | 108.15 ms | PASS |
| 28 | `src/utils/profileEdit.test.js` | 10 | 10 | 0 | 99.46 ms | PASS |
| 29 | `src/utils/programmeCatalogue.test.js` | 2 | 2 | 0 | 95.96 ms | PASS |
| 30 | `src/utils/recommendations.test.js` | 17 | 17 | 0 | 130.58 ms | PASS |
| 31 | `src/utils/registrationApi.test.js` | 38 | 38 | 0 | 144.96 ms | PASS |
| 32 | `src/utils/selfDeletion.test.js` | 9 | 9 | 0 | 112.62 ms | PASS |
| 33 | `src/utils/signOutFlow.test.js` | 18 | 18 | 0 | 135.95 ms | PASS |
| | **Frontend Subtotal** | **443** | **443** | **0** | **4,553.26 ms (4.55 s)** | **PASS** |

---

## 4. Test Commands Used

```powershell
# Frontend (from frontend/)
node --test "src/**/*.test.js"

# Backend (from backend/)
.\.venv\Scripts\python.exe -m unittest tests.test_environment_policy tests.test_student_ocr tests.test_assessment_service tests.test_auth
```
