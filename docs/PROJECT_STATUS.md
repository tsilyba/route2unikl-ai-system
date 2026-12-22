# Route2UniKL — Project Status Baseline

| | |
|---|---|
| Baseline date | 22 November 2026 (MYT) |
| Branch | `feature/admin-module` |
| Baseline commit | `2287868` (M1.5B), in sync with `origin/feature/admin-module` when this baseline was written |
| Last updated | 23 December 2026 (MYT), latest: **REPOSITORY CLEANUP C1 + UI/UX ONBOARDING (uncommitted): unused root packages, template assets, a duplicate page and an external script removed; `UIUX_START_HERE.md` and a root `README.md` added; no behaviour, Firebase or migration change** ([section 8 BE](#be-repository-cleanup-c1-and-uiux-onboarding-23-dec-2026-myt-implemented-and-verified-locally-uncommitted)). 22 December 2026 (MYT): **M6-4 P0B — PRODUCTION CATALOGUE AUTHORISATION HARDENED (uncommitted; tested offline): strict, writer-bound, 48-hour production release authorisation; plan-bound production rollback; production apply and rollback STILL LOCKED (`PRODUCTION_RELEASE_AUTHORISATION = None`); P1 not started; P0A + P0A-D committed as `97a0567` (not pushed)** ([section 8 BD](#bd-m6-4-p0b--production-catalogue-authorisation-hardening-22-dec-2026-myt-implemented-and-tested-offline-uncommitted)). 22 December 2026 (MYT): **M6-4 P0A — PRODUCTION FYP DEMONSTRATION CONFIGURATION IMPLEMENTED AND VERIFIED LOCALLY (uncommitted): production enables only structured recommendations, through two explicit settings (nothing by default); production registration closed in the application (existing accounts sign in, students through the access probe); local production restricted to exact loopback origins; production and staging Firebase not contacted; production migration and deployment pending** ([section 8 BC](#bc-m6-4-p0a--production-fyp-demonstration-configuration-22-dec-2026-myt-implemented-and-verified-uncommitted)). 17 December 2026 (MYT): **ROADMAP REVISED — M6-3E/M6-3F PREPARED (uncommitted): real staging migration rehearsal, backfill and rules procedure; local React/FastAPI against real staging Firebase (local-staging mode); CRUD and security acceptance matrix; hosting and billing deferred** ([section 8 BB](#bb-revised-roadmap--m6-3em6-3f-preparation-real-staging-firebase-before-hosting-17-dec-2026-myt-prepared-uncommitted)). 17 December 2026 (MYT): **M6-3D STAGING HOSTING PREPARATION (uncommitted; conditionally accepted; deployment deferred): Cloud Run container and keyless attached runtime identity, Firebase Hosting configuration with a deploy guard (production locked), frontend App Check (reCAPTCHA Enterprise, lazy, fail closed), App Check CORS fix, Cloud Build upload allowlist, cost assessment and safe deployment sequence; CONDITIONALLY ACCEPTED; next step: owner links billing (runbook 17.14); nothing provisioned or deployed** ([section 8 BA](#ba-m6-3d--staging-hosting-https-runtime-authentication-and-app-check-preparation-17-dec-2026-myt-implemented-uncommitted)). 17 December 2026 (MYT): **M6-3C STAGING PREFLIGHT AND DATA PREPARATION (committed as `2d6f32c`): `route2unikl-staging` verified read-only (empty; least-privileged impersonated identities, no IAM/rules/infrastructure permissions); staging seeder with fictional production-shaped data and impersonated-credential support tested on a disposable emulator; owner-approved fictional seed APPLIED to staging and independently verified (66 documents, 11 accounts; original catalogue); no migration, backfill or rules deploy** ([section 8 AZ](#az-m6-3b-completion-and-m6-3c--staging-preflight-and-data-preparation-17-dec-2026-myt-implemented-uncommitted)). 16 December 2026 (MYT): **M6-2 COMPLETION PATCH (committed with M6-2 as `213dcf9`): strict per-environment frontend configuration (no production value in a staging bundle), reliable disposable integration runner (exit 0 only when every module passes), legacy-archive size and admin-availability fixes, minimal staging checklist** ([section 8 AY](#ay-m6-2-completion-patch-16-dec-2026-implemented-and-verified-uncommitted)). 16 December 2026 (MYT): **M6-2 MIGRATION PREPARATION IMPLEMENTED AND REHEARSED (uncommitted): legacy assessment/student compatibility with verbatim archiving, profile completion, registration rate limiting and App Check, cloud-capable catalogue release tool (production apply locked), disposable rehearsal of the full production migration; no cloud contact** ([section 8 AX](#ax-m6-2--production-migration-preparation-and-legacy-data-compatibility-16-dec-2026-implemented-uncommitted)). 16 December 2026 (MYT): **M6-1 REAL FIREBASE READ-ONLY INSPECTION COMPLETE (committed as `b64d630`): production `programs` = legacy pre-2027 catalogue (35, no 2027 fields; current backend would list none); 11 Auth accounts (1 admin), 0 account-access records (backfill would create 11); legacy `results`, `ai_assessments` (3 orphaned), pre-Batch-2 `assessment_sessions` and obsolete `spm_results`; PITR and delete protection off; nothing written** ([section 8 AW](#aw-m6-1--real-firebase-read-only-inspection-16-dec-2026-complete-uncommitted)). 16 December 2026 (MYT): **M5-2 ACCEPTED AND COMMITTED: local browser UAT, owner-confirmed checks and automated verification recorded; cloud staging, production activation, cloud backfill, hosting, live AI, catalogue verification and device testing remain open; Z98 and all UAT records excluded from migration** ([section 8 AV.3](#av3-owner-acceptance-16-dec-2026-committed)). 16 December 2026 (MYT), latest: **M5-2 BROWSER UAT ACCEPTED (core functionality and account security) AND FINAL CORRECTIONS: admin assessment statistics corrected (server-scored, demonstration and legacy counts), student Announcements page with pagination and dashboard preview, admin wording; fictional draft Z98 stays unpublished and out of migration data** ([section 8 AV.2](#av2-browser-uat-final-corrections-and-student-announcements-page-16-dec-2026-uncommitted)). 11 December 2026 (MYT): **M5-2 ADMINISTRATOR AUTHORISATION CORRECTION, uncommitted: require_admin now checks the current Firebase Auth account, the live admin claim and an active account-access record on every request (F-4 resolved for administrators); local account-access backfill applied to demo-route2unikl (1 administrator record, verified, backup and previous rules preserved)** ([section 8 AV.1](#av1-local-account-access-backfill-and-administrator-authorisation-correction-11-dec-2026-uncommitted)). 11 December 2026 (MYT): **M5-2 RELEASE READINESS, uncommitted, verified locally only: environment capability policy and CORS allowlist, environment-based API address and build-time validation (L-B resolved), F-1 to F-4 resolved in the repository (hardened rules not deployed), account-access backfill with emulator rehearsal, controlled draft publication, student announcements, lint clean** ([section 8 AV](#av-m5-2--production-configuration-security-hardening-and-release-readiness-accepted-committed)). 11 December 2026 (MYT), final: **M5-1 ACCEPTED AND COMMITTED: owner browser UAT passed (archived programme hidden from the student catalogue, System Information and admin descriptions corrected); limitations retained: 5 legacy lint problems, draft publication blocked, no student announcement display, findings F-1 to F-4 open, staging and production configuration not ready, live AI generation unverified** ([section 8 AU.1](#au1-owner-browser-uat-and-acceptance-11-dec-2026-committed)). 11 December 2026 (MYT), latest: **M5-1 FULL ADMIN–STUDENT INTEGRATION VERIFICATION: integration matrix PASS on the disposable emulator (new 14-test end-to-end module with real tokens and the real app), two integration defects corrected (archived programmes in All Programmes / Dashboard; admin status texts after the cut-over), rules and lifecycle findings, production readiness audit and staging sequence** ([section 8 AU](#au-m5-1--full-adminstudent-integration-verification-accepted-committed)). 11 December 2026 (MYT), final: **STUDENT BATCH 3 ACCEPTED AND COMMITTED: owner browser UAT passed (eligibility scenarios, Sejarah TH regression, interest-scoped ranking and fair ties, demonstration-evidence isolation, preparation plans with Firestore resources, provisional requirements, mobile corrections); known limitations: 9 pre-existing legacy lint problems, no real-device testing, live RAG generation unverified** ([section 8 AT.2](#at2-owner-final-browser-uat-and-acceptance-11-dec-2026-committed)). 11 December 2026 (MYT), latest: **STUDENT BATCH 3 BROWSER UAT CORRECTIONS: evidence-aware wording, prominent top-score ties with full score breakdowns, plan/guidance buttons, plan contract v2 (provisional status, single assessment insight, demonstration label only when the field score is used), compact mobile navigation and stepper; no overflow at 320–1280 px** ([section 8 AT.1](#at1-browser-uat-results-and-corrections-11-dec-2026)). 11 December 2026 (MYT): **STUDENT BATCH 3 (M4-4D/E) IMPLEMENTED, uncommitted: structured recommendation and personalised preparation-plan pages on the authenticated API (JSON and legacy `/recommend` retired, 410), retrieval-augmented assessment generation from current Firestore programmes (lexical default, isolated vector adapter), server-side synthetic-score isolation and stale-assessment handling, admissions-review-only pathway flag (MIMET-2 representation; no catalogue change)** ([section 8 AT](#at-student-batch-3--recommendation-interface-preparation-plan-and-rag-m4-4de-accepted-committed)). 10 December 2026 (MYT), final: **STUDENT BATCH 2 ACCEPTED AND COMMITTED: owner browser UAT passed (assessment generation, submission, scoring, persistence, retake, autosave recovery, approved results interface, structured recommendation API for the Sejarah TH synthetic student)** ([section 8 AS.2](#as2-owner-browser-uat-and-acceptance-10-dec-2026-committed)). 10 December 2026 (MYT), latest: **STUDENT BATCH 2 UAT CORRECTIONS: assessment autosave and resume (revision-checked progress in the session document), approved result design (per-area percentages, no overall score or raw marks), ranking limited to the selected interests with `explore_other_programmes`, assessment evidence evaluated within the interest-matched group, demonstration evidence flagged; uncommitted** ([section 8 AS.1](#as1-browser-uat-corrections-10-dec-2026-uncommitted)). 10 December 2026 (MYT), later: **STUDENT BATCH 2 (M4-4C): server-owned AI assessment sessions (explicit start, server-held answer keys, server scoring, one submission, single configured provider, no fallback, Gemini not permitted, labelled emulator-only synthetic bank) and the structured recommendation endpoint (contract v3, disabled by default, emulator only; explicit interest mapping, programme-specific academic suitability, field-specific assessment evidence, honest ties/unranked state, Form 4/5 predictive guidance) IMPLEMENTED, uncommitted** ([section 8 AS](#as-student-batch-2--ai-assessment-integrity-and-structured-recommendations-m4-4c-accepted-committed)). 10 December 2026 (MYT): **STUDENT BATCH 1B ACCEPTED AND COMMITTED: owner live browser UAT of the local Google AI Studio demonstration passed (gemini-3.5-flash-lite; consent modal; fictional slip read; all six subjects recognised; all three ambiguous grades highlighted and left unresolved; manual correction and confirmation; profile persisted after refresh); consent notice v3 no longer guarantees reading accuracy; Gemini still restricted to the local fictional-slip demonstration and blocked for real students and cloud deployments** ([section 8 AR.4](#ar4-owner-browser-uat-and-acceptance-10-dec-2026-committed)). 7 December 2026 (MYT): **STUDENT BATCH 1B: Google AI Studio (Gemini) kept as the OCR provider by owner and supervisor decision; local adult-developer-only demonstration with fictional slips implemented (off by default, emulator only, listed developer uids, fixture-only uploads); Gemini still blocked for real students and cloud deployments by its under-18 terms; uncommitted** ([section 8 AR.3](#ar3-google-ai-studio-ocr-local-developer-demonstration-7-dec-2026-implemented-uncommitted)). 6 December 2026 (MYT): **STUDENT BATCH 1B CLOSURE: live benchmark v2 passed on synthetic fictional slips (gemini-3.5-flash-lite, prompt v2: 5/5 requests, 40/40 subjects, 37/37 readable grades, 3/3 ambiguous grades left unresolved; not a real-world accuracy measure); lifecycle test fixtures fixed; OCR dependency documented; student-facing OCR still OFF; uncommitted** ([section 8 AR.2](#ar2-live-benchmark-v2-passed-closure-6-dec-2026-implemented-uncommitted)). **STUDENT BATCH 1B live-benchmark corrections (Flash-Lite preferred model, prompt v2 with unresolved grades, one 503 retry within an overall deadline, report format 2, Pillow decoding, consent records in account deletion): IMPLEMENTED, uncommitted; no external call made** ([section 8 AR.1](#ar1-live-benchmark-corrections-6-dec-2026-implemented-uncommitted)). 5 December 2026 (MYT): **STUDENT BATCH 1B (OCR recovery, consent modal, secure policy-gated OCR pipeline, developer harness): IMPLEMENTED, uncommitted; student-facing OCR remains OFF (no provider permitted for under-18 use); no external call made** ([section 8 AR](#ar-student-batch-1b--result-slip-ocr-recovery-consent-and-secure-pipeline-accepted-and-committed)). **STUDENT BATCH 1 (M4-4A academic profile API + M4-4B entry and OCR-draft review): IMPLEMENTED on `feature/student-module`; owner UAT 10/10 core workflows passed; UAT corrections (evidence classification, intake feasibility, navigation and assessment gate, UI) verified; ACCEPTED AND COMMITTED; `results/{uid}` now server-written only (rules changed locally, not deployed)** ([section 8 AQ](#aq-student-batch-1--academic-profile-and-ocr-draft-review-m4-4ab-accepted-and-committed)). Admin module committed as `32bee7b` and pushed. 4 December 2026 (MYT): **ADMIN MODULE ACCEPTED; clean development database restored and verified (content `b2c34399…9fd8` exact; restored-catalogue verification 15/15); UAT evidence exported; awaiting commit approval** ([section 8 AP](#ap-admin-module-closure-accepted-by-the-owner-uncommitted)). 3 December 2026: **Admin Module: owner UAT of Batches 1–3 passed for the core workflows; UI refinement and restored-catalogue verification implemented, uncommitted** ([section 8 AO](#ao-admin-module--owner-uat-ui-refinement-and-acceptance-preparation-implemented-uncommitted)). **Admin Batch 3: draft-code uniqueness made atomic; migrated catalogue RESTORED to the local emulator (content `b2c34399…9fd8` exact); native emulator persistence configured outside the repository; demo administrator created** ([section 8 AN](#an-admin-batch-3--fixes-catalogue-restore-and-local-demonstration-setup-implemented-uncommitted)). **Admin Batch 2 (drafts, form rules editor, M5, M6, dashboard statistics, change history, M7): IMPLEMENTED, UNCOMMITTED** ([section 8 AM](#am-admin-batch-2--drafts-form-editor-m5-m6-dashboard-audit-and-m7-implemented-uncommitted)). **Admin Batch 1 (Manage Programmes): COMMITTED LOCALLY as `38a9e86`, browser verification pending** — admin programme list, detail, guarded edits (details, intakes, structured eligibility, resources), archive/reactivate and audit; writes emulator-only ([section 8 AL](#al-admin-batch-1--manage-programmes-committed-locally-browser-verification-pending)). **M4-4A DEFERRED to the Student Module developer** (inspection only, nothing implemented; [STUDENT_MODULE_HANDOVER.md](STUDENT_MODULE_HANDOVER.md)). **M4-3D5 follow-up: migrated programmes snapshot SAVED, VERIFIED AND ACCEPTED outside the repository (read-only, zero writes; content `b2c34399…9fd8`; SHA-256 `d11a7ff015db…`); native emulator persistence commands recommended, not run; ranking decisions recorded as mandatory pre-activation work; M4-4 plan proposed; documentation committed with this closure** ([section 8 AK](#ak-m4-3d5-follow-up--migrated-catalogue-snapshot-persistence-and-ranking-decisions)). **M4-3D5 read-only validation of the migrated emulator catalogue: PASSED, COMMITTED LOCALLY as `5727af6`** (15 emulator integration tests `OK`; content `b2c34399…9fd8` and update times `d78bb545…a82b` unchanged before and after; zero writes; 161 programme scenarios and an 18-profile recommendation matrix match the hand-written expectations; no new defect; ranking-quality findings for M4-4; the migrated data is in emulator memory only) ([section 8 AJ](#aj-m4-3d5--read-only-validation-of-the-migrated-emulator-catalogue-passed)). **M4-3D4C-R2 Authorised corrected emulator migration: COMMITTED AND VERIFIED in the local emulator** (one atomic commit of 34 field-level updates and the status-only archive; `committed_verified`, `expected_post_state`; content `47ed9e18…` → `b2c34399…9fd8`, exactly the approved expected post-state; 35 documents, 34 active, 1 archived; 34 valid eligibility objects, 31 provisional, 3 incomplete; T07 revision 2; T101 absent; intakes 13/34/1; independent read-only field verification with no problem; documentation committed as `ddbe2d5`) ([section 8 AI](#ai-m4-3d4c-r2--authorised-corrected-emulator-migration-committed-and-verified)). **M4-3D4C-R1 approval binding: COMMITTED LOCALLY as `943ca07`** (corrected plan bound in the executor) (executor `M4-3D4C-R1.1`: `APPROVED` = plan `589add11…af01`, operation set `24cf1d1c…b5b6`, expected post-state `b2c34399…9fd8` now enforced, source checkpoint `61676fd`; the saved corrected plan passes `--offline` with `check_passed`; the rejected plan stays refused). **M4-3D4C-R1 Firestore storage remediation: COMMITTED LOCALLY as `61676fd`, not pushed; nothing written** (T07 revision 2: three complete pathways instead of a nested-array any-of, logically equivalent for every eligibility decision; new storage-compatibility validation in the planner, executor and importer; safe server-error evidence; the rejected M4-3D4B plan refused permanently and no plan approved; read-only dry run of the corrected plan: 34 updates, 1 archive, T101 blocked, 0 conflicts, drift or storage problems, original baseline unchanged; plan `589add11…af01`, expected post-state `b2c34399…9fd8`) ([section 8 AH](#ah-m4-3d4c-r1--firestore-storage-remediation-corrected-plan-awaiting-approval)). **M4-3D4C.2 Authorised emulator migration: COMMIT REJECTED, NOTHING APPLIED; the 2027 catalogue is NOT migrated** (prerequisites, offline check and read-only baseline check passed; verified backup written; exactly one atomic commit attempt rejected by the emulator with `InvalidArgument`, "Nested arrays are not allowed": T07's `any_of` science alternatives are an array of arrays; read-only reconciliation: `original_baseline`, content and update-time fingerprints unchanged; no retry, rollback or other write; a corrected, re-approved plan is required) ([section 8 AG](#ag-m4-3d4c2--authorised-emulator-migration-commit-rejected-nothing-applied)). **M4-3D4C.1 Safe emulator migration executor: COMMITTED LOCALLY as `5052568`, not pushed** (separate module `scripts/execute_catalogue_2027_emulator.py`; bound to the approved M4-3D4B evidence by constants and by rebuilding the complete plan from committed sources; non-mutating by default; writes only with `--execute`, the approved plan fingerprint, `--confirm-project` and a backup directory outside the repository; fresh-baseline verification of contents and full-precision update times; lossless, read-back-verified backup; one WriteBatch of 35 field-level updates with last-update-time preconditions; one commit with SDK retries disabled; read-only post-verification and ambiguous-outcome reconciliation; no rollback, create, set or delete; 46 new tests, 24/25 mutations detected (1 equivalent); isolation 26 modules; 847/847 backend unit tests; **no Firestore or emulator access; no write; the migration is NOT authorised**) ([section 8 AF](#af-m4-3d4c1--safe-emulator-migration-executor-implemented-not-run)). **M4-3D4B Reviewed catalogue read-only migration planner: COMMITTED LOCALLY as `1774de4`, not pushed; read-only; the 35 planned writes are not authorised for execution** (the existing planner extended, version `M4-3D4B.1`: the reviewed preparation artefact read explicitly for planning and accepted only if its canonical fingerprint equals the one now bound in the manifest; minimal manifest reconciliation (intake convention, expected intake 14/35/1 and rule-state 32/3/0 counts, artefact binding); field allowlist `title` (M101 only), `programme_code`, `institute`, `application_intakes`, `source_document`, `source_as_at`, `eligibility`, everything else preserved, registration dates not migrated (no contract field); conflicts for differing eligibility, intakes or metadata, missing legacy fields and a collection changed during planning; drift against the approved baseline; before/after snapshot fingerprints; `--json` machine-readable plan with execution preconditions; 20 new planner tests (95), 18/18 planner mutations detected; 801/801 backend unit tests; **read-only emulator dry run: 35 documents, 34 UPDATE, 1 ARCHIVE, 1 CREATE T101 blocked, 0 deletions, 0 conflicts, 0 drift, collection unchanged (content fingerprint equal to the approved baseline), no write**) ([section 8 AE](#ae-m4-3d4b--reviewed-catalogue-read-only-migration-planner-implemented-uncommitted)). **M4-3D4A (A.1–A.3) Reviewed catalogue preparation and validation: COMMITTED LOCALLY as `2f1bc1f`, not pushed; NOT FOR IMPORT** (M4-3D4A.3 final validation: T101 fields approved for preparation, including the MESTECH general admissions link, and the T101 draft reconciled with the artefact while keeping its DRAFT marker, `approved_for_preparation` statuses and four open owner items, so the planner reports four blockers; owner-approved legacy-field preservation recorded; all 35 rule sets reconciled against an independent re-read of the 2027 list (0 intake and 0 date mismatches) and the requirement matrix; 32 provisional, 3 incomplete; 169 hand-written per-programme expected outcomes plus policy, qualification, MIMET, subject-group and full-catalogue recommendation tests (42 tests); 27/27 rule mutations detected; MIMET-2 and non-exhaustive subject lists have no machine-readable admissions-review outcome and `other_routes` is absent from the recommendation response (live activation blockers; smallest correction proposed, not implemented); readiness: 34 updates and the archive ready for read-only planning (M4-3D4B), T101 a blocked create, activation blocked; 781/781 backend unit tests; **runtime catalogue, live recommendations and Firestore unchanged**) ([section 8 AD](#ad-m4-3d4a3--reviewed-catalogue-final-validation-validated-uncommitted)). **M4-3D4A.2 Approved programme decisions and structured catalogue preparation: PREPARED; committed in `2f1bc1f`; NOT FOR IMPORT** (owner decisions INT-1/2/3, APP-1, ETAC-1 to ETAC-5, MIMET-1/2, A511-1, FDN-1, GS-1 and T101 preparation applied; new version-controlled artefact `backend/data/catalogue/reviewed/unikl_programmes_2027_reviewed.PREPARATION_NOT_FOR_IMPORT.json` with 35 reviewed version-1 eligibility objects (32 provisional, 3 incomplete: U50, C50, H50), corrected codes, institutes and intake tokens (Jan/Feb 14, July 35, October 1 after the 2027 list was rendered locally; INT-2 resolved), the archive entry and a T101 record proposal with its creation blockers; read by no importer, planner or runtime code; all 35 objects pass the schema validator, which does not establish migration readiness; MIMET-2 schema limitation recorded; 20 new tests; isolation module count 24 → 25; 759/759 backend unit tests; **runtime catalogue, manifest, planner, T101 draft, live recommendations and Firestore unchanged**) ([section 8 AC](#ac-m4-3d4a2--approved-programme-decisions-and-structured-catalogue-preparation-prepared-uncommitted)). **M4-3D4A.1 Programme criteria source review: COMPLETE (documentation only); owner decisions since applied in M4-3D4A.2** ([PROGRAMME_CRITERIA_2027_REVIEW.md](PROGRAMME_CRITERIA_2027_REVIEW.md): sources inspected — 2027 list, Diploma and Foundation PDFs, the MESTECH poster (local original byte-identical to the inspected copy), 30 programme pages; catalogue reconciled (35 active = 9 Foundation + 26 Diploma; 34 updates, 1 create, 1 archive, 0 deletions); 35-programme requirement matrix; readiness 13 ready, 5 ready subject to GS-1, 14 awaiting subject-list decisions, 3 incomplete by design (D4); T101 record blocked by missing official fields; intake tokens `2027-JAN-FEB` / `2027-JUL` / `2027-OCT` proposed; 15 owner decisions consolidated; no code, data or Firestore change) ([section 8 AB](#ab-m4-3d4a1--programme-criteria-source-review-complete-decisions-pending)). **M4-3D3D Controlled structured recommendation path with E3/E4: COMMITTED LOCALLY as `5622a29`, not pushed; inactive; E3/E4 remain open in the live application** (new `structured_recommendation.py`, not imported by any route or live service: catalogue-normalised student profile prepared once per request, readiness and every input issue reported, the evaluator's outcomes as the only academic gate, exact intended-intake matching (programmes without listed intakes and rules not established for the selected intake are listed separately, never in the Top 3; a January-confirmed rule never becomes a July recommendation; `final` needs a ready profile and a valid intake), conditional alternatives kept separate, only server-validated assessments trusted (browser-scored and demo records reported, never ranked), suitability index S = 0.35·academic + 0.35·interest + 0.30·assessment over the available components (no floor, ceiling, bonus, defaults or redistribution; partial bases 70/65/35); repository opt-in `include_eligibility` (default output unchanged); 46 new tests, 24/25 mutations detected and 1 equivalent; 739/739 backend unit tests; isolation module count 23 → 24; **live recommendations, Firestore and programme data unchanged; E3/E4 remain open in the live application**) ([section 8 AA](#aa-m4-3d3d--controlled-structured-recommendation-path-and-e3e4-committed-locally-as-5622a29-inactive)). **M4-3D3C Deterministic eligibility evaluator: COMMITTED LOCALLY as `5f519f4`, not pushed** (standalone, pure evaluator of student SPM results against the structured eligibility schema and the shared BM + Sejarah policy: sealed, catalogue-normalised student input with explicit profile completeness; SPM-from-2021 scope with unsupported qualifications never treated as failures; exact maximum bipartite matching for distinct-subject groups (greedy counterexamples and an exhaustive oracle tested); confirmed-profile evaluation with missing, invalid and review-dependent information distinguished from definitive failure; conditional and bridging pathways; verification, intake applicability and conditions kept separate; stable reason codes and a deterministic, serialisable result; 58 new tests, 18/18 mutations detected; 693/693 backend unit tests; verified claims scoped to the confirmed intakes (intake matching required in M4-3D3D); isolation module count 22 → 23; **not connected to live recommendations; no programme data change**) ([section 8 Z](#z-m4-3d3c--deterministic-eligibility-evaluator-committed-locally-as-5f519f4-not-pushed)). **M4-3D3B Structured eligibility schema and validation: COMMITTED LOCALLY as `e75b6ee`, not pushed** (standalone validator for the optional, versioned `eligibility` object, schema version 1: SPM pathways with credit and grade counts, subject groups with counts, exclusive distinct-subject slots checked by Hall's condition, any-of alternatives, explicit substitutions, published references for historical Applied Science and the pending General Science, non-academic conditions, bridging, non-SPM routes; verification separate from intake applicability; explicit unresolved and conflict states; shared versioned BM and Sejarah pass policy (D2) that programmes cannot omit or weaken; canonical subject IDs and grades only from the M4-3D3A catalogue; 13 labelled schema fixtures; 58 new tests, 16/16 mutations detected; 635/635 backend unit tests; isolation module count 21 → 22; **no evaluator, no repository or recommendation change, no programme data change**; MESTECH poster inspected and fingerprinted) ([section 8 Y](#y-m4-3d3b--structured-eligibility-schema-and-validation-committed-locally-as-e75b6ee-not-pushed)). **M4-3D3A SPM subject catalogue and normalisation: COMMITTED LOCALLY as `e5347b5`, not pushed** (version-controlled catalogue of all 95 SPM subjects from the Lembaga Peperiksaan list valid from SPM 2021, 95 official codes; 56 owner-approved aliases including 36 English aliases approved on 2 Dec 2026 (Science → Sains among them), 2 pending (General Science, Arabic Language); historical Applied Science (4581) recorded for review only; exact matching, code/name conflict detection, unknown-subject reporting, one grade per subject; credit/pass/fail/absent (TH)/missing/CEFR/invalid grade statuses; direct-SPM scope from SPM 2021; 41 new tests; 577/577 backend unit tests; isolation module count 20 → 21; **not connected to live recommendations**; final owner decisions D1–D14, U52 typo correction and T101 poster requirements vs owner-approved additions recorded; MESTECH poster inspected in M4-3D3B) ([section 8 X](#x-m4-3d3a--spm-subject-catalogue-and-normalisation-committed-locally-as-e5347b5-not-pushed)). 1 December 2026 (MYT): **M4-3D2 Programme eligibility-criteria audit: COMPLETE (read-only) — NOT PASSED** (36 records audited against the official UniKL entry-requirement PDFs, programme pages and the 2026 offering list; refined classification: confirmed incorrect 4 (D50, D51, R03, R04), genuine contradiction 2 (D05, T07), incomplete source 2 (D01, D04), not mentioned 20, engine limitation only 3, unverified 4, blocked 1 (T101), match 0; 2027 applicability unconfirmed for all; provisional decisions D1–D13 and owner decisions D6 (D50/D51: identical academic rules, separate progression pathways) and D14 (M101 is the renamed M06; not a migration blocker) recorded; official SPM subject list from 2021 identified (Lembaga Peperiksaan); **M4-3D3 structured eligibility engine and SPM subject catalogue: FINAL DESIGN, not implemented** in [ELIGIBILITY_ENGINE_DESIGN.md](ELIGIBILITY_ENGINE_DESIGN.md); no data or code changed) ([section 8 V](#v-m4-3d2--programme-eligibility-criteria-audit-complete-not-passed), [PROGRAMME_ELIGIBILITY_AUDIT.md](PROGRAMME_ELIGIBILITY_AUDIT.md)). **M4-3D1 Eligibility engine correctness fixes (E1, E2): COMMITTED LOCALLY as `ea288c0` (not pushed)** (exact subject-name matching against a controlled alias table; one grade per subject, duplicates resolved to the lowest grade, a subject with any unrecognised grade treated as not entered; 13 new regression tests; 536/536 backend unit tests; **E3 and E4 remain OPEN**; **the official Firestore programme eligibility criteria have NOT been fully audited: that audit is the next required milestone, before M4-4**) ([section 8 U](#u-m4-3d1--eligibility-engine-correctness-fixes-e1-and-e2-committed-locally-as-ea288c0-not-pushed)). **M4-3 through M4-3C Phase B2: COMMITTED LOCALLY as `4d35bd1` (development checkpoint; NOT PUSHED)** (backend recommendations read active programmes from Firestore through the shared repository, no JSON fallback; strict eligibility with at most 3 eligible programmes and explicit result states; approved 2027 catalogue manifest (35 codes); optional programme metadata schema (Phase A); T101 draft **NOT FOR IMPORT**; read-only, emulator-only migration **planner** verified once against the local emulator with 34 updates, 1 archive, T101 create blocked, 0 conflicts and no data changed; **the catalogue migration itself is NOT implemented and NOT executed**; 523/523 backend unit tests at that commit; eligibility-review findings E1–E4 open at that commit) ([section 8 T](#t-m4-3--firestore-recommendations-strict-eligibility-and-2027-catalogue-preparation-committed-locally-as-4d35bd1-not-pushed)). **M4-2 Safe emulator programme import: COMMITTED AND PUSHED as `6bc6c8d`** (legacy seeders guarded, findings F1–F3; emulator-only, create-only importer, dry run by default; read-only emulator dry run passed; one owner-authorized emulator import created 35 programmes with 118 embedded resources, exact parity with the JSON plus `status: "active"`; in-process repository and API checks passed; 417/417 backend unit tests; no production or staging data inspected or modified; emulator data is temporary and not in Git; student-side JSON dependencies remain; M4-3 followed) ([section 8 S](#s-m4-2--safe-emulator-programme-import-committed-and-pushed)). 30 November 2026 (MYT): **M4-1 Shared read-only programme repository and API: COMMITTED AND PUSHED as `12e439e`** (`backend/services/program_repository.py`; public `GET /api/programs` and `GET /api/programs/{program_id}`; Firestore `programs` only, existing 18-field schema retained, explicit `active`/`archived` status, no JSON runtime fallback; 382/382 backend unit tests at that commit) ([section 8 R](#r-m4-1--shared-read-only-programme-repository-and-api-committed-and-pushed)). **M4-0 Programme data foundation audit: COMPLETE (read-only)** ([section 8 Q](#q-m4-0--programme-data-foundation-audit-read-only-complete)). **M3D-0B.2 Step 2a Frontend capability separation: COMMITTED AND PUSHED as `5adbd33`** (account-management behaviour now selected by explicit, frozen per-environment capabilities instead of `useEmulators`; staging registration and self-deletion refused before any Firebase call; 264/264 frontend tests; 34 of 34 mutations detected; owner browser checks passed in emulator mode; **M3D-0B.2 Steps 2b–2d and staging integration NOT STARTED**; not staging-ready) ([section 8 P](#p-m3d-0b2-step-2a--frontend-capability-separation-committed-and-pushed)). 29 November 2026 (MYT): **M3D-0B.1 Frontend Firebase environment isolation: COMPLETED, COMMITTED AND PUSHED as `ebaa089` (29 Nov 2026)** (`feat(firebase): enforce frontend environment isolation`, parent `44991cb`, 10 files; local and remote level, 0 ahead / 0 behind; no staging or production Firebase deployment); `VITE_ROUTE2UNIKL_ENV` now required (no default) and validated before Firebase is initialised; staging configuration isolated from production; configuration errors and Firebase SDK failures fail closed to an error page, with no retry or fallback to another project; 225/225 frontend tests passed; changed-file lint passed; both production builds passed after the L-A correction; owner browser checks B1–B3 and B5–B11 passed, with a scoped emulator network observation (owner-reported); security audit PASS WITH LIMITATIONS, L-A resolved; no milestone is in progress; M3D-0B.2 architecture review complete (Step 2a followed, above); no staging project exists ([section 8 O](#o-m3d-0b1--frontend-firebase-environment-isolation-committed-and-pushed)). **M3D-0A Backend Firebase environment isolation: COMMITTED AND PUSHED as `44991cb` (29 Nov 2026)**; `ROUTE2UNIKL_FIREBASE_MODE` required (no default) ([section 8 N](#n-m3d-0a--backend-firebase-environment-isolation-committed-and-pushed)). Before that: **M3C Account Lifecycle Security Hardening: COMMITTED AND PUSHED as `55c9d06` (27 Nov 2026), local emulators only, not deployed; owner browser walkthrough completed with partial coverage; final security audit PASS WITH LIMITATIONS (27 Nov 2026)** ([section 8 M](#m-m3c--account-lifecycle-security-hardening-emulator-only)): Disable/Enable locks renewed with an ownership check before every step, a 35-minute takeover grace and a stale-operation record check before every Firebase Authentication write (audit finding M1 mitigated, not eliminated); the backend's student-data endpoints enforce the experimental guard's decision in emulator mode (missing, malformed, disabled and deletion records refused; sessions before `sessionsValidAfter` refused: JL1, KL1, DL3); student self-service deletion through a protected, emulator-only backend endpoint that reuses the M3B-3 deletion, with a recent sign-in required, replacing the unsafe browser deletion (S4, FL6, DL5); the owner's profile delete removed from the experimental rules (S5/W1 under the guard); DL14 texts corrected; production behaviour of the backend unchanged; the production app no longer offers self-delete. M3B-3 (`0c3d3b0`) Admin Delete Student Account, **local emulators only, not deployed; owner browser walkthrough on 26 Nov 2026 partially verified the D1–D14 plan (5 verified, 8 partially verified, 1 not verified; D4, D5 and D13 incomplete)**: permanent deletion of `active` or `disabled` student accounts (Firebase Authentication account, `users`, `results` and `ai_assessments` documents), with a typed-email confirmation in the browser and a uid confirmation checked by the server; access closed first, data deleted in one atomic Firestore batch, Auth deleted only after the data removal is confirmed, minimal tombstone and audit record kept; every failure recorded and resumable, including an Auth account already gone ("Incomplete deletions"); administrators protected at three points; deletion locks renewed with a takeover grace period; the backend's student-data endpoints refuse accounts in deletion (JL1, emulator mode only); the L1 403-message defect fixed; saving S3's results in the app during the walkthrough opened the AI-assessment page, so the AI generation workflow was triggered (external AI provider request not verified; browser test plan corrected); post-implementation security audit (26 Nov 2026): PASS WITH LIMITATIONS, acceptable only as a local-emulator development milestone, **not production-ready** ([section 8 L](#l-m3b-3--admin-delete-student-account-emulator-only)). M3B-2 (`e5e41a6`) Admin Disable & Enable accounts, **local emulators only, not deployed**: protected endpoints mounted only in emulator mode, coordinated with the account-access record, operation locks, audit records, resumable incomplete operations, and Manage Users controls; owner browser walkthrough on 26 Nov 2026: 13/13 conversational checkpoints passed (owner-reported); these do not map one-to-one to the 13 planned tests, of which 3 were verified, 7 partially verified, 1 not verified and 2 covered by automated tests only; Firestore rules rejection, audit-record contents and old refresh-token behaviour after Enable were not manually verified; post-implementation security audit (26 Nov 2026): PASS WITH LIMITATIONS, acceptable as a local-emulator development milestone, **not production-ready** (Medium findings M1–M3 open) ([section 8 K](#k-m3b-2--admin-disable--enable-accounts-emulator-only)). M3B-1B-P1-B2B/C (`7936909`) local account integration, **local emulators only, not deployed**: the backend mounts the registration route only when it starts in Firebase emulator mode, and the React dev server uses the emulators and backend registration only with `VITE_USE_FIREBASE_EMULATORS=true`; production behaviour unchanged; owner browser walkthrough in emulator mode completed on 26 Nov 2026 (11 of 11 steps passed, with recorded limitations), after a password-length defect found in step M5 was fixed in the frontend; registration passwords containing hidden control characters (Unicode `Cc`) are now refused on both registration paths and the backend (JL9 change; owner browser retest pending) ([section 8 J](#j-m3b-1b-p1-b2bc--local-account-integration-emulator-only)). M3B-1B-P1-B2A (`29fcdd3`) trusted backend registration, **local emulator testing only**, **not deployed** ([section 8 I](#i-m3b-1b-p1-b2a--trusted-backend-registration-emulator-only)). M3B-1B-P1-B1 (`6e3675f`) backend account-access service for `account_access/{uid}` records, backend-only, **not deployed** ([section 8 H](#h-m3b-1b-p1-b1--backend-account-access-service)). M3B-1B-P1-A (`7ec0ecb`) Firebase Authentication emulator foundation for local development and tests; the backend records its Firebase configuration at initialization, refuses emulator settings in production mode, and re-checks the configuration before and after every token verification (503 on any mismatch) ([section 8 G](#g-m3b-1b-p1-a--firebase-authentication-emulator-foundation)). M3B-1B-P0 experimental Firestore account-access guard (`d646700`), an emulator proof of concept in test-only files, **not deployed**, production rules unchanged ([section 8 F](#f-m3b-1b-p0--experimental-firestore-account-access-guard)). 23 November 2026 (MYT): Admin sign-out hardening (`69bcc07`); Admin fail-closed security & testing register added ([section 8](#8-admin-module--fail-closed-security--testing-register)); M3A Manage Users (read-only) committed (`4905ac0`), M3B deferred; M2 Admin Dashboard & Sidebar implemented; browser-side Gemini OCR disabled for security; M1.5C **deferred**; frontend provider-secret review; shared grade validation for both grade-entry pages (see [section 5](#ocr-status-m15c-deferred)) |
| Production Firebase project | `route2unikl` |
| Related documents | [CLAUDE.md](../CLAUDE.md) · [FIRESTORE_BASELINE.md](FIRESTORE_BASELINE.md) |

## Evidence labels

Every status claim in this document uses one of these labels.

| Label | Meaning |
|---|---|
| **Repo-verified** | Implementation confirmed by reading the source code in this repository. |
| **Unit tests** | Covered by the mocked FastAPI tests in `backend/tests/` (`test_auth.py`, `test_admin_users.py`, `test_firebase_config.py`, `test_account_access_service.py`, `test_registration.py`, `test_account_actions.py`, `test_account_deletion.py`, `test_account_lifecycle_hardening.py`; M4: `test_program_repository.py`, `test_programs_route.py`, `test_program_importer.py`, `test_recommendation_service.py`). |
| **Frontend unit tests** | Covered by the Node test-runner tests in `frontend/src/**/*.test.js` (run with `node --test "src/**/*.test.js"` in `frontend/`; synthetic data, no browser, Firebase or network). |
| **Emulator tests** | Covered by the Firestore rules suite in `firestore-tests/` (local emulator, `demo-route2unikl`). |
| **Emulator integration tests** | Covered by `backend/integration_tests/`: the backend against the local Firebase Authentication and Firestore emulators (`demo-route2unikl`), run with a separate command (section 8 G). Emulator results are not production evidence. |
| **Browser smoke test** | Exercised manually in the real app: local React dev server connected to production Firebase. Owner-reported. |
| **Console** | Checked in the Firebase Console. Owner-reported. |
| **Rules Playground** | Simulated in the Firebase Console Rules Playground. A rules simulation, not an application test. Owner-reported. |
| **Untested** | No recorded test. |

## 1. Implemented features

### Student journey

| Feature | Main location | Evidence |
|---|---|---|
| Registration (Email/Password, creates `users/{uid}`). Production: CLOSED since M6-4 P0A (uncommitted; section 8 BC): the production login page says new registration is unavailable, `/register` refuses to submit, and existing accounts still sign in (students through the login access probe); this closes registration in the application only, not Firebase Authentication's own sign-up API (before P0A: in the browser). Local emulator mode only: through the trusted backend registration (section 8 J). On both paths the password must have 6–128 characters and no hidden control characters, checked before any request (JL9 change, section 8 J) | `frontend/src/pages/auth/Register.jsx`, `frontend/src/utils/registrationApi.js` | Repo-verified; Emulator tests (payload); Browser smoke test (production flow); Frontend unit tests (backend client); Emulator integration tests (backend flow); Manual (emulator mode, owner-reported, 26 Nov 2026: steps M2–M5, M10) |
| Login (local emulator mode only: a student whose Firestore access is refused is signed out with a message; section 8 J) | `frontend/src/pages/auth/Login.jsx`, `frontend/src/utils/accountAccess.js` | Repo-verified; Browser smoke test (production); Frontend unit tests (access check); Manual (emulator mode, owner-reported, 26 Nov 2026: steps M6–M9) |
| Forgot password | `frontend/src/pages/auth/ForgotPassword.jsx` | Repo-verified; Untested |
| Profile read and name edit | `frontend/src/pages/user/Profile.jsx` | Repo-verified; Emulator tests; Browser smoke test |
| Profile "delete account" (M3C): **local emulator mode only**, through the protected backend endpoint `POST /api/account/delete` after the student re-enters their password (recent sign-in required); the M3B-3 deletion steps remove the Auth account and `users`, `results`, `ai_assessments`, keep a tombstone and an audit record, and the browser signs out only after the server reports completion. The browser no longer deletes anything itself. **Production build: no self-delete** (the page asks the student to contact the administrator). Section 8 M | `frontend/src/pages/user/Profile.jsx`, `frontend/src/utils/selfDeletion.js`, `backend/routes/account_self_service.py` | Repo-verified; Unit tests; Frontend unit tests; Emulator integration tests (section 8 M); Manual: pending |
| Interest selection (profile ingestion) | `frontend/src/pages/user/ProfileIngestion.jsx` | Repo-verified; Emulator tests (payload) |
| Manual grade entry for Form 4/5 → `results/{uid}` | `frontend/src/pages/user/ManualGradeEntry.jsx` | Uses the shared grade validation (below). Repo-verified; Frontend unit tests (validation); Emulator tests (payload) |
| SPM results page for SPM leavers → `results/{uid}` | `frontend/src/pages/user/UploadResults.jsx` | Automatic OCR **disabled** (M1.5C deferred); manual subject and grade entry only, using the shared grade validation (below), saved with the manual-entry values. Repo-verified; Frontend unit tests (validation); Emulator tests (manual-entry payload) |
| Shared grade validation for both grade-entry pages | `frontend/src/utils/gradeEntry.js` | Grades must be A+, A, A-, B+, B, C+, C, D, E or G; partly filled elective rows are rejected and fully empty ones ignored; at most 20 subjects; whitespace trimmed; fresh rows per page visit. Browser-side data quality only: `firestore.rules` does not check individual grades. Repo-verified; Frontend unit tests |
| Academic results saved in production (before OCR was disabled) | — | Browser smoke test + Console (document confirmed). Save method (manual or OCR) not recorded. Browser read-back not independently tested |
| AI assessment (FastAPI RAG) → `ai_assessments/{uid}` | `frontend/src/pages/user/DummyAI.jsx`, `backend/routes/assessment.py`, `backend/services/rag_orchestrator.py` | Repo-verified; Unit tests (auth, static fallback); Emulator tests (payload); Untested in production |
| Recommendations. **Backend (M4-3, committed locally as `4d35bd1`):** active programmes from Firestore `programs` through the shared repository (no JSON fallback; 503 when unavailable); strict eligibility; at most 3 eligible programmes, never padded; explicit states for no match and missing or incomplete results; no admission guarantee (section 8 T). **M4-3D1 (committed locally as `ea288c0`):** exact subject matching and one grade per subject (E1, E2 fixed; section 8 U). **Frontend:** still has its JSON fallback and does not yet show the new states (M4-4) | `frontend/src/pages/user/Recommendation.jsx`, `backend/services/recommendation_service.py`, `backend/routes/assessment.py` | Repo-verified; Unit tests (`test_recommendation_service.py`, 53 tests; baseline parity fixture); read-only emulator check (section 8 T); findings E3–E4 open; M4-3D2 criteria audit not passed (section 8 V); frontend Untested |
| Preparation plan (bundled JSON) | `frontend/src/pages/user/PreparationPlan.jsx` | Repo-verified; Untested |
| Programme catalogue (Firestore `programs`, public) | `frontend/src/pages/user/AllPrograms.jsx`, `frontend/src/pages/user/Dashboard.jsx` | Repo-verified; Emulator tests; Browser smoke test |

### Admin and security

| Feature | Main location | Evidence |
|---|---|---|
| Admin route guard for `/admin/dashboard` (browser claim check with forced token refresh; an invalid session is signed out before the redirect to login, and a failed sign-out shows a blocked screen with a retry) | `frontend/src/components/ProtectedAdminRoute.jsx`, `frontend/src/utils/adminClaims.js`, `frontend/src/utils/signOutFlow.js` | Repo-verified; Browser smoke test (Admin login, dashboard access, refresh); Frontend unit tests (sign-out flow) |
| Login / landing redirect by claim | `frontend/src/pages/auth/Login.jsx`, `frontend/src/pages/LandingPage.jsx` | Repo-verified; Browser smoke test |
| Server confirmation of Admin access before any admin content is shown (`GET /api/admin/verify`: 401 → sign out, then go to login only after sign-out succeeds; a failed sign-out keeps the admin area blocked ("Couldn't sign you out") with a retry; 403 or no explicit `is_admin: true` → denied; auth outage or unreachable server → blocked with Retry; stale results ignored) | `frontend/src/components/admin/AdminLayout.jsx`, `frontend/src/components/admin/AdminStatusPanel.jsx`, `frontend/src/utils/adminVerification.js`, `frontend/src/utils/signOutFlow.js` | Repo-verified; Frontend unit tests (classification, sign-out flow); Unit tests (endpoint) |
| Admin layout and dashboard (M2): separate admin layout without the student Header/Footer, fixed desktop sidebar, mobile slide-in navigation (overlay, Escape, focus handling), logout; dashboard with welcome, module overview (M3–M7 disabled, "Coming soon") and access status; no statistics; unknown `/admin/*` paths show an admin "Page not found" | `frontend/src/components/admin/`, `frontend/src/pages/admin/AdminDashboard.jsx`, `frontend/src/App.jsx` | Repo-verified; Frontend unit tests (navigation configuration) |
| Manage Users, read-only (M3A): `GET /api/admin/users` (search by name or email; student-type, account-status and profile filters; pagination, newest first) and `GET /api/admin/users/{uid}` (account, profile, learning journey, metadata-only record summaries); admin status from custom claims; Auth accounts without a profile flagged; allow-listed fields only; no account actions | `backend/routes/admin_users.py`, `backend/services/user_admin_service.py`, `frontend/src/pages/admin/AdminUsers.jsx`, `frontend/src/pages/admin/AdminUserDetail.jsx` | Repo-verified; Unit tests (endpoints, mocked Firebase); Frontend unit tests (filters, labels, errors) |
| FastAPI token verification, `require_admin`, `ensure_same_user`, coded HTTP 503 | `backend/core/auth.py` | Repo-verified; Unit tests |
| `GET /api/auth/me`, `GET /api/admin/verify` | `backend/routes/auth_check.py` | Unit tests; `/api/admin/verify` is called by `AdminLayout` (M2); `/api/auth/me` is not used by the frontend |
| Frontend `authFetch` and auth error panel (since M3B-3, 401/403 errors keep the backend's machine-readable code and fixed message: L1 fix, section 8 L) | `frontend/src/utils/apiClient.js`, `frontend/src/utils/apiErrors.js`, `frontend/src/components/ApiAuthErrorPanel.jsx` | Repo-verified; Frontend unit tests (`apiErrors`) |
| Firestore Security Rules | [`firestore.rules`](../firestore.rules) | Emulator tests; deployed to production (owner-reported) |
| Firebase emulator mode for local development and tests (Authentication and Firestore emulators, `demo-` project, loopback only; production mode refuses emulator settings); configuration recorded at initialization and re-checked before and after every token verification. Frontend (P1-B2B/C): the React dev server uses the emulators only with `VITE_USE_FIREBASE_EMULATORS=true`, never in a production build, and then with no production configuration value | `backend/core/firebase.py`, `backend/core/auth.py`, `firebase.json`, `frontend/src/firebase.js`, `frontend/src/utils/firebaseEmulator.js` | Repo-verified; Unit tests; Frontend unit tests; Emulator integration tests (sections 8 G and J) |
| Frontend Firebase environment (M3D-0B.1, `ebaa089`): `VITE_ROUTE2UNIKL_ENV` required (`emulator`, `staging`, `production`; no default), validated before Firebase is initialised; staging configuration isolated from production; an invalid configuration or a Firebase SDK failure shows only a "cannot start" page, with no retry or fallback | `frontend/src/utils/firebaseEnvironment.js`, `frontend/src/firebase.js`, `frontend/src/main.jsx`, `frontend/src/components/FirebaseConfigurationError.js` | Repo-verified; Frontend unit tests; Browser checks (owner-reported, section 8 O) |
| Frontend account-management capabilities (M3D-0B.2 Step 2a, `5adbd33`): registration path, login access probe, student self-deletion and (not yet used) Admin account actions come from an explicit, frozen capability table of the validated environment; emulator unchanged, production kept only browser registration until M6-4 P0A, which closes production registration and turns the login access probe on for production students (uncommitted; section 8 BC), staging and invalid environments get none | `frontend/src/utils/environmentCapabilities.js`, `frontend/src/utils/registrationApi.js` (`registerWithPlan`), `frontend/src/firebase.js`, `frontend/src/pages/auth/Register.jsx`, `Login.jsx`, `frontend/src/pages/user/Profile.jsx` | Repo-verified; Frontend unit tests; Browser checks (owner-reported, section 8 P) |
| Programme data API (M4-1, `12e439e`): shared read-only repository over Firestore `programs` (the existing 18 fields plus an explicit `status`); public `GET /api/programs[?level=]` and `GET /api/programs/{program_id}` return active programmes only (404 for missing, archived or invalid programmes; 503 if Firestore is unavailable; no JSON fallback; no write routes) | `backend/services/program_repository.py`, `backend/routes/programs.py` | Repo-verified; Unit tests (section 8 R); in-process checks against imported emulator data (section 8 S) |
| Emulator programme importer (M4-2, **uncommitted**): emulator-only (`demo-route2unikl`, Firestore `127.0.0.1:8080`), dry run by default, create-only atomic batch with explicit `status: "active"`; legacy programme seeders guarded (F1–F3) | `backend/scripts/import_programs_emulator.py`, `scripts/seedPrograms.js`, `scripts/uploadPrograms.js`, `backend/seed_chroma.py` | Unit and mutation tests; emulator dry run and one authorized emulator import (section 8 S) |
| Account-access service (backend-only; its only caller is the emulator-only registration below): validates, reads and inspects `account_access/{uid}` records and creates one only if none exists, with the state taken from Firebase Authentication | `backend/services/account_access_service.py` | Repo-verified; Unit tests; Emulator integration tests (section 8 H) |
| Trusted backend registration (**local emulator testing only**; `main.py` mounts the router only when the backend starts in emulator mode, and the route answers 404 outside emulator mode; the React registration page uses it only in emulator mode, and production has no registration path since M6-4 P0A, uncommitted, section 8 BC; before P0A production registration ran in the browser): creates the Auth account with the Admin SDK, then the `users/{uid}` profile, then the active access record | `backend/services/registration_service.py`, `backend/routes/registration.py`, `backend/main.py` | Repo-verified; Unit tests; Emulator integration tests (sections 8 I and J) |
| Admin Disable & Enable student accounts (M3B-2; **local emulator testing only**: routes mounted only in emulator mode, 404 otherwise): `GET /api/admin/users/{uid}/access`, `POST .../disable`, `POST .../enable` (`require_admin`; never the caller's own account or an administrator); the access record is restricted before Auth on Disable and activated last on Enable; sessions revoked and `sessionsValidAfter` set on Enable; operation locks and audit records in backend-only collections; incomplete operations recorded and resumable; Account access panel with confirmation dialogs on User Details | `backend/services/account_action_service.py`, `backend/routes/admin_account_actions.py`, `backend/services/account_access_service.py`, `frontend/src/pages/admin/AdminUserDetail.jsx`, `frontend/src/components/admin/ConfirmDialog.jsx`, `frontend/src/utils/adminAccountActions.js` | Repo-verified; Unit tests; Frontend unit tests; Emulator integration tests (section 8 K); Manual (emulator mode, owner-reported, 26 Nov 2026: 13/13 conversational checkpoints; the planned tests only partly covered, see section 8 K); post-implementation security audit PASS WITH LIMITATIONS (local-emulator milestone; not production-ready) |
| Admin Delete Student Account (M3B-3; **local emulator testing only**: routes mounted only in emulator mode, 404 otherwise): `POST /api/admin/users/{uid}/delete` (body `{"confirm_uid"}` equal to the path uid) and `GET /api/admin/account-operations/incomplete-deletions` (`require_admin`; never the caller, an administrator, or an account without a valid access record); permanent deletion of the Auth account and `users`, `results`, `ai_assessments`, in a recoverable order with a tombstone and audit record; typed-email confirmation dialog, return to Manage Users with a notice, and an "Incomplete deletions" recovery panel; the student-data endpoints `/api/assessment/*` refuse accounts in deletion (emulator mode only) | `backend/services/account_action_service.py`, `backend/services/account_access_service.py`, `backend/routes/admin_account_actions.py`, `backend/core/student_access.py`, `backend/routes/assessment.py`, `frontend/src/pages/admin/AdminUserDetail.jsx`, `frontend/src/pages/admin/AdminUsers.jsx`, `frontend/src/components/admin/ConfirmDialog.jsx`, `frontend/src/utils/adminAccountActions.js` | Repo-verified; Unit tests; Frontend unit tests; Emulator integration tests (section 8 L); Manual: **partially verified** (owner walkthrough, 26 Nov 2026; section 8 L) |
| Browser "Seed Programs" button removed | `frontend/src/App.jsx` | Repo-verified |

Apart from the shared grade-validation helper, the Admin navigation, verification, Manage Users and
sign-out helpers, and the emulator-configuration, registration-client and access-check helpers (P1-B2B/C),
the Firebase environment helper and the configuration error page (M3D-0B.1, section 8 O),
no automated tests exist for the frontend UI, recommendation scoring, RAG retrieval quality,
AI output quality or OCR accuracy.

## 2. Milestone history

| Milestone | Commit | Date (MYT) | Files | Summary |
|---|---|---|---|---|
| Foundation (before the Admin module) | `dca8e2d`, `32902ab` and earlier | before 22 Nov 2026 | — | Student journey, OCR, ChromaDB RAG assessment, 35-programme dataset, recommendation engine, preparation plan |
| M1 — Admin Authentication & RBAC | `677728f` | 22 Nov 2026 | 6 | Admin custom-claim checks at login and landing, `ProtectedAdminRoute`, placeholder Admin dashboard |
| M1.5A — FastAPI Authentication & Authorization | `fff01be` | 22 Nov 2026 | 10 | Firebase ID-token verification on all assessment routes, `require_admin`, ownership checks, generic errors, `authFetch`, 26 unit tests |
| M1.5B — Firestore Rules & Seed Button Removal | `2287868` | 22 Nov 2026 | 8 | `firestore.rules`, `firebase.json`, 44 emulator tests, browser seeding removed |
| Documentation baseline | `3c48bec` | 22 Nov 2026 | 3 | `CLAUDE.md`, `docs/PROJECT_STATUS.md`, `docs/FIRESTORE_BASELINE.md` |
| M1.5C — Secure Gemini Integration | **Deferred**; security patch only (`35e75d6`) | 23 Nov 2026 | 6 | Browser-side Gemini OCR removed from `UploadResults.jsx` (no SDK, no key reference, no upload/Analyze controls); manual entry kept; shared grade validation for the SPM leaver and Form 4/5 pages (`gradeEntry.js`, 18 frontend unit tests); B2–B4 fixed on both pages; `CLAUDE.md` updated (no provider secrets in `VITE_*` variables). The server-side Gemini integration was **not** implemented. |
| M2 — Admin Dashboard & Sidebar | `9e75a38` | 23 Nov 2026 | 14 | Separate admin layout, fixed sidebar, mobile navigation, logout; server confirmation via the existing `GET /api/admin/verify`; dashboard with module overview (M3–M7 disabled) and access status; 22 frontend unit tests. No backend, rules or dependency changes. |
| M3A — Manage Users (read-only) | `4905ac0` | 23 Nov 2026 | 15 | `GET /api/admin/users` and `GET /api/admin/users/{uid}` (`require_admin`, Admin SDK, allow-listed responses); Manage Users list and User Details pages (on an expired session or unconfirmed access, the login page opens only after sign-out succeeds; a failed sign-out shows an error and a retry); 37 new backend tests and 24 new frontend unit tests (navigation tests updated). No account actions, rules or dependency changes. M3B (account actions) deferred. |
| Admin sign-out hardening | `69bcc07` | 23 Nov 2026 | 7 | Automatic sign-out after an ended session (`AdminLayout` on HTTP 401 from `/api/admin/verify`; `ProtectedAdminRoute` on invalid-session error codes) no longer ignores a failed Firebase sign-out: the login page opens only after sign-out succeeds; a failure keeps the admin area blocked and shows "Couldn't sign you out" with "Try signing out again". Shared helper `frontend/src/utils/signOutFlow.js` (also used by M3A): overlapping sign-outs share one attempt; callbacks of superseded attempts, stale verifications and unmounted components are ignored. 18 new frontend unit tests. Manual logout, student redirects, backend, rules and dependencies unchanged. |
| M3B-1B-P0 — Experimental Firestore account-access guard | `d646700` | 24 Nov 2026 | 5 | Guard in the test-only `firestore-tests/account-access.experimental.rules`; shared rules-test harness; experimental suite of 100 tests (the original 44 plus 56 guard tests). Production `firestore.rules` unchanged and not deployed (section 8 F). |
| M3B-1B-P1-A — Firebase Authentication emulator foundation | `7ec0ecb` | 24 Nov 2026 | 7 | Authentication emulator on `127.0.0.1:9099`; explicit backend emulator mode (`demo-` project, loopback hosts, anonymous credential); production mode refuses emulator settings; immutable record of the initialised configuration, re-checked before and after every token verification (503 on mismatch); 31 new backend unit tests and 14 emulator integration tests (section 8 G). |
| M3B-1B-P1-B1 — Backend account-access record service | `6e3675f` | 24 Nov 2026 | 4 | Backend-only service that validates, reads and inspects `account_access/{uid}` records and creates one only if none exists (atomic create, state from Firebase Authentication, never overwrites); no route; 23 new backend unit tests and 9 emulator integration tests (section 8 H). |
| M3B-1B-P1-B2A — Trusted backend registration (emulator only) | `29fcdd3` | 24 Nov 2026 | 5 | Backend service and route that create the Auth account (Admin SDK), then the `users/{uid}` profile, then the active access record; strict input validation that never repeats the input; a partial failure disables the new account and returns 503 `REGISTRATION_INCOMPLETE`; router not mounted, 404 outside emulator mode; 24 new backend unit tests and 13 emulator integration tests (section 8 I). |
| M3B-1B-P1-B2B/C — Local account integration (emulator only), with the JL9 password fix | `7936909` | 26 Nov 2026 | 15 | Registration route mounted only in emulator mode; React dev server on the emulators only with `VITE_USE_FIREBASE_EMULATORS=true`; emulator-mode registration through the backend and a login-time access check; password rule on both registration paths (6–128 characters, no control characters); 9 emulator integration tests; owner browser walkthrough 11/11 (section 8 J). |
| M3B-2 — Admin Disable & Enable accounts (emulator only) | `e5e41a6` | 26 Nov 2026 | 14 | Disable and Enable routes mounted only in emulator mode; coordinated with the access record; operation locks, audit records, resumable incomplete operations; Account access panel; 42 backend unit and 10 emulator integration tests, 22 frontend unit tests (section 8 K). |
| M3B-3 — Admin Delete Student Account (emulator only) | `0c3d3b0` | 26 Nov 2026 | 20 | Permanent, recoverable deletion of student accounts and their `users`, `results` and `ai_assessments` documents; tombstone and audit; recovery list; student-data endpoints refuse accounts in deletion (emulator mode); L1 fixed; 38 backend unit, 14 emulator integration and 19 frontend unit tests; owner browser walkthrough partially verified the plan (D4, D5 and D13 incomplete); post-implementation audit PASS WITH LIMITATIONS; local-emulator development milestone only, not production-ready (section 8 L). |
| M3C — Account Lifecycle Security Hardening (emulator only) | `55c9d06` | 26 Nov 2026 | — | Disable/Enable lock hardening (renewal and ownership check before every step, takeover grace, stale-operation record check; M1 mitigated); strict student-data enforcement in emulator mode (JL1, KL1, DL3); emulator-only student self-deletion through the backend (S4, FL6, DL5); owner's profile delete removed from the experimental rules (S5/W1); DL14 texts; 41 backend unit, 11 emulator integration, 12 frontend unit and 4 rules tests; owner browser walkthrough with partial coverage; final audit PASS WITH LIMITATIONS (section 8 M). |
| M3D-0A — Backend Firebase environment isolation | `44991cb` | 29 Nov 2026 | 6 | `ROUTE2UNIKL_FIREBASE_MODE` required (`emulator`, `staging`, `production`; no default); production pinned to `route2unikl`; staging needs a separate project and a key outside the repository; the key's project checked before initialisation (section 8 N). Committed and pushed |
| M3D-0B.1 — Frontend Firebase environment isolation | `ebaa089` | 29 Nov 2026 | 10 | `VITE_ROUTE2UNIKL_ENV` required; validation before Firebase initialisation; staging configuration isolated from production; SDK failures fail closed (section 8 O). Committed and pushed |
| M3D-0B.2 Step 2a — Frontend capability separation | `5adbd33` | 29–30 Nov 2026 | 9 | Explicit capabilities per environment replace `useEmulators` for account behaviour; staging registration and self-deletion refused before any Firebase call (section 8 P). Committed and pushed; Steps 2b–2d not started |
| M4-0 — Programme data foundation audit | — (read-only; no code) | 30 Nov 2026 | — | Architecture agreed (Firestore single source of truth, FastAPI data-access layer, ChromaDB derived index, JSON retired after migration); data and consumer audit; seeder risks F1–F5 (section 8 Q) |
| M4-1 — Shared read-only programme repository and API | `12e439e` | 30 Nov 2026 | 7 | `program_repository.py` and public `GET /api/programs`, `GET /api/programs/{program_id}`; 18-field schema retained; explicit status; no JSON fallback; no writes (section 8 R). Committed and pushed |
| M4-2 — Safe emulator programme import | — (uncommitted) | 1 Dec 2026 | 6 + docs | Legacy seeders guarded (F1–F3); emulator-only, create-only importer; read-only dry run; one authorized emulator import of 35 programmes and 118 resources; in-process repository and API checks (section 8 S). Implemented and verified; not committed |

Recorded test results (not re-run for this documentation baseline):

- **M1.5A:** `python -m unittest discover -s tests -t . -v` — 26 tests, `OK`.
- **M1.5B:** `npm test` in `firestore-tests/` — 12 suites, 44 tests, 44 passed, 0 failed.
  Negative control: the W2 regression suite failed against the pre-fix rules (43 passed, 1 failed),
  confirming that the test detects the defect.
- **M1.5C security patch:** `node --test src/utils/gradeEntry.test.js` in `frontend/` — 18 tests passed;
  backend tests — 26 tests, `OK`; Firestore rules — 44/44 passed (rules unchanged).
- **M2:** `node --test "src/**/*.test.js"` in `frontend/` — 40 tests passed (22 new Admin tests and the
  18 grade-validation tests); backend tests — 26 tests, `OK`; Firestore rules — 44/44 passed (rules unchanged).
- **M3A:** backend tests — 63 tests, `OK` (37 new Manage Users tests with mocked Firebase Authentication
  and Firestore, plus the existing 26); frontend unit tests — 66 passed; Firestore rules — 44/44 passed
  (rules unchanged); manual browser verification — 10/10 (owner-reported).
- **Admin sign-out hardening:** frontend unit tests — 84 passed (18 new sign-out flow tests); backend
  tests — 63 tests, `OK`; Firestore rules — 44/44 passed (rules unchanged); frontend production build and
  lint of the changed files — passed; manual browser regression checks — 5/5 (owner-reported).
- **M3B-1B-P0 (experimental, not deployed):** `npm test` in `firestore-tests/` (production
  `firestore.rules`) — 44/44 passed; experimental suite (explicit command, see section 8 F) — 100/100
  passed; mutation testing — see section 8 F. Backend and frontend tests were not re-run (no backend or
  frontend changes).
- **M3B-1B-P1-A (local emulator foundation, with the runtime configuration check):** backend tests — 94
  tests, `OK` (the existing 63 and 31 new Firebase configuration tests); emulator integration tests
  (separate command, section 8 G) — 14 tests, `OK`; frontend unit tests — 84 passed; Firestore rules —
  44/44 (production) and 100/100 (experimental); configuration mutation check — 17 of 17 weakened copies
  detected.
- **M3B-1B-P1-B1 (backend account-access service, not connected):** backend tests — 117 tests, `OK` (the
  existing 94 and 23 new service tests); emulator integration tests — 23 tests, `OK` (the existing 14 and 9
  new); frontend unit tests — 84 passed; Firestore rules — 44/44 (production) and 100/100 (experimental);
  the emulator concurrency test repeated 10 times (scratch run) — one record created per run, no
  unconfirmed outcome.
- **M3B-1B-P1-B2A (trusted backend registration, emulator only):** backend tests — 141 tests, `OK` (the
  existing 117 and 24 new registration tests); emulator integration tests — 36 tests, `OK` (the existing
  23 and 13 new); frontend unit tests — 84 passed; Firestore rules — 44/44 (production) and 100/100
  (experimental); the registration module repeated 3 times and run in reverse module order (scratch run,
  before the final audit added one test) — all passed.
- **M3B-1B-P1-B2B/C (local account integration, emulator only; not committed when recorded):** backend
  tests — 142 tests, `OK` (one registration test split into two); emulator integration tests — 45 tests,
  `OK` (the existing 36 and 9 new), in two full runs; an earlier full run stopped in module set-up when the
  emulator reset request timed out after 10 seconds, and the immediate re-run passed (not reproduced since;
  see JL8); frontend unit tests — 109 passed (the existing 84 and 25 new); Firestore rules — 44/44
  (production) and 100/100 (experimental); frontend production build — passed; lint of the changed
  frontend files — passed, except the unused `React` import in `Register.jsx`, which predates this milestone
  (E6) and was left unchanged; bundle scan — section 8 J. Browser verification — **in progress** (owner;
  step M5 found a defect, section 8 J). After the M5 password-length fix (26 Nov 2026, section 8 J): backend tests — 146 tests, `OK` (4 new);
  frontend unit tests — 115 passed (6 new); emulator integration and Firestore rules not re-run (backend
  source unchanged).
  **Final pre-commit audit (26 Nov 2026), all suites re-run after the owner's browser walkthrough:** backend
  tests — 146 tests, `OK`; emulator integration tests — 45 tests, `OK`; frontend unit tests — 115/115;
  Firestore rules — 44/44 (production) and 100/100 (experimental); frontend production build — passed (bundle
  scan unchanged; `DEV` inlined as false and the emulator flag unset); lint of the changed frontend files —
  passed (the pre-existing `Register.jsx` error unchanged). Manual browser walkthrough in emulator mode
  (owner-reported) — 11/11 steps passed, with the limitations recorded in section 8 J.
  **JL9 password policy change (26 Nov 2026; control characters refused):** backend tests — 151 tests, `OK`
  (5 new); emulator integration tests — 45 tests, `OK`; frontend unit tests — 120/120 (5 new); Firestore
  rules — 44/44 (production) and 100/100 (experimental); frontend production build — passed; lint of the
  changed frontend files — passed (pre-existing `Register.jsx` error unchanged); owner browser retest pending.
- **M3B-2 (Admin Disable & Enable, emulator only; not committed when recorded):** backend tests — 193 tests,
  `OK` (42 new); emulator integration tests — 55 tests, `OK` (the existing 45 and 10 new; the new module
  passed 3 consecutive runs); frontend unit tests — 142/142 (22 new); Firestore rules — 44/44 (production)
  and 100/100 (experimental), unchanged rules; frontend production build — passed (bundle scan unchanged);
  lint of the changed frontend files — passed; mutation check — 17 of 17 weakened copies detected; end-to-end
  HTTP check against scratch emulators — passed. The emulator suites ran on alternative ports through a
  scratch configuration outside the repository, because the owner's own emulators were running (section 8 K).
  Browser verification — not yet performed when these results were recorded; **owner browser walkthrough
  on 26 Nov 2026: 13/13 conversational checkpoints passed** (owner-reported). They do not map one-to-one to the
  13 planned tests: 3 verified, 7 partially verified, 1 not verified, 2 automated tests only (section 8 K).
  **Post-implementation security audit (26 Nov 2026, read-only): PASS WITH LIMITATIONS.** Re-run during the
  audit: backend tests — 193 tests, `OK`; frontend unit tests — 142/142; lint of the changed frontend files —
  passed; emulator integration tests — 55 tests, `OK`; Firestore rules — 44/44 and 100/100 (scratch ports);
  mutation check — 17 of 17 detected; frontend production build — passed; a scratch probe of refresh tokens
  after Enable (finding M3). Findings M1–M3 (Medium) and L1–L7 (Low) are open (section 8 K).
- **M3B-3 (Admin Delete Student Account, emulator only; not committed when recorded):** backend tests — 231
  tests, `OK` (the existing 193 and 38 new); emulator integration tests — 69 tests, `OK` (the existing 55 and
  14 new), in repeated full runs; frontend unit tests — 161/161 (19 new); Firestore rules — 44/44 (production)
  and 100/100 (experimental), unchanged rules; mutation check — backend 32 of 32 and frontend 13 of 13 weakened
  copies detected; frontend production build — passed (bundle scan: no provider secret); lint of the changed
  frontend files — passed. Emulator suites on alternative ports (scratch configuration), as for M3B-2.
  Browser verification — not yet performed when these results were recorded. **Owner browser walkthrough on
  26 Nov 2026 (owner-reported): of the 14 planned tests, 5 verified, 8 partially verified, 1 not verified (D13);
  D4 and D5 incomplete; the original plan was not fully completed** (section 8 L). Saving S3's results in the
  app opened the AI-assessment page, so the AI generation workflow was triggered. The three ChromaDB files were
  rewritten at that time (confirmed); an external AI provider request is not verified. The test plan has been
  corrected (section 8 L, DA1).
  **Post-implementation security audit (26 Nov 2026, read-only): PASS WITH LIMITATIONS.** Re-run during the
  audit: backend tests — 231 tests, `OK`; emulator integration tests — 69 tests, `OK` (two consecutive runs);
  frontend unit tests — 161/161; Firestore rules — 44/44 and 100/100 (scratch ports); mutation check — 32 of 32
  and 13 of 13 detected; lint and production build — unchanged. A scratch nested-data probe against a real
  scratch emulator passed 2/2. Findings: DA1 (Medium; test plan, corrected) and DA2–DA7 (Low) (section 8 L).
  Acceptable only as a local-emulator development milestone; not production-ready.
- **M3C (Account Lifecycle Security Hardening, emulator only; not committed when recorded):** backend tests — 272 tests,
  `OK` (231 existing, 7 of them updated for the intended behaviour changes; 41 new); emulator integration tests — 80 tests,
  `OK`, in two consecutive full runs (69 existing, 1 updated; 11 new); frontend unit tests — 173/173 (12 new); Firestore
  rules — 44/44 (production, unchanged) and 104/104 (experimental); mutation check — backend 22 of 22, frontend 9 of 9,
  rules 2 of 2 detected; lint of the changed frontend files — passed except the pre-existing unused `React` import in
  `Profile.jsx` (E6); production build — passed. Emulator suites on alternative ports (scratch configuration). A
  test-process incident during the mutation check is recorded in section 8 M. Browser verification — not yet performed when these results were recorded.
  **Test-safety follow-up (27 Nov 2026):** persistent isolation guards (`backend/tests/isolation.py`); backend tests —
  283 tests, `OK` (11 new isolation tests; guard triggers only in those); emulator integration tests — one run with one
  failure (ML10, a spurious `LOCK_LOST` under concurrency; not a guard trigger), the next run 80 `OK`.
  **ML10 fix (27 Nov 2026):** backend tests — 295 tests, `OK` (12 new renewal tests; 9 of them fail against the
  previous renewal); frontend unit tests — 173/173 (two new reason labels); emulator integration tests — 81 tests,
  `OK` in 3 consecutive full runs, and the four concurrency tests repeated 10 times, all `OK`: 0 `LOCK_LOST`, 261
  contended renewals retried successfully, 0 isolation-guard triggers (scratch ports, guards active).
  **Owner walkthrough and final audit (27 Nov 2026):** browser walkthrough completed with partial coverage (C1, C2
  partially verified; C3, C5–C7 verified, C6 with evidence limits; C4 and C8–C11 not verified manually); final read-only
  audit PASS WITH LIMITATIONS, no Critical or High findings; A1 and A2 corrected afterwards: backend tests — 303 tests,
  `OK`; emulator integration tests — 81 tests, `OK` (twice), plus `test_auth_emulator.py` executed directly — 14 `OK`
  (section 8 M).
- **M3D-0A (backend Firebase environment isolation; committed and pushed as `44991cb`, 29 Nov 2026):** M3D-0A automated results (27 Nov 2026; mocks and synthetic values only; test-isolation guards active; no Firebase connection, no credentials read): backend unit tests 335 passed; configuration tests (`test_firebase_config.py`) 61 passed; isolation tests (`test_isolation.py`) 21 passed; emulator integration tests 81 passed; direct emulator authentication tests (`test_auth_emulator.py` run directly) 14 passed. L1 (implicit production default) resolved in M3D-0A.2 (section 8 N).
- **M3D-0B.1 (frontend Firebase environment isolation; committed and pushed as `ebaa089`, 29 Nov 2026):** frontend unit tests 225/225 (synthetic values, mocked Firebase SDK); lint of the changed files passed (project-wide E6 unchanged); mutation testing 18 of 18, then 21 of 21 after the L-A correction; production builds passed before and again after the L-A correction (B14, 29 Nov 2026: with `VITE_ROUTE2UNIKL_ENV=production` and without the selector; temporary directories outside the repository; bundles not launched; no Firebase service contacted); owner browser checks B1–B3 and B5–B11 passed in emulator mode (owner-reported); owner network observation in emulator mode, limited to one inspected browser reload: the Firebase Authentication request went to `127.0.0.1:9099`, Firestore requests to the local emulator at `127.0.0.1:8080`, and no requests to `firestore.googleapis.com`, `identitytoolkit.googleapis.com` or `securetoken.googleapis.com` were observed (section 8 O).
- **M3D-0B.2 Step 2a (frontend capability separation; committed and pushed as `5adbd33`, 30 Nov 2026):** frontend unit tests 264/264 (25 new capability tests, 14 new registration tests; mocks and synthetic values only); lint of the eight changed files passed with zero warnings; mutation testing 34 of 34 detected; two scratch production builds passed (production selector and missing selector; bundles not launched); owner browser checks passed in emulator mode (section 8 P).
- **M4-1 (shared read-only programme repository and API; committed and pushed as `12e439e`, 30 Nov 2026):** 47 new backend unit tests (32 repository, 15 route; in-memory fake Firestore without write methods; isolation guards active), including the existing 35 JSON records as a test-only fixture; full backend unit suite 382/382 `OK`; `tests/test_isolation.py` module count updated from 16 to 18 (owner-approved; checks unchanged); emulator integration testing pending (section 8 R).
- **M4-2 (safe emulator programme import; committed and pushed as `6bc6c8d`, 1 Dec 2026):** 35 new importer tests (mocked Firestore without write methods other than an atomic create batch); mutation testing 14 of 14 detected; full backend unit suite 417/417 `OK` (`tests/test_isolation.py` module count 18 → 19, owner-approved); emulator dry run passed; one authorized emulator import created 35 programmes and 118 resources with exact parity; in-process repository and API checks passed (section 8 S).
- **M4-3D5 (read-only validation of the migrated emulator catalogue, 3 Dec 2026; committed locally as `5727af6`):** new emulator
  integration module `test_migrated_catalogue_emulator.py`, 15 tests `OK` against the running emulator, database
  fingerprints unchanged; `tests/test_isolation.py` module count 28 → 29. Repository, recommendation and route
  tests 126 `OK`; evaluator and schema 116 `OK`; structured recommendation 46 `OK`; isolation 21 `OK`; full backend
  unit suite 883 `OK` (section 8 AJ).
- **M4-3D4C-R2 (authorised corrected emulator migration, 3 Dec 2026; operational, no code change):** offline check
  `check_passed`; read-only baseline check `check_passed` / `original_baseline`; backup verified; one commit
  `committed_verified` / `expected_post_state`; independent read-only field verification with no problem (206
  changed-field and 663 preserved-field checks); a re-check refuses to apply the plan again (section 8 AI). Test
  suites unchanged.
- **M4-3D4C-R1 binding (committed locally as `943ca07`, 3 Dec 2026):** executor tests 56 → 60 (real binding equals the documented
  values; the saved corrected plan passes offline with `check_passed`; modified plan, wrong approval and wrong
  expected post-state refused); full backend unit suite re-run (section 8 AH).
- **M4-3D4C-R1 (Firestore storage remediation; committed locally as `61676fd`, 3 Dec 2026):** new `test_firestore_storage.py` (16)
  and `test_t07_storage_equivalence.py` (6, including 25 hand-written cases and 10,000 generated profiles);
  executor tests 46 → 56; isolation module count 26 → 28 (21 unit, 7 emulator integration); see section 8 AH for all
  suite results and mutation evidence.
- **M4-3D4C.2 (authorised emulator run, 3 Dec 2026; operational, no code change):** offline check `check_passed`;
  read-only baseline check `check_passed` / `original_baseline`; backup verified by read-back; one commit attempt
  `commit_rejected` (`InvalidArgument`, nested arrays in T07's eligibility); reconciliation `original_baseline`,
  fingerprints unchanged; no retry or rollback (section 8 AG). The test suites were not changed or re-run.
- **M4-3D4C.1 (safe emulator migration executor; committed locally as `5052568`, 3 Dec 2026):** new `test_catalogue_executor.py`
  (46 tests, fakes plus a real offline `WriteBatch`); executor mutations 24 of 25 detected (1 equivalent);
  `test_isolation.py` 21/21 with the module count 25 → 26 (19 unit, 7 emulator integration); planner/importer 95/95;
  reviewed catalogue 42/42; repository, recommendation, route, structured, evaluator and schema 288/288; **full
  backend unit suite 847/847 `OK`**; offline validation of the saved M4-3D4B plan `check_passed` (section 8 AF).
- **M4-3D4B (reviewed catalogue read-only migration planner; committed locally as `1774de4`, 3 Dec 2026):** `test_program_importer.py`
  75 → 95 tests (reviewed-artefact validation and fingerprint binding, manifest reconciliation, field allowlist,
  legacy and unrelated-field preservation, drift, eligibility/intake conflicts, stale-plan detection, JSON plan,
  determinism, import protection, live-recommender compatibility); planner source mutations 18 of 18 detected;
  `test_reviewed_catalogue_2027.py` 42/42 (the planner is now the single explicit reader); isolation 21/21 (25
  modules, unchanged); repository, recommendation, route, structured, evaluator and schema 288/288; **full backend
  unit suite 801/801 `OK`**; read-only emulator dry run (section 8 AE).
- **M4-3D4A.3 (reviewed catalogue final validation; committed in `2f1bc1f`, 2 Dec 2026):** `test_reviewed_catalogue_2027.py`
  extended 20 → 42 tests (169 hand-written per-programme expected outcomes; 105 policy and 105 unsupported-qualification
  subtests; MIMET bridging and subject-group limitation tests; offline full-catalogue recommendation; T101 draft and
  legacy-field policy); in-memory mutation check 27 of 27 detected (1 equivalent); `test_program_importer.py` 75/75
  (three planner assertions updated for the reconciled T101 draft); isolation 21/21 (module count unchanged at 25);
  structured recommendation 46/46; evaluator 58/58; schema and catalogue 99/99; repository, recommendation, route and
  importer 201/201; **full backend unit suite 781/781 `OK`**; suites run individually (section 8 AD).
- **M4-3D4A.2 (approved programme decisions and structured catalogue preparation; committed in `2f1bc1f`, 2 Dec 2026):** new
  `test_reviewed_catalogue_2027.py` (20 tests: artefact shape and manifest reconciliation, intakes, rule content,
  representative evaluator outcomes, T101 record proposal); `test_isolation.py` 21/21 with the module count updated
  24 → 25 (18 unit, 7 emulator integration); structured recommendation 46/46; evaluator 58/58; schema and catalogue
  99/99; repository, recommendation, programmes-route and importer tests 201/201; **full backend unit suite 759/759
  `OK`**; suites run individually (section 8 AC).
- **M4-3D3D (controlled structured recommendation path, E3/E4; committed locally as `5622a29`, 2 Dec 2026):** new
  `test_structured_recommendation.py` (46 tests); mutation testing 24 of 25 detected, 1 equivalent (a redundant
  guard no input can reach); `test_isolation.py` 21/21 with the module count updated 23 → 24 (17 unit, 7 emulator
  integration); evaluator 58/58; schema and catalogue 99/99; repository, recommendation and programmes-route tests
  126/126; **full backend unit suite 739/739 `OK`** (section 8 AA).
- **M4-3D3C (deterministic eligibility evaluator; committed locally as `5f519f4`, 2 Dec 2026):** new `test_eligibility_evaluator.py`
  (58 tests, including an exhaustive matching oracle over 1,500 generated cases and invariants over 3,250 generated
  evaluations); mutation testing 18 of 18 detected;
  `test_isolation.py` 21/21 with the module count updated 22 → 23 (16 unit, 7 emulator integration); schema and
  catalogue tests 99/99; repository and recommendation tests 103/103; **full backend unit suite 693/693 `OK`**
  (section 8 Z).
- **M4-3D3B (structured eligibility schema and validation; committed locally as `e75b6ee`, 2 Dec 2026):** new
  `test_eligibility_schema.py` (58 tests); mutation testing 16 of 16 detected; `test_isolation.py` 21/21 with the
  module count updated 21 → 22 (15 unit, 7 emulator integration); `test_subject_catalogue.py`,
  `test_program_repository.py` and `test_recommendation_service.py` together 144/144; **full backend unit suite
  635/635 `OK`** (section 8 Y).
- **M4-3D3A (SPM subject catalogue and normalisation; committed locally as `e5347b5`, 2 Dec 2026):** new `test_subject_catalogue.py`
  (41 tests); mutation testing 10 of 10 detected, plus 8 of 8 for the grade-status correction and 8 of 8 for the
  final alias and historical-subject changes; `test_isolation.py` 21/21 with the module count updated 20 → 21
  (14 unit, 7 emulator integration); **full backend unit suite 577/577 `OK`** (section 8 X).
- **M4-3D2 (programme eligibility-criteria audit; read-only, 1 Dec 2026):** no tests changed; read-only emulator
  comparison (35 documents identical to the JSON); official sources hash-verified (two entry-requirement PDFs) or
  quoted verbatim (16 programme pages); result NOT PASSED (section 8 V).
- **M4-3D1 (eligibility engine correctness fixes E1 and E2; committed locally as `ea288c0`, not pushed):** 13 new regression tests in
  `test_recommendation_service.py` (53/53; the 40 existing tests, including baseline parity, unchanged and passing);
  against the pre-fix code 8 new tests fail on behaviour; mutation testing 9 of 9 detected; differential check of the
  pre-fix and fixed code on 3,000 random clean result sets (105,000 programme evaluations): 0 differences;
  `test_isolation.py` 21/21 (module count unchanged at 20); **full backend unit suite 536/536 `OK`** (section 8 U).
- **M4-3 to M4-3C Phase B2 (Firestore recommendations, strict eligibility, 2027 catalogue preparation; committed locally as `4d35bd1`, not pushed):**
  M4-3/M4-3A/M4-3B: new `test_recommendation_service.py` (40 tests; baseline parity fixture), `tests/test_isolation.py`
  module count 19 → 20 (owner-approved), full suite 457/457 `OK`, mutation testing 8 of 8, read-only emulator parity
  check passed. M4-3C Phase A: 26 new repository and route tests, 483/483 `OK`, mutation testing 9 of 9. Phase B2:
  40 new planner tests in the existing `test_program_importer.py` (75/75), `test_isolation.py` 21/21 (module count
  unchanged at 20), mutation testing 18 of 18, **full backend unit suite 523/523 `OK`**; one read-only planner run
  against the local emulator, data unchanged (section 8 T).

## 3. Repository status at baseline

This is a snapshot taken on 22 Nov 2026 (MYT) **before** the documentation files (`CLAUDE.md`,
`docs/`) were created and staged. It is not the current working-tree status; run `git status` for that.

- At the time of the snapshot: branch `feature/admin-module`, HEAD `2287868`, nothing staged.
- **Unrelated local modifications** (not part of any milestone; never stage or revert them):
  `.gitignore` (one added line) and three files under `backend/chroma_db/`.
- **Tracked although listed in `.gitignore`:** `backend/chroma_db/`, `backend/.cache/` (ONNX model)
  and `scripts/node_modules/` (5,928 files). Git still reports changes to them.
- **Local-only, ignored:** `backend/.env`, `frontend/.env`, `backend/serviceAccountKey.json`, `backend/.venv/`.
- **No `.firebaserc`:** Firebase CLI commands must pass `--project route2unikl` explicitly.
- **No Python dependency manifest** (`requirements.txt` or similar). The local venv uses Python 3.12
  with FastAPI 0.165, ChromaDB 1.5.9, uvicorn 0.54, pydantic 2.14, httpx 0.28 and python-dotenv 1.2.
  (Later addition: `backend/requirements-ocr.txt`, Student Batch 1B, declares Pillow only; see section 4.)

## 4. Deployment status

| Component | Status |
|---|---|
| Firestore Security Rules | **Deployed** to `route2unikl` on 22 Nov 2026 (MYT), owner-reported. See [FIRESTORE_BASELINE.md](FIRESTORE_BASELINE.md). |
| Frontend (React) | **Not deployed.** Runs on the local Vite dev server. No hosting configuration exists in the repository. Since M3D-0B.1 (`ebaa089`) the dev server and builds need `VITE_ROUTE2UNIKL_ENV` (section 8 O); since M5-2 a build validates its configuration first and refuses an invalid one (L-B resolved; section 8 AV). |
| Backend (FastAPI) | **Not deployed.** Since M5-2 the frontend reads the API address from `VITE_ROUTE2UNIKL_API_BASE_URL` (emulator default `http://localhost:8000`; required https origin in staging/production) and the backend's CORS allowlist from `ROUTE2UNIKL_CORS_ORIGINS` (emulator default the two local dev-server origins; required in staging/production). |
| Backend Python dependencies | No full manifest yet (section 3). `backend/requirements-ocr.txt` (Student Batch 1B) declares the OCR image decoder (`pillow==12.0.0`); install it into the venv with `.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt`. **Any backend deployment must install it**, or result-slip reading reports itself unavailable (fail closed). Student-facing OCR is off regardless (section 8 AR). |
| ChromaDB | Local persistent store in `backend/chroma_db/`. |
| Firestore indexes | Not managed in the repository (no `firestore.indexes.json`). Production has no composite indexes (M6-1, section 8 AW). |
| Production Firestore database | `(default)`, Native, Standard, `asia-southeast1`; point-in-time recovery and delete protection **disabled** (M6-1 read-only inspection, 16 Dec 2026, section 8 AW). |

Production smoke tests were run from the local React dev server connected to production Firebase.

## 5. Known limitations and technical debt

### Security

| ID | Issue | Evidence | Severity | Planned |
|---|---|---|---|---|
| S1 | Browser-exposed Gemini API key. **Active browser use removed** in the M1.5C security patch: `UploadResults.jsx` no longer imports the Gemini SDK, references the key or calls the Gemini API, and the production build contains no Gemini SDK, endpoint or key variable. An earlier check found the Vite dev server still serving the Gemini variable from `frontend/.env`; in a later name-only inspection of the local dev server (22 Nov 2026), neither `VITE_GEMINI_API_KEY` nor `VITE_OLLAMA_API_KEY` was among the variables served to the browser. **Historical exposure remains:** the Gemini key, and any provider key ever placed in a `VITE_*` variable while the dev server ran, must be treated as compromised and rotated or revoked (owner action). | `frontend/src/pages/user/UploadResults.jsx`, `frontend/.env` (local) | High until rotated or revoked | Owner action; M1.5C (deferred) |
| S2 | Self-asserted academic results. Before the security patch, `UploadResults.jsx` wrote `status: "verified"` / `recordType: "OFFICIAL_SPM_CERT"` / `verificationMethod: "AI_OCR_GEMINI"` even when no OCR ran, and grades were editable. It now writes the manual-entry values. Existing documents may still carry the old values; they never meant independent verification. Readers of `recordType` (M6-4 review): the admin user-detail page displays it (`services/user_admin_service.py` `_results_summary` → "Stored labels"); the admin dashboard reads it but counts `status` only; the `legacy_records` adapter uses its presence, with the other legacy fields, to recognise a legacy results record; eligibility, recommendations, preparation plans and assessments do not depend on it (they use `academicProfile`). The manual-entry combination labels an SPM leaver's actual results as `PREDICTED_GRADES` because the rules offer no other label. **M6-4 (DATA-03, owner-approved value):** the backend mirror now derives `recordType` from `academicProfile.evidenceType` — `actual_spm` → `SELF_REPORTED_SPM_RESULTS`, `current_school_grades` → `PREDICTED_GRADES`, anything else refused (status `manual_entry`, verificationMethod `MANUAL_ENTRY` unchanged; FIRESTORE_BASELINE.md). Code fix committed (`ffbb957`); staging `results/<s4>` correction completed and independently verified (M6-4 Phase E); production rules compatibility and production migration pending. Remaining: OCR-confirmed SPM results (`source: ocr_confirmed`; OCR disabled) also get `SELF_REPORTED_SPM_RESULTS` / `MANUAL_ENTRY` — student confirmation is not official verification, and an OCR-specific `recordType` is an open design decision; the deployed production rules still use the legacy two-value convention for browser writes and must be reconciled before production cutover (FIRESTORE_BASELINE.md). | `UploadResults.jsx`, `isValidResults` in `firestore.rules`; `services/academic_profile_service.py` `_legacy_mirror` | Low–Medium | Code fix committed (`ffbb957`); staging S4 corrected and verified (M6-4 Phase E); production pending |
| S3 | Self-asserted assessment. `ai_assessments` is written by the browser, and `/api/assessment/recommend` derives the score from stored `answers[].isCorrect`. | `DummyAI.jsx`, `recommend_endpoint` in `backend/routes/assessment.py` | Medium | Future |
| S4 | Incomplete account deletion. Profile deletes `users/{uid}`, then the Auth user; `results/{uid}` and `ai_assessments/{uid}` remain (owners cannot delete them under the rules). The Admin deletion (M3B-3, local emulators only, section 8 L) removes all three documents and the Auth account. **M3C (section 8 M):** the browser deletion is removed from `Profile.jsx`; in emulator mode the student self-delete uses the protected backend endpoint; the production app offers no self-delete. | `Profile.jsx`, `firestore.rules` | Medium | Closed in emulator mode (M3C); production endpoint and rules change pending approval |
| S5 | Accepted limitation W1: a student can delete and re-create their own `users` document, changing the student type and resetting `createdAt`. It can never grant Admin. **M3C:** the experimental rules no longer allow the owner's delete (section 8 M); the production rules still do. | `firestore.rules` comment, emulator suite 12 | Low | Production rules change (change procedure) |
| S6 | **Resolved in M2:** the Admin area previously checked the claim in the browser only. `AdminLayout` now calls `GET /api/admin/verify` and shows no admin content unless the server confirms access. Frontend checks still only control what is displayed; Admin data must come from `require_admin` endpoints (M3+). | `ProtectedAdminRoute.jsx`, `frontend/src/components/admin/AdminLayout.jsx` | Resolved | — |
| S7 | FastAPI interactive docs (`/docs`, `/openapi.json`) are public by default. | `backend/main.py` | Low | Before backend deployment |
| S8 | No Firebase App Check. | `frontend/src/firebase.js` | Low–Medium | Later |
| S9 | `scripts/uploadPrograms.js` hard-codes an absolute local path to an Admin SDK key file outside the repository and a placeholder `databaseURL`. The key itself is not committed; the path and filename are in Git history. | `scripts/uploadPrograms.js` | Low | Clean up in M4 |
| S10 | The existing AI assessment also calls the Gemini API from the backend (Gemma models and a `gemini-2.5-flash` fallback via `GEMINI_API_KEY`). The Gemini API terms cited by the owner restrict use in applications likely to be accessed by under-18s, so this feature needs the same provider-terms review; the OpenAI and Ollama terms also need review. | `backend/services/rag_orchestrator.py` | High (compliance) | Separate review before any public deployment |
| S11 | `frontend/.env` contains an unused `VITE_OLLAMA_URL`. No frontend code reads it, now or in Git history, but the Vite dev server serves its value to the browser (name-only inspection; the value was not inspected). | `frontend/.env` (local) | Low | Local configuration cleanup (owner action) |
| S12 | Third-party script: `frontend/index.html` loads `https://docs.opencv.org/4.10.0/opencv.js` without an integrity check. It was added with the old OCR feature (`326aad5`) and appears unused (no `cv` references in `frontend/src`). It runs with full access to the page and its Firebase sign-in state. Recorded as P-1 in the M3D-0B.1 audit (section 8 O). | `frontend/index.html` | Medium | Separate security review; resolve before any staging deployment |

### OCR status (M1.5C deferred)

- **OCR is temporarily unavailable.** The browser-based Gemini OCR was disabled for security. Removing
  the browser calls does not make OCR operational or secure; it only stops the key from being used by
  the frontend code. SPM leavers enter subjects and grades manually on the same page, and manual
  academic results entry remains supported (`UploadResults.jsx` and `ManualGradeEntry.jsx`).
- **Gemini / Google AI Studio remains the preferred OCR provider.** Tesseract was evaluated earlier and
  rejected for accuracy (owner-reported).
- **Planned architecture:** React → authenticated FastAPI endpoint → Gemini API. The key stays on the
  server, with authentication, eligibility checks, upload validation, limits and strict output validation.
- **Activation prerequisites:** a provider-terms and privacy review, particularly for users under 18 and
  for personal data (names, identification numbers) on SPM result slips; rotation or revocation of the
  previously browser-exposed key; and explicit owner approval.
- **Known issue for the future integration (B1):** the removed merge logic matched subjects by
  substring, so `MATEMATIK TAMBAHAN` overwrote `MATEMATIK`. Mathematics and Additional Mathematics must
  be kept separate by exact matching of normalized subject names.
- The previous browser implementation remains available in Git history (`UploadResults.jsx` at `3c48bec`).
- **Student Batch 1 (section 8 AQ)** prepared the server side of the workflow without any provider: a reading is
  stored as `results/{uid}.ocrDraft` (never used for eligibility), reviewed and corrected by the student, and becomes
  the profile only through `POST /api/me/academic-profile/ocr-draft/confirm`. Exact catalogue matching replaces the
  substring merge (B1). There is still no upload endpoint; the only draft source is an emulator-only simulation.
- **Student Batch 1B (section 8 AR)** added the consent notice and a policy-gated, authenticated upload endpoint. The
  student-facing upload stays OFF: no provider is permitted for students (Gemini is blocked by its age and
  personal-data terms; Google Cloud Vision is evaluated only). A developer-only harness exercises the recovered
  Gemini extraction on fictional slips; its live run needs separate owner approval and a new key. AR.3 added a
  local, adult-developer-only browser demonstration (emulator only, listed uids, approved fictional slips only); the
  owner's live browser UAT of it passed on 10 Dec 2026 (AR.4). Real students remain blocked.

### AI providers (backend)

- The AI assessment's provider chain in `backend/services/rag_orchestrator.py` is OpenAI → Gemma via the
  Gemini API → Ollama Cloud → static fallback questions. Provider keys are read only from `backend/.env`;
  the browser never calls a provider directly.
- **Ollama Cloud is integrated server-side** (`call_ollama_cloud`): requests go to
  `{OLLAMA_BASE_URL}/api/chat` with `OLLAMA_API_KEY` sent as a Bearer token. Ollama is tried only when
  `OLLAMA_API_KEY` is set and the earlier providers did not succeed.
- **The actual Ollama Cloud connection has not been verified.** No Ollama request has been made in testing,
  and whether `backend/.env` defines `OLLAMA_API_KEY` or `OLLAMA_BASE_URL` has not been checked (values are
  never read). Ollama Cloud requests must not be described as working until they are tested with approval.
- **Base URL discrepancy:** Ollama's documented cloud host is `https://ollama.com`, with the chat endpoint
  `/api/chat` (owner-confirmed). The backend default for `OLLAMA_BASE_URL` is `https://api.ollama.com`,
  which differs. If `OLLAMA_BASE_URL` is not set in `backend/.env`, Ollama requests may fail and the
  assessment falls back to another provider or the static questions. Setting `OLLAMA_BASE_URL`
  (configuration) or correcting the default (code) is a separate approved change.
- Provider-terms review for all providers: see S10.

### Admin user listing (M3A)

- **Read-only.** No M3A endpoint changes accounts, profiles, claims or sessions. The account actions
  (disable, enable, delete) are separate M3B routes that exist only in local emulator mode (sections 8 K and L).
  A deleted account no longer appears in this Auth-based list; an unfinished deletion whose Auth account is
  already gone is listed under "Incomplete deletions" (section 8 L).
- **Account limit:** Firebase Authentication accounts are read in pages of 1,000, up to 2,000 per request.
  If more exist, the response reports `complete: false` and the page warns that results may be
  incomplete; results are never silently truncated. Search, filters and sorting run in memory on the
  server over the scanned accounts, newest registration first (ties by uid).
- **Cost:** each list request reads one Firestore `users` document per scanned Auth account (field
  mask: name, student type, journey step); a details request reads three documents.
- **Missing vs orphaned profiles:** enumeration is Auth-driven. Auth accounts without a `users/{uid}`
  profile are detected and labelled "Profile missing". Firestore profiles without an Auth account are
  **not** detected; reconciling such orphaned profiles is future work.
- **Details** are available only for accounts that exist in Firebase Authentication, and only for uids
  made of letters, digits, `_` and `-` (as created by Email/Password sign-up).
- **Data minimisation:** responses use explicit allow-lists. Password hashes and salts, tokens, raw
  custom claims, provider identifiers, grades, assessment answers and scores are never returned. Admin
  status comes only from the Firebase custom claim.

### Programme data consistency

Programme data exists in three places, read by different parts of the system:

| Source | Read by |
|---|---|
| Firestore `programs` | `AllPrograms.jsx`, `Dashboard.jsx`; the backend repository (`program_repository.py`) and `GET /api/programs` (M4-1); `recommendation_service.py` (M4-3, uncommitted) |
| `frontend/src/assets/unikl_foundation_testplan.json` (35 programmes, 118 `preparatory_guideline` resources) | `Recommendation.jsx` (fallback), `PreparationPlan.jsx`, `rag_orchestrator.py` (programme-ID list), `seed_chroma.py`; the M4-2 importer as its source; `scripts/seedPrograms.js` (guarded, exits before loading) |
| ChromaDB collection `unikl_programs` (`backend/chroma_db/`) | `rag_orchestrator.py` (retrieval for AI assessment) |

- Editing Firestore alone does not change recommendations, preparation plans or RAG retrieval.
- `scripts/seedPrograms.js` (exposed as `npm run seed` in `frontend/package.json`) deletes every
  `programs` document that is not in the JSON, then merge-writes the 35 programmes.
- `scripts/uploadPrograms.js` adds programmes from `scripts/unikl_programmes.csv` with auto-generated
  IDs, which would create duplicates.
- `backend/seed_chroma.py` removes ChromaDB records not in the JSON; `scripts/build_master_json.py` regenerates the JSON.
- A single source of truth and a synchronisation/re-indexing strategy must be chosen before M4–M6.
  **Decided in M4-0:** Firestore is the source of truth (section 8 Q). **M4-3C (uncommitted):** the approved 2027
  catalogue (35 codes; M101 renamed; T101 new; Foundation in Science and Arts to be archived) is prepared in
  `backend/data/catalogue/` but **not applied**: the JSON, the emulator, ChromaDB and production still hold the
  35 pre-2027 programmes (section 8 T, [CATALOGUE_2027_MIGRATION.md](CATALOGUE_2027_MIGRATION.md)).

### Engineering

- No CI; all tests run manually.
- `frontend/package.json` lists server-only packages (`firebase-admin`, `csv-parser`) and the `seed`
  script (candidate for cleanup C2). *Resolved in C1 (section 8 BE, uncommitted):* the root `package.json`,
  `package-lock.json` and `node_modules/` (`@google/generative-ai`, `tesseract.js`; no longer imported) were removed
  from the repository.
- *Resolved in C1:* the unused duplicate `frontend/src/pages/Register.jsx` was removed (routes use
  `frontend/src/pages/auth/Register.jsx`).
- `.vscode/settings.json` points to `backend/venv/bin/python` (macOS layout); the local Windows venv is `backend/.venv`
  (candidate for cleanup C2).
- *Resolved in C1:* `frontend/README.md` now points to `UIUX_START_HERE.md` (it was the default Vite template).

### Student progress fields (M6-4 LOGIC-02, LOGIC-01)

The `users/{uid}` progress fields describe navigation, not achievement. Semantics for the 30 December release
(owner decision, Option B: no preparation-plan completion workflow):

- **`currentStep` is the highest journey step the student has reached (LOGIC-01)**: 1 Registered, 2 Interests chosen,
  3 Assessment completed, 4 Recommendations viewed, 5 Preparation plan opened. Revisiting an earlier page, refreshing,
  retaking the assessment or choosing interests again never lowers it (interests are still saved; the backend separately
  treats an assessment taken for other interests as stale). No journey reset workflow exists or is defined. Registration
  creates the profile without a step; the first progress write records it. A missing or malformed stored step (anything
  but an integer 1–5) counts as not recorded and receives the page's step.
- **Concurrency safeguard (LOGIC-01):** every browser step write goes through `recordJourneyProgress`
  (`frontend/src/utils/journeyProgress.js`): one Firestore transaction reads `users/{uid}`, writes `currentStep` only if
  it raises the stored step (plus only the page's own fields), and commits only if the document is unchanged since that
  read; otherwise it re-runs on the newer value. A stale tab or simultaneous writes therefore keep the highest step
  (tested against the emulator and rules: `firestore-tests` section 20). A transaction needs a connection: offline, the
  step is not recorded (the Recommendations and plan pages ignore that; interest selection and the assessment show their
  existing error).
- **Rule-level non-regression (M6-4, repository rules; NOT deployed):** `firestore.rules` now refuse a browser update
  that lowers a recorded step (an integer 1–5); an equal or higher valid step, and every update that does not change
  the step (name, interests, flags), are allowed as before. A missing or malformed stored step is "not recorded" and may
  be replaced by any valid step (no other permission widened). So the step is protected at both levels, including
  against older or modified clients (`firestore-tests` sections 22–23; negative control: 4 failures without the clause).
  **Bounded race recovery:** the rules judge a commit against the document as stored at commit time, so when another
  tab raised the step after a transaction's read, its lower step is refused with permission-denied, which the SDK does
  not retry (emulator-verified). `recordJourneyProgress` then runs at most ONE more transaction, only if the refused
  attempt had read the profile and was writing `currentStep`; it re-reads and, if the step has been overtaken, saves the
  page's own fields without the step. Otherwise the original denial is raised with no second write. Genuine denials
  (signed out, another student, disabled account, invalid fields) are refused at the read or stay refused; a refused
  recovery surfaces as an error, never as success; there is never a third transaction. Limits: two consecutive refusals
  (for example the account disabled between attempts) surface as an error; progress and the flags stay self-asserted UX
  data (the rules do not protect `hasViewedRecommendations` and the other flags from a stale write, and nothing proves an
  activity was completed). Deployment pending (change procedure; staging, then production with the M5-2 release);
  integrated staging regression pending.
- **Profile page save (DATA-01, local fix M6-4):** `Profile.jsx` used to save the WHOLE `users/{uid}` document it read
  when it opened, so a value changed elsewhere afterwards (for example `currentStep` advanced in another tab) was
  written back with its stale value; the rules allowed it because every progress field is owner-editable. The Profile
  editor owns only `name` (email read-only, student type display only); every other field belongs to registration or
  the journey pages. The save (`frontend/src/utils/profileEdit.js` `saveProfileEdits`) now sends only `{ name }`, and
  only when it differs from the loaded value: an unchanged save writes nothing ("No changes to save."), so it cannot
  replace newer data. Same-field edits in two tabs: the last saved name wins (no conflict workflow is defined). The page
  never creates a profile; a missing profile still fails as before (the error is only logged, UX-03). Limits: the rules
  still accept a whole-document write of allowed fields from an older or modified client (`firestore-tests` section 21),
  except that the hardened repository rules (M6-4, not deployed) refuse it when it would lower the step.
- **`currentStep` 5 means "Preparation plan opened"**: the plan page records it after a plan loaded successfully
  (`PreparationPlan.jsx`). Step 5 is the highest step (`firestore.rules`: integer 1–5). The admin dashboard tile
  "Opened preparation plan" counts students at step 5 (`by_journey_step["5"]`, `frontend/src/utils/adminStatistics.js`
  `preparationPlanOpened`); missing or malformed steps count as "Not recorded" and the tile shows "Not available" when
  the count is missing, never 0.
- **`hasCompletedPreparationPlan` is a legacy field with unreliable historical semantics.** Before LOGIC-02 the plan page
  set it to `true` merely by loading. The browser no longer writes it, existing values are preserved unchanged, the
  dashboard no longer counts it as opened, and the admin user detail shows it only as "Preparation plan flag (legacy; not
  verified completion)". The backend still reports its count in `students.progress` (unchanged API shape).
- **The release does not verify completion of preparation activities.** The Finish button only navigates; Recommendations
  records a view (`hasViewedRecommendations: true`, step 4 if higher), not completion. A completion workflow (criteria,
  storage, admin reporting) is a separate future feature.
- **LOGIC-01 (local fix, M6-4):** before the fix, viewing Recommendations after the plan set `currentStep` back from 5 to
  4 (and choosing interests set it to 2, the assessment to 3), so the opened count under-reported. With the fix a student
  who opened the plan stays at step 5. Existing records keep their stored values (no back-fill).
- **Before production:** historical `hasCompletedPreparationPlan` values (staging seed values on several fictional
  accounts; production values unknown) need a migration or deprecation decision. LOGIC-02 changed no schema, rules or
  stored records.

### Previously reported — needs re-verification

- The static AI fallback path calls `print()` with an emoji, which raised `UnicodeEncodeError` on a
  cp1252 console during M1.5A testing.
- On the Profile page, saving an empty name is rejected by the rules without clear user feedback (observed during M1.5B review).

## 6. Roadmap (recommended order)

| Order | Milestone | Scope | Prerequisites and notes |
|---|---|---|---|
| — | **M1.5C — Secure Gemini Integration (DEFERRED)** | Security patch done: browser-side Gemini OCR disabled. Remaining: React → authenticated FastAPI → Gemini API. | Not completed. Activation requires a provider-terms and privacy review (users under 18, personal data on SPM slips), rotation or revocation of the old key, and owner approval. Required before OCR returns and before any public deployment. |
| 1 | M2 — Admin Dashboard and Sidebar | **Implemented.** Admin layout, sidebar, mobile navigation and logout; Admin access confirmed with `/api/admin/verify`. | Module cards are labelled "Coming soon"; no statistics. |
| 2 | M3A — Manage Users (read-only) | **Implemented.** `require_admin` list and details endpoints using the Admin SDK; Manage Users and User Details pages. | Listing limits and missing-profile detection: see section 5. |
| — | **M3B — Account actions** | Disable, enable and delete accounts. | **M3B-2 Disable & Enable** (section 8 K) and **M3B-3 Delete** (section 8 L, `0c3d3b0`; browser walkthrough partially verified; audit PASS WITH LIMITATIONS): implemented for the local emulators only; not usable in production until the production blockers in sections 8 J, K, L and M are met. |
| — | **M3C — Account Lifecycle Security Hardening** | Disable/Enable lock hardening, strict student-data enforcement, backend student self-delete, experimental rules without the owner's delete, DL14 texts. | Implemented for the local emulators only (section 8 M); committed and pushed as `55c9d06`; owner browser walkthrough with partial coverage; final audit PASS WITH LIMITATIONS. |
| — | **M3D — Real Firebase staging** (proposed) | The account lifecycle against a separate staging project with test accounts only, never `route2unikl`. | In progress: **M3D-0A** (backend Firebase environment isolation) COMMITTED AND PUSHED as `44991cb` (section 8 N); **M3D-0B.1** (frontend Firebase environment isolation) COMMITTED AND PUSHED as `ebaa089` (section 8 O); **M3D-0B.2** Step 2a (frontend capability separation) COMMITTED AND PUSHED as `5adbd33` (section 8 P); Steps 2b–2d and staging integration NOT STARTED; no staging project exists. Needs owner approval for each step (project creation, staging rules, staging admin claim, `auth_time` canary). |
| 3 | M4 — Manage Programmes | Admin CRUD for programmes. | **M4-0 read-only audit complete (30 Nov 2026, section 8 Q):** Firestore is the agreed single source of truth, FastAPI the shared data-access layer, ChromaDB a derived index, and the static JSON is retired after migration verification; programmes are archived, never deleted. The legacy seeders are guarded (F1–F3, M4-2). **M4-1** (shared read-only repository and public read-only API) COMMITTED AND PUSHED as `12e439e` (section 8 R). **M4-2** (seeder safeguards; emulator-only, create-only importer; dry run and emulator import of 35 programmes) COMMITTED AND PUSHED as `6bc6c8d` (section 8 S). **M4-3 to M4-3C Phase B2** (Firestore recommendations, strict eligibility and Top 3; 2027 catalogue manifest, optional metadata schema, T101 draft NOT FOR IMPORT, read-only migration planner) COMMITTED LOCALLY as `4d35bd1`, not pushed (section 8 T). **M4-3D1** (E1, E2 fixed) COMMITTED LOCALLY as `ea288c0`, not pushed (section 8 U). **M4-3D2** eligibility-criteria audit COMPLETE — NOT PASSED (section 8 V). **Final owner decisions D1–D14 recorded (2 Dec 2026). M4-3D3A** (SPM subject catalogue) COMMITTED LOCALLY as `e5347b5`, not pushed (section 8 X); final alias decisions applied (36 active, 2 pending). **M4-3D3B** (structured eligibility schema and validation) COMMITTED LOCALLY as `e75b6ee`, not pushed (section 8 Y). **M4-3D3C** (deterministic evaluator) COMMITTED LOCALLY as `5f519f4`, not pushed (section 8 Z). **M4-3D3D** (controlled structured recommendation path with E3/E4) COMMITTED LOCALLY as `5622a29`, not pushed, inactive (section 8 AA). **M4-3D4A.1** programme-criteria source review COMPLETE (section 8 AB). **M4-3D4A.2** owner decisions applied and reviewed rules prepared, NOT FOR IMPORT, not committed (section 8 AC). **M4-3D4A.3** final validation, T101 draft reconciled, legacy-field policy recorded, not committed (section 8 AD). **M4-3D4A committed locally as `2f1bc1f`. **M4-3D4B** read-only migration planner implemented, emulator dry run 34 / 1 / 1 blocked / 0 conflicts / 0 drift, committed locally as `1774de4` (section 8 AE). **M4-3D4C.1** executor committed locally as `5052568` (section 8 AF). **M4-3D4C.2** authorised run: commit rejected (nested arrays in T07's eligibility), nothing applied (section 8 AG). **M4-3D4C-R1** remediation committed locally as `61676fd` and the corrected plan bound as `943ca07` (section 8 AH). **M4-3D4C-R2** corrected emulator migration committed and verified (section 8 AI). **M4-3D5** read-only validation committed locally as `5727af6` (section 8 AJ); programmes snapshot saved (section 8 AK). **M4-4A–E deferred to the Student Module developer (3 Dec 2026; [STUDENT_MODULE_HANDOVER.md](STUDENT_MODULE_HANDOVER.md)).** **Admin Batch 1** (admin programme management, emulator-only writes) committed locally (section 8 AL). Live activation stays blocked (section 8 AD). E3/E4 remain open in the live application until the cut-over. **Not done:** E3, E4, catalogue migration execution, T101, `rag_orchestrator.py` programme IDs, M4-4 frontend. |
| 4 | M5 — Manage Programme Criteria | Eligibility fields (`min_spm_credits`, `min_math_grade`, `min_bm_grade`, `min_bi_grade`, `requires_science`). | Consumed by `recommendation_service.py`. **Admin Batch 2:** cross-programme structured-rules overview and per-programme form editor implemented (section 8 AM); legacy-field editing gated until the structured cut-over. |
| 5 | M6 — Manage Preparatory Resources | The 118 `preparatory_guideline` entries inside programme records. | Same data-consistency strategy as M4. **Implemented** (Batch 1 per programme, Batch 2 across programmes; section 8 AM). |
| 6 | M7 — System Information | System information and announcements. | **Implemented** (Admin Batch 2, section 8 AM); student display of announcements belongs to the Student Module. |

All Admin management goes through FastAPI endpoints protected by `require_admin`. Admins get no
additional browser access to Firestore.

## 7. Recommended next milestone

**M3D — Real Firebase staging** (in progress; every step needs separate approval). M3C (section 8 M) and M3D-0A
(section 8 N) are committed and pushed, and so are M3D-0B.1 (section 8 O, `ebaa089`) and M3D-0B.2 Step 2a (section 8 P,
`5adbd33`); Steps 2b–2d and staging integration are deferred; no staging project exists. The owner has prioritised
M4–M7: the M4-0 read-only audit is complete (section 8 Q), M4-1 is committed and pushed (section 8 R, `12e439e`),
M4-2 is committed and pushed (section 8 S, `6bc6c8d`), M4-3 through M4-3C Phase B2 are committed locally as `4d35bd1`
(not pushed; section 8 T), M4-3D1 (E1, E2 fixed) is committed locally as `ea288c0` (not pushed; section 8 U), and the
M4-3D2 programme eligibility-criteria audit is complete but **not passed** (section 8 V).
**Final owner decisions D1–D14, the U52 typo correction and T101's academic criteria were recorded on 2 Dec 2026, and
M4-3D3A (SPM subject catalogue) is committed locally as `e5347b5` (not pushed; section 8 X), and M4-3D3B
(structured eligibility schema and validation) is committed locally as `e75b6ee` (not pushed; section 8 Y), and
M4-3D3C (deterministic evaluator) is committed locally as `5f519f4` (not pushed; section 8 Z), and M4-3D3D
(controlled structured recommendation path with E3/E4, inactive) is committed locally as `5622a29` (not pushed; section
8 AA), and the M4-3D4A.1 programme-criteria source review is complete (section 8 AB), and the M4-3D4A.2 owner decisions
are applied with the reviewed rules prepared as a NOT FOR IMPORT artefact (section 8 AC), and the M4-3D4A.3 final
validation is complete (combined M4-3D4A committed locally as `2f1bc1f`; section 8 AD), and the M4-3D4B read-only
planner is committed locally as `1774de4` (section 8 AE), the M4-3D4C.1 executor is committed locally as `5052568`
(section 8 AF), the authorised M4-3D4C.2 run was rejected by the emulator with nothing applied (section 8 AG), and
the M4-3D4C-R1 remediation is committed locally as `61676fd` with the corrected plan bound as `943ca07` (section 8 AH),
and the M4-3D4C-R2 corrected emulator migration is committed and verified (section 8 AI), and the M4-3D5 read-only
validation passed (section 8 AJ).**
**Next, each step separately approved:** M4-4 application integration (see section 8 AJ), and
cut-over; M4-3D5 accuracy validation; then M4-4 (frontend recommendation states, no JSON fallback); the catalogue migration
execution step (not implemented); T101 only once its record is complete. The text below is the earlier
recommendation, kept for history.

**M3B — Account actions (disable, enable, delete).** M3A (read-only Manage Users) is implemented.
M3B starts only after a separate security and deletion-design approval: protected `require_admin`
endpoints, no actions on the caller's own account or on admin accounts, and an account-deletion process
that also removes `results` and `ai_assessments` (resolves S4 and W1), with partial-failure handling.
The preconditions for the Disable, Enable and Delete actions, the required student self-delete fixes and
the minimum reconciliation are listed in [section 8 J](#j-m3b-1b-p1-b2bc--local-account-integration-emulator-only).
M3B-2 (Disable and Enable) is implemented for the local emulators ([section 8 K](#k-m3b-2--admin-disable--enable-accounts-emulator-only)),
and so is M3B-3 (Admin Delete Student Account, [section 8 L](#l-m3b-3--admin-delete-student-account-emulator-only)). M3B-3 was
partially verified by the owner in the browser (D4, D5 and D13 incomplete) and audited (PASS WITH LIMITATIONS). It is
acceptable only as a local-emulator development milestone; it was committed as `0c3d3b0`. The remaining M3B work (addressed in emulator mode by M3C, section M) is the student self-delete fix (S4, FL6) and the
production blockers listed in sections 8 J, K and L.
M1.5C remains deferred: OCR is not operational and manual results entry remains supported. Before OCR
returns or any public deployment: rotate or revoke the previously exposed key(s), remove the unused
`VITE_OLLAMA_URL` from `frontend/.env`, resolve the Ollama base-URL discrepancy, complete the
provider-terms and privacy review (S1, S10, S11), and implement M1.5C.
Start M3B only at step 1 (inspect and plan) of the milestone workflow in [CLAUDE.md](../CLAUDE.md).

## 8. Admin Module — Fail-Closed Security & Testing Register

A living technical record of the security behaviour of the completed Admin milestones (M1, M1.5A,
M1.5B, M2, M3A and the Admin sign-out hardening), of the experimental, **undeployed** M3B-1B-P0
account-access guard (section F), of the M3B-1B-P1-A local emulator foundation (section G) and of the
backend-only M3B-1B-P1-B1 account-access service (section H), of the emulator-only M3B-1B-P1-B2A
trusted registration (section I), of the emulator-only M3B-1B-P1-B2B/C local account integration
(section J), of the emulator-only M3B-2 Disable & Enable account actions (section K) and of the
emulator-only M3B-3 Delete Student Account action (section L) and of the emulator-only M3C account lifecycle
hardening (section M), based on the repository code and the
recorded test results. It is **not** the final Development and Testing Report.
Last recorded: 26 November 2026 (MYT).

"Fail-closed" means that any failure to confirm identity or Admin status leaves the Admin area and
Admin data unavailable. Frontend checks only decide what is displayed. Data is protected by
`require_admin` on the FastAPI endpoints and by `firestore.rules`.

**Evidence labels used in this section** (consistent with the evidence labels at the top of this document):

- **Backend unit**: mocked FastAPI tests in `backend/tests/`.
- **Frontend unit**: Node test-runner tests in `frontend/src/**/*.test.js`.
- **Emulator**: Firestore rules tests in `firestore-tests/` (local emulator).
- **Emulator mutation**: the experimental suite re-run in the emulator against deliberately weakened
  copies of the experimental rules; a weakening counts as detected when tests fail (M3B-1B-P0 only; the
  scripts are not stored in the repository).
- **Emulator integration**: backend tests in `backend/integration_tests/` against the local Firebase
  Authentication and Firestore emulators (M3B-1B-P1-A).
- **Manual**: owner-reported browser verification. Results are recorded per milestone; individual steps,
  screenshots and logs are not stored in the repository.
- **Code inspection**: confirmed by reading the source only.
- **Not yet tested**: no recorded test.

### A. Authentication and authorization

| # | Behaviour | Responsible component / endpoint | When verification fails | Evidence |
|---|---|---|---|---|
| A1 | Admin status comes only from the Firebase custom claim `admin: true` (strict boolean) | Frontend: `hasAdminClaim` in `frontend/src/utils/adminClaims.js` (forced token refresh), used by `ProtectedAdminRoute.jsx` and `Login.jsx`. Backend: `get_current_user` in `backend/core/auth.py` (`is_admin = decoded.get("admin") is True`) | A non-admin account is redirected to `/dashboard`. If the claim cannot be read (for example, after a network failure), `ProtectedAdminRoute` shows "Unable to verify access" with Try Again and no admin content. The backend treats any other value (`false`, the string `"true"`, missing) as non-admin. The email address and the Firestore `role` field are never used. | Backend unit (non-boolean or false claims are not admin; string and false claims receive 403 on Manage Users); Emulator (a string claim grants nothing, suite 5); Code inspection (frontend claim helper, which has no unit test); Browser smoke test (M1: Admin login, dashboard access, refresh) |
| A2 | Backend Admin authorization | `require_admin` in `backend/core/auth.py` | HTTP 403 "Administrator privileges required." The endpoint handler does not run. | Backend unit |
| A3 | Server confirmation before any Admin content renders | `GET /api/admin/verify` (`backend/routes/auth_check.py`, `require_admin`); `frontend/src/components/admin/AdminLayout.jsx`; `frontend/src/utils/adminVerification.js` | The Admin layout renders only after HTTP 200 with `is_admin === true` for the same uid. Any other outcome shows a full-screen status panel instead of the Admin area. Late or stale results are ignored after unmount, retry or an account change. | Frontend unit (`adminVerification.test.js`, 13 tests: strict `is_admin`, different-account response, 401/403/503/network classification); Backend unit (endpoint: student denied, admin recognised); Code inspection (render gate) |
| A4 | HTTP 401 and 403 | Backend: `get_current_user`, `require_admin`, `ensure_same_user`. Frontend: `AdminLayout.jsx`, `AdminStatusPanel.jsx`, Manage Users `RequestErrorPanel` (`AdminUsers.jsx`) | Backend 401: missing or non-Bearer token; invalid, expired, revoked or malformed token; deleted account. Backend 403: disabled account, non-admin on Admin endpoints, and a request for another user's student records (this also applies to admins). Frontend 401: automatic sign-out (section B). Frontend 403: "Admin access not confirmed" with Sign out, shown instead of the Admin area (Admin layout) or instead of the user data (Manage Users pages, where the already verified navigation stays visible). | Backend unit; Frontend unit (classification, Manage Users error descriptions); Code inspection (panels) |
| A5 | Backend unavailability and verification failures | Backend: `get_current_user` (HTTP 503 `AUTH_SERVICE_UNAVAILABLE`), Manage Users routes (HTTP 503 `USER_SERVICE_UNAVAILABLE`). Frontend: `AdminLayout.jsx`, `ProtectedAdminRoute.jsx`, `RequestErrorPanel` | If Firebase initialisation or token verification cannot complete, the backend returns 503 and never authenticates; it logs only the exception type. The frontend shows a blocked panel for a sign-in outage, an unreachable server or an unexpected response, with Try again (and Sign out in the Admin layout). These are availability measures; the security property is that no failure grants access. | Backend unit (503 cases, no secrets in responses or logs); Frontend unit (classification); Code inspection |
| A6 | Students attempting to access Admin routes | Frontend: `ProtectedAdminRoute.jsx` (navigation only). Backend: `require_admin` on every Admin endpoint. Firestore: `firestore.rules` | Redirect to `/dashboard`, which is a convenience, not protection. Admin endpoints return 403. Students can access only their own Firestore documents. | Backend unit (student receives 403 from `/api/admin/verify` and both Manage Users endpoints); Emulator (no access to other students' records, suite 3; Admin cannot be self-granted through profile fields, suites 4 and 12); Code inspection (redirect) |
| A7 | Protection of Admin API endpoints | `GET /api/admin/verify`, `GET /api/admin/users`, `GET /api/admin/users/{uid}`, all with `Depends(require_admin)` | Authorization runs before the handler, so denied requests never reach account listing or Firestore reads. The Manage Users routes accept only GET; other methods return 405. Invalid uids return 422 before any lookup. | Backend unit (wiring tests on the real `main.app`: routes registered, authentication required, GET only) |
| A8 | Firestore Security Rules | `firestore.rules` | The Admin claim grants no browser read, list or write access to `users`, `results` or `ai_assessments`, and a string claim grants nothing. Programme data cannot be written from any browser client, Admin included. Students cannot grant themselves Admin through document fields. Unknown collections and unauthenticated access to private data are denied. The Admin SDK bypasses these rules, so the backend authorizes every Admin route itself (A2). | Emulator (44/44: suites 1, 3, 4, 5, 6, 9, 12); deployed to `route2unikl` on 22 Nov 2026 (owner-reported) |

### B. Sign-out and session security

Shared helper: `frontend/src/utils/signOutFlow.js` (`endSession`, `signOutThenRedirect`,
`createAttemptTracker`), used by `AdminLayout.jsx`, `ProtectedAdminRoute.jsx` and the Manage Users pages
(through `adminUsers.js` and `adminUsersApi.js`).

| # | Behaviour | Where | What happens | Evidence |
|---|---|---|---|---|
| B1 | Automatic sign-out after an invalid Admin session | `AdminLayout.jsx` (HTTP 401 from `/api/admin/verify`); `ProtectedAdminRoute.jsx` (claim check fails with a session-ended Firebase error code); Manage Users pages (HTTP 401 from their endpoints) | Firebase sign-out starts automatically. For `auth/user-token-expired` and `auth/user-disabled`, the Firebase SDK signs out by itself, and the guard follows the resulting signed-out state. | Code inspection; Frontend unit (helper) |
| B2 | No redirect to `/login` until Firebase sign-out succeeds | `endSession` and `signOutThenRedirect` | The redirect, or the "signed out" state, is applied only after the sign-out promise resolves. A failure, whether rejected or thrown immediately, never redirects. | Frontend unit (`signOutFlow.test.js`, 18 tests; sign-out tests in `adminUsers.test.js`) |
| B3 | Admin content blocked while sign-out is pending | `AdminStatusPanel.jsx`, `ProtectedAdminRoute.jsx`, `RequestErrorPanel` | The Admin layout shows the "Session expired" panel ("Your session is no longer valid. Signing you out…") with no buttons. The route guard shows "Verifying admin access..." or "Signing out...". On Manage Users pages, the error panel replaces the page content ("Signing you out and returning to the login page…"); the already verified Admin navigation remains visible, but no user data is shown. | Code inspection |
| B4 | Admin content blocked after a failed sign-out | Same components | The Admin layout and the route guard show "Couldn't sign you out"; the Manage Users panel shows "We couldn't sign you out. Check your internet connection, then try again." There is no redirect, no admin data and no "Back to login" link while the session may still be active. | Code inspection; Frontend unit (helper and Manage Users sign-out controls); Not yet tested in a browser (see E3) |
| B5 | "Try signing out again" recovery | Same components | Starts a new sign-out attempt. The button is hidden or disabled while signing out. On success the user goes to `/login`; on failure the failure screen returns. | Frontend unit (retry after failure); Code inspection |
| B6 | Stale verification and sign-out callbacks | `createAttemptTracker`; the current-run check in `AdminLayout.jsx` and `ProtectedAdminRoute.jsx`; cancellation on unmount | Callbacks of a superseded attempt, a restarted verification or an unmounted component are ignored, so they cannot redirect or change the screen. | Frontend unit (stale, superseded and unmounted cases); Code inspection (wiring) |
| B7 | Overlapping sign-out attempts | `signOutFlow.js` | Overlapping requests share one Firebase sign-out; each still-active caller receives the same outcome. The next request after it settles starts a new attempt. | Frontend unit |
| B8 | Manual Admin logout (M2, unchanged) | `performSignOut` in `AdminLayout.jsx` (header and sidebar Log out, with a confirmation dialog) | "Signing out" panel, then `/login` after sign-out. On failure, only the error code is logged, an alert says "We couldn't log you out", and access is re-verified; there is no redirect. | Code inspection |

### C. Manage Users security (M3A)

| # | Protection | Implementation | Evidence |
|---|---|---|---|
| C1 | Server-side Admin authorization on the list and detail endpoints | `Depends(require_admin)` on `GET /api/admin/users` and `GET /api/admin/users/{uid}` (`backend/routes/admin_users.py`). Query parameters and the uid are validated (HTTP 422). | Backend unit (`test_admin_users.py`: no token, or an invalid, expired, revoked or deleted-account token → 401; student, string or false claim → 403; sign-in outage → 503; none of these access Firebase Authentication accounts or Firestore) |
| C2 | Response-field allow-list | The service builds responses from explicit allow-lists, and FastAPI response models drop any other field. List items contain uid, email, name, student type, is_admin, disabled, email_verified, created and last sign-in times, profile status and journey step. Details add sign-in providers, a profile summary and metadata-only record summaries. | Backend unit (exact field sets for list items and details) |
| C3 | Sensitive account and academic data excluded | Never returned: password hashes and salts, token data, raw custom claims, phone numbers, provider identifiers, grades, assessment answers, scores and the academic snapshot. Firestore reads use field masks; the `results` and `answers` arrays are read on the server only to count entries. Errors are generic, and logs record only the exception type. | Backend unit (sentinel values never appear in responses or logs; field masks asserted) |
| C4 | Administrator status from the custom claim only | A profile `role` of `"admin"` and a string claim `"true"` are not treated as admin. | Backend unit |
| C5 | Student access restrictions | Backend 403 for students on both endpoints; the frontend route guard redirects students to `/dashboard` (navigation only). | Backend unit; Code inspection (redirect) |
| C6 | No account modifications in M3A | Only GET routes exist (other methods return 405). The service makes no write calls. In tests, the mutating Firebase Admin Auth functions (create, update and delete users, set custom claims, revoke refresh tokens) are patched and asserted unused, and the fake Firestore has no write methods. | Backend unit; Code inspection |
| C7 | Missing profiles and incomplete listings (data completeness, **not** a security boundary) | Auth accounts without a `users/{uid}` profile are labelled "Profile missing". Listings scan at most 2,000 Auth accounts and report `complete: false` with a warning instead of silently truncating. Firestore profiles without an Auth account are not detected. | Backend unit |

### D. Evidence and verification

| Evidence | Scope | Latest recorded result |
|---|---|---|
| Backend unit tests | `test_auth.py` (26), `test_admin_users.py` (37), `test_firebase_config.py` (61), `test_account_access_service.py` (23), `test_registration.py` (34), `test_account_actions.py` (42), `test_account_deletion.py` (38), `test_account_lifecycle_hardening.py` (53), `test_isolation.py` (21), `test_program_repository.py` (32, M4-1), `test_programs_route.py` (15, M4-1), `test_program_importer.py` (35, M4-2) | 417 tests, `OK` (M4-2, uncommitted); 382 at `12e439e` (M4-1); 335 before M4-1 |
| Backend emulator integration tests (M3B-1B-P1-A, P1-B1, P1-B2A, P1-B2B/C, M3B-2, M3B-3) | `backend/integration_tests/`: `test_auth_emulator.py` (14), `test_account_access_service.py` (9), `test_registration_emulator.py` (13), `test_local_account_flow.py` (9), `test_account_actions_emulator.py` (10), `test_account_deletion_emulator.py` (14) and `test_account_lifecycle_emulator.py` (12) against the Authentication and Firestore emulators (`demo-route2unikl`), separate command (section G) | 81 tests, `OK` |
| Frontend unit tests | `gradeEntry` (18), `adminNavigation` (12), `adminVerification` (13), `adminUsers` (24), `signOutFlow` (18), `firebaseEmulator` (3; 8 before M3D-0B.1), `firebaseEnvironment` (53, M3D-0B.1), `FirebaseConfigurationError` (4, M3D-0B.1), `environmentCapabilities` (25, M3D-0B.2 Step 2a), `registrationApi` (36; 22 before Step 2a), `accountAccess` (6), `adminAccountActions` (38), `apiErrors` (5), `selfDeletion` (9) | 264/264 passed (M3D-0B.2 Step 2a, `5adbd33`); 225/225 at `ebaa089` (M3D-0B.1); 173/173 before |
| Firestore emulator tests (production rules) | `firestore-tests/rules.test.mjs` against `firestore.rules`, run by `npm test` (12 suites, defined in `shared-rules-suite.mjs`) | 44/44 passed |
| Firestore emulator tests (experimental, M3B-1B-P0) | `firestore-tests/account-access.experimental.suite.mjs` against the test-only `account-access.experimental.rules`: the same 44 tests plus 56 guard tests (section F) and 4 M3C tests (section M; two of the 44 assert the denial of the owner's profile delete) | 104/104 passed |
| Mutation testing (experimental, M3B-1B-P0) | The experimental suite re-run against deliberately weakened copies of the experimental rules (section F) | 19 of 20 weakenings detected; the undetected one removes a redundant check |
| Mutation testing (configuration, M3B-1B-P1-A) | `test_firebase_config.py` re-run against deliberately weakened copies of `backend/core/firebase.py` and `backend/core/auth.py` (section G) | 17 of 17 weakenings detected |
| Mutation testing (account deletion, M3B-3) | The account-action and deletion unit tests against weakened in-memory copies of the services, routes and student-data check; the helper tests against weakened scratch copies of the frontend helpers (section L) | Backend 32 of 32, frontend 13 of 13 detected |
| Mutation testing (M3C) | The backend unit suite against 22 weakened in-memory copies (locks, stale checks, self-service, student-data decision, recent sign-in, `auth_time`); frontend helper tests against 9 weakened scratch copies; the experimental suite against 2 weakened copies of the experimental rules (section M) | Backend 22 of 22, frontend 9 of 9, rules 2 of 2 detected |
| Mutation testing (M3D-0B.1) | The frontend environment, emulator and error-page tests against weakened scratch copies of `frontend/src` (selector, staging isolation, production pin, SDK-failure handling, exports, error page, aliased SDK import) (section O) | 18 of 18 detected; after the L-A correction 21 of 21 |
| Mutation testing (M3D-0B.2 Step 2a) | The full frontend suite against 34 weakened scratch copies of `frontend/src` (capability matrix, fallbacks, prototype lookup, freezing, registration plan, `registerWithPlan`, Register/Login/Profile guards, `firebase.js` wiring) (section P) | 34 of 34 executed and detected |
| Mutation testing (M4-2) | The importer and legacy-guard tests against 14 weakened scratch copies (apply confirmation, dry run, conflicts, create-only, status, emulator host, project, mode, duplicates, extra fields, counts, connected configuration, `seed_chroma` CSV guard, `seedPrograms.js` exit) (section S) | 14 of 14 executed and detected |
| Frontend build and lint | Production build; lint of the changed files with zero warnings allowed | Passed (pre-existing project-wide lint issues: see E6). M3D-0B.1: changed-file lint passed; production builds passed before and again after the L-A correction (B14: with and without the selector; section O). M3D-0B.2 Step 2a: lint of the eight changed files passed (zero warnings; project-wide E6 now 19 errors, 2 warnings); both scratch builds passed (section P) |
| Manual (owner-reported) | M3A Manage Users browser verification | 10/10 |
| Manual (owner-reported) | Admin sign-out hardening browser regression checks | 5/5 |
| Manual (owner-reported) | M3B-1B-P1-B2B/C local walkthrough in emulator mode, steps M1–M11 (section J) | 11/11 passed, with limitations (M7, M10, M11; section J); one defect found in M5 and fixed |
| Manual (owner-reported) | M3B-2 local walkthrough in emulator mode: 13 conversational checkpoints, mapped to the 13 planned tests (section K) | 13/13 conversational checkpoints passed. Planned tests: 3 verified, 7 partially verified, 1 not verified, 2 automated tests only. Firestore rules rejection, audit-record contents and old refresh-token behaviour after Enable not manually verified (section K) |
| Manual (owner-reported) | M3C in emulator mode (plan C1–C11, section M) | **Partial coverage** (27 Nov 2026): C3, C5, C6 (with evidence limits) and C7 verified; C1 and C2 partially verified; C4 not verified; C8–C11 not verified manually (automated coverage only) |
| Manual (owner-reported) | M3B-3 Delete Student Account in emulator mode (plan D1–D14, section L) | **Partially verified** (26 Nov 2026): 5 verified, 8 partially verified, 1 not verified (D13); D4 and D5 incomplete; the original plan was not fully completed |
| Manual (owner-reported) | Earlier browser smoke tests recorded in section 1 (for example, M1 Admin login, dashboard access and refresh) | See section 1 |

Manual results are recorded per milestone; this register does not attribute individual behaviours to
specific manual steps. Not yet tested: a failed automatic sign-out in a real browser (B4, B5; the
helper logic is covered by frontend unit tests), and rendered-component behaviour beyond code
inspection (A3, B3–B6).

### E. Known limitations and open issues

| # | Limitation | Type | Effect / status |
|---|---|---|---|
| E1 | If Firebase's own sign-out fails during a token refresh (for an expired token or a disabled account), the stale-result check in `ProtectedAdminRoute` discards the error and the guard stays on "Verifying admin access..." until the page is reloaded. | Usability problem | Access remains blocked (fail-closed). Open. |
| E2 | A persistent browser-storage failure can prevent sign-out from completing. The user stays on the blocked "Couldn't sign you out" screen, and the stored session can remain in that browser until site data is cleared. | Security limitation (residual local session) and usability problem | Admin content stays blocked in the app. Recovery is user-side, such as clearing the site's data. Open. |
| E3 | The automatic sign-out failure UI has helper-level automated tests, but no browser-level failure-injection test. | Test-coverage gap | Open. |
| E4 | The component wiring (`AdminLayout`, `ProtectedAdminRoute`, `AdminStatusPanel`, the Manage Users pages) has no rendered-component unit tests; that would need a test-renderer dependency. | Test-coverage gap | Open. |
| E5 | Student-facing sign-out handling is outside the hardening patch: `ApiAuthErrorPanel.jsx` ignores a failed sign-out and then redirects; `Login.jsx` ignores a failed sign-out after a failed claim check; the student `Header.jsx` Logout has no error handling. | Security limitation (low) and future development task | Open; needs a separate approval. |
| E6 | Project-wide lint: 21 errors and 2 warnings in 15 files not touched by M3A or the sign-out hardening (mostly unused variables; `react-hooks` findings in `DummyAI.jsx` and `Recommendation.jsx`). | Future development task (code quality) | Open. |
| E7 | M3B account actions: Disable and Enable (M3B-2, section K) and Delete (M3B-3, section L) are implemented for the local emulators only; M3C (section M) moves the student self-delete to the backend (emulator only) and removes the owner's delete from the experimental rules. | Future development task | Production use pending the blockers in sections J, K, L and M; M3B-3 browser verification partial (D4, D5 and D13 incomplete; section L). |
| E8 | A retry from the Admin layout's "Couldn't sign you out" panel is not tied to a verification run; in a rare overlap, a late failure could block a screen that had just been verified again. | Usability problem | Fails closed. Open. |
| E9 | A failed manual Admin logout uses an alert and re-verification instead of the shared failure panel. | Usability problem and future development task | Open. |
| E10 | Manage Users does not detect Firestore profiles without an Auth account, and scans at most 2,000 accounts per request (reported, not hidden). | Future development task | Open (section 5). |

Other project-wide security items (S1–S11) are tracked in [section 5](#5-known-limitations-and-technical-debt).
This register does not claim that every edge case is resolved.

### F. M3B-1B-P0 — Experimental Firestore Account-Access Guard

> **Status: experimental proof of concept (committed in `d646700`), NOT deployed.** The production rules
> file `firestore.rules` is unchanged (byte-identical to `69bcc07`), and production Firestore has no account-access guard. The
> results below come from the local emulator (`demo-route2unikl`) with mock tokens. None of them is a
> production security guarantee.

**Purpose.** Disabling or deleting a Firebase Authentication account, or revoking its refresh tokens,
does not end ID tokens that were already issued: they remain valid until they expire (up to one hour),
and Firestore Security Rules do not check revocation. P0 tests whether the rules can deny such an
account's browser access to its own private documents immediately, using a record that only the backend
can write.

**Security boundary.** The guard covers browser access through the Firebase SDK to `users/{uid}`,
`results/{uid}` and `ai_assessments/{uid}` only. It does not cover the FastAPI backend (the Admin SDK
bypasses rules; the backend relies on its own token checks, section A), the public `programs` catalogue,
or Firebase Authentication itself.

**Files** (all in `firestore-tests/`):

| File | Role |
|---|---|
| `account-access.experimental.rules` | The experimental rules: the production rules plus the guard. Test-only: `firebase.json` does not reference it, so `firebase deploy` never uses it. |
| `account-access.experimental.suite.mjs` | Experimental suite: the original 44 tests, with an active record for every test identity, plus 56 guard tests. Refuses to run if the loaded rules do not contain the guard. Runs only by explicit command; its name does not match the `node --test` default patterns. |
| `shared-rules-suite.mjs` | Shared harness and the original 44 tests, moved unchanged from `rules.test.mjs`. |
| `rules.test.mjs` | Production baseline: the 44 tests against `../firestore.rules`. Run by `npm test`. |

Commands, run from `firestore-tests/`:

- Production baseline: `npm test`
- Experimental: `firebase emulators:exec --only firestore --project demo-route2unikl --config ../firebase.json "node --test --test-reporter=spec account-access.experimental.suite.mjs"`

**Record schema.** `account_access/{uid}`, written only by the backend (Admin SDK):

| Field | Type | Meaning |
|---|---|---|
| `state` | `'active'`, `'disabled'`, `'deleting'` or `'deleted'` | Only `'active'` grants access. |
| `version` | integer ≥ 0 | Incremented by the backend; not used in access decisions. |
| `sessionsValidAfter` | timestamp, optional | Set when an account is re-enabled; a session must have started after it. |

Any other field makes the record malformed, and access is denied. Operation locks, audit history and
bookkeeping timestamps (such as `updatedAt`) should therefore be stored in separate backend-only
collections. This is a recommendation; it is not implemented.

| # | Protection | Implementation (experimental rules) | Evidence |
|---|---|---|---|
| F1 | One guard on every operation the rules allow on the three collections | `isActiveOwner(uid)`: the existing `isOwner(uid)` check, then `hasActiveAccount()`. It starts all 8 `allow` statements (`get`, `create` and `update`, plus `delete` on `users`). No `list` is allowed. The owner check runs first, so the record is read only for the owner's own requests. | Emulator (suite 0 requires the exact list of all 12 `allow` statements in the file); Emulator mutation (removing the guard from any one of the 8 statements: 23–37 tests fail); Code inspection |
| F2 | Only an active, well-formed record grants access | Denied: `disabled`, `deleting` and `deleted` records, a missing record, and malformed records (16 cases: missing fields, wrong types, unknown or wrongly cased states, a negative or non-integer `version`, a wrongly typed threshold, misspelt or extra fields). Applies to get, create, update and delete; stored data is unchanged afterwards. | Emulator (suite 13); Emulator mutation (state check removed: 9 tests fail; extra-field check removed: 2; `version` checks removed: 3; missing record allowed, as in the documented Realtime Database pattern: 22) |
| F3 | Deleted academic documents cannot be recreated | With the record at `deleting` or `deleted` and the documents removed by the backend, a session that is still valid cannot create or read `users`, `results` or `ai_assessments`. | Emulator (suite 13) |
| F4 | Re-enabled accounts: a session that began before the threshold is denied | `timestamp.value((auth_time − 1) × 1000) >= sessionsValidAfter`, that is, `auth_time` ≥ ceil(threshold) + 1 second. A missing or non-integer `auth_time` is denied when a threshold exists; without a threshold, `auth_time` is not consulted. A threshold never overrides a non-active state. | Emulator (suite 14: 14 boundary cases, including sign-ins in the same second and thresholds 1 µs past a whole second; missing, null, string, float and boolean `auth_time`); Emulator mutation (comparison that rounds the threshold down: 6 tests fail; no one-second margin: 4; `seconds()`-based comparison: 10; missing `auth_time` tolerated: 1) |
| F5 | `account_access` is backend-only | `allow read, write: if false` (the catch-all also denies it). Students, the Admin claim, a string claim and signed-out visitors cannot get, list, query, create, update or delete records, or write sub-collections. A student cannot activate, create or alter their own record or threshold. | Emulator (suite 15); Emulator mutation (owner read allowed: 6 tests fail) |
| F6 | Existing ownership, payload and query restrictions still apply | The original 44 tests pass against the experimental rules. Every test identity has an active record, so denials come from the original checks, not from the guard. An Admin with an active record still has no access to students' documents; list, filtered and collection-group queries remain denied. | Emulator (suites 1–12 and 16); Emulator mutation (payload validation removed: 16 tests fail; an extra wildcard match granting owner reads: 40) |
| F7 | Production rules unchanged; ordinary deployment and default test runs do not pick up the experimental rules | `firebase.json` references only `firestore.rules`, which is byte-identical to `69bcc07`. `npm test` and a bare `node --test` run only the production baseline. | Code inspection (`firebase.json`; Git object hash of `firestore.rules`); Emulator (a bare `node --test` ran only the 44 baseline tests); Emulator mutation (the experimental suite refused to run with the production rules; with the experimental rules copied into a scratch `firestore.rules`, the baseline failed 15 tests) |

**Mutation testing.** The experimental suite was re-run against 20 deliberately weakened copies of the
experimental rules (F1–F6). 19 were detected, each making between 1 and 40 tests fail. The undetected
one removes the threshold's type check, which is redundant: the timestamp comparison itself denies a
wrongly typed threshold. The scripts ran from a temporary directory and are not stored in the repository.

**Emulator observation (not documented by Firebase).** In the emulator, the rules function
`Timestamp.seconds()` returned the second within the minute (0–59), not seconds since the epoch. A first
draft that used it accepted every old session; the boundary tests rejected it. The final comparison uses
timestamps only (`timestamp.value`), which the emulator compared to 1 µs. The Firebase rules reference
states neither the range of `seconds()` nor the precision of timestamp comparison.

**Limitations and pending work**

| # | Limitation | Type | Status |
|---|---|---|---|
| FL1 | Not deployed. Production Firestore has no account-access guard: a disabled or deleted account keeps browser access to its own documents until its ID token expires (up to one hour). | Security limitation | Open. Deployment needs FL2, FL5 and separate owner approval. |
| FL2 | Production `auth_time`: the Firestore rules reference for `request.auth.token` does not list `auth_time`, and the emulator tests used hand-built mock tokens. If production tokens do not provide it as an integer, re-enabled accounts would be denied (fails closed). | Not yet tested | Needs an owner-approved production check on a test account before deployment. |
| FL3 | Session-check precision: `auth_time` is in whole seconds, so a genuine sign-in less than 2 seconds after the threshold is denied (fails closed). The check assumes `auth_time` is within one second of the real sign-in time, on a clock consistent with Firestore server time; Firebase does not document this. The backend must set the threshold with a server timestamp, confirm the account is disabled first, and wait about 3 seconds before re-enabling it. | Security limitation (residual) and design constraint | Open; backend design (M3B-2). |
| FL4 | Cost and latency: about one extra billed document read per owner request on the three collections, including denied requests (Firebase bills document reads made by rules), using 1 of the 10 document reads allowed per rules evaluation. | Cost and performance | Code inspection; not measured. |
| FL5 | Records are not provisioned: registration and login do not create `account_access` records, and no backfill exists. Deploying the experimental rules now would deny every account, Admin accounts included. | Future development task | Pending (next M3B-1B step). |
| FL6 | Student self-delete (`Profile.jsx`) still deletes from the browser and does not use the guard; S4 remains open. | Future development task | Pending. The Admin deletion (M3B-3, section L) does not change the self-delete (DL5). |
| FL7 | Firebase does not document the ordering between a rules check and a simultaneous change to the record; a write made just before an account is disabled may still be saved. The emulator tests include no concurrency testing. | Security limitation (residual) | Not yet tested. |
| FL8 | The guard does not apply to the FastAPI backend, which uses the Admin SDK (rules do not apply) and relies on its own token checks (section A). | Boundary (by design) | — |
| FL9 | The emulator is not production: rules-engine details, token contents, billing and latency may differ. | Test-coverage gap | Open. |

### G. M3B-1B-P1-A — Firebase Authentication Emulator Foundation

> **Status: committed in `7ec0ecb`. Local development and test infrastructure, plus configuration
> hardening of the backend's Firebase initialisation and token verification (G1, G2, G7, G8).** Token verification itself, `check_revoked=True`,
> the error mapping and `require_admin` are unchanged. No deployment, production data, real account or
> custom claim was involved. Emulator results are not production evidence.

**Purpose.** Account-management work (M3B) must be developed and tested without touching real accounts.
P1-A adds the Firebase Authentication emulator next to the existing Firestore emulator, adds an explicit
backend emulator mode, and tests the existing backend authentication against emulator-created accounts.

**Configuration.** `backend/core/firebase.py` selects the mode with `ROUTE2UNIKL_FIREBASE_MODE` (as recorded for P1-A; **superseded by M3D-0A, section N**: three modes, the variable is required, and production must be `route2unikl`):

| Setting | Production mode | Emulator mode |
|---|---|---|
| `ROUTE2UNIKL_FIREBASE_MODE` | `production`, set explicitly (unset also meant production until M3D-0A.2; it is refused since) | `emulator`. Any other value is refused (`staging` added in M3D-0A, section N). |
| `ROUTE2UNIKL_EMULATOR_PROJECT_ID` | Must not be set | Required: a `demo-` project ID, for example `demo-route2unikl` |
| `FIREBASE_AUTH_EMULATOR_HOST`, `FIRESTORE_EMULATOR_HOST` | Must not be set | Both required: a loopback `host:port` (`127.0.0.1`, `localhost` or `[::1]`) |
| `GOOGLE_APPLICATION_CREDENTIALS` | Not checked (unchanged) | Must not be set |
| `GOOGLE_CLOUD_PROJECT`, `GCLOUD_PROJECT` | Not checked until M3D-0A; since then, if set, must be `route2unikl` | If set, must equal the emulator project ID |
| Credential | `backend/serviceAccountKey.json` (since M3D-0A its `project_id` must be `route2unikl`, checked before initialisation) | An anonymous emulator credential: no key file, no application-default credentials |

`firebase.json` adds the Authentication emulator on `127.0.0.1:9099`; the Firestore emulator stays on
`127.0.0.1:8080`. The emulator integration tests are run from `backend/` with:

```
firebase emulators:exec --only auth,firestore --project demo-route2unikl --config ../firebase.json ".venv\Scripts\python.exe -m unittest discover -s integration_tests -t . -v"
```

They are kept outside `backend/tests/`, so the default backend command never needs or starts an emulator.

**Running the backend against the emulators** (local only): set `ROUTE2UNIKL_FIREBASE_MODE=emulator` and the
other emulator-mode variables above (the mode is required since M3D-0A.2; see section N), and start the server
bound to the loopback interface, for example `uvicorn main:app --host 127.0.0.1 --port 8000`
(127.0.0.1 is uvicorn's default; never `--host 0.0.0.0`). An emulator-mode backend accepts forged tokens
(GL2), so it must not be reachable from other machines.

**Token verification: emulator versus production.** In production mode the Admin SDK checks the token's
RS256 signature against Google's keys, its key ID, expiry, audience, issuer and subject, and then, with
`check_revoked=True`, the account's disabled state and revocation time. In emulator mode the SDK skips the
signature and expiry checks; audience, issuer, subject, disabled state and revocation are still checked,
against the emulator. The real production verifier is exercised offline by a unit test that rejects
unsigned, wrong-algorithm and wrong-project tokens before any network request.

| # | Protection | Implementation | Evidence |
|---|---|---|---|
| G1 | Production initialisation | With the mode `production` (unset was also accepted until M3D-0A.2 and is refused since, section N), the first initialisation loads the same key file and initialises the app exactly as before. Later calls validate and reuse the app this module created without reloading the key; an app created elsewhere in the process is refused (G7). | Backend unit; Code inspection |
| G2 | Production mode refuses emulator settings | The Admin SDK reads `FIREBASE_AUTH_EMULATOR_HOST` and `FIRESTORE_EMULATOR_HOST` itself, and while the Auth variable is set it skips ID-token signature and expiry checks. Production mode therefore raises `FirebaseConfigError` if either host or the emulator project variable is present, before loading the key. Token verification then answers 503 `AUTH_SERVICE_UNAVAILABLE` without verifying any token. | Backend unit (every emulator setting, with and without an explicit `production` mode; 503 through the real `get_current_user`); Emulator integration (test 10; the limitation test shows a forged token being accepted when the variable is set) |
| G3 | Emulator mode accepts only a complete, isolated configuration | Requires a `demo-` project and loopback hosts for both emulators; refuses application-default credentials, a conflicting Google project, an unknown mode and an existing non-emulator app. Any failure raises; there is no fallback to production. Error messages and logs name variables, never their values. | Backend unit; Emulator integration (test 10: five invalid configurations → 503, no app created, no request made); configuration mutation check (17 of 17 weakenings detected, covering G2, G3, G7 and G8; scratch scripts, not stored in the repository) |
| G4 | No real credentials or production project in emulator mode | Anonymous credential; the test run replaces the key loader with one that fails if called; the app's project is the `demo-` project; the Firestore client uses the emulator host; every recorded HTTP request went to a loopback address. | Emulator integration (test 9, plus a check of all request hosts when the run ends) |
| G5 | Emulators bound to loopback only | `firebase.json` hosts are `127.0.0.1`. One check during a scratch run showed every emulator socket listening on `127.0.0.1` (the emulator hub also on `[::1]`). | Code inspection (`firebase.json`); one observation during a scratch run, not stored in the repository |
| G6 | Existing backend authentication behaves as expected against the Auth emulator | New account signed in through the emulator → `/api/auth/me` 200. Missing, malformed, wrong-project or unknown-account tokens → 401. Student or string `"true"` claim → 403 on `/api/admin/verify` and both Manage Users endpoints. `admin: true` (new token) → 200, and Manage Users lists emulator accounts with their Firestore-emulator profiles; a token issued before the claim was set → 403. Disabled → 403 "This account has been disabled.", and sign-in and token refresh fail. Deleted → 401 "Account not found", and sign-in fails. Revoked → tokens issued before the revocation → 401 "Session revoked"; a new sign-in → 200. | Emulator integration (tests 1–8) |
| G7 | Immutable record of the initialised configuration | The first successful `initialize_firebase()` records a frozen `FirebaseConfig` (mode, project ID, Auth and Firestore emulator hosts in emulator mode, credential type) and the app it created. Nothing is recorded until the app, its project and the Firestore client are all confirmed; a failure after the app was created removes that app, so a retry starts clean. The record is never overwritten: re-creating a removed app (for example in tests) requires the same configuration, including the same production project. Later `initialize_firebase()` calls accept only the recorded app under a matching environment; an app created elsewhere, a replaced app or a credential of the wrong type is refused. | Backend unit (lifecycle: failed initialisation and retry, repeated initialisation, re-creation after removal, immutability, external and replaced apps, credential mismatch); Emulator integration (test 9 checks the record; test 10 re-creates the app after removal) |
| G8 | Configuration re-checked before and after every token verification | `get_current_user` calls `check_runtime_configuration()` before verifying the token and again before accepting the verified identity. It fails if the mode, project, either emulator host or the credential type differs from the record, if production mode sees any emulator setting, if emulator settings are missing or invalid, or if the app is missing or not the recorded one. Before verification, a failure means the token is never verified; after verification, the verified identity is discarded. Both answer 503 `AUTH_SERVICE_UNAVAILABLE`; logs contain only the exception type. `/api/auth/me`, `/api/admin/verify` and both Manage Users endpoints are covered, because `require_admin` depends on `get_current_user`. Valid configurations still authenticate, and Admin claims are still enforced. | Backend unit (mismatch on all four endpoints without verification; a change during verification rejected; valid configurations and Admin claims); Emulator integration (test 11: seven changes after initialisation → 503 on student and Admin endpoints, verification never called, 200 again once restored; test 12: a change during real emulator verification → 503) |

**Emulator behaviour that differs from production or is unverified there** (asserted by two limitation
tests and the re-enable test, so that a change is noticed):

- Emulator ID tokens are unsigned (`alg: none`). With `FIREBASE_AUTH_EMULATOR_HOST` set, the Admin SDK
  accepts a forged token for an existing emulator account, including one claiming `admin: true`.
- Disabling and re-enabling an account does not change its revocation time in the emulator: after
  re-enabling, the old ID token is accepted again until refresh tokens are revoked. Account actions must
  revoke tokens when re-enabling (as in the M3B-1A design).
- After revocation, the emulator still exchanges the old refresh token for new ID tokens; Firebase
  documents that revocation ends refresh tokens in production.

**Limitations and pending work**

| # | Limitation | Type | Status |
|---|---|---|---|
| GL1 | Emulator results do not prove production behaviour (token signing, expiry, refresh-token revocation and re-enable semantics differ or are unverified). The production initialisation path was tested only with a fake credential: start-up with the real service-account key, and verification of real signed tokens, were not exercised (no production access was authorised). | Test-coverage gap | Open |
| GL2 | Emulator mode accepts forged tokens by design of the emulator. It must never be used with real data; the loopback hosts, the `demo-` project and the production refusal (G2) keep it local. | Security limitation (by design) | Accepted for local development |
| GL3 | Process-environment race: the Admin SDK reads `FIREBASE_AUTH_EMULATOR_HOST` inside each verification, and Python cannot lock the process environment. A change made after the first check and undone before the second can still affect that one verification without being detected. The two checks (G8) close every other ordering. Nothing in the code changes these variables at run time (`backend/.env` is loaded at import, before initialisation). | Security limitation (residual) | Open; accepted (see GL7) |
| GL4 | A misconfigured server still starts (`main.py` prints the error) and answers 503 on authenticated routes instead of refusing to start. | Operations | Deferred by owner decision (24 Nov 2026); `main.py` unchanged |
| GL5 | The React app was not connected to the emulators: it used production Firebase, and an emulator-mode backend rejects production tokens (wrong project). | Future development task | Addressed in P1-B2B/C: the dev server uses the emulators with `VITE_USE_FIREBASE_EMULATORS=true` (section J); owner browser walkthrough completed on 26 Nov 2026 |
| GL6 | The emulator integration tests (14 in P1-A, 23 since P1-B1, 36 since P1-B2A, 45 since P1-B2B/C) need the Firebase CLI and run with a separate command, manually (no CI). The `CLAUDE.md` commands table does not list the command, and each run leaves an untracked `backend/firestore-debug.log` (not covered by `.gitignore`), which must be deleted afterwards and never staged. | Test-process gap | Deferred by owner decision (24 Nov 2026): no `CLAUDE.md`, `.gitignore` or new ignore-file change |
| GL7 | These checks are configuration hardening against misconfiguration and accidental environment changes. They are not protection against a compromised backend process: code running inside the process can change the environment, the recorded configuration or the checks themselves. | Security limitation (by design) | Accepted |
| GL8 | A local emulator-mode backend must be bound to `127.0.0.1` (see "Running the backend against the emulators"). The code cannot enforce how the server is started. | Operations | Documented |

### H. M3B-1B-P1-B1 — Backend Account-Access Service

> **Status: committed in `6e3675f`. Backend-only service, not connected to login, migration or any
> mounted route, and not deployed.** Its only caller is the emulator-only registration of section I
> (P1-B2A), whose router is not mounted. It ran only against in-memory fakes and the local
> emulators (`demo-route2unikl`); no real account, custom claim or Firestore document was read or written.

**Purpose.** The experimental guard (section F) needs an `account_access/{uid}` record for every account.
`backend/services/account_access_service.py` is the only code that reads or creates these records. It uses
the Admin SDK through `core.firebase`, so the P1-A configuration checks (G7) apply to every call, and
Firestore Security Rules do not apply to it. The record schema is exactly the guard's: `state` (`active`,
`disabled`, `deleting` or `deleted`), `version` (integer ≥ 0) and an optional `sessionsValidAfter`
timestamp. Locks, audit history and other operational data are kept out of this collection.

**Interface** (internal Python functions; no HTTP endpoint):

| Function | What it does | Writes |
|---|---|---|
| `validate_access_record(data)` | Checks stored data against the guard's schema and returns valid, or malformed with problem codes (unknown field, missing or invalid `state` or `version`, invalid `sessionsValidAfter`). A boolean `version` or a timestamp without a time zone is invalid. | No |
| `read_access_record(uid)` | The stored record: valid, missing or malformed (never repaired). | No |
| `inspect_account(uid)` | The record together with the Firebase Authentication status, and any inconsistency between them. | No |
| `provision_access_record(uid)` | Trusted, server-only provisioning: creates the record only if none exists. | Create only |

| # | Protection | Implementation | Evidence |
|---|---|---|---|
| H1 | UID validated before any Firebase call | The Manage Users rule (`UID_PATTERN`: letters, digits, `_` and `-`, 1 to 128 characters), applied as a full match, so a trailing newline is refused. | Backend unit |
| H2 | Records only for existing Auth accounts, with the Auth status | The Auth account is read first. If it does not exist, nothing is written (`AUTH_ACCOUNT_NOT_FOUND`). An enabled account gets `{state: 'active', version: 1}`; a disabled account gets `{state: 'disabled', version: 1}`. `sessionsValidAfter` is never written. | Backend unit; Emulator integration (tests 1, 2, 6) |
| H3 | Atomic create-if-absent; existing records never modified | A single Firestore `create()`, which fails if the document exists, with automatic retries turned off. Active, disabled, deleting, deleted and malformed records, and any `sessionsValidAfter`, stay exactly as stored (in the emulator, the document's update time is unchanged). Malformed records are reported, never repaired. | Backend unit; Emulator integration (tests 3, 4, 5) |
| H4 | Concurrent and duplicate requests | Exactly one request creates the record; every other one reports the stored record with `created = false`. Firestore refuses a competing create either with "already exists" or with "aborted" (write contention), and both are handled by reading the stored record. If nothing is stored after such a refusal, the outcome is reported as unconfirmed. | Backend unit (16 threads; both refusal kinds); Emulator integration (test 7: 8 concurrent requests). A scratch run repeated test 7 ten times: 10 records created (one per run), 24 "already exists" and 46 "aborted" refusals, none unconfirmed. |
| H5 | Failures are never reported as success | `activated` is true only for a newly created `active` record whose Auth account was still enabled when checked again after the write. Errors use fixed codes: `FIREBASE_UNAVAILABLE` (initialisation or configuration), `AUTH_UNAVAILABLE`, and `STORE_UNAVAILABLE` (Firestore unavailable, a failed write, or a write whose outcome is unknown; retrying is safe because nothing is overwritten). An Auth change during provisioning (disabled, deleted or unverifiable) is reported as an inconsistency, not as an activation; the record that was written is not corrected (HL2). | Backend unit |
| H6 | Inconsistencies detected, never repaired | `inspect_account` reports: missing or malformed record; Auth account missing; Auth disabled but record active; Auth enabled but record disabled; deletion in progress; record deleted while the Auth account exists. Inspection never writes. | Backend unit (every combination); Emulator integration (test 8: account disabled, then deleted, in Auth after provisioning) |
| H7 | No public endpoint; private data not logged | Neither `main.py` nor any route references the service directly (checked by a test). Since P1-B2A, `registration_service.py` calls it, through a router that answers 404 outside emulator mode (section I) and that `main.py` mounts only in emulator mode since P1-B2B/C (section J). Logs contain the uid, codes and exception types only; an error's message is its code. Email addresses, tokens and academic data are never logged. | Backend unit |
| H8 | Emulator only | The section G harness: loopback hosts, `demo-` project, the key loader fails if called, every HTTP request on loopback. | Emulator integration (test 9) |

**Missing records.** A missing record is never treated as permission to activate an account.
`provision_access_record` takes the state from Firebase Authentication, so a disabled Auth account always
gets a `disabled` record and a missing Auth account gets none. Whether an *enabled* account without a record
should receive an `active` record is decided by the trusted caller (P1-B2). The function only guarantees that
it never overwrites a record and never contradicts the Auth status at the time of writing.

**Why there is no self-provisioning.** Registration (`Register.jsx`) creates the Auth account in the browser,
without the backend. The backend therefore has no trusted evidence that an account is newly registered: an
ID token proves only that the account exists and is enabled. A provisioning endpoint for signed-in users would
let any enabled account without a record (for example one whose record was lost) obtain an `active` record.

**Decisions for P1-B2 (unresolved)**

| Topic | Options | Recommendation |
|---|---|---|
| New registrations | (a) Backend-mediated registration: the browser sends the registration to a FastAPI endpoint that creates the Auth account with the Admin SDK and then provisions the record, so the evidence comes from the server. Needs rate limiting, input validation, a consistent "email already in use" response and a decision on handling the password on the server. (b) A Cloud Functions trigger on Auth account creation; new infrastructure, outside the current architecture. (c) A self-provisioning endpoint limited to very recently created accounts (Auth creation time and the token's `auth_time` within a short window, and no record ever stored): a heuristic, not proof. | (a), for server-side evidence within the current architecture; owner decision. Implemented for emulator testing only in P1-B2A (section I). |
| Existing accounts | A server-only backfill that calls `provision_access_record` for every Auth account, with a dry-run mode and separate approval before any production write (M3B-1A migration plan). | As planned. |
| Login | Report a missing record (for monitoring) without creating one. | Never create a record from login. Since P1-B2B/C, login (browser and backend) is tested not to create or change a record (section J, J5). Monitoring is not implemented. |
| Self-delete | `Profile.jsx` still deletes from the browser and does not touch the record (FL6). | Move to the backend with M3B; required fixes in section J. |
| Reconciliation (HL2, HL5) | Minimum safe approach: a downgrade-only correction in a Firestore transaction. Re-read Auth and the record; if Auth is disabled or missing and the record is still `active` with the version that was read, set `state: 'disabled'` and increment `version`, keeping `sessionsValidAfter`. Never upgrade a record, never touch `deleting` or `deleted`, and never write a record that changed in the meantime. Run it immediately when provisioning reports `AUTH_DISABLED_RECORD_ACTIVE`, `AUTH_ACCOUNT_MISSING` or `AUTH_STATE_UNVERIFIED`, and as a scheduled sweep over all accounts. Coordinated account actions (M3B) restrict the record before changing Auth, so they never open the window; changes made directly in the Firebase console are caught only by the sweep. | Required before the guard is deployed; to be designed with the M3B operation and lock model (not implemented). |

**Limitations**

| # | Limitation | Type | Status |
|---|---|---|---|
| HL1 | Not connected in production: no login, migration or production route calls the service (the registration router is mounted only in emulator mode, section J), and the guard is not deployed, so P1-B1 changes nothing in production. | Future development task | Open; connected locally in P1-B2B/C (emulator only). Production needs the requirements in section J. |
| HL2 | Auth lifecycle race during provisioning: if the account is disabled or deleted in Auth after the first Auth lookup but before the write, the new record stays `active` (confirmed on the emulators in a scratch run). The second Auth check reports it (`activated = false`, issue `AUTH_DISABLED_RECORD_ACTIVE` or `AUTH_ACCOUNT_MISSING`), but nothing corrects the record. Once the guard is deployed, such a record would let that account's existing browser session keep Firestore access to its own documents until its ID token expires (up to one hour); the backend still rejects the account, and it cannot sign in again. | Security limitation (lifecycle consistency) | Open; reconciliation required before the guard is deployed (see "Reconciliation" above) |
| HL3 | A write that times out is reported as `STORE_UNAVAILABLE` even if it was stored; the retry then reports the stored record with `created = false`, so the caller cannot always tell that its own earlier attempt created it. | Operations | Accepted (never reported as success) |
| HL4 | Emulator results are not production evidence (Firestore contention behaviour, latency, Auth propagation). | Test-coverage gap | Open |
| HL5 | Auth changes after provisioning: Firebase Authentication and Firestore cannot be updated atomically. An account disabled or deleted after the last Auth check (for example in the Firebase console) keeps its `active` record, and provisioning has correctly reported success because the record matched Auth when checked (confirmed on the emulators in a scratch run). `inspect_account` detects the mismatch afterwards. Same consequence as HL2. | Security limitation (lifecycle consistency) | Open; same reconciliation |

### I. M3B-1B-P1-B2A — Trusted Backend Registration (Emulator Only)

> **Status: committed in `29fcdd3`, for local emulator testing only; not deployed.** At that commit,
> `main.py` did not include `backend/routes/registration.py`. Since P1-B2B/C (section J), `main.py`
> mounts it only when the backend starts in Firebase emulator mode, and the React registration page uses
> it only in emulator mode; a production-mode backend has no registration endpoint. Even when mounted, the
> route answers 404 outside Firebase emulator mode without touching Firebase. All evidence comes from
> in-memory fakes and the local emulators (`demo-route2unikl`); no real account, custom claim or Firestore
> document was read or written.

**Purpose.** Option (a) of the P1-B2 decisions (section H): the server creates the Firebase Authentication
account itself, so it knows the account is new, and only then provisions the account's access record. An ID
token is never used as evidence that an account is new.

**Workflow** (`backend/services/registration_service.py`; `POST /register` in `backend/routes/registration.py`):

1. Validate the request: exactly `name`, `email`, `password` and `role`, all strings; any other field (a
   uid, claims, flags, an access state) is refused. `name`: 1–100 characters, no control characters.
   `email`: up to 254 characters in a conservative address format (Firebase checks it again). `password`:
   6–128 characters (Firebase's minimum; Firebase stores the password); since the JL9 change (section J), no
   Unicode control characters (category `Cc`), never trimmed. `role`: `spm_leaver` or `form_4_5`
   (the Manage Users `STUDENT_TYPES`). The body is limited to 4 KB.
2. Create the Firebase Authentication account with the Admin SDK (`create_user`: enabled, email not
   verified). Firebase chooses the uid. An email already in use is refused (409) before anything is written.
3. Create `users/{uid}` (approved by the owner on 24 Nov 2026) with exactly the fields the registration rule requires: `name`, `email` (as
   Firebase stored it), `role` and `createdAt` (server time). Created only if absent.
4. Provision the access record through `provision_access_record` (section H), last, so the Firestore guard
   opens only for a complete account.
5. Report success (201, body `{"status": "registered"}`) only if provisioning reports `activated`: a
   newly created `active` record whose account was still enabled when checked after the write.

| # | Protection | Implementation | Evidence |
|---|---|---|---|
| I1 | Evidence that the account is new comes from the server | Steps 3 and 4 use the uid that `create_user` returned in the same operation; a caller cannot supply a uid. An email already in use is refused before any write, so registration can never modify or activate an existing account, whatever its access record. | Backend unit; Emulator integration (tests 1, 3, 4) |
| I2 | Strict input; no privileged fields | Unknown fields → 422 (`unexpected_field`); wrong types refused; `admin` and every other role refused. Invalid input never reaches Firebase. | Backend unit; Emulator integration (test 2) |
| I3 | Passwords never disclosed | The route validates the body itself, because FastAPI's default 422 response repeats the submitted input. Responses carry a code and invalid field names only. The password is held as a secret value, passed only to `create_user`, and never stored, logged, returned or put into an exception. Firebase error messages (which can contain the email) are never logged; logs contain the uid, the step and codes only. | Backend unit (password, name and email sentinels never in logs, errors or responses); Emulator integration (test 11: logs, responses and stored documents) |
| I4 | Success only when confirmed | 201 only after an activated access record. | Backend unit; Emulator integration (tests 1, 7–9) |
| I5 | Partial failures never return success, and the new account is disabled when possible | If the profile or the access record cannot be created, a record unexpectedly exists, or Auth changes during provisioning, the service tries to disable the account just created (never deletes it) and returns 503 `REGISTRATION_INCOMPLETE`. The uid is logged for recovery, never returned. If disabling fails, the account stays **enabled**: the error log records `account_disabled=False`, and nothing retries it automatically. A retry of the request gets 409 and never completes or re-enables the account. | Backend unit (including a failed disable); Emulator integration (tests 7–9: account disabled, sign-in refused with `USER_DISABLED`; test 7: a retry gets 409 and the account stays disabled) |
| I9 | The server-written profile matches the student schema | `users/{uid}` has exactly `name`, `email` (equal to the ID token's email claim), `role` and `createdAt` (a timestamp), for both roles. Under the deployed production rules, the student can read it and make the app's next profile update with their own token; changing the role is refused, and another student cannot read it. | Emulator integration (test 13: Firestore emulator enforcing `firestore.rules`) |
| I6 | Duplicate and concurrent requests | Firebase Authentication enforces unique emails: one request creates the account, the others get 409; no second account, profile or record. | Backend unit (16 threads); Emulator integration (tests 5 and 6: 8 concurrent requests) |
| I7 | Not exposed | `main.py` mounts the router only when the backend starts in emulator mode (since P1-B2B/C; checked by a test with an unset, `production`, unknown and emulator mode, and on the real application in `test_local_account_flow.py` test 8, section J). Outside emulator mode the route answers 404 without touching Firebase or calling the registration service. If the emulator configuration is not ready, or Firebase was initialised in production mode even though the environment claims emulator mode, it answers 503 without calling the service. | Backend unit (service spy; real readiness check); Emulator integration (test 10: service spy, no account created) |
| I8 | Emulator only | The section G harness: loopback hosts, `demo-` project, the key loader fails if called, every HTTP request on loopback. | Emulator integration (test 12) |

**Partial registration outcomes**

| Failure | State left behind | Response | Recovery |
|---|---|---|---|
| Invalid input; email in use | Nothing created or changed | 422; 409 | — |
| Auth account creation fails, or its outcome is unknown | Possibly an enabled account without profile or record; its uid is not known | 503 `REGISTRATION_UNAVAILABLE` | A retry gets 409 if the account exists. An administrator finds it by email (`inspect_account` reports `RECORD_MISSING`) and completes or removes it. With the guard deployed, the missing record already denies Firestore access. |
| Profile cannot be created | Account disabled; no profile; no record | 503 `REGISTRATION_INCOMPLETE` | An administrator completes the registration (profile, record, enable) or removes the account. |
| Access record fails, or its outcome is unknown | Account disabled; profile; no record, or an `active` record if a timed-out write was stored (HL2, HL3) | 503 `REGISTRATION_INCOMPLETE` | As above; reconciliation (section H) would downgrade an `active` record. |
| A record unexpectedly exists; Auth changes during provisioning | Account disabled; profile; the record as found, or an `active` record written meanwhile (HL2) | 503 `REGISTRATION_INCOMPLETE` | As above. |
| The account cannot be disabled | Account **still enabled**; partial data; not restricted | 503 `REGISTRATION_INCOMPLETE`, the same response as above; the error log records `account_disabled=False` | Nothing retries the disable. An administrator must find the account from the error log and handle it manually; until then the account can sign in and use the backend (with the guard deployed, a missing record would still deny Firestore access). |
| Response lost after success | Complete, enabled account | No response reaches the client; a retry gets 409 | The student signs in successfully. |

A lost success response and an incomplete registration both make a retry return 409, but they differ: after a
lost response the account is complete and sign-in succeeds; after an incomplete registration the first
response was 503 and the account is disabled, so sign-in fails with `USER_DISABLED` (unless disabling itself
failed, above).

Recovery is manual and not guaranteed: completing or removing an incomplete registration needs the M3B
account actions or a separately approved server-side tool, and depends on an administrator acting on the
logs. Accounts are never deleted automatically.

**Abuse prevention and production prerequisites** (assessment only; nothing below is implemented, because
the route is not exposed):

- The Admin SDK's `create_user` is not subject to the per-IP sign-up limits Firebase applies to browser
  sign-ups, so the backend must add its own before exposure: rate limits per client and per email, kept in
  a shared store rather than process memory; bot protection (for example Firebase App Check or reCAPTCHA);
  and monitoring of incomplete registrations.
- HTTPS only, with CORS limited to the frontend's origin.
- A 409 reveals whether an email is registered, as Firebase's own sign-up error does unless its
  email-enumeration protection is enabled. A uniform response needs another way to inform the student,
  such as email verification (owner decision).
- Password policy: Firebase's minimum of 6 characters is kept for consistency with the current app; a
  stronger policy is an owner decision.

**Owner decisions for this milestone (24 Nov 2026) and deferred production requirements.** Before the route
may be mounted or exposed, each deferred item needs a separate, approved change:

| Item | Decision for P1-B2A | Required before exposure |
|---|---|---|
| Profile creation | Registration creates `users/{uid}` (approved). | — |
| Duplicate email | 409 `EMAIL_IN_USE`, for emulator testing only. | Decide whether to keep 409 or use a uniform response (IL4). |
| Password minimum | Firebase's 6 characters, for compatibility. | Decide the production password policy. |
| Rate limiting and bot protection | Deferred. | Implement per-client and per-email rate limits in a shared store, and bot protection (IL2). |
| HTTPS and CORS | Deferred. | HTTPS only; CORS limited to the frontend's origin. |
| Incomplete registrations | Manual recovery. | An approved recovery procedure or tool, and monitoring of the logs (IL3). |
| Auth/Firestore reconciliation | Not implemented here. | Reconciliation (section H) before the guard is deployed (IL5). |
| Mounting the route | Not mounted. Since P1-B2B/C (approved): mounted only in emulator mode. | A separately approved change to mount it in production mode. |

**Limitations**

| # | Limitation | Type | Status |
|---|---|---|---|
| IL1 | Not exposed or integrated: there is no live registration endpoint, and the frontend still registers in the browser. | Future development task | Integrated locally in P1-B2B/C (emulator mode only, section J); still not exposed in production |
| IL2 | No rate limiting or bot protection. | Security limitation (must be resolved before exposure) | Open |
| IL3 | Incomplete registrations need manual administrator recovery, which is not guaranteed. An account whose creation outcome is unknown cannot be restricted automatically (its uid is unknown), and an account whose disable failed stays enabled until someone acts on the error log. | Operations | Open; manual recovery accepted for this milestone |
| IL4 | A 409 reveals that an email is registered. | Privacy | Kept for emulator testing (owner decision); decide before exposure |
| IL5 | The HL2 race applies: an access record written while Auth changes stays `active`. The account is disabled, but the record is not downgraded until reconciliation exists. | Security limitation (lifecycle consistency) | Open (section H reconciliation) |
| IL6 | Emulator results are not production evidence (Auth quotas, latency, email normalisation, password policy). | Test-coverage gap | Open |

### J. M3B-1B-P1-B2B/C — Local Account Integration (Emulator Only)

> **Status: implemented for the local Firebase emulators only; not deployed; production behaviour
> unchanged. Owner browser walkthrough in emulator mode completed on 26 Nov 2026: 11 of 11 steps passed,
> with the limitations recorded under "Owner browser verification results"; step M5 first found a defect,
> fixed in the frontend (see "Defect found in browser verification").** A production-mode backend has no
> registration route, and a production build of the React app never uses the emulators or the backend
> registration. Evidence comes from unit tests, the emulator integration tests, the owner's browser
> walkthrough (emulator mode) and scratch checks
> against the local emulators (`demo-route2unikl`); no real account, custom claim, Firestore document or
> rules deployment was involved.

**Purpose.** Connect the pieces of P1-A, P1-B1 and P1-B2A into one local student flow (registration,
login and account-access checks) that can be exercised in the browser against the emulators, with the
experimental guard (section F) loaded into the Firestore emulator.

| Component | Production | Local emulator mode |
|---|---|---|
| Backend `main.py` | No registration route | Mounts `POST /api/account/register` when the backend starts in Firebase emulator mode (`registration_enabled()` in `backend/routes/registration.py`) |
| React Firebase clients (`frontend/src/firebase.js`, `frontend/src/utils/firebaseEmulator.js`) | Configuration from `frontend/.env` | Only in the Vite dev server (`DEV`) with `VITE_USE_FIREBASE_EMULATORS` exactly `true` (as recorded for P1-B2B/C; **superseded by M3D-0B.1, section O**: `VITE_ROUTE2UNIKL_ENV=emulator` is now required, and the flag, if set, must be exactly `true`): the demo project `demo-route2unikl` with placeholder values, the Authentication emulator on `127.0.0.1:9099` and the Firestore emulator on `127.0.0.1:8080`, connected before first use. The Firebase SDK shows its "Running in emulator mode" banner. |
| Registration page (`Register.jsx`, `frontend/src/utils/registrationApi.js`) | Browser sign-up, then `users/{uid}` written from the browser | The same form and both student types; one POST to the backend; the backend's code is turned into a message that never repeats the input; on success, the login page |
| Login page (`Login.jsx`, `frontend/src/utils/accountAccess.js`) | Sign-in and claim check | After the claim check, for students only: one read of the student's own `users/{uid}`. If Firestore refuses it (`permission-denied`), the student is signed out and sees "Your account can't access student data at the moment. Please contact the Route2UniKL administrator." Any other failure does not block the login (the rules, not this check, enforce access). Login never writes. |

**Local flow:** registration form → `POST /api/account/register` (no token) → the backend creates the
Auth account, the `users/{uid}` profile and the `active` access record (section I) → 201 → login page →
sign-in with the Authentication emulator → claim check → own-profile check → student dashboard. Firestore
reads and writes go to the emulator with the student's own token, where the experimental rules (if
loaded) check the access record; backend calls go to the emulator-mode backend, which verifies the token
against the Authentication emulator.

| # | Protection | Implementation | Evidence |
|---|---|---|---|
| J1 | The browser uses the emulators only in the dev server with the exact flag | (Superseded by M3D-0B.1, section O: `shouldUseEmulators` was removed; emulator mode now needs `VITE_ROUTE2UNIKL_ENV=emulator` and `DEV === true`.) As recorded: `shouldUseEmulators`: `DEV === true` and the flag is the string `true`. A production build has `DEV` false, so the flag is ignored. | Frontend unit (`firebaseEmulator.test.js`: production builds, unset and near-miss flag values, missing environment) |
| J2 | No production configuration in emulator mode | The emulator configuration is built from constants (demo project, placeholder key and app ID); production values passed in are ignored. Hosts are loopback and match `firebase.json`. | Frontend unit |
| J3 | Environment variables are read individually | `firebase.js` passes each variable by name, so a build inlines only those. | Bundle scan of the production build (24 Nov 2026; counts only, `.env` not read): the only `VITE_` names are the six `VITE_FIREBASE_*` names and `VITE_USE_FIREBASE_EMULATORS`, each twice (object key and property read); no inlined environment object (no quoted `VITE_` keys, no `BASE_URL`). The emulator code path and the demo constants are present in the bundle but unreachable (`DEV` is false). `dist/` was deleted afterwards. M3D-0B.1 adds `VITE_ROUTE2UNIKL_ENV`, `VITE_ROUTE2UNIKL_STAGING_PROJECT_ID` and six `VITE_STAGING_FIREBASE_*` names, read the same way (section O). |
| J4 | Backend registration from the browser in emulator mode only, without echoing input | `registerThroughBackend` first checks the password (6–128 characters counted in code points like the backend, and since JL9 no control characters; never trimmed) and sends no request if it fails; otherwise it sends exactly `name`, `email`, `password` and `role` as JSON, without cookies, and never rejects; 201 is the only success; 409 `EMAIL_IN_USE`, 422 (field names only), 503 `REGISTRATION_INCOMPLETE` or `REGISTRATION_UNAVAILABLE`, 404, 413, network failure and anything else have fixed messages. | Frontend unit (`registrationApi.test.js`: no message contains the name, email or password; a `__proto__` field name is not looked up; password boundaries, see "Defect found in browser verification") |
| J5 | Login never creates or changes an access record | The browser check only reads `users/{uid}`; the backend's `get_current_user` does not use the service. | Emulator integration (`test_local_account_flow.py` test 7: sign-in and a backend call leave a `disabled` record, including its update time, unchanged; test 6: no record is created for an account without one); Code inspection |
| J6 | Blocked accounts are refused, including with previously issued tokens | Disabled (record first, then Auth): Firestore 403 and backend 403 with the earlier token; sign-in `USER_DISABLED`. Deleted (record `deleting`, data removed, Auth deleted, record `deleted`): read 403, re-creating the profile 403, backend 401; sign-in `EMAIL_NOT_FOUND`. Missing record: profile create and read 403. Incomplete registration: account disabled, no record. | Emulator integration (tests 3–7, with the experimental rules loaded) |
| J7 | Students cannot read other students' documents or the access records | Own profile 200; another student's profile 403; own `account_access` record 403. | Emulator integration (test 1) |
| J8 | Production-mode backend has no registration route | `main.py` checks `registration_enabled()` at import. | Backend unit (unset, `production`, unknown and emulator modes); Emulator integration (test 8: production-mode application → 404, no account created); scratch run (24 Nov 2026): the documented emulator-mode start lists the route |
| J9 | Only the emulators are used | Section G harness. | Emulator integration (test 9) |
| J10 | Access-failure messages reveal nothing sensitive | Registration and access messages are fixed text; the access message names no state, record or code. | Frontend unit; scratch run: the emulator-mode server log contained neither the test password nor the email |

The nine integration areas required for this milestone map to `test_local_account_flow.py` as follows:
complete registration and successful login (test 1); duplicate email (2); incomplete registration (3);
disabled login (4); missing record (6); blocked Firestore access (4, 5, 7); production-mode registration
refusal (8); no accidental production connection (9, plus the frontend unit tests and bundle scan). The
module loads the experimental rules into the running Firestore emulator and restores `firestore.rules`
afterwards.

**Running the local flow** (PowerShell; local emulators only; the commands below were checked in scratch
runs on 24 Nov 2026, except the browser steps). Use four terminals:

1. Emulators: **superseded (3 Dec 2026)** — never start them from the repository root (the Firestore emulator writes
   `firestore-debug.log` into its working directory). Use the startup procedure in section 8 AN (working directory
   `route2unikl-emulator-run`, explicit `--config`, `--import` / `--export-on-exit`). Historical command:
   `firebase emulators:start --only auth,firestore --project demo-route2unikl`
   (`firebase.json` disables the Emulator UI). Restarting the emulators clears all data and reloads `firestore.rules`.
2. Optional, to test the guard: load the experimental rules into the running Firestore emulator, from the repository root:

   ```
   $rules = [System.IO.File]::ReadAllText("$PWD\firestore-tests\account-access.experimental.rules")
   $body = @{ rules = @{ files = @(@{ name = 'firestore.rules'; content = $rules }) } } | ConvertTo-Json -Depth 5
   Invoke-RestMethod -Method Put -Uri 'http://127.0.0.1:8080/emulator/v1/projects/demo-route2unikl:securityRules' -ContentType 'application/json; charset=utf-8' -Body ([System.Text.Encoding]::UTF8.GetBytes($body))
   ```

   This affects only the running emulator. Restarting it, or saving `firestore.rules`, restores the production rules.
3. Backend, from `backend/` (never `--host 0.0.0.0`, see GL2 and GL8):

   ```
   $env:ROUTE2UNIKL_FIREBASE_MODE = 'emulator'
   $env:ROUTE2UNIKL_EMULATOR_PROJECT_ID = 'demo-route2unikl'
   $env:FIREBASE_AUTH_EMULATOR_HOST = '127.0.0.1:9099'
   $env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8080'
   .venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```

   If start-up prints a Firebase configuration error, check that `GOOGLE_APPLICATION_CREDENTIALS` is not set
   and that `GOOGLE_CLOUD_PROJECT` and `GCLOUD_PROJECT` are unset or `demo-route2unikl` (section G).
4. Frontend, from `frontend/` (since M3D-0B.1, section O; the earlier command without `VITE_ROUTE2UNIKL_ENV` now shows
   the configuration error page), in a new PowerShell window:

   ```powershell
   $env:VITE_ROUTE2UNIKL_ENV = 'emulator'
   $env:VITE_USE_FIREBASE_EMULATORS = 'true'
   node .\node_modules\vite\bin\vite.js --host=127.0.0.1 --port=5173 --strictPort
   ```

   Then open `http://127.0.0.1:5173`. `frontend/.env` does not need to change.

Helper commands for the browser plan (PowerShell, emulator only; `Bearer owner` is the emulators' administrative
access and works only on the emulators):

| Purpose | Command |
|---|---|
| Find an account's uid by email | `(Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/projects/demo-route2unikl/accounts:lookup' -Headers @{Authorization='Bearer owner'} -ContentType 'application/json' -Body '{"email":["<email>"]}').users[0]` (`disabled` is omitted while the account is enabled) |
| Read an access record | `(Invoke-RestMethod -Uri 'http://127.0.0.1:8080/v1/projects/demo-route2unikl/databases/(default)/documents/account_access/<uid>' -Headers @{Authorization='Bearer owner'}).fields` |
| Block a record (state and version only) | `Invoke-RestMethod -Method Patch -Uri 'http://127.0.0.1:8080/v1/projects/demo-route2unikl/databases/(default)/documents/account_access/<uid>?updateMask.fieldPaths=state&updateMask.fieldPaths=version' -Headers @{Authorization='Bearer owner'} -ContentType 'application/json' -Body '{"fields":{"state":{"stringValue":"disabled"},"version":{"integerValue":"2"}}}'` |
| Disable the Auth account | `Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/projects/demo-route2unikl/accounts:update' -Headers @{Authorization='Bearer owner'} -ContentType 'application/json' -Body '{"localId":"<uid>","disableUser":true}'` |
| Create an account without a record (the old browser way) | `Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:signUp?key=demo-api-key' -ContentType 'application/json' -Body '{"email":"no-record@example.test","password":"<test password>","returnSecureToken":true}'` |

**Manual browser verification plan (performed by the owner on 26 Nov 2026; results below).** Use only example addresses (for example
`student1@example.test`) and test passwords. Do not open the AI assessment page: the backend calls live AI
providers in emulator mode too. The emulator has no programme data, so programme lists are empty.

| # | Step | Expected result |
|---|---|---|
| M1 | Open the app in emulator mode (steps 1–4, with the experimental rules) | The Firebase emulator banner is shown at the bottom of the page. |
| M2 | Register an SPM leaver | "Registration Successful! Please login." and the login page. The lookup shows the account; the record is `state: active`, `version: 1`. |
| M3 | Register a Form 4/5 student | As M2; after login, the profile page shows the student type "Upper Secondary Student". |
| M4 | Register again with the M2 email | "An account with this email already exists. Please log in, or reset your password." No second account. |
| M5 | Mismatched passwords; then a 5-character password, **typed** into both fields (not pasted: a pasted TAB or space counts as a character, see "Defect found in browser verification") | "Passwords do not match…" (no request sent); then "Please check your password (6 to 128 characters)." (no request sent; no account created). Since the JL9 change, a password containing a TAB or line break, even pasted, shows "Password cannot contain hidden control characters." (no request sent). |
| M6 | Log in with the M2 account | Student dashboard; the profile page shows the registered name and email. |
| M7 | While still signed in as M2: block the record, then disable the Auth account; then, without reloading, open the profile page through the app's navigation | The profile data does not load (Firestore refuses the earlier session; the page's own error handling applies, JL3). A full page reload may sign the user out instead, because the Firebase SDK re-checks the account. Logging in again shows "This account has been disabled…". The backend refusal of the earlier token is covered by integration test 4. |
| M8 | Block only the record of the M3 account (Auth still enabled); log in | "Your account can't access student data at the moment…", and the user is signed out. The record is unchanged afterwards (`disabled`, `version: 2`). |
| M9 | Create an account without a record (helper command); log in with it | The same access message, signed out; still no record afterwards. |
| M10 | Stop the backend; register | "We couldn't reach the Route2UniKL server…"; no account created. |
| M11 | Stop the dev server, start it without the flag (new terminal), open the app | No emulator banner: the app uses the production configuration. **Do not register or sign in** in this mode (that would use production Firebase). |

**Defect found in browser verification (M5, 26 Nov 2026).**

- *Observed (owner-reported):* registering `student3@example.test` with the password `Test1` succeeded:
  the success message, the login page, and `POST /api/account/register` → 201 in the FastAPI log. Expected:
  "Please check your password (6 to 128 characters)."
- *Root cause:* the request did not carry a 5-character password. A read-only lookup of that account in the
  local Authentication emulator (which keeps test passwords readable; only the length and character class
  were printed) found 6 characters: a leading TAB (U+0009) followed by `Test1`. A TAB cannot be typed into
  the field, so it most likely came with a pasted value, in both password fields. The masked fields do not
  show it. The backend counted it, as specified ("never trimmed"), so 6 characters passed the 6–128 rule,
  and Firebase Authentication accepted it too. The backend length check was not faulty. It already ran
  before any Firebase Authentication or Firestore operation, and the existing tests already refused 5 and
  129 characters. The frontend, however, had no length check of its own.
- *Fix:* the frontend now refuses passwords outside 6–128 characters before sending anything, with the
  documented message (`isPasswordLengthValid` in `frontend/src/utils/registrationApi.js`). It counts
  characters as code points, as the backend does, so the two agree on characters such as emoji. Passwords
  are never trimmed or changed. The backend rule is unchanged. New regression tests cover exactly 5, 6, 128
  and 129 characters: on the backend (service and route) and in the frontend.
- *Not changed (owner decision, JL9):* a password that contains control characters such as TAB, or leading
  or trailing spaces, is still accepted if its length is 6–128. Repeating M5 by pasting the same value would
  therefore still succeed. Type the password instead. *Update (26 Nov 2026): control characters are now
  refused; see "Password policy change (JL9)" below. Spaces remain allowed.*

| Evidence | Result |
|---|---|
| Backend unit: `PasswordLengthBoundaryTests` (service) and `test_password_length_boundaries` (route) in `test_registration.py`, 4 new tests | 5 and 129 characters (also 129 emoji) → `INVALID_REGISTRATION` naming only `password`; route 422 `{"code":"INVALID_REGISTRATION","fields":["password"]}`; Firebase Authentication never called; no Auth account, profile or access record. 6 and 128 characters (also an inner space and 128 emoji) → registered, with the password passed to Firebase exactly as received. A leading TAB plus 5 characters is accepted unchanged (current rule); 3 spaces plus 2 characters is refused. The password never appears in responses, errors or logs. |
| Frontend unit: 6 new tests in `registrationApi.test.js` | 5, 0 and 129 characters (also 129 emoji) → the documented message and **no request**; 6 and 128 characters (also an inner space and 128 emoji, which is 256 UTF-16 units) → sent unchanged; non-string values refused; the message never contains the password. |
| Mutation check (scratch, in memory; source not edited) | Limits shifted to minimum 5, minimum 7, maximum 127 and maximum 129: 4, 4, 3 and 4 of the 4 new backend tests failed; unchanged limits: 0 failed. |
| Full runs (26 Nov 2026) | Backend unit 146 tests, `OK`; frontend unit 115/115; lint of the changed frontend files passed. Emulator integration and Firestore rules suites were not re-run: the backend source is unchanged, and the integration harness wipes the emulators, which were in use for browser verification. |
| Browser | M5 repeated by the owner after the fix: a typed 5-character password (`Test1`) was refused — PASS (owner-reported). |

**Defect history (this milestone)**

| # | Found by | Defect | Root cause | Fix | Status |
|---|---|---|---|---|---|
| D1 | Frontend unit test (during implementation, 24 Nov 2026) | A field name such as `__proto__` in a 422 response would have been looked up on the object prototype, producing a garbled message | Plain object property lookup | Own-property check (`Object.hasOwn`) in `registrationApi.js` | Fixed before review |
| D2 | Owner browser walkthrough, step M5 (26 Nov 2026) | A password entered as `Test1` was accepted (201) | The submitted value was a leading TAB plus `Test1` (6 characters); the frontend had no length check of its own | Frontend length check before any request; boundary regression tests (above) | Fixed; M5 re-tested PASS |

**Owner browser verification results** (owner-reported, 26 Nov 2026; local emulators, `demo-route2unikl`,
experimental rules loaded; no production login or registration was performed)

| # | Result | Notes and limitations |
|---|---|---|
| M1 | PASS | Emulator banner shown. |
| M2 | PASS | SPM leaver registered. |
| M3 | PASS | Form 4/5 student registered. |
| M4 | PASS | Duplicate email refused. |
| M5 | PASS (after fix) | Mismatched passwords refused. The first minimum-length attempt exposed defect D2; after the fix, a typed `Test1` was refused. |
| M6 | PASS | Student login; name, email and student type correct. |
| M7 | PASS for the login refusal | After the record and the Auth account were disabled, the browser showed signed-out navigation, and logging in again gave the disabled-account message. **The Firestore refusal of the earlier token was not directly observed in the browser**; it is covered only by emulator integration tests 4 and 5 and the experimental rules suite. |
| M8 | PASS | Auth enabled, record disabled: the access-denied message. |
| M9 | PASS | Auth account without a record: the access-denied message. |
| M10 | PASS for the error message | With FastAPI stopped, registration showed the connection error. **That no account was created was not independently checked.** In emulator mode the registration page sends only the backend request, never a Firebase sign-up (code inspection of `Register.jsx`), so with the backend stopped nothing can create one; the network-failure message is covered by a frontend unit test. |
| M11 | PASS | Restarted without the flag: no emulator banner. No production login or registration was performed (by design), so the production registration and login flows were not exercised in this milestone. |

**Final pre-commit audit (26 Nov 2026).** The owner's emulators were stopped first (only processes confirmed as
`demo-route2unikl` emulators), then every suite was re-run: backend unit 146, `OK`; emulator integration 45,
`OK`; frontend unit 115/115; Firestore rules 44/44 (production) and 100/100 (experimental); production build
passed, and the bundle scan was unchanged (`DEV` inlined as false, emulator flag unset; `dist/` deleted); lint of
the changed frontend files passed (the pre-existing `Register.jsx` error is unchanged and also present at
`29fcdd3`). The diff against `29fcdd3` contains only this milestone's files. `.gitignore` and the three ChromaDB
files had the same hash, size and modification time before and after the runs. The changes contain no
credential patterns, and only `@example.test` addresses.

**Password policy change (JL9, 26 Nov 2026; owner request, before the milestone commit).** Passwords that
contain a Unicode control character are now refused at registration.

- *Exact rule (both registration paths and the backend):* a password is valid only if it has 6 to 128
  Unicode code points **and** no character of Unicode category `Cc`, which is exactly U+0000–U+001F and
  U+007F–U+009F (TAB, line feed, carriage return, DEL, NUL, ESC, the C1 controls such as NEL). The password
  is checked as entered and is never trimmed, normalised, stripped or otherwise changed. Ordinary spaces
  (internal, leading or trailing), no-break spaces and all other printable characters remain allowed.
- *Messages:* a control character → "Password cannot contain hidden control characters." (checked first,
  so it is shown even if the length is also wrong); a wrong length → "Please check your password (6 to 128
  characters)." (unchanged). Neither repeats the password or its characters.
- *Backend:* `validate_registration` in `backend/services/registration_service.py` refuses it with
  `INVALID_REGISTRATION` naming only `password` (route: 422 `{"code":"INVALID_REGISTRATION","fields":["password"]}`),
  before Firebase is initialised or called. The response shape is unchanged; nothing is logged.
- *Frontend:* `passwordValidationMessage` in `frontend/src/utils/registrationApi.js` (`/\p{Cc}/u` and the
  code-point length). `Register.jsx` calls it after the password-confirmation check and **before both
  paths**: the emulator-mode backend request and the production browser sign-up
  (`createUserWithEmailAndPassword`). `registerThroughBackend` also checks it before sending. Routing and the
  Firebase configuration are unchanged.
- *Production effect (browser registration path only):* new registrations are now refused before any
  Firebase call when the password has a control character, is shorter than 6 characters (previously refused
  by Firebase with its own error text) or is longer than 128 characters (previously accepted by Firebase).
  Login, the password-reset email, and existing accounts and their stored passwords are unchanged (the app
  has no password-change page). The unrouted duplicate `frontend/src/pages/Register.jsx` (section 5) was not
  changed.
- *Not covered (outside the requested `Cc` rule):* other invisible characters, such as zero-width spaces
  (category `Cf`), remain allowed. If the backend alone refuses a control character (only possible when the
  frontend check is bypassed), the browser shows the generic length message, because the 422 response names
  the field, not the reason.

| Evidence | Result |
|---|---|
| Backend unit: `PasswordControlCharacterTests` (4 tests) and `test_passwords_with_control_characters_are_refused` (route) in `test_registration.py`; `test_spaces_count_and_are_never_trimmed` replaces the earlier TAB-accepted test | `Test1` refused (length); `Test123` accepted and passed to Firebase unchanged; TAB + `Test1`, trailing TAB, LF, CR, CRLF, DEL, NUL, ESC, NEL and U+009F refused with only `password` named, Firebase never initialised or called, no Auth account, profile or access record, the password in no error, response or log; Python's category `Cc` is exactly the 65 documented code points, and each of them is refused; space, `~`, U+00A0 and U+00A1 accepted; leading, trailing and internal spaces passed on unchanged; 128 characters accepted and 129 refused (existing boundary tests). |
| Frontend unit: 5 new tests in `registrationApi.test.js`; the earlier TAB-accepted test replaced | The same cases; all 65 `Cc` code points refused with the control message and **no request**; the control message takes precedence over the length message; spaces sent exactly as typed; 128/129 characters. |
| Mutation check (scratch; backend patched in memory, frontend on a scratch copy; repository files not edited) | Backend: rule disabled, C0 only, ASCII controls only (no C1) and an over-broad rule refusing all non-ASCII were each detected; unchanged: 0 failures. Frontend: rule disabled, C0 only, and length checked before control characters were each detected; unchanged: 0 failures. |
| Full runs (26 Nov 2026, emulators stopped first) | Backend unit 151, `OK`; emulator integration 45, `OK`; frontend unit 120/120; Firestore rules 44/44 (production) and 100/100 (experimental); production build passed (the `\p{Cc}` expression and the new message are in the bundle; bundle scan unchanged); lint of the changed frontend files passed (pre-existing `Register.jsx` error unchanged). `.gitignore` and the three ChromaDB files unchanged (hash, size and modification time). |
| Browser | A focused retest by the owner is pending. A production-mode browser test is not recommended: if the check failed, it would create a real account. |

**Student self-delete: findings (code inspection and the P0 suites) and required fixes.** `Profile.jsx`
deletes `users/{uid}` from the browser and then calls `deleteUser`. With the guard deployed this would
leave: `results/{uid}` and `ai_assessments/{uid}` (S4); the access record `active` for a deleted account
(as HL5) until reconciliation; and, until the ID token expires (up to one hour), a session that can still
read and write those documents and re-create `users/{uid}`. `deleteUser` also fails for sessions that
are not recent ("requires recent login"), after the profile is already gone, leaving an enabled account
without a profile. Required before the guard is deployed (M3B; not implemented):

1. A backend deletion endpoint for the signed-in student, identity from the verified token only, that
   requires a recent sign-in (`auth_time` within a short window).
2. A resumable order: record `deleting` (transaction, version check) → revoke refresh tokens → delete
   `results`, `ai_assessments` and `users` → delete the Auth account → record `deleted`. A failure leaves
   the record `deleting`, which already denies Firestore access, and a retry continues.
3. Remove the browser deletion from `Profile.jsx`; call the endpoint, then sign out.
4. A rules change, under the change procedure in [FIRESTORE_BASELINE.md](FIRESTORE_BASELINE.md), removing
   the owner's delete on `users` (also resolves S5/W1).
5. Unit and emulator integration tests for each partial failure, the resume path and the earlier token.

**Minimum reconciliation (not implemented; design in section H).** Downgrade only, in a Firestore
transaction: re-read the Auth account and the record; only if Auth is disabled or missing and the record is
still `active` with the version that was read, set `state: 'disabled'` and increment `version`, keeping
`sessionsValidAfter`. Never upgrade, never touch `deleting` or `deleted`, never write a record that changed
meanwhile, and log only the uid and codes. It is needed in two places: immediately after provisioning
reports an Auth change (HL2, IL5), and as a scheduled sweep for changes made outside the coordinated actions
(HL5, console changes, and browser self-delete while it exists). Records are never changed silently: every
correction is logged and reported.

**Preconditions for Admin Disable, Enable and Delete (M3B-2).** Before these actions are implemented
(emulator first), agree the design; before they are used in production, also complete the production items
below.

- Endpoints under `require_admin` only; no action on the caller's own account or on Admin accounts; the
  target uid validated; identity and Admin status from the verified token.
- Coordinated order, record before Auth: Disable = record `disabled` (transaction, version check) → Auth
  disabled → revoke refresh tokens. Enable = confirm both are disabled → revoke refresh tokens → set
  `sessionsValidAfter` with a server timestamp → wait about 3 seconds (FL3) → record `active` → Auth enabled
  (the emulator does not end old tokens on re-enable; section G). Delete = the resumable deletion order above.
- An operation lock and audit model in separate backend-only collections (the record allows no extra
  fields), so that concurrent actions cannot interleave, and an audit trail without personal data in logs.
- The minimum reconciliation above, so a partly completed action or a console change cannot leave an
  `active` record.
- Defined handling and recovery for every partial failure, never reported as success.
- Emulator integration tests for each order, each partial failure and earlier tokens (Firestore and
  backend), plus unit tests.

**Pending production requirements** (none is implemented; each needs separate approval):

| Requirement | Reference |
|---|---|
| Backfill of access records for existing accounts (dry run first) | FL5, section H |
| Guard deployment through the rules change procedure, after a production `auth_time` canary | FL1, FL2 |
| Backend registration in production: rate limiting and bot protection, HTTPS and CORS, the 409 enumeration decision, the password policy, a recovery procedure and monitoring for incomplete registrations, and mounting the route in production mode | Section I, IL2–IL4 |
| The production registration page switched to the backend (otherwise, with the guard, browser registration cannot create the profile: test 6) | JL2 |
| Reconciliation (minimum, above) | HL2, HL5, IL5 |
| Student self-delete moved to the backend | Above; S4, FL6 |
| Enabling the login access check in production, once the guard is deployed | JL3 |
| Backend deployment, `/docs` exposure and App Check | Section 4, S7, S8 |

**Limitations**

| # | Limitation | Type | Status |
|---|---|---|---|
| JL1 | The backend does not consult the access record: an enabled account with a missing or blocked record still gets 200 from `/api/auth/me` (tests 6 and 7). Backend routes follow the Auth state (`check_revoked=True`), which the coordinated order changes right after the record. | Boundary (by design, FL8) | Partly addressed in M3B-3 (section L, DP9): in emulator mode, the student-data endpoints refuse `deleting` and `deleted` records; other states, `/api/auth/me` and production mode unchanged (DL3). **M3C (section M): closed for the student-data endpoints in emulator mode** (the guard's full decision); `/api/auth/me` and production mode unchanged |
| JL2 | With the guard, the production browser registration can no longer create `users/{uid}` (test 6), so the guard cannot be deployed before registration goes through the backend in production. | Dependency | Open |
| JL3 | The login access check runs in emulator mode only, and it is a usability check: Firestore rules enforce access. Other student pages do not show the access message when a session is blocked later; they use their own error handling (not reviewed). | Usability problem | Open |
| JL4 | Browser behaviour rests on the owner's walkthrough (11/11 passed) and code inspection: no rendered-component tests exist (E4). Not observed in the browser: the Firestore refusal of an earlier token (M7) and account non-creation with the backend stopped (M10). The production registration and login flows were not exercised (M11, by design). | Test-coverage gap | Partly closed (owner walkthrough, 26 Nov 2026); the rest open |
| JL5 | The production bundle contains the emulator code path and demo constants, unreachable because `DEV` is false. | Code size (no exposure) | Accepted |
| JL6 | Running the flow locally needs four terminals and manual commands; the emulator UI is disabled in `firebase.json`. | Developer experience | Accepted; no `firebase.json` change |
| JL7 | Emulator results are not production evidence (section G). | Test-coverage gap | Open |
| JL8 | One full integration run stopped in module set-up when the emulator reset request timed out (10 seconds); the re-run and a later run passed. The cause was not investigated. | Test flakiness | Open; watch for recurrence |
| JL9 | Passwords may contain control characters (such as TAB) and leading or trailing spaces; each counts towards the 6–128 characters and is never trimmed. Characters that cannot be typed or seen in the masked field can make a password differ from what the student believes they chose (the M5 defect). Refusing control characters (refusing, never trimming) would be a change to the password policy. | Usability problem and policy decision | **Resolved (26 Nov 2026)** for control characters: Unicode category `Cc` is refused on both registration paths and the backend, without trimming ("Password cannot contain hidden control characters."; see "Password policy change (JL9)"). Spaces remain allowed by design; other invisible characters (such as zero-width spaces, category `Cf`) are not covered. The wider production password policy (section I) is still an owner decision. |

### K. M3B-2 — Admin Disable & Enable Accounts (Emulator Only)

> **Status: implemented and tested against the local Firebase emulators only; committed in `e5e41a6`, not deployed.
> Owner browser walkthrough on 26 Nov 2026: 13/13 conversational checkpoints passed (owner-reported). They do not
> map one-to-one to the planned tests B1–B13: 3 verified, 7 partially verified, 1 not verified, 2 automated tests
> only (see "Actual Browser Walkthrough Results" and "Coverage of the planned tests"). Post-implementation security audit (26 Nov 2026):
> PASS WITH LIMITATIONS — acceptable as a local-emulator development milestone; NOT production-ready (Medium
> findings M1–M3 open; see "Post-implementation security audit").** The new routes exist only when the backend starts in
> Firebase emulator mode; a production-mode backend has no account-changing endpoint, and the read-only M3A
> routes are unchanged. No production account, claim, Firestore document or rules deployment was involved.
> Delete was not part of M3B-2; it is M3B-3 (section L), which changes the states below for `deleting` and
> `deleted` records and adds Delete to the allowed actions of active and disabled accounts.

**Purpose.** Let an administrator disable and enable student accounts from Manage Users, with the
account-access record (section F) and Firebase Authentication kept consistent, earlier sessions blocked,
and every operation either verified as complete or recorded as incomplete and resumable.

**Endpoints** (`backend/routes/admin_account_actions.py`, mounted under `/api/admin/users`):

| Method and path | Purpose | Notes |
|---|---|---|
| `GET /{uid}/access` | Access state for the UI: Auth status, the record (state, version, `sessionsValidAfter`), consistency issues, any unfinished operation, the account state and the allowed actions | Read-only. No email, name, claims or another administrator's uid (only `started_by_you`). |
| `POST /{uid}/disable` | Disable a student account | 200 only after verification; body `{"outcome":"completed", "operation", "operation_id", "resumed_operation_id", "audit_recorded", "lock_released", "account"}` |
| `POST /{uid}/enable` | Enable a disabled student account | As above; takes about 4–5 seconds (waits below) |

Order of checks on every route: (1) emulator mode, else 404 `{"detail":"Not Found"}` before any token check;
(2) Firebase initialised in emulator mode, else 503; (3) `require_admin` (401/403); (4) uid pattern (422); then the
service. Errors: `{"code", "message"}`, with `operation`, `operation_id`, `failed_step` and `reason` for
`OPERATION_INCOMPLETE`. Codes: 403 `SELF_ACTION_FORBIDDEN`, `ADMIN_TARGET_FORBIDDEN`; 404 `USER_NOT_FOUND`;
409 `ACCESS_RECORD_UNSUPPORTED`, `ALREADY_DISABLED`, `ALREADY_ACTIVE`, `OPERATION_IN_PROGRESS`,
`INCOMPLETE_OPERATION_PENDING`; 503 `ACCOUNT_ACTION_UNAVAILABLE` (nothing changed), `OPERATION_INCOMPLETE`
(stopped part-way, recorded).

**Account states and allowed actions** (computed by the server; the UI only shows them):

| State | Condition | Allowed |
|---|---|---|
| `protected` | The caller's own account, or an account with the `admin: true` claim | none |
| `unsupported` | Record missing, malformed, `deleting` or `deleted` (since M3B-3: missing or malformed only; `deleting`/`deleted` are the deletion states in section L) | none (never created, repaired or reactivated) |
| `in_progress` | A running operation lock with a valid lease | none |
| `incomplete` | An unfinished operation (failed step recorded, or lease expired) | unfinished Disable: Disable (resume); unfinished Enable: Enable (resume) or Disable (cancel) |
| `active` | Auth enabled, record `active` | Disable |
| `disabled` | Auth disabled, record `disabled` | Enable |
| `inconsistent` | Auth and the record disagree, no operation recorded | Disable or Enable |

**Workflow** (`backend/services/account_action_service.py`). Every step is idempotent; a resumed operation
continues from the current state.

| Disable | Enable |
|---|---|
| 1. `restrict_record`: record `active` → `disabled` (Firestore access closes first) | 1–2. Normalise to fully disabled: `restrict_record`, `disable_auth` (only when resuming or inconsistent) |
| 2. `disable_auth`: Auth account disabled | 3. `revoke_sessions`: wait 1.1 s, then revoke refresh tokens |
| 3. `verify`: Auth disabled and record `disabled` | 4. `set_session_threshold`: `sessionsValidAfter` = Firestore server time (record still `disabled`) |
| | 5. `settle`: wait 3 s (FL3: a sign-in within the guard's margin would be refused) |
| | 6. `enable_auth`: Auth account enabled |
| | 7. `activate_record`: record `disabled` → `active`, **last** |
| | 8. `verify`: Auth enabled, record `active` with `sessionsValidAfter` |

**Design decisions and findings**

- *Enable activates the record last* (a change from the order sketched in section J, which put the record
  before Auth). With this order a failure at any step leaves the record not `active`, so Firestore stays closed:
  a failure at `enable_auth` leaves both disabled; a failure at `activate_record` leaves Auth enabled with the
  record `disabled` (the student can sign in but cannot read their data; the backend accepts their new tokens,
  JL1). The earlier order would have left an `active` record whose Auth account is disabled after a failure.
- *Revocation margin (new finding, confirmed on the emulators).* The Admin SDK treats a token as revoked only if
  its issue time (`iat`, set by Firebase Authentication) is earlier than the account's revocation time, both in
  whole seconds (`firebase_admin/_auth_client.py:763`), so a token issued in the same second as the revocation
  remains valid for the backend. Without a margin, a session created just before a resumed Enable passed the
  backend check (integration test 7 failed in 1 of 2 runs with the margin set to 0). Enable therefore waits
  1.1 s after Auth is confirmed disabled before revoking. The Firestore guard was not affected (its own
  one-second margin, F4). This applies to production as well.
  *Correction (post-implementation audit, 26 Nov 2026):* the revocation time is **not** necessarily Firebase's
  time. `revoke_refresh_tokens` writes `valid_since = int(time.time())`, taken from the **backend host's clock**
  (`firebase_admin/_auth_client.py:164`), while `iat` comes from Firebase Authentication's clock. The 1.1 s
  margin covers same-second timing only when the two clocks agree, as on the emulators (one host clock). If the
  backend clock is behind Firebase's by more than about 1.1 s, tokens issued shortly before the Disable could
  survive the backend's revocation check; if it is ahead by more than about 4 s, fresh sign-ins after Enable
  would be refused (fails closed). See M2. The guard's threshold (`sessionsValidAfter`) is Firestore server time
  compared with `auth_time` (FL3) and does not use the backend clock.
- *Disable does not revoke tokens:* a disabled account fails the backend's check (`check_revoked=True` also
  checks the disabled state), cannot refresh tokens, and is refused by the guard; Enable always revokes first.
- *Version checks:* each record change expects the version that the operation last saw and writes with a
  precondition on the document's update time (`account_access_service.change_record_state`); a record changed by
  anything else is never overwritten (reason `RECORD_CHANGED`).
- *Locks:* `account_operations/{uid}`, created atomically (create-if-absent) with a 120-second lease. A running lock
  refuses every action; after a failure the lock is kept as `incomplete` with the failed step and a reason code
  (a lock whose lease expired counts as incomplete). The same action resumes it; Disable may take over an
  unfinished Enable; Enable may not take over an unfinished Disable. A lock is taken over only with a
  precondition, so two administrators cannot both take it; another operation's lock is never overwritten, even
  temporarily. After the lock is acquired, the state is read again before anything changes.
- *Audit:* `account_audit/{operationId}` is created before any account change (no audit record → no change), then
  updated with the outcome.
- *Reconciliation (downgrade only):* Disable on an account whose Auth is disabled but whose record is still
  `active` only downgrades the record. `account_access_service.reconcile_access_record()` also handles a missing
  Auth account (record `active` → `disabled`), never upgrades, and never touches `deleting`, `deleted`, missing or
  malformed records; it is used by tests only until the scheduled sweep (deferred to the production migration).
  The coordinated actions never create an `active` record with a disabled Auth account.

**Operation records** (backend-only collections; the access record keeps exactly `state`, `version` and
`sessionsValidAfter`; the experimental and production rules deny browser access to unknown collections):

| Collection | Fields |
|---|---|
| `account_operations/{uid}` (lock) | `operationId`, `operation` (`disable`/`enable`), `actorUid`, `status` (`running`/`incomplete`), `leaseExpiresAt`, `failedStep`, `reason`, `previousOperationId`, `startedAt`, `updatedAt` |
| `account_audit/{operationId}` | `operationId`, `operation`, `actorUid`, `targetUid`, `outcome` (`started`/`completed`/`incomplete`), `failedStep`, `reason`, `resumesOperationId`, `resumesOperation`, `before` and `after` (`{auth, record, version, sessionsValidAfterSet}`), `startedAt`, `finishedAt` |

No email address, name, password, token, custom claim or academic data is stored or logged; logs contain uids,
operation identifiers, steps and codes.

| # | Protection | Evidence |
|---|---|---|
| K1 | Routes absent outside emulator mode; the guard runs before token verification | Backend unit (unset, `production`, unknown mode: 404, token never verified, service never called; `main.py` mounts the routes only in emulator mode); Emulator integration (test 9: production-mode application, 404, nothing changed) |
| K2 | Administrators only; never the caller's own account or an administrator account | Backend unit (no token 401, student and non-boolean claims 403; self refused before Firebase is touched; administrator targets refused, nothing written); Emulator integration (tests 2, 3) |
| K3 | Disable restricts Firestore before Auth; a disabled student cannot sign in; earlier tokens are refused by Firestore and the backend | Backend unit (event order); Emulator integration (test 1) |
| K4 | Enable revokes, sets the threshold, waits and activates the record last; earlier **ID tokens** stay blocked by Firestore and the backend; a fresh sign-in works. *Corrected (post-implementation audit, 26 Nov 2026):* earlier sessions are **not** fully blocked on the backend in the emulator: a **refresh token** issued before the Disable is refused while the account is disabled (`USER_DISABLED`), but after Enable it can still be exchanged for a new ID token, which the backend accepts (`/api/auth/me` 200); Firestore still refuses it (403; threshold). Whether production refuses revoked refresh tokens is unverified (GL1). See M3. | Backend unit (event order including both waits); Emulator integration (tests 1, 7: old ID token → Firestore 403, backend 401; fresh sign-in → 200); audit scratch probe (26 Nov 2026; not a repository test): pre-Disable refresh token after Enable → refresh 200, backend 200, Firestore 403 |
| K5 | A failure at any step never leaves an `active` record, is reported as `OPERATION_INCOMPLETE`, is recorded on the lock and in the audit, and can be resumed | Backend unit (failure injected at each Enable step and at both Disable steps; resume; Disable cancelling an Enable); Emulator integration (tests 6, 7) |
| K6 | Missing, malformed and deletion-state records are refused and left unchanged | Backend unit; Emulator integration (test 4) |
| K7 | Concurrent and repeated actions change the account once | Backend unit (12 threads; a lock appearing between the check and the acquisition is left untouched; a lock taken over concurrently is refused); Emulator integration (test 5: 6 concurrent requests) |
| K8 | Records changed by anything else are never overwritten | Backend unit (change after the check: version mismatch; change just before the write: precondition) |
| K9 | No change without an audit record; a missing audit outcome or lock release is reported, not hidden | Backend unit |
| K10 | Reconciliation only downgrades | Backend unit (all record and Auth combinations); Emulator integration (test 8, including a deleted Auth account) |
| K11 | Responses and logs contain no personal data | Backend unit (allow-listed fields; email sentinel never logged or returned); scratch HTTP check (server log contained no test password or email) |
| K12 | Only the emulators are used | Emulator integration (test 10) |

**Mutation check** (scratch, one process per mutation; repository files not edited): 17 of 17 weakened copies
of the service, the record primitives and the routes were detected by the unit tests, including: Disable
changing Auth before the record; Enable activating the record before Auth; no revocation, no revocation margin,
no settle wait, no threshold; administrators not protected; the self check only after Firebase is touched; no
version check; no precondition on record writes; running locks taken over; leases that never expire; Enable
taking over an unfinished Disable; a lock kept when the audit record cannot be created; unsupported records
allowed; reconciliation that upgrades; and routes available outside emulator mode. Two of these (running locks
and Enable over an unfinished Disable at takeover) were first missed and led to the test "a lock that appears
after the check is never touched".

**Admin UI** (User Details → **Account access** panel; `frontend/src/pages/admin/AdminUserDetail.jsx`,
`frontend/src/components/admin/ConfirmDialog.jsx`, `frontend/src/utils/adminAccountActions.js`):
state badge and explanation (active, disabled, needs attention, incomplete change with the stopped step and
reason, change in progress, protected, not available); buttons only from the server's allowed actions and never
for administrators or the caller (Disable account, Enable account, Resume disable, Resume enable); a modal
confirmation dialog (focus on Cancel, Escape and backdrop cancel, not dismissible while running); loading labels
("Disabling…", "Enabling…"), buttons disabled while an action runs or the state reloads, and a submission guard
against double clicks; success, warning and error messages (an unreachable server is never reported as
"nothing changed"); the page's account details refresh after a change while staying visible. When the server
does not offer account actions (production mode), the panel says so. The browser never calls Firebase to
change accounts. The list page is unchanged apart from its description; its Active/Disabled badge reflects
Firebase Authentication only (incomplete operations are shown on User Details).

**Running locally.** As in section J (steps 1–4, with the experimental rules loaded). Then create a dedicated
emulator administrator (emulator only: the URLs are the local emulator and `Bearer owner` works only there; no
endpoint can create administrators):

```
$admin = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:signUp?key=demo-api-key' -ContentType 'application/json' -Body '{"email":"admin1@example.test","password":"<test password>","returnSecureToken":true}'
$claims = @{ localId = $admin.localId; customAttributes = '{"admin":true}' } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/projects/demo-route2unikl/accounts:update' -Headers @{Authorization='Bearer owner'} -ContentType 'application/json' -Body $claims
```

List audit records:
`(Invoke-RestMethod -Uri 'http://127.0.0.1:8080/v1/projects/demo-route2unikl/databases/(default)/documents/account_audit' -Headers @{Authorization='Bearer owner'}).documents | ForEach-Object { '{0} {1} {2} step={3}' -f $_.fields.startedAt.timestampValue, $_.fields.operation.stringValue, $_.fields.outcome.stringValue, $_.fields.failedStep.stringValue }`

These commands were checked in a scratch run on alternative ports (26 Nov 2026), together with an
emulator-mode backend on a scratch port: admin verification 200; CORS preflight for POST with Authorization
from `http://localhost:5173` allowed; access, Disable and Enable over HTTP (Enable took about 4 s); self-disable
and a student caller 403; the server log contained no test password or email.

**Manual browser verification plan (not run as written: the owner's walkthrough on 26 Nov 2026 used its own 13 conversational checkpoints; the coverage of each planned test is given below).** Use example
addresses and test passwords only. Use a normal window for the administrator and a private window for the student.

| # | Step | Expected |
|---|---|---|
| B1 | Prepare: section J steps 1–4 with the experimental rules; create the administrator (above); register two students in the app (S1 SPM leaver, S2 Form 4/5) | Both registrations succeed |
| B2 | Administrator: log in → Manage Users | The administrator and both students are listed |
| B3 | Open your own account's details | Account access: "Protected", your own account; no buttons |
| B4 | Open S1's details | "Active"; "Disable account" button |
| B5 | Private window: log in as S1; open the profile page | Profile loads |
| B6 | Administrator: Disable account → press Escape; then Disable account → Cancel; then Disable account → confirm | Escape and Cancel close the dialog without change; confirming shows "Disabling…", then "Account disabled"; the badge and the Status row show Disabled; the panel offers "Enable account" |
| B7 | Private window: without reloading, open the profile page through the navigation; then sign out and try to log in as S1 | Profile data does not load; login shows the disabled-account message |
| B8 | Administrator: Enable account → confirm | "Enabling…" for about 4–5 seconds, then "Account enabled"; badge Active |
| B9 | Private window: log in as S1 again | Login succeeds and the profile loads |
| B10 | Administrator: on S2, click Disable account → confirm, and click the confirm button again quickly | One change only (the second click has no effect); list the audit records: one `disable completed` for S2 |
| B11 | Make S2 inconsistent outside the app: enable S2's Auth account directly (section J helper "Disable the Auth account" with `"disableUser":false`); refresh S2's details | "Needs attention" with the explanation; Disable account and Enable account offered; Disable completes it (Disabled) |
| B12 | Stop the backend; click Refresh in the panel; start the backend again and click Refresh | "Can't reach the Route2UniKL server…", then the current state again |
| B13 | Private window: as S1, open `http://localhost:5173/admin/users` | Redirected away from the admin area (existing guard); the actions are server-protected (K2) |

Incomplete operations cannot be produced from the browser without fault injection; they are covered by the
automated tests (K5) and their display by the frontend unit tests.

**Actual Browser Walkthrough Results** (owner-reported, 26 Nov 2026; local emulators, `demo-route2unikl`). The
walkthrough used its own 13 conversational checkpoints, labelled B1–B13 in the conversation. **These labels do
not correspond to the planned tests B1–B13 above**; the coverage of each planned test is given in the next table.
All 13 conversational checkpoints were reported as passed.

| Conversational checkpoint | What was verified (owner-reported) |
|---|---|
| Walkthrough B1 | The JL9 test student's User Details showed "Active" and the "Disable account" button. |
| Walkthrough B2 | The Disable confirmation dialog showed the expected warning. |
| Walkthrough B3 | Disable succeeded: the status became "Disabled" and "Enable account" appeared. |
| Walkthrough B4 | The Enable confirmation dialog showed the expected warning about sessions. |
| Walkthrough B5 | Enable succeeded: the status became "Active" and "Disable account" reappeared. |
| Walkthrough B6 | The re-enabled student signed in and opened the profile. Before this check, the student's password was reset with the local Auth emulator. |
| Walkthrough B7 | The current administrator's own account showed "Protected", with no Disable or Enable action. |
| Walkthrough B8 | A second local-emulator administrator account showed "Protected", with no Disable or Enable action. |
| Walkthrough B9 | With the student already signed in, the administrator disabled the account: the existing student session showed a disabled-account message, and a fresh login attempt was refused. |
| Walkthrough B10 | The Disabled status persisted after refreshing the administrator's browser page. |
| Walkthrough B11 | An unauthenticated Admin API request returned `{"detail":"Not authenticated."}`; its HTTP status was not independently recorded (in code this response is HTTP 401, `backend/core/auth.py`). |
| Walkthrough B12 | An authenticated non-administrator request to the Admin API returned HTTP 403. |
| Walkthrough B13 | An independent lookup in the Auth emulator showed `disabled: True` for the JL9 test student. |

After testing, the owner re-enabled the JL9 test student.

**Coverage of the planned tests** (from the walkthrough evidence above). VERIFIED: the planned expectation was
observed. PARTIALLY VERIFIED: only part of it was observed. NOT VERIFIED: no manual check, and no automated test
covers the planned browser behaviour. AUTOMATED TEST ONLY: not observed in the browser; covered by automated tests.

| Planned test | Status | Evidence and gaps |
|---|---|---|
| B1 Prepare (experimental rules, administrator, two new students S1 and S2) | PARTIALLY VERIFIED | An administrator account and the JL9 test student were used (walkthrough B1, B7). Registering S1 and S2 was not recorded (the JL9 test student is an earlier account, section J), and whether the experimental rules were loaded into the emulator was not recorded. |
| B2 Administrator login → Manage Users lists the administrator and both students | PARTIALLY VERIFIED | Administrator login and access to User Details are implied by walkthrough B1 and B7; the content of the list was not recorded. |
| B3 Own account → "Protected", no buttons | VERIFIED | Walkthrough B7. Walkthrough B8 also showed a second administrator as "Protected" (beyond the plan). |
| B4 S1's details → "Active", "Disable account" | VERIFIED | Walkthrough B1, with the JL9 test student in place of S1. |
| B5 Student signs in; profile loads | PARTIALLY VERIFIED | Walkthrough B9 records that the student was already signed in before the Disable; the profile loading at that point was not recorded. |
| B6 Disable: Escape and Cancel close without change; confirm → "Disabling…", "Account disabled"; badge and Status row Disabled; "Enable account" offered | PARTIALLY VERIFIED | Walkthrough B2 (dialog warning), B3 (status Disabled; "Enable account" appeared), B10 (persisted after refresh). The owner also observed the success message "Account disabled. The account has been disabled." Escape, Cancel and the "Disabling…" loading label were not verified; the Status row was not recorded. |
| B7 Earlier session: profile data does not load (Firestore guard); fresh login shows the disabled-account message | PARTIALLY VERIFIED | Walkthrough B9: the existing session showed a disabled-account message and a fresh login was refused; walkthrough B13: Auth emulator `disabled: True`. The Firestore part is **AUTOMATED TEST ONLY**: the message seen is application-level (the backend's disabled-account refusal in `backend/core/auth.py`, or the Firebase SDK), not evidence that Firestore rules rejected the earlier session (K3; integration test 1; rules suite F). |
| B8 Enable: "Enabling…" for about 4–5 s, "Account enabled", badge Active | PARTIALLY VERIFIED | Walkthrough B4 (dialog warning about sessions) and B5 (status Active; "Disable account" reappeared). The owner also observed the success message "Account enabled. The account has been enabled. The student must sign in again." The "Enabling…" loading label and the operation duration were not verified. |
| B9 Student logs in again; profile loads | VERIFIED | Walkthrough B6. The password had first been reset with the local Auth emulator, so this shows only that a fresh sign-in works after Enable; it says nothing about earlier sessions (a password change can itself end earlier sessions in Firebase Authentication; not checked on the emulator). |
| B10 Double click on confirm → one change; the audit records list one `disable completed` | NOT VERIFIED | Not performed. The backend's single change under concurrent requests (K7) and the audit records (K9; integration tests 1 and 5–7) are covered by automated tests, but the browser's double-submission guard has no automated test (KL6), and the audit records were not inspected manually. |
| B11 Inconsistent account → "Needs attention"; Disable completes it | AUTOMATED TEST ONLY | Not performed in the browser. Backend unit tests (states and allowed actions; actions from inconsistent states), integration test 8 (Auth disabled outside the application → Disable downgrades the record), frontend unit tests (texts). |
| B12 Backend stopped → "Can't reach the Route2UniKL server…"; current state after restart | AUTOMATED TEST ONLY | Not performed in the browser. Frontend unit tests cover the message mapping only (no rendered-component test). |
| B13 Student opens the admin area → redirected; actions server-protected | PARTIALLY VERIFIED | Server-side protection: walkthrough B12 (non-administrator → HTTP 403) and B11 (unauthenticated → "Not authenticated."). The browser redirect away from `/admin/users` was not recorded. |

Of the 13 planned tests: 3 VERIFIED, 7 PARTIALLY VERIFIED, 1 NOT VERIFIED, 2 AUTOMATED TEST ONLY. **"13/13" refers
to the conversational checkpoints only, not to the planned tests.**

**Not manually verified:**

- Firestore rules rejection: **not independently observed** during the manual browser walkthrough. Whether the
  experimental rules were loaded was not recorded, and the disabled-account message seen is application-level.
  Firestore enforcement rests on the automated tests only.
- The content of the audit records.
- Old refresh-token behaviour after Enable (M3), and old ID tokens after Enable.
- The access record's state independently of the application. The panel's "Disabled" means the backend read
  both Auth and the record as disabled; walkthrough B13 checked the Auth state only.
- Incomplete-operation handling (not producible from the browser without fault injection).
- Production behaviour.

**Post-implementation security audit (26 Nov 2026; read-only; no file changed).** Verdict: **PASS WITH
LIMITATIONS.** The audit reviewed every M3B-2 change and the Git diff against `7936909`, the experimental and
production rules, and the installed Firebase Admin SDK, and re-ran the automated checks: backend unit 193 `OK`;
frontend unit 142/142; lint passed; emulator integration 55/55 and Firestore rules 44/44 and 100/100 (scratch
ports, so the owner's emulator data was untouched); mutation check 17/17; production build passed; plus a scratch
probe of refresh tokens after Enable (M3). Not run: the repository commands on the default ports (occupied by the
owner's emulators), browser automation, and anything against production. Confirmed during the audit: production
gating (`backend/main.py:41`; `backend/routes/admin_account_actions.py:80–89`, 404 before any token check, then
`require_admin`); self and administrator protection (`backend/services/account_action_service.py:546`, `:230`,
`:275–290`); the Disable and Enable step order (`:491–503`); version and precondition checks; atomic locks; an
audit record before any change (`:563–568`); the guard on every allow of the three student collections
(`firestore-tests/account-access.experimental.rules:169–241`); and catch-all denial of `account_operations` and
`account_audit` in both rules files (experimental `:268–269`; `firestore.rules:189–190`). No Critical or High
finding.

| # | Severity | Finding | Status |
|---|---|---|---|
| M1 | Medium | **Lock lease not longer than the worst-case operation; Firebase Authentication writes are not fenced.** `LEASE_SECONDS = 120` (`account_action_service.py:69`) and an expired lease counts as incomplete (`:216`), but one Admin SDK call can take up to 120 s per attempt with up to 4 retries on HTTP 500/503 (`firebase_admin/_http_client.py:42–50`). Another administrator can therefore take over while the first operation still runs. Record writes stay version-checked, but Auth writes (`:438–445`, `:459–469`) are not, so a late Auth change could leave Auth enabled with the record `disabled` (Firestore closed; the backend accepts the student's tokens, JL1). | Open for Disable and Enable; not tested. Must be resolved before production. For deletion locks, M3B-3 adds lease renewal with an ownership check before every step and a takeover grace period (section L; a timing assumption, not a fence, DL2). |
| M2 | Medium | **Revocation time from the backend host clock.** `valid_since = int(time.time())` (`firebase_admin/_auth_client.py:164`) is compared with Firebase-issued `iat` (`:763`); the 1.1 s margin assumes the two clocks agree (see the corrected design note above). The emulators share one host clock, so the tests cannot show the problem. | Open; production concern (clock synchronisation and a production check needed). |
| M3 | Medium | **An old refresh token restores backend access after Enable in the emulator.** Audit probe: a refresh token from before the Disable was refused while disabled (`USER_DISABLED`), but after Enable it was exchanged for a new ID token (200), which the backend accepted (`/api/auth/me` 200) and Firestore refused (403). Old ID tokens: backend 401, Firestore 403. K4 has been corrected. Production refusal of revoked refresh tokens is unverified (GL1; emulator behaviour in section G). | Open; production verification required. |
| L1 | Low | **Frontend HTTP 403 mapping.** `SELF_ACTION_FORBIDDEN` and `ADMIN_TARGET_FORBIDDEN` are HTTP 403, and `authFetch` turns every 401/403 into `ApiAuthError` without the code (`frontend/src/utils/apiClient.js:87–93`), so the panel shows "Admin access not confirmed" (`frontend/src/utils/adminAccountActions.js:174–176`); the specific messages (`:164–165`) are unreachable. The unit test feeds these codes with HTTP 409 (`adminAccountActions.test.js:207–214`), a false assumption. Reachable only through a race or a direct request (the buttons are hidden). No access is granted. | **Resolved in M3B-3** (section L, DP14): the code is kept on 401/403; regression tests use HTTP 403 |
| L2 | Low | **No automatic sign-out after a 401 during an action.** The panel assumes the page request handles an expired session (`frontend/src/pages/admin/AdminUserDetail.jsx:78`), but a failed action only reloads the panel (`:102`), unlike the automatic sign-out on Manage Users (B1). The backend refuses every request. | Open |
| L3 | Low | **Audit accuracy gaps.** (a) An audit record whose creation outcome is unknown, or an operation interrupted by a crash, stays `started` with no outcome (`account_action_service.py:563–568`, `:593–604`), so `started` can mean "never ran" or "stopped part-way"; a resumed operation gets a new audit record and the earlier one stays `started`. (b) A failure while reading the state in the `verify` step is always recorded as `STORE_UNAVAILABLE`, even when the Auth account was removed or Auth was unavailable (`:580–583`). (c) Refused requests are only logged (KL4), and changes made outside the application are not audited. | Open |
| L4 | Low | **Phantom lock.** A lock create whose outcome is unknown (`:311–317`) can leave a running lock: the account is blocked for up to 120 s, then shown as an incomplete operation with no failed step and no audit record. No account change is made. | Open |
| L5 | Low | **Forged tokens in emulator mode.** The emulator accepts unsigned tokens (GL2), so any local process can forge an administrator token for an emulator account and disable or enable emulator accounts. Loopback and emulator data only. | Accepted for local development (GL2, GL8) |
| L6 | Low | **Resume shortcut.** A resumed Enable skips revocation and a new threshold when the account already looks fully enabled with any `sessionsValidAfter` (`:506–518`); reachable only if something outside the application changes the record. | Informational |
| L7 | Low | **No rate limiting.** Each Enable holds a server worker thread for about 4–5 s. | Informational |

**Untested cases** (no automated or manual test covers them):

- Lock lease expiry while an operation is still running (M1).
- Refresh tokens after Enable (M3): observed only in the audit's scratch probe; no repository test.
- Frontend HTTP 403 error mapping for action responses through the real `authFetch` path (L1): the unit tests
  use HTTP 409.
- Also: the target account gaining the administrator claim during an operation; simultaneous Disable and Enable
  on the emulators (unit tests only); rendered-component behaviour (KL6); production behaviour (KL8).

**Readiness.**

- *Local-emulator development milestone:* acceptable to commit to `feature/admin-module` (audit verdict PASS WITH
  LIMITATIONS). None of the findings can affect production: the account-changing routes exist only in emulator
  mode, no production-mode code path writes to Firebase, and the production rules, `firebase.json` and production
  data are unchanged.
- *Production:* **not ready.** M1–M3 must be resolved or verified, together with the pending production
  requirements below and in section J. Local test results are not production evidence (KL8).

**Pending production requirements** (none implemented; each needs separate approval): everything listed in
section J (backfill of access records, guard deployment after the `auth_time` canary, production registration
through the backend, reconciliation sweep, self-delete fix, backend deployment); mounting these routes in
production mode; a decision on whether backend routes should also consult the record (JL1); monitoring of
incomplete operations and audit retention; a production check of the revocation-time comparison and of Firestore
precondition behaviour under contention. Added by the post-implementation audit (26 Nov 2026): resolution of M1
(a lease longer than the worst-case operation, or lock-ownership checks before Firebase Authentication writes);
M2 (clock synchronisation of the backend host, or a revocation time taken from Firebase, verified in production);
M3 (a production check that revoked refresh tokens are refused after Enable).

**Limitations**

| # | Limitation | Type | Status |
|---|---|---|---|
| KL1 | The backend does not consult the access record (JL1): after a Disable that stopped before `disable_auth`, or an Enable that stopped before `activate_record`, the backend still accepts the student's tokens while Auth is enabled; Firestore stays closed. | Boundary (by design) | Closed for the student-data endpoints in emulator mode by M3C (section M); `/api/auth/me` still follows Auth |
| KL2 | Leases use the backend's clock and assume one backend instance; an operation running longer than 120 seconds could be taken over. Operations take seconds. | Design constraint | Accepted for local use; review before production. Audit: a single Admin SDK call can exceed the lease, and Auth writes are not fenced (M1). M3C (section M): 300 s lease renewed with an ownership check before every step, 35-minute takeover grace, stale-operation record check before Auth writes; mitigated, not fenced (ML1). |
| KL3 | Enable takes about 4–5 seconds in one request (1.1 s and 3 s waits). | Usability | Accepted |
| KL4 | The audit records have no admin page; they are read with the helper command. Refused requests are logged, not audited. | Future development task | Open |
| KL5 | The list page shows Firebase Authentication status only; incomplete operations are shown on User Details. | Usability | Accepted |
| KL6 | No rendered-component tests (E4); the dialog and panel wiring rely on code inspection and the browser plan. | Test-coverage gap | Owner walkthrough: 13/13 conversational checkpoints; planned tests only partly covered (see "Coverage of the planned tests"); still no rendered-component tests |
| KL7 | The automated detection of the revocation margin is probabilistic (same-second timing); the unit tests pin the waits. | Test-coverage gap | Accepted |
| KL8 | Emulator results are not production evidence (contention, preconditions, revocation and clock behaviour). | Test-coverage gap | Open (see M2 and M3) |
| KL9 | The emulator suites ran on alternative ports (scratch configuration outside the repository) because the owner's emulators were running; the repository command uses the ports in `firebase.json`. | Test process | Recorded |
| KL10 | Post-implementation audit findings M1–M3 (Medium) and L1–L7 (Low) and the untested cases listed under "Post-implementation security audit". | Security limitations and test-coverage gaps | Open (L5 accepted; L6, L7 informational). Updated by M3B-3 (section L): L1 resolved; M1 addressed for deletion locks only; JL1 closed for accounts in deletion (emulator mode only). Updated by M3C (section M): M1 mitigated for every operation; JL1/KL1 closed for the student-data endpoints (emulator mode); M3 mitigated for student data only |

### L. M3B-3 — Admin Delete Student Account (Emulator Only)

> **Status: implemented and tested against the local Firebase emulators only; committed as `0c3d3b0`, not deployed.
> Owner browser walkthrough (26 Nov 2026): the D1–D14 plan was only PARTIALLY verified (5 verified, 8 partially
> verified, 1 not verified; D4, D5 and D13 incomplete; see "Coverage of the planned tests"). Post-implementation
> security audit (26 Nov 2026): PASS WITH LIMITATIONS. Acceptable ONLY as a local-emulator development milestone;
> NOT production-ready (see "Production blockers").**
> Saving S3's SPM results in the app during the walkthrough opened the "Generating AI Assessment" page, so the AI
> generation workflow was triggered. Whether an external AI provider request was sent or completed is NOT verified
> (see "AI assessment generation during the walkthrough"). The browser test plan below has been corrected.
> The new routes exist only when the backend starts in Firebase emulator mode, like M3B-2 (section K). The
> production `firestore.rules`, `firebase.json` and production data are unchanged; no production account, claim
> or document was involved. AI, OCR, RAG and the recommendation algorithm are unchanged.

**Purpose and deletion policy.**

- **Permanent deletion.** There is no soft deletion, undo or restore. Deleted accounts and data cannot be recovered
  through the application.
- **Who can be deleted:** a student account that is `active` or `disabled` (Firebase Authentication and the access
  record agree), or one whose deletion is unfinished. Refused, with nothing changed: the caller's own account;
  every account with the `admin: true` claim; accounts without a valid access record (legacy accounts and
  malformed records are **never** silently deleted, `ACCESS_RECORD_UNSUPPORTED`); inconsistent accounts
  (`DELETE_NOT_ALLOWED`); and accounts with another unfinished operation (`INCOMPLETE_OPERATION_PENDING`).
- **Confirmation.** The browser shows an irreversible-deletion warning and enables the confirm button only after
  the student's email address is typed in full (letter case and surrounding spaces ignored). When the
  sign-in account is already gone (recovery), the account ID must be typed instead. This is a usability safeguard only.
  The server requires the body `{"confirm_uid": "<uid>"}` with exactly the uid in the path. It checks this before
  Firebase is touched (422 `DELETE_CONFIRMATION_MISMATCH`) and rejects any other field (422). It never trusts the
  frontend alone.

**Endpoints** (`backend/routes/admin_account_actions.py`; mounted by `backend/main.py` only in emulator mode;
same order of checks as section K: emulator mode (404), Firebase initialised in emulator mode (503),
`require_admin` (401/403), uid pattern (422), then the body. This order holds for a well-formed JSON body:
FastAPI rejects a malformed JSON body with 422 before any of these checks, audit finding DA7):

| Method and path | Purpose | Notes |
|---|---|---|
| `POST /api/admin/users/{uid}/delete` | Permanently delete a student account, or resume an unfinished deletion | 200 only after verification, with the same body as Disable/Enable (`account.state` `deleted`, `auth_status` `missing`) |
| `GET /api/admin/account-operations/incomplete-deletions` | Unfinished deletions, including accounts whose Firebase Authentication account is already gone | Read-only; at most 100 entries; the same allow-listed fields as `/access` (no email or name) |
| `GET /api/admin/users/{uid}/access` (M3B-2) | Now also answers for an account in deletion whose Auth account is gone (`auth_status: "missing"`) | Otherwise unchanged |

New codes: 422 `DELETE_CONFIRMATION_MISMATCH`; 409 `ACCOUNT_DELETION_IN_PROGRESS` (Disable or Enable on an
unfinished deletion), `ACCOUNT_DELETED`, `DELETE_NOT_ALLOWED`. New reasons for `OPERATION_INCOMPLETE`:
`ADMIN_TARGET`, `LOCK_LOST`, `NESTED_DATA`, `DATA_REMAINS`.

**Account states and allowed actions** (changes to section K):

| State | Condition | Allowed |
|---|---|---|
| `active` | Auth enabled, record `active` | Disable, **Delete** |
| `disabled` | Auth disabled, record `disabled` | Enable, **Delete** |
| `deletion_incomplete` (new) | Record `deleting`, or a deletion lock that is not running, or record `deleted` while the Auth account or a deletion lock remains | Delete (resume) only: a deletion is never undone or cancelled |
| `deleted` (new) | Record `deleted`, Auth account gone, no deletion lock | none |
| `in_progress` | A running lock; for a deletion lock also during the takeover grace period (below) | none |
| `protected` | The caller, or an account with the admin claim (including one promoted during a deletion) | none |
| `unsupported` | Record missing or malformed (no longer `deleting`/`deleted`: those are now the two deletion states) | none |

**Data scope** (inspection of the repository on 26 Nov 2026):

| Data | Where | Handling |
|---|---|---|
| Sign-in account | Firebase Authentication | Deleted |
| Profile | `users/{uid}` | Deleted |
| Academic results | `results/{uid}` | Deleted |
| AI assessment | `ai_assessments/{uid}` | Deleted |
| Subcollections of those documents | None are written by the application | Checked before deleting: if any exists, the deletion stops before deleting anything (`NESTED_DATA`), because deleting a document does not delete its subcollections |
| Access record | `account_access/{uid}` | Kept as the tombstone `{state: "deleted", version}` |
| Operation lock | `account_operations/{uid}` | Removed when the deletion completes |
| Audit record | `account_audit/{operationId}` | Kept (below) |
| Browser storage | `localStorage` `selected_prep_program_id` (a programme ID, not personal data) | Not reachable from the server; left in that browser |
| Server logs | uids, operation IDs, steps and codes (no email, name or academic data) | Not deleted (outside the application) |
| ChromaDB, backend files and caches | Programme data only; the backend writes no student files | Nothing to delete |
| AI providers | Assessment requests send interests only, never the uid (`backend/routes/assessment.py`) | Provider-side retention outside the application's control (S10) |

No Firebase Storage or Realtime Database is used. Gaps: server logs, copies made outside the application (for
example console exports) and, in production, Firestore backups or point-in-time recovery are not covered.

**Retained records.** The tombstone holds only `state` and `version`. The audit record holds the operation
identifier, `operation: "delete"`, `actorUid`, `targetUid`, outcome, failed step, reason, resumed operation,
`before`/`after` summaries (`{auth, record, version, sessionsValidAfterSet}`), timestamps, and
`dataPresentBefore`/`dataPresentAfter`: existence flags for the three documents, never their contents. No name, email
address, SPM results or assessment content is retained. **Retained uids (the tombstone's document ID, `targetUid`,
`actorUid`) are potentially identifying information** and need a retention policy before production.

**Deletion order** (`backend/services/account_action_service.py`; every step is idempotent and a resumed deletion
continues from the current state). Before step 1: the self check (before Firebase is touched); the state check
(administrator, record, other operations); an exclusive lock (create-if-absent, 300-second lease); a re-read under
the lock; and the audit record with `dataPresentBefore`. A failure there changes nothing and gives the lock back.
The lease is renewed, only if this request still owns the lock, before each step below.

| # | Step | What it does | If it fails here (recorded on the lock and in the audit; resumable) |
|---|---|---|---|
| 1 | `mark_deleting` | Record `active`/`disabled` → `deleting` (version-checked, precondition). From here the Firestore guard refuses the student, and so do the backend's student-data endpoints | Record unchanged or `deleting`; nothing deleted |
| 2 | `disable_auth` | Auth account disabled: no sign-in or token refresh; the backend refuses its tokens | Record `deleting` (no access); data intact |
| 3 | `check_admin_before_data_deletion` | The admin claim is re-read | `ADMIN_TARGET`: stops; data and Auth account kept; account shown as `protected`; resume refused |
| 4 | `check_no_nested_data` | No subcollections under the three documents | `NESTED_DATA`: nothing deleted |
| 5 | `delete_student_data` | **One atomic Firestore batch** deletes the three documents and increments the record's version with a precondition (the fence): all or nothing | Nothing deleted (a changed record makes the whole batch fail: `RECORD_CHANGED`) |
| 6 | `confirm_data_removed` | The three documents are re-read: all must be absent | `DATA_REMAINS`: the Auth account is not deleted |
| 7 | `check_admin_before_auth_deletion` | The admin claim is re-read again | `ADMIN_TARGET`: the Auth account is kept (data already gone) |
| 8 | `delete_auth` | Firebase Authentication account deleted (already gone counts as done) | Data gone, Auth account disabled, record `deleting` |
| 9 | `finalize_record` | Record `deleting` → `deleted` (the tombstone; never changed again) | Auth account gone: no longer in Manage Users; listed under "Incomplete deletions" |
| 10 | `verify` | Auth account gone, record `deleted`, and the three documents absent (re-read) | `UNEXPECTED_STATE` or `DATA_REMAINS`; never reported as success |

Firestore and Firebase Authentication cannot be changed atomically. The Auth account is deleted only after the
data removal is confirmed, and the record is finalised after Auth. The batch in step 5 is atomic within Firestore
only. A request is reported as completed only after step 10 passes. Section J sketched "revoke refresh tokens" at
step 2; disabling the Auth account is used instead, because a disabled account can neither refresh tokens nor
pass the backend's check (`check_revoked=True`), and the Auth deletion follows.

**Recovery.** Every failure leaves the lock `incomplete` with the failed step and the reason, and the audit
record `incomplete`. The same Delete resumes the deletion, from User Details ("Resume deletion") while the Auth
account exists. If the Auth account is already gone (failure at step 9 or 10), the account no longer appears in the
Auth-based Manage Users list or details (404). `GET .../incomplete-deletions` finds it from its deletion lock or its
`deleting` record, and the Manage Users page shows it under **Incomplete deletions** with "Finish deletion" (typed
account ID). Disable and Enable refuse an account in deletion (409 `ACCOUNT_DELETION_IN_PROGRESS`) and never take
over its lock; Delete never takes over another operation's lock.

**Security protections**

| # | Protection | Evidence |
|---|---|---|
| DP1 | Routes absent outside emulator mode (both routers) | Backend unit (unset and `production`: 404, including the list route; `main.py` mounts them only in emulator mode); Emulator integration (test 12) |
| DP2 | Administrators only; never the caller or an administrator; legacy, malformed and inconsistent accounts refused unchanged | Backend unit; Emulator integration (tests 3, 4, 5) |
| DP3 | Server-side confirmation bound to the target uid, checked before Firebase is touched; extra fields rejected | Backend unit (service and route); Emulator integration (test 3) |
| DP4 | Order: access closed first, data deleted atomically, Auth deleted only after the data removal is confirmed, tombstone last | Backend unit (event order); Emulator integration (test 1, independent checks through the emulator's REST API) |
| DP5 | A failure at every step is recorded, never reported as success, and resumable; the batch is all or nothing | Backend unit (generic failure at each of the 9 steps with invariants and resume; real failures of the record write, Auth disable, subcollection check, batch and Auth deletion; a silently ineffective step caught by verification); Emulator integration (tests 6–9; test 7 shows the emulator applying none of the batch's deletes when its precondition fails) |
| DP6 | Auth deleted but record not finalised: still found and resumable | Backend unit; Emulator integration (test 9: User Details 404, listed under incomplete deletions, resumed) |
| DP7 | Administrator checks before starting, before the data deletion and before the Auth deletion; a claim appearing mid-deletion stops it and is never reported as success | Backend unit; Emulator integration (test 4, both points) |
| DP8 | Concurrency: one deletion at a time; a lock appearing between the check and the acquisition is never touched; lease renewed with an ownership precondition before every step; a lost lock stops the deletion before its next change; takeover of a running deletion only after lease and grace | Backend unit (10 threads; lock race in both directions; renewal count; lost lock; grace); Emulator integration (test 10: 6 concurrent requests) |
| DP9 | Backend student-data access (JL1, for deletion): `require_student_data_access` (`backend/core/student_access.py`) on `/api/assessment/generate-questions` and `/api/assessment/recommend` refuses `deleting`/`deleted` records with 403 `ACCOUNT_DELETED`, even with a still-valid token, before the handler runs; an unreadable record → 503 (fails closed); production mode unchanged (no read) | Backend unit (AI and recommendation functions replaced by spies that must not run); Emulator integration (test 6: Auth still enabled, both endpoints 403; test 11: active and legacy accounts unchanged) |
| DP10 | Earlier sessions after deletion: Firestore read and re-creation refused; backend 401; refresh token refused; sign-in `EMAIL_NOT_FOUND`; the same email re-registers as a new uid, the tombstone unchanged | Emulator integration (test 1) |
| DP11 | Records never reactivated: transitions `deleting → deleted` only; the tombstone is final; reconciliation never touches them | Backend unit |
| DP12 | No personal data in responses, audit records or logs | Backend unit (email and document contents absent); Emulator integration (tests 1, 9) |
| DP13 | The rules actually loaded in the test emulators are the experimental guard | Emulator integration (test 0, canary: a `disabled` record makes the student's own profile read fail, which the production rules would allow) |
| DP14 | L1 resolved: `authFetch` keeps the backend's code on 401/403 (`frontend/src/utils/apiErrors.js`); `SELF_ACTION_FORBIDDEN`/`ADMIN_TARGET_FORBIDDEN` show their own messages; every other 401/403 keeps its previous meaning, and `AUTH_SERVICE_UNAVAILABLE` never relabels a 401/403 | Frontend unit (`apiErrors.test.js`; L1 regression tests with HTTP 403 in `adminAccountActions.test.js`) |

**Concurrency and in-flight calls (M1).** Deletion locks have a 300-second lease, renewed with a precondition on
the lock before every step. Renewal cannot interrupt a Firebase Authentication call that is already running, and
Firebase offers no conditional (fenced) Auth write. A running deletion lock is therefore treated as abandoned only
after its lease **and** a 30-minute grace period, 35 minutes after its last renewal. The slowest step makes two
Admin SDK calls of up to about 10 minutes each (120 s per attempt, up to 4 retries). This is a timing assumption
(backend clock, documented SDK timeouts), **not a fence**. It is safe because:

- every Auth write of a deletion moves in one direction (disable, delete);
- Enable never runs on an account in deletion;
- every Firestore write is version- or precondition-checked.

A failure that was recorded is resumable at once; only a crashed process waits for the grace period.
M1 remains open for Disable and Enable (120-second lease, no renewal).

**Admin UI.**

- *User Details → Account access:*
  - "Delete account" (danger) for active and disabled students; "Resume deletion" for unfinished ones.
  - The dialog has the irreversible-deletion warning and the typed-email field; the confirm button stays disabled
    until the email matches.
  - Loading label "Deleting…"; double submission prevented.
  - After success, the page returns to Manage Users (keeping the search and filters), replacing the details page
    in the history. A dismissible "Account deleted" notice is shown, built from two flags only.
  - Failures show the stopped step, the reason and what to do next. An unreachable server is never reported as
    "nothing changed".
- *Manage Users → Incomplete deletions:* hidden when there are none or when the server offers no account actions.
  - Auth account present: a link to User Details.
  - Auth account gone: "Finish deletion" with the typed account ID.
  - Promoted administrators and running deletions are explained, without an action.
- *Student pages:* a refused request now shows "This account has been deleted." in the existing access-denied
  panel (L1 change).

**Tests and actual results** (26 Nov 2026; emulator suites on the scratch alternative ports, as in KL9, because
the owner's emulators were running):

| Check | Result |
|---|---|
| Backend unit | 231 tests, `OK`: the existing 193 and 38 new (`tests/test_account_deletion.py`). M3B-2 expectations updated for the new states and allowed actions; test fakes extended (Auth deletion, subcollections, queries, atomic batches with preconditions) |
| Emulator integration | 69 tests, `OK`: the existing 55 and 14 new (`integration_tests/test_account_deletion_emulator.py`); two M3B-2 expectations updated (allowed actions; Disable/Enable on a `deleting` record now `ACCOUNT_DELETION_IN_PROGRESS`). The full suite passed in six full runs (three pairs of consecutive runs, the last pair after the final code change). Students' data is created through registration and the Admin SDK, removal is checked through the emulator's REST API, and no AI provider is called (stubs) |
| Frontend unit | 161/161: the existing 142 and 19 new (`adminAccountActions` 14, `apiErrors` 5); three M3B-2 expectations updated (Delete is now a known action) |
| Firestore rules | 44/44 (production) and 100/100 (experimental); rules unchanged |
| Mutation check (scratch, one process per mutation; repository files not edited) | Backend: 32 of 32 weakened copies detected by the unit tests (step order, admin re-checks, nested-data check, data confirmation, final checks, the batch fence, confirmation, transitions, lock grace, renewal, takeovers, the recovery list, the student-data check on both routes, emulator-only mounting). One was first missed (the batch primitive accepting a record that is not `deleting`) and led to a direct test. Frontend: 13 of 13 (typed confirmation, warning, L1 mapping, error fields, notice state) |
| Frontend build and lint | Production build passed; bundle scan: no provider key, service-account or private-key marker; one Google API key pattern (the public Firebase web configuration, as before). Lint of the changed frontend files passed; project-wide lint unchanged (E6: 21 errors, 2 warnings in 15 untouched files) |
| Post-implementation audit re-run (26 Nov 2026; read-only) | The same results: backend unit 231 `OK`; emulator integration 69 `OK` in two consecutive runs; frontend unit 161/161; Firestore rules 44/44 and 100/100; mutation check 32/32 and 13/13; lint and production build unchanged. Plus a scratch nested-data probe against a real scratch emulator: 2/2 (see "Post-implementation security audit") |
| Manual browser verification | **Partially verified** (owner walkthrough, 26 Nov 2026). Of the 14 planned tests: 5 verified, 8 partially verified, 1 not verified (D13); D4 and D5 incomplete. The original D1–D14 plan was not fully completed (see "Coverage of the planned tests") |

**Manual browser verification plan (corrected after the owner's walkthrough on 26 Nov 2026; the original D1–D14
plan was only partly completed, see "Coverage of the planned tests").** Local emulators with the experimental rules
(section J steps 1–4 and the administrator from section K). Use a normal window for the administrator and a private
window for the student. Use example addresses, test passwords and fictional results only.

**Never trigger AI assessment generation in these tests.** A successful save on the student's Manual Grade Entry or
Upload Results page opens `/ai-assessment` automatically (`frontend/src/pages/user/ManualGradeEntry.jsx:103`,
`frontend/src/pages/user/UploadResults.jsx:118`). That is the "Generating AI Assessment" page, which immediately calls
`POST /api/assessment/generate-questions`, and through it ChromaDB and the live AI providers. The original D1 step
("as S3, enter SPM results manually") could therefore not be followed without triggering it (audit finding DA1).

In deletion tests, students must not save results in the app and must not open `/ai-assessment`: stop at the
dashboard or the profile page. Create the fictional student documents with these emulator-only helpers instead.
They use the local Firestore emulator's REST API (port 8080) with its administrative `Bearer owner` credential.
Replace `<uid>` in the URI and, for `results`, also in the body. Both commands were validated with PowerShell 5.1
against a scratch emulator on 26 Nov 2026.

- `results/{uid}`: the fields of a manual entry in the app, with fictional grades:
  `Invoke-RestMethod -Method Patch -Uri 'http://127.0.0.1:8080/v1/projects/demo-route2unikl/databases/(default)/documents/results/<uid>' -Headers @{Authorization='Bearer owner'} -ContentType 'application/json' -Body '{"fields":{"userId":{"stringValue":"<uid>"},"results":{"arrayValue":{"values":[{"mapValue":{"fields":{"subject":{"stringValue":"MATHEMATICS"},"grade":{"stringValue":"A"}}}},{"mapValue":{"fields":{"subject":{"stringValue":"BAHASA MELAYU"},"grade":{"stringValue":"B+"}}}}]}},"status":{"stringValue":"manual_entry"},"recordType":{"stringValue":"PREDICTED_GRADES"},"verificationMethod":{"stringValue":"MANUAL_ENTRY"},"updatedAt":{"timestampValue":"2026-11-26T00:00:00Z"}}}'`
- `ai_assessments/{uid}`:
  `Invoke-RestMethod -Method Patch -Uri 'http://127.0.0.1:8080/v1/projects/demo-route2unikl/databases/(default)/documents/ai_assessments/<uid>' -Headers @{Authorization='Bearer owner'} -ContentType 'application/json' -Body '{"fields":{"answers":{"arrayValue":{"values":[]}},"isDemoMode":{"booleanValue":true}}}'`

| # | Step | Expected |
|---|---|---|
| D1 | Register students S3 (SPM leaver) and S4 (Form 4/5) in the app. Do **not** save results in the app. Create S3's `results/{uid}` and `ai_assessments/{uid}` documents with the two helpers above | Registrations succeed; both helper calls return the document; the AI-assessment page is never opened |
| D2 | Administrator: Manage Users → S3's details | Account access "Active" with "Disable account" and "Delete account"; Academic records show results and an assessment |
| D3 | Private window: log in as S3 and stay on the profile page | Profile loads |
| D4 | Administrator: Delete account; check the dialog; type a wrong email; press Escape; open it again and press Cancel | Warning "This cannot be undone…"; confirm button disabled until the email matches; Escape and Cancel close it with no change |
| D5 | Delete account; type S3's email in different letter case; confirm | Confirm becomes enabled; "Deleting…"; back on Manage Users with "Account deleted"; S3 not in the list; Dismiss removes the notice |
| D6 | Independent checks with the emulator helpers (Auth lookup, Firestore REST with `Bearer owner`, audit list from section K) | No Auth account; `users`, `results`, `ai_assessments` for S3's uid not found; `account_access/<uid>` = `{state: deleted, version: 4}`; one `delete completed` audit record without email or name |
| D7 | Private window (S3's earlier session): reload the profile page; sign out; log in as S3 again | No profile data loads; login fails (no such account) |
| D8 | Register again with S3's email | Succeeds as a new, empty account (new uid) |
| D9 | Administrator: S4 → Disable account; then Delete account (type the email) | Disabled, then deleted as in D5 |
| D10 | Your own account and another administrator's account | "Protected"; no Delete button |
| D11 | An account without an access record (section J helper) | "Not available"; no Delete button |
| D12 | Manage Users with no unfinished deletions | No "Incomplete deletions" panel |
| D13 | Stop the backend; Delete account on a student → confirm; start the backend; Refresh | "Can't reach the Route2UniKL server…" without "nothing changed"; afterwards the account is still Active |
| D14 | Private window: a student opens `http://localhost:5173/admin/users` | Redirected away; the delete API refuses students (DP2) |

Incomplete deletions (steps 1–10 failing) cannot be produced from the browser without fault injection. They are
covered by the automated tests (DP5, DP6), and their display by the frontend unit tests.

**Actual browser walkthrough results** (owner-reported, 26 Nov 2026; local emulators, `demo-route2unikl`). The
owner reported 25 checks, numbered W1–W25 here. **These numbers do not correspond to the planned tests D1–D14**;
the coverage of each planned test is given in the next table. "Independent" means checked outside the
application's pages, in the Auth emulator or directly in the Firestore emulator's documents.

| Check | What was observed (owner-reported) | Evidence |
|---|---|---|
| W1 | Student S3 registered with fictional personal information | Browser |
| W2 | S3's fictional SPM results saved in the app. **The save redirected automatically to the "Generating AI Assessment" page** (owner-confirmed after the audit; see "AI assessment generation during the walkthrough") | Browser |
| W3 | A disposable AI-assessment document created for S3 directly in the Firestore emulator | Emulator |
| W4 | S3's User Details: "Active", with Disable and Delete actions | Browser |
| W5 | The delete dialog showed the permanent-deletion warning | Browser |
| W6 | An incorrect confirmation email kept the delete button disabled | Browser |
| W7 | The correct email enabled it | Browser |
| W8 | S3 deleted successfully | Browser |
| W9 | S3's Firebase Authentication account no longer existed | Independent |
| W10 | `users/{uid}`, `results/{uid}` and `ai_assessments/{uid}` absent | Independent |
| W11 | Tombstone `account_access/{uid}`: `state=deleted`, `version=4` | Independent |
| W12 | Audit record: `operation=delete`, `outcome=completed`; the three data-presence flags `true` before and `false` after; Auth missing; no student name, email or academic content | Independent |
| W13 | S3's existing browser session redirected to Login; the old credentials failed | Browser |
| W14 | The same email re-registered successfully | Browser |
| W15 | The new Firebase uid differed from the deleted uid | Owner-reported (method not recorded) |
| W16 | The new account had no earlier SPM results or AI-assessment documents | Owner-reported (method not recorded) |
| W17 | Student S4 registered, disabled, then deleted successfully | Browser |
| W18 | S4's Firebase Authentication account no longer existed | Independent |
| W19 | The current administrator's own account: "Protected", no Delete action | Browser |
| W20 | A second administrator account: "Protected", no Delete action | Browser |
| W21 | A legacy Auth account without an access record: "Not available", no Delete action | Browser |
| W22 | No "Incomplete deletions" panel; a read-only Firestore query found zero incomplete operations among the records it returned | Browser; independent query |
| W23 | A regular student opening `/admin/users` was redirected to the Dashboard | Browser |
| W24 | With FastAPI stopped, the Admin area showed "Can't reach the Route2UniKL server"; S3 still existed. This must be the re-registered S3 account (new uid, W14–W15): the original was deleted in W8 | Browser; independent (existence) |
| W25 | After FastAPI restarted, that account remained "Active" with Disable and Delete | Browser |

**Coverage of the planned tests** (from the walkthrough evidence above; categories as in section K). VERIFIED: the
planned expectation was observed. PARTIALLY VERIFIED: only part of it was observed. NOT VERIFIED: the planned check
was not performed in the browser.

| Planned test | Status | Evidence and gaps |
|---|---|---|
| D1 Prepare (as originally written) | PARTIALLY VERIFIED | W1–W3, W17: S3 and S4 registered; S3's results saved and an AI-assessment document created. Not recorded: S4's student type (Form 4/5), and whether the experimental rules were loaded into the emulator. Following the original step opened the AI-assessment page (W2, DA1); the step is corrected above. |
| D2 S3's details: "Active", Disable and Delete; academic records shown | PARTIALLY VERIFIED | W4. The academic-records display was not recorded. |
| D3 S3 signed in; profile loads | PARTIALLY VERIFIED | W13 shows that an S3 session existed before the deletion; the profile loading was not recorded. |
| D4 Dialog: warning; confirm disabled until the email matches; Escape and Cancel close it with no change | PARTIALLY VERIFIED | W5, W6. **Escape and Cancel were not observed.** |
| D5 Delete with the email in different letter case → "Deleting…" → Manage Users with "Account deleted"; S3 not listed; Dismiss | PARTIALLY VERIFIED | W7, W8. **Not recorded: typing the email in different letter case, the "Deleting…" label, the return to Manage Users with the "Account deleted" notice, S3's absence from the list, and Dismiss.** Letter-case matching and the notice texts are covered by frontend unit tests only (no rendered-component test, DL11). |
| D6 Independent checks: Auth, three documents, tombstone version 4, audit record | VERIFIED | W9–W12. Whether exactly one audit record exists for S3 was not stated. |
| D7 S3's earlier session: no profile data; login fails | PARTIALLY VERIFIED | W13: redirect to Login; old credentials refused. Not shown directly: Firestore refusing the earlier ID token (read and re-creation), and the refresh-token refusal. Automated test only (integration test 01). |
| D8 Re-register with S3's email: a new, empty account (new uid) | VERIFIED | W14–W16 (the method for W15–W16 was not recorded). |
| D9 S4: Disable, then Delete | PARTIALLY VERIFIED | W17, W18 (Auth deletion independently verified). S4's Firestore documents, tombstone and audit records were not checked, and the dialog details were not recorded. |
| D10 Own and another administrator's account: "Protected", no Delete | VERIFIED | W19, W20. |
| D11 Account without an access record: "Not available", no Delete | VERIFIED | W21. |
| D12 No unfinished deletions: no "Incomplete deletions" panel | VERIFIED | W22. |
| D13 Backend stopped → Delete → "Can't reach the Route2UniKL server…" without "nothing changed"; afterwards still Active | NOT VERIFIED | **Not performed as planned: no Delete was attempted while the backend was stopped.** W24 shows the Admin area's own server-availability check, not the Delete action's failure handling. W25 shows the state after a restart, with no failed Delete before it. The Delete failure message is covered by frontend unit tests only (message mapping; no rendered-component test). |
| D14 Student opens `/admin/users` → redirected; the delete API refuses students | PARTIALLY VERIFIED | W23 (redirect). The API refusal was not tested manually; automated test only (integration test 03: 403). |

Of the 14 planned tests: **5 VERIFIED, 8 PARTIALLY VERIFIED, 1 NOT VERIFIED. The original D1–D14 plan was not
fully completed.**

**Not manually verified** (automated tests only, or untested):

- Firestore rules refusing the deleted student's earlier ID token (read and re-creation), and whether the
  experimental rules were loaded during the walkthrough (integration tests 00 and 01).
- Refresh-token refusal after deletion (integration test 01).
- In the delete flow:
  - Escape and Cancel in the dialog;
  - the "Deleting…" label;
  - the "Account deleted" notice and Dismiss;
  - letter-case matching of the typed email.

  Frontend unit tests cover only the texts and the matching.
- The Delete action's failure handling while the backend is unreachable (D13).
- The backend's student-data refusal for accounts in deletion (`ACCOUNT_DELETED`; DP9; integration test 06).
- Incomplete deletions and their recovery: "Resume deletion", "Finish deletion" and the panel with entries. These
  cannot be produced from the browser without fault injection (DP5, DP6).
- Concurrent or repeated Delete requests (DP8; integration test 10).
- Production behaviour.

**AI assessment generation during the walkthrough.**

- **Owner-confirmed:** after "Save SPM Results" was clicked during S3's testing (W2), Route2UniKL redirected
  automatically to the "Generating AI Assessment" page. That page calls `POST /api/assessment/generate-questions`
  (`frontend/src/pages/user/DummyAI.jsx:65`), so **the AI generation workflow was triggered**. This does NOT confirm
  that an external AI provider completed a request.
- **Confirmed by the audit (file metadata, read-only):** the three tracked ChromaDB files below were rewritten on
  26 Nov 2026 between 18:54:05 and 18:54:07 (MYT), during the owner's walkthrough. Their sizes are unchanged and
  their contents differ from the state recorded at the start of M3B-3 (SHA-256 prefixes):

  | File (`backend/chroma_db/`) | At the start of M3B-3 (last modified 24 Nov 2026, 16:34) | After the walkthrough (26 Nov 2026) |
  |---|---|---|
  | `chroma.sqlite3` | `d58486415c66acc9` | `edb966c0b31c8528` (18:54:05) |
  | `0d72ed42-…/data_level0.bin` | `ea9ac6972cb46667` | `4883b33d348d4acb` (18:54:07) |
  | `0d72ed42-…/length.bin` | `45f3346c8a0c0a07` | `2c2203cd447511cb` (18:54:07) |

- **Why this points to the AI generation, without proving it:**
  - In the application, ChromaDB is opened only by `backend/services/rag_orchestrator.py` (`retrieve_program_context`,
    reached from `generate-questions`) and by the seeder `backend/seed_chroma.py`.
  - The implementation session had no activity between 18:43 and 20:35.
  - Every automated test replaces the AI functions with stubs.

  The timing and the code paths are consistent with W2. This is a correlation, not proof.
- **Not verified:** whether any request reached an external AI provider, and whether one completed.
  - The orchestrator tries OpenAI, then Gemma via the Gemini API, then Ollama Cloud, and falls back to static
    questions if all fail.
  - The backend's console output from that time was not captured (the backend was restarted at 20:34), and no
    provider-side usage was checked.
  - By code inspection, the prompt contains only the declared interests and the retrieved programme context: no uid,
    name, email or grades (`build_assessment_prompt`).
- **Consequences:**
  - Live AI quota may have been used without the per-call approval CLAUDE.md requires. The cause is the test plan
    (DA1), now corrected.
  - The three ChromaDB files were already modified relative to `HEAD` before M3B-3 and are not part of this
    milestone. They have not been opened, reset, restored or staged since, and are left in their current state; any
    decision about them is the owner's.

**Post-implementation security audit (26 Nov 2026; read-only).** Verdict: **PASS WITH LIMITATIONS.**

- **Scope:**
  - every M3B-3 change and the Git diff against `e5e41a6`;
  - emulator-only routing and `require_admin`;
  - protection of the caller, other administrators and legacy accounts;
  - each deletion step, the batch fence, and recovery at every stage;
  - locks, renewal and in-flight Auth calls;
  - the administrator-claim race;
  - the student-data check, residual data and the audit records;
  - the frontend and the L1 fix;
  - the manual evidence.
- **Automated checks re-run:** see "Post-implementation audit re-run" in the results table above. The emulator suites ran on
  the scratch alternative ports, so the owner's emulators were untouched.
- **Not run:** browser automation, live AI calls, and anything against production.
- **Repository:** the audit changed no repository file, and the production `firestore.rules`, `firebase.json` and
  Firebase project were not touched.
- **No Critical or High finding.**
- **The residual M1 (Disable/Enable) does not undo a deletion.** A delayed Enable call could briefly re-enable Auth
  during a deletion, but the Firestore guard and the backend check still refuse the student (record `deleting`). The
  stale Enable then stops at its next step, and the Auth deletion happens regardless.

| # | Severity | Finding | Status |
|---|---|---|---|
| DA1 | Medium | **Test-plan defect.** The original D1 asked the owner to save results in the app, and a successful save opens the AI-assessment page (`ManualGradeEntry.jsx:103`, `UploadResults.jsx:118`). The plan's own warning "Do not run the AI assessment page" could therefore not be followed. This very likely caused the AI generation in W2. | **Corrected in this document** (D1 and the helpers above); observation recorded above |
| DA2 | Low | **Administrator-claim race.** The claim is checked before the lock, under the lock, before the data deletion and before the Auth deletion. The undetectable window is one Admin SDK call, and claims are set only outside the application. Sufficient for an emulator milestone; production needs an operational control. | Open (DL1; production blocker) |
| DA3 | Low | **The server-side confirmation proves the request names the target, not that a person confirmed it.** The browser always sends `confirm_uid` equal to the path uid, so any administrator token can delete an eligible student. A short-lived confirmation issued by the server would be stronger for production. | Accepted for this milestone (DL10) |
| DA4 | Low | **A stale running deletion lock is shown as running for up to 35 minutes.** Causes: a crashed process, or a lock that could not be released or marked incomplete, including after a completed deletion reported with `lock_released: false`. The panel says "Refresh in a moment" (`frontend/src/utils/adminAccountActions.js:137`), and the success note says resuming clears it (`:246`). Resume is offered only after the grace period, so both texts mislead. Nothing unsafe happens. | Open (DL14); the text correction is a code change and was not made |
| DA5 | Low | **Test-coverage gaps.** The repository suites test the nested-data stop with fakes only. The audit's scratch probe against a real scratch emulator passed 2/2: a subcollection under an existing document, and an orphaned subcollection under a deleted document, both stopped at `check_no_nested_data` with nothing deleted. Several safeguards are detected by a single unit test each. There are no rendered-component tests. | Open (DL11) |
| DA6 | Low | **Scope of the student-data check.** It refuses only `deleting`/`deleted` records, and only in emulator mode. It is checked once per request, so a deletion starting between the check and `/recommend`'s reads lets that one request read the student's own data. `/api/auth/me` is not covered; it returns only the uid and the admin flag. | Accepted for this milestone (DL3) |
| DA7 | Low | **Order of checks.** FastAPI 0.165 decodes the JSON body before any dependency, so a malformed JSON body gets 422 before the 404/503/401/403 checks on the emulator-mounted routes. Nothing is exposed; the routes do not exist in production. | Documented (Endpoints above) |

Issues from earlier milestones, unchanged by M3B-3: the student self-delete (DL5), M1 for Disable and Enable, M2
and M3, and L2–L7 (section K).

**Limitations**

| # | Limitation | Type | Status |
|---|---|---|---|
| DL1 | **Administrator-claim race.** Firebase offers no conditional Auth deletion, so a claim set after the last check (step 7) and before or during the Auth deletion cannot be detected; the window is one Admin SDK call. Claims can be set only outside the application (console, scripts). A claim detected mid-deletion stops it, but leaves the account disabled with the record `deleting`. The promoted administrator then cannot sign in, and the application offers no repair (manual). | Unavoidable race (documented) | Open; operational control: never grant claims to accounts being deleted |
| DL2 | The takeover grace is a timing assumption based on the backend clock and the SDK's documented timeouts, not a fence (see "Concurrency and in-flight calls"). Disable and Enable keep the 120-second lease (M1 open for them). | Design constraint | Open for production |
| DL3 | JL1 is closed only for `deleting`/`deleted` records and only in emulator mode. Disabled, missing and malformed records rely on Firebase Authentication on the backend as before (KL1). The record is checked once per request; `/api/auth/me` is not covered (uid and admin flag only) (audit DA6). | Boundary | M3C: closed for the student-data endpoints in emulator mode (section M); open for production and `/api/auth/me` |
| DL4 | The production `firestore.rules` have no account-access guard: with the production rules, an earlier session could re-create `users/{uid}` after a deletion. Not reachable today (no deletion route in production); the guard must be deployed before deletion is. | Production requirement | Open |
| DL5 | **Student self-delete (`Profile.jsx`) is unchanged and still unsafe** (S4, FL6): it deletes `users/{uid}` from the browser and then the Auth account, leaving `results`, `ai_assessments` and the access record. | Future development task | M3C: replaced by the backend workflow in emulator mode; the production app offers no self-delete (section M) |
| DL6 | Tombstones and audit records are kept indefinitely; the uids in them are potentially identifying. Server logs contain uids. | Privacy | Retention policy needed before production |
| DL7 | A student document re-created after the tombstone is written cannot be removed by resuming: the deletion stays incomplete (`DATA_REMAINS`) until it is cleaned up manually. Not reachable through the application (the guard denies browser writes; no backend route writes these documents). | Edge case | Accepted (never reported as success) |
| DL8 | The recovery list is capped at 100 entries and reads every operation lock; it is not paginated. | Scale | Accepted for local use |
| DL9 | Student pages fall back to client-side recommendations or questions on a non-authentication failure, including 503 `ACCOUNT_STATUS_UNAVAILABLE` from the new check (existing pattern; the student's Firestore reads are refused anyway for an account in deletion). | Existing behaviour | Open (student pages out of scope) |
| DL10 | The typed email is a usability safeguard; an administrator token alone can delete any eligible student through the API (by design: administrators are trusted, every deletion is audited). The server-side `confirm_uid` proves only that the request names the target (audit DA3); a short-lived, server-issued confirmation would be stronger for production. | Boundary | Accepted for this milestone |
| DL11 | No rendered-component tests for the dialog, the panel or the incomplete-deletions list (E4, KL6). The nested-data stop is tested with fakes only in the repository suites (the audit's scratch probe against a real emulator passed 2/2, DA5). | Test-coverage gap | Open |
| DL12 | Emulator results are not production evidence (KL8). The emulator suites ran on alternative ports (KL9). | Test process | Recorded |
| DL13 | M2 and M3 (section K) concern Enable; they do not weaken a deletion (a deleted account's tokens are refused, its refresh token fails, test 1), but they remain open. | Carried over | Open |
| DL14 | A stale running deletion lock is shown as "Deletion in progress … Refresh in a moment", with no action, for up to 35 minutes. This happens after a crash, or when the lock could not be released or marked incomplete, including after a completed deletion reported with `lock_released: false`. The success note says resuming clears it, but Resume is offered only after the grace period (audit DA4). | Usability (texts mislead; nothing unsafe) | Texts corrected in M3C (section M); the 35-minute wait is by design |
| DL15 | In the student flow, a successful results save opens the AI-assessment page, which calls the live AI providers at once (`ManualGradeEntry.jsx:103`, `UploadResults.jsx:118`). Browser tests that save results in the app therefore trigger AI generation (DA1; walkthrough W2). | Test process (existing student flow, unchanged) | Plan corrected: emulator deletion tests create `results/{uid}` with the REST helper |

**Production blockers** (none implemented; each needs separate approval):

- Everything pending in sections J and K:
  - access-record backfill;
  - guard deployment after the `auth_time` canary (DL4);
  - production registration through the backend;
  - the reconciliation sweep;
  - backend deployment;
  - M1 for Disable/Enable, M2 and M3.
- The student self-delete fix (DL5, S4, FL6).
- Mounting the account-action routes in production mode, with the student-data check enabled in production
  (DL3).
- A retention and privacy policy for tombstones, audit records, server logs and backups (DL6, data-scope gaps).
- An operational control for administrator claims (DL1).
- Monitoring of incomplete deletions.
- Rate limiting (L7).
- A production check of the Auth deletion and of the batch-precondition behaviour under contention (DL12).

### M. M3C — Account Lifecycle Security Hardening (Emulator Only)

> **Status: COMMITTED AND PUSHED as `55c9d06` (27 Nov 2026); tested against the local Firebase emulators only; not deployed.
> Owner browser walkthrough (27 Nov 2026): completed with partial coverage (mapping below). Final security audit
> (27 Nov 2026): PASS WITH LIMITATIONS, no Critical or High findings; A1 and A2 corrected. Production `firestore.rules`, `firebase.json` and
> production data unchanged. Acceptable only as a local-emulator development milestone; NOT production-ready.**

Scope agreed with the owner on 26 Nov 2026: strict, fail-closed enforcement in the local emulator (decision D1 does
not block M3C: a missing or malformed record denies; `disabled`, `deleting` and `deleted` deny; an `active` record
permits only a session that satisfies `sessionsValidAfter`; Firestore errors fail closed). The blocked-only
alternative was **not** introduced. Production deployment and migration decisions remain separate.

**1. Disable/Enable concurrency hardening (audit finding M1)** — `backend/services/account_action_service.py`

| Change | Detail |
|---|---|
| One lease for every operation | `LEASE_SECONDS = 300` (was 120 s for Disable/Enable, 300 s for Delete). |
| Ownership check before every step | The lease is renewed with a precondition on the lock's update time before every step and before the verification, for Disable and Enable as for Delete. A lost lock stops the operation (`LOCK_LOST`) before its next change; the lock is left to its new owner. |
| Takeover grace for every operation | A **running** lock of any operation is taken over only after its lease **and** `TAKEOVER_GRACE_SECONDS = 1800` (35 minutes after its last renewal), longer than two Admin SDK calls with retries. Before M3C, a running Disable/Enable lock could be taken over as soon as its 120 s lease expired. |
| Stale-operation check before every Auth write | `disable_auth` (Disable and Enable) and `enable_auth` re-read the access record immediately before writing to Firebase Authentication and stop with `RECORD_CHANGED` unless it is still exactly the version this operation last wrote or confirmed (for `enable_auth`: still `disabled`, with the threshold set). A stale Enable whose record was changed by a newer operation never re-enables sign-in afterwards. |
| `resumable_after` | `GET /api/admin/users/{uid}/access` (and the incomplete-deletions list) report, for a running lock, when it can be taken over if its process stopped (lease + grace). |

**Not a fence (stated honestly).** Firebase Authentication writes cannot be made conditional. An Auth call already in
flight, and delayed beyond lease + grace (for example, a suspended process), can still land after a newer operation.
`test_residual_race_a_late_auth_write_cannot_reopen_data_access` reproduces this with fakes: the late write leaves
the account `inconsistent` (Auth enabled, record `disabled`); the stale Enable stops (`LOCK_LOST`) and never
activates the record, so the guard and the backend's student-data check stay closed, and a new Disable makes the
account consistent. M1 is therefore **mitigated, not eliminated**. Consequence for usability: after a crash, a
Disable/Enable now also shows "Change in progress" for up to about 35 minutes (previously 2 minutes) before it can be
resumed.

**2. Strict backend student-data enforcement (JL1, KL1, DL3)** — `backend/core/student_access.py`, `backend/core/auth.py`

In Firebase **emulator mode**, `require_student_data_access` (used by `/api/assessment/generate-questions` and
`/api/assessment/recommend`) now applies the experimental guard's exact decision (`hasActiveAccount`):

| Record / session | Response |
|---|---|
| Missing or malformed record | 403 `ACCOUNT_ACCESS_DENIED` |
| `disabled` | 403 `ACCOUNT_ACCESS_DENIED` |
| `deleting`, `deleted` | 403 `ACCOUNT_DELETED` (as in M3B-3) |
| `active` with `sessionsValidAfter`, and `(auth_time − 1 s) < sessionsValidAfter`, or `auth_time` missing or not an integer | 401 `SESSION_TOO_OLD` (sign in again) |
| `active` without a threshold, or a session after it | allowed |
| Record unreadable (any error) | 503 `ACCOUNT_STATUS_UNAVAILABLE` (fail closed) |

- `AuthenticatedUser` now carries the token's `auth_time` (integer only; never returned to clients — `/api/auth/me`
  still returns only `uid` and `is_admin`). The comparison uses Firebase-issued `auth_time` and the Firestore server
  time of `sessionsValidAfter`; the backend host clock is not involved. The boundary table is the same 14 cases as
  the rules suite (section 14 of the experimental suite).
- Administrators are not exempt (as in the guard). **Production mode is unchanged**: no record is read and the
  authenticated user is returned as before (tested).
- Effect on audit finding **M3**: in the emulator, the refresh token from before Disable is still exchanged after
  Enable (asserted in `test_02` of the new integration module). The resulting ID token keeps the old `auth_time`,
  so the student-data endpoints now refuse it (401 `SESSION_TOO_OLD`) and the guard refuses it (403).
  **`/api/auth/me` still accepts it** (identity only; no student data). M3 is mitigated for student data only and
  remains unverified on real Firebase.

**3. Student self-service deletion (S4, FL6, DL5)** — `backend/routes/account_self_service.py`,
`account_action_service.delete_own_account`, `frontend/src/pages/user/Profile.jsx`, `frontend/src/utils/selfDeletion.js`

- `POST /api/account/delete`, body exactly `{"confirm_uid": "<own uid>"}`. Mounted **only in emulator mode** (404
  otherwise, before any token check). Checks in order: emulator gate (404/503) → `get_current_user` → administrators
  refused (403 `ADMIN_TARGET_FORBIDDEN`) → body read and validated **after** authentication (so the DA7 pattern is not
  repeated: a malformed body without a token answers 401) → `confirm_uid` must equal the token uid (422; checked
  before Firestore is read) → **recent sign-in**: `auth_time` within `RECENT_SIGN_IN_SECONDS = 300` of the server's
  time and at most 5 s in the future (403 `RECENT_SIGN_IN_REQUIRED`) → the access record, exactly as for the
  student-data endpoints, except that the student's own unfinished deletion (`deleting`) may be resumed → the M3B-3
  deletion steps.
- `delete_own_account` runs the same steps, locks, renewals, tombstone and audit as the administrator deletion, with
  the student as the actor. Only an `active` account or the student's own unfinished deletion is accepted (disabled,
  inconsistent, incomplete and unsupported accounts are refused); administrators are refused even if the claim is not
  in the token. Audit records now carry `requestedBy: "student" | "administrator"` for deletions.
- **Recovery:** a partial failure is 503 `OPERATION_INCOMPLETE` with its operation identifier, step and reason. It is
  listed under the administrators' "Incomplete deletions" and resumed there; the student can resume it themselves
  only while they can still sign in (before `disable_auth`).
- **Browser:** `Profile.jsx` no longer imports or calls `deleteDoc` / `deleteUser`. In emulator mode the student
  enters their password; the page re-authenticates (`reauthenticateWithCredential`), refreshes the token, calls the
  endpoint, and signs out and opens `/login` **only after** the server reports `outcome: "completed"`. A failed
  sign-out shows "Your account has been deleted, but this browser could not finish signing out". **Production build
  (no emulators): the page shows "Deleting your account from the app is not available yet. Please contact the
  Route2UniKL administrator…" — the production self-delete is removed (a production-visible change; owner decision
  to confirm).**

**4. Experimental Firestore rules** — `firestore-tests/account-access.experimental.rules` (test-only; never
deployed): the owner's `allow delete` on `users/{uid}` is removed. No browser can delete student documents; deletion
is the backend workflow only. This closes S5/W1 and the browser part of S4 **under the guard**. Production
`firestore.rules` is unchanged and still allows it (a production rules change needs the change procedure in
[FIRESTORE_BASELINE.md](FIRESTORE_BASELINE.md)). `shared-rules-suite.mjs` takes an option so the production suite runs
its 44 tests unchanged and the experimental suite asserts the denial in the same two tests (section 8 and 12).

**5. Smaller fixes:** DL14/DA4 texts corrected in `adminAccountActions.js` (a running lock now says it may still be
running, and that it can be resumed after the server's `resumable_after` time, or about 35 minutes after its last
activity; the "lock not cleared" notes give the real waiting time instead of "two minutes"); the Manage Users
navigation description no longer says "(read-only)"; the stale M3B-3 "not committed" statements in this document are
corrected (`0c3d3b0`).

**Status of findings after M3C**

| Finding | Status after M3C (emulator mode) |
|---|---|
| M1 (lock lease vs Auth calls) | Mitigated: renewal + ownership check before every step, 35-min takeover grace and the stale-operation record check for every operation. Not a fence; residual late-Auth-write race documented and tested (fail closed). |
| M2 (revocation time from the host clock) | Unchanged. The new student-data check does not use the host clock; the recent-sign-in check does (5-minute window, 5 s future skew). |
| M3 (old refresh token after Enable) | Mitigated for student data (backend 401, guard 403); `/api/auth/me` still accepts; unverified on real Firebase. |
| JL1, KL1, DL3 | Closed in emulator mode for the student-data endpoints. `/api/auth/me` and production mode unchanged. |
| S4, FL6, DL5 (unsafe self-delete) | Closed in emulator mode (backend workflow; browser deletion removed from the app). Production: no self-delete in the app; production rules still allow the owner's `users` delete. |
| S5 / W1 | Closed under the experimental rules only. Open in production rules. |
| DL14 / DA4 | Texts corrected; the waiting time itself is unchanged by design (35 minutes). |
| DA7 | Not repeated in the new route; the admin delete route unchanged. |
| L7 (rate limiting) | Open; also applies to the new route. |

**Automated test evidence (26 Nov 2026; all emulator suites on alternative ports through a scratch configuration
outside the repository, because the owner's emulators were running — KL9)**

| Suite | Result |
|---|---|
| Backend unit | 272 tests, `OK` (231 existing, 7 updated for the intended changes; 41 new in `test_account_lifecycle_hardening.py`). After the test-safety follow-up (27 Nov 2026): 283 tests, `OK` (11 new in `test_isolation.py`). After the ML10 fix: 295 tests, `OK` (12 new renewal tests). After the audit A2 correction: 303 tests, `OK` |
| Emulator integration | 80 tests, `OK`, in two consecutive full runs (69 existing, 1 updated; 11 new in `test_account_lifecycle_emulator.py`). A first run had 7 errors from a test-helper name clash in the new module (fixed; no product change). With the isolation guards (27 Nov 2026): one run FAILED (`test_05_concurrent_disable_requests_change_the_account_once`, ML10), the next run 80 `OK`; 0 guard triggers in both. After the ML10 fix: 81 tests (1 new), `OK` in 3 consecutive full runs; the four concurrency tests repeated 10 times, all `OK`; 0 `LOCK_LOST`, 261 contended renewals recovered |
| Frontend unit | 173/173 (161 existing; 12 new: `selfDeletion` 9, `adminAccountActions` 2, `adminNavigation` 1) |
| Firestore rules | 44/44 (production, unchanged rules) and 104/104 (experimental: 100 with two tests now asserting the denial, plus 4 in section 17) |
| Mutation (backend) | 22 of 22 weakened in-memory copies detected (locks, stale checks, self-service, student-data decision, recent sign-in, `auth_time`), in a run with a credential and network guard |
| Mutation (frontend / rules) | 9 of 9 (scratch copies of the helpers) / 2 of 2 (scratch copies of the experimental rules re-allowing the owner's delete) |
| Lint, build | Changed frontend files pass, except the unused `React` import in `Profile.jsx`, which predates M3C (E6; identical in `0c3d3b0`). Production build passed; bundle scan: no Gemini or Ollama reference, only the public Firebase web configuration |

**Test-process incident during the mutation check (recorded truthfully; corrected 27 Nov 2026).**
- *What happened.* A scratch mutation harness (outside the repository, no isolation guard) re-executed the assessment
  route under a mutation that deliberately removed the emulator-only condition of the student-data check. The existing
  `test_auth.py` tests patch only `routes.assessment.initialize_firebase` and `core.auth._ensure_firebase_app`, not
  `services.account_access_service.initialize_firebase`, so the weakened check reached the REAL
  `core.firebase.initialize_firebase()` in production mode. This happened in two harness runs (26 Nov 2026).
- *Confirmed:* a Firebase app was left in the test process afterwards (a later test failed with "a Firebase app already
  exists in this process").
- *Inferred from the code, not observed directly:* in production mode the only way that function creates an app is
  `credentials.Certificate(backend/serviceAccountKey.json)` followed by `firebase_admin.initialize_app`; so the key was
  loaded and the app belonged to the key's project (expected `route2unikl`; the app's project ID was not inspected). The
  code path after it contains only `get()` reads of `account_access/{uid}` for the tests' fake uids (for example
  `student-uid-123`) and no write.
- *Unverified:* whether any read request reached production Firestore. There is no request log; the local DNS cache
  held no Google API entries afterwards, which is inconclusive. It can be neither confirmed nor excluded from the
  available evidence. The owner may check the Firestore usage metrics of `route2unikl` for 26 Nov 2026.
- *Root cause:* test isolation relied only on per-test patches of the specific Firebase references each code path
  normally uses; nothing at test-process level prevented a production credential, app or network request, so a code
  change (or mutation) that took an unpatched path could reach production.
- *Persistent safeguards (27 Nov 2026), `backend/tests/isolation.py`, installed by `backend/tests/__init__.py` (unit
  mode) and `backend/integration_tests/__init__.py` (emulator mode) before any test module is imported:*
  `firebase_admin.credentials.Certificate` and `ApplicationDefault` and `google.auth.default` raise (no key, no
  Application Default Credentials); `firebase_admin.initialize_app` refuses the production project, an app without an
  explicit credential and, in emulator mode, any non-`demo-` project; Python socket connections and name lookups are
  loopback-only; the process refuses to start with `GOOGLE_APPLICATION_CREDENTIALS` set, and the integration package
  refuses to load unless both emulator hosts are loopback and the project is a `demo-` project. Test patches restore
  these guards, never the real functions. Any harness that loads the suite through the `tests` package inherits them.
  Limit: gRPC (Firestore client) uses its own sockets, not covered by the socket guard; the credential and app guards
  still prevent any production credential or app.
- *Verification without contacting production:* `backend/tests/test_isolation.py` (11 tests when added; 19 after the audit A2 correction) first asserts that every
  guard is in place, then shows that the key cannot be loaded (the key file is never opened), ADC is refused, no app for
  `route2unikl` can be created, non-loopback lookups and connections (including `requests`) are refused before any
  packet, loopback still works, and the incident path (production-mode initialisation reached from the student-data
  check with no test patch, no mutation) now fails closed with 503 `ACCOUNT_STATUS_UNAVAILABLE` and leaves no app. In a
  full unit run, guard triggers were attributed per test: only `test_isolation.py` triggered them (no existing test
  reaches a guarded path). The mutation harness was not re-run after the incident beyond the guarded run above.

**Manual browser verification plan (owner; emulator mode only; one step at a time).** Never save results in the app
(DL15, DA1): create fictional `results`/`ai_assessments` documents with the emulator REST helpers in section L. Do not
open `/ai-assessment`.

| # | Check | Expected |
|---|---|---|
| C1 | Student signed in; administrator disables the account | Student pages lose data access; Disable completes; audit `completed` |
| C2 | Administrator enables; the student's old tab is used without signing in again | Firestore reads refused; student must sign in again; a fresh sign-in works |
| C3 | Manage Users navigation | Description no longer says "(read-only)" |
| C4 | Profile → Delete Account → Cancel | Nothing changes; no request sent |
| C5 | Profile → wrong password | "Password not accepted … Nothing was changed"; account intact |
| C6 | Profile → correct password → Delete my account permanently | Signed out, login page; sign-in with the old password fails; administrator: account gone from Manage Users, access state "Deleted", audit `requestedBy: student` |
| C7 | Same email registers again | A new account is created (new uid); the old tombstone unchanged |
| C8 | Administrator account opens its own Profile (if reachable) and tries to delete | Refused: "Not available for administrators" |
| C9 | A disabled-record student (Disable interrupted, as in K) tries to delete | Refused: "Your account can't be deleted here"; nothing changes |
| C10 | Optional: incomplete self-deletion. It cannot be induced from the browser; it is covered by automated tests (unit, and integration `test_09`). Skip unless the owner wants a guided failure injection | If performed: listed under "Incomplete deletions"; the administrator resumes it; completed |
| C11 | Production build or dev server without `VITE_USE_FIREBASE_EMULATORS=true` (inspect only; do not sign in to production). Since M3D-0B.1 (section O), production needs `VITE_ROUTE2UNIKL_ENV=production` and the owner's approval; without a selector only the configuration error page appears | Profile shows the "not available yet" message; no delete button |

**Limitations**

| # | Limitation | Type | Status |
|---|---|---|---|
| ML1 | Firebase Authentication writes are not fenced; a late Auth write after lease + grace can leave the account `inconsistent` (fail closed; Disable repairs it). | Residual race (M1) | Open; production evidence needed (M3D) |
| ML2 | After a crash, a Disable/Enable now blocks the account for up to about 35 minutes (was 2) before it can be resumed. | Usability (by design) | Accepted for the emulator; review with monitoring |
| ML3 | `/api/auth/me` and the Admin endpoints do not consult the access record; `/api/auth/me` accepts a refreshed old session after Enable (M3). | Boundary | Open |
| ML4 | The recent-sign-in check uses the backend host clock (5-minute window). | Design constraint (M2-like) | Open; synchronised clock required in production |
| ML5 | A student whose self-deletion stops after `disable_auth` cannot resume it; an administrator must (Incomplete deletions). No notification exists. | Recovery dependency | Open; monitoring needed |
| ML6 | No rate limiting on `/api/account/delete` (L7). Password re-authentication happens in the browser against Firebase Authentication. | Abuse protection | Open; required before production |
| ML7 | Production app has no self-delete; production rules still allow the owner's `users` delete (S5/W1 in production). | Production gap | Owner decision: keep as is until the production migration, or change rules via the change procedure |
| ML8 | No rendered-component tests for `Profile.jsx` (E4). | Test-coverage gap | Open; owner browser plan above |
| ML9 | Emulator results are not production evidence (KL8). | Test process | Recorded |
| ML10 | **Defect found 27 Nov 2026; fixed in the working tree on 27 Nov 2026 (not committed).** `_renew_lock` treated a Firestore contention abort (`Aborted`) like a lost lock; since M3C renews Disable/Enable locks too, simultaneous requests could stop the legitimate operation with `LOCK_LOST` before any change (observed once in 4 full integration runs). **Root cause confirmed** with an emulator probe (isolation guards active): when six requests create the same lock at once and the winner renews immediately, the winner's conditional update was `Aborted` in 68 of 80 trials, and every time the lock was still the winner's with its update time unchanged (write not applied, ownership intact). **Fix:** `FailedPrecondition`/`NotFound` stay an immediate `LOCK_LOST` (genuine change of ownership); `Aborted` re-reads the lock and retries with the same precondition only while it is verified to be this operation's (`operationId`, `running`) and unchanged (update time), at most 4 attempts with 0.05/0.1/0.2 s backoff, then `LOCK_CONTENTION` (recorded, resumable); any other error is an unknown outcome resolved by one re-read (this attempt's lease stored → renewed; unchanged → `STORE_UNAVAILABLE`, no retry; otherwise `LOCK_LOST`); an unreadable lock → `STORE_UNAVAILABLE`; lease + grace already passed → `LEASE_EXPIRED` (recorded, resumable). Nothing is written without the precondition and nothing is taken over. **Evidence:** 12 deterministic unit tests (9 of them fail against the previous renewal); emulator test `test_12_lock_renewal_survives_simultaneous_lock_requests`; 3 full integration runs (81 `OK` each) and 10 repeats of the four concurrency tests (all `OK`): 0 `LOCK_LOST`, 0 exhausted retries, 261 contended renewals retried successfully. Emulator only; not verified on real Firebase. Residual: release, mark-incomplete and give-back writes of the lock are not retried (a contended release is reported as `lock_released: false`; not observed in these runs) | Correctness (spurious incomplete) | Resolved in emulator testing (working tree); production behaviour unverified |

**Production blockers added by M3C** (none implemented; each needs separate approval): mounting
`/api/account/delete` in production mode (with rate limiting, HTTPS/CORS and monitoring of incomplete deletions);
enabling the strict student-data check in production (requires the backfill, FL5, and production registration of
records, JL2); the production rules change removing the owner's `users` delete; a production check of M1, M3 and the
recent-sign-in clock assumption. Everything listed under "Production blockers" in section L still applies.

**Owner browser walkthrough (27 Nov 2026; local emulators; owner-reported): completed with partial coverage.**
Mapping of the owner's 19 checkpoints onto the planned checks C1–C11:

| Plan | Classification | Evidence (owner-reported, 27 Nov 2026) and limits |
|---|---|---|
| C1 Disable a signed-in student | **Partially verified** | S3 was signed in on Profile; the administrator disabled S3; navigating to Dashboard in the student's window signed the student out (checkpoints 1–3). A browser logout is **not** independent proof that the Firestore rules rejected the old token; the Disable audit record was not checked. |
| C2 Enable; the old session | **Partially verified** | The account returned to Active (4); the signed-out browser stayed signed out (5); a fresh sign-in reached Profile (6). Old ID tokens and refresh tokens after Enable were **not** exercised manually (automated coverage: `test_02` of `test_account_lifecycle_emulator.py`, `test_01` of `test_account_actions_emulator.py`). |
| C3 Manage Users description | **Verified** | The description reflects the available account actions (18). |
| C4 Delete Account, then Cancel | **Not verified** | Not reported. |
| C5 Wrong password | **Verified** | The incorrect password was rejected (8); an independent Auth emulator lookup confirmed the account still existed (9). |
| C6 Self-deletion with the correct password | **Verified, with evidence limits** | The permanent-deletion warning and password confirmation were shown (7); deletion succeeded, signed the student out and opened Login (10); an independent Auth lookup confirmed the account was deleted (11); independent Firestore REST checks found `users/{uid}`, `results/{uid}` and `ai_assessments/{uid}` absent (12); tombstone `state=deleted`, version 7 (13); audit `operation=delete`, `requestedBy=student`, `outcome=completed`, actor uid = target uid (14). **Limits:** `results/{uid}` and `ai_assessments/{uid}` were already absent before the deletion, so their removal was **not** demonstrated manually (automated tests cover it); "gone from Manage Users" and "the old password is refused" were not reported separately. |
| C7 Re-registration with the same email | **Verified** | Succeeded with a new uid (15); the deleted uid kept its tombstone (16); the new account shows Active in User Details (17). |
| C8 Administrator self-deletion | **Not verified manually** | The administrator has no Profile page (19). The backend refusal is covered by automated tests only (unit route tests; integration `test_07`). |
| C9 Disabled-record student tries to delete | **Not verified manually** | Automated tests only (unit route tests; integration `test_08`). |
| C10 Incomplete self-deletion and recovery | **Not verified manually** | Automated tests only (unit; integration `test_09`); concurrency likewise automated only. |
| C11 Production build shows "not available yet" | **Not verified manually** | The final audit inspected a production build (`DEV` false, emulator flag undefined, message present): build/code evidence, not a manual check. |

**Not demonstrated manually:** Firestore rejection of an old token; old-token or refresh-token behaviour after Enable;
concurrency and incomplete-operation recovery; removal of existing `results`/`ai_assessments` documents; the backend
refusal of administrator self-deletion; the production Profile restriction.

**Final post-implementation security audit (27 Nov 2026, read-only): PASS WITH LIMITATIONS.** No Critical or High
findings. M3C is acceptable only as a local-emulator development milestone; at the time of the audit it was
**IMPLEMENTED BUT UNCOMMITTED** (committed afterwards as `55c9d06`), and it is **not production-ready**. ML10 is resolved in local-emulator testing and **not verified on real Firebase**.

| # | Severity | Finding | Status |
|---|---|---|---|
| A0 | Medium | The possible production read from the 26 Nov 2026 mutation-check incident: a Firebase app initialisation in the test process is **confirmed**; loading `backend/serviceAccountKey.json` is **inferred** from the code path; any production Firestore read is **unverified** (only `get()` reads on that path; no write). | Open (evidence gap, not a code defect). Owner may check, read-only, the service-account key's activity in the Google Cloud console and the Firestore usage metrics of `route2unikl` for 26 Nov 2026 |
| A1 | Low | Documentation still described browser verification as not performed and recorded no audit result. | **Resolved** 27 Nov 2026 (this update) |
| A2 | Low | Four test modules (`tests/test_auth.py`, `tests/test_firebase_config.py`, `tests/test_account_access_service.py`, `integration_tests/test_auth_emulator.py`) could be executed directly without the guards; direct key loaders (`google.oauth2.service_account`, `google.auth.load_credentials_*`) were not intercepted; gRPC sockets are not covered by the socket guard. | **Resolved** for direct execution and the direct key loaders (27 Nov 2026; see below). **Remains (documented limit):** gRPC opens its own sockets; the credential and app guards still prevent any production credential or app |
| A3 | Low | Release, mark-incomplete and give-back writes of a lock are not retried on contention; a contended release is reported as `lock_released: false` and leaves "in progress" for ~35 minutes. Not observed. | Open (accepted for the emulator milestone) |
| A4 | Low | A lock renewal with an unknown outcome can land after the operation stopped; the lock then stays "running" for ~35 minutes. Fails closed. | Open (accepted) |
| A5 | Low | Self-deletion: the route checks the session against `sessionsValidAfter` before the lock; the service re-checks the account state under the lock, not the session. An administrator Disable + Enable inside that window would not stop it (own account, sign-in within 5 minutes). | Open (accepted) |
| A6 | Info | A student who can still sign in can finish a deletion an administrator started; that resume is audited as `requestedBy: student`. | Open (accepted) |
| A7 | Low (pre-existing) | `Profile.jsx` profile fetch has no error handling; a refused read leaves "Loading Profile…". | Open (outside M3C) |
| A8 | Info | The recent-sign-in check accepts any sign-in within 5 minutes and uses the backend host clock (ML4). | Open (accepted) |
| A9 | Low (pre-existing, E6) | Unused `React` import in `Profile.jsx`. | Open (outside M3C) |

**A2 correction (27 Nov 2026).** `tests/isolation.require_guards()` fails closed unless the guards are in place
(in emulator mode for integration modules). The four modules now import the `tests` (or `integration_tests`) package and
call it right after their `sys.path` set-up, before any Firebase, Google or application import; an integration module
executed outside the emulator environment is refused by the package's existing checks. The guards also refuse the direct
key loaders `google.oauth2.service_account.Credentials.from_service_account_file` / `from_service_account_info` and
`google.auth.load_credentials_from_file` / `load_credentials_from_dict`. Regression coverage (`tests/test_isolation.py`,
8 new tests, 19 in all): every test module installs the guards at module level and never imports `main`; the four
audited modules do so before any Firebase, Google or application import; no module captures the real credential
functions by name; each of the 16 test modules, executed as a fresh direct execution (its own folder first on
`sys.path`), verifies the guards first (stopping as UNGUARDED, without any attempt, if missing), then has the key,
the direct loaders, a `route2unikl` app and production initialisation refused, with no app created; integration
modules are refused without emulator settings, with the production project or a non-loopback host; a set
`GOOGLE_APPLICATION_CREDENTIALS` refuses direct execution. The same probe run against the HEAD versions of the four
modules reported UNGUARDED for each (the original gap, reproduced without any attempt). Running `python
tests/test_auth.py`, `tests/test_firebase_config.py` and `tests/test_account_access_service.py` directly: 26, 31 and
23 tests `OK`; `python integration_tests/test_auth_emulator.py` without the emulators: refused (IsolationError);
inside `firebase emulators:exec`: 14 tests `OK`.

| Suite (27 Nov 2026; guards active; scratch emulator ports) | Result |
|---|---|
| Backend unit | 303 `OK` after the A2 correction (295 at the audit); guard triggers only in `test_isolation.py`; no Firebase app left |
| Emulator integration | 81 `OK` (audit run, and twice after the A2 correction); `test_auth_emulator.py` executed directly under the emulators: 14 `OK` |
| ML10 concurrency (audit) | The four concurrency tests repeated 10 times: 10 of 10 `OK`; 0 `LOCK_LOST`; 187 contended renewals recovered; 0 exhausted |
| Frontend unit | 173/173 (audit; frontend unchanged since) |
| Lint of the changed frontend files | One error: the pre-existing unused `React` import in `Profile.jsx` (A9/E6) |
| Production build | Passed (audit); no AI-provider reference in the bundle |
| Firestore rules | 44/44 production; 104/104 experimental (audit; rules unchanged since) |
| Skipped | None. No mutation experiment was re-run; no production request; no credential loaded |

**Remaining production blockers:** Mounting the account-action and self-deletion routes in production with rate limiting, HTTPS/CORS and monitoring of
incomplete operations (L7, ML6); the access-record backfill (FL5) and production registration that creates records
(JL2); the `auth_time` canary and guard deployment (FL1, FL2); the production rules change removing the owner's
`users` delete (S5/W1, DL4); real-Firebase evidence for M1/ML1, M2, M3 (including `/api/auth/me`), ML10 and the clock
assumption (ML4); retention (DL6) and administrator-claim control (DL1); S1, S7, S8, S10, S11; the owner's decision D9
on the production Profile restriction.

### N. M3D-0A — Backend Firebase Environment Isolation (Committed and Pushed)

> **Status (29 Nov 2026): COMMITTED AND PUSHED as `44991cb` (parent `55c9d06`); staging preparation only.**
> Implemented and tested on 27 Nov 2026. Frontend isolation followed in M3D-0B.1 (section O).
> No staging project exists. Production `firestore.rules`, `firebase.json`, the frontend and the account-lifecycle
> routes are unchanged. The production key's project compatibility is UNVERIFIED (L6).

**Purpose.** Prepare the backend for a future, separate staging project without any risk of reaching the wrong
Firebase project: explicit modes, strict project identity, and staging credentials outside the repository.

**Modes** (`backend/core/firebase.py`; `ROUTE2UNIKL_FIREBASE_MODE` is **required**, M3D-0A.2):

| Mode | Use | Requirements | Refused |
|---|---|---|---|
| `emulator` | Day-to-day development and tests (local Firebase emulators) | `ROUTE2UNIKL_EMULATOR_PROJECT_ID` = a `demo-` project (`demo-route2unikl`); `FIREBASE_AUTH_EMULATOR_HOST` and `FIRESTORE_EMULATOR_HOST` = loopback `host:port` (`127.0.0.1:9099`, `127.0.0.1:8080`); anonymous emulator credential | `GOOGLE_APPLICATION_CREDENTIALS`; a conflicting `GOOGLE_CLOUD_PROJECT` / `GCLOUD_PROJECT`; the staging-only settings |
| `staging` | A future, separate real project with fictional accounts (**not available yet**) | `ROUTE2UNIKL_STAGING_PROJECT_ID` = a valid project ID that is neither `route2unikl` nor `demo-…`; `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH` = an absolute path that resolves outside this repository; the key's `project_id` must equal the staging project | Every emulator setting; `GOOGLE_APPLICATION_CREDENTIALS`; a conflicting Google project. Enables **no** account-lifecycle feature |
| `production` | The existing project `route2unikl` (**owner-authorized start only**) | `backend/serviceAccountKey.json`, whose `project_id` must be exactly `route2unikl` | Every emulator setting; the staging-only settings; a conflicting Google project |

- **Fail closed:** a missing, blank (empty or whitespace-only) or invalid value (including different capitalisation
  or surrounding spaces) raises `FirebaseConfigError` before anything else. The backend still starts, but
  Firebase is not initialised, no key is read, no lifecycle route is mounted, and every authenticated endpoint
  returns 503 (`get_current_user` cannot verify the token). There is no fallback to any mode.
- **Identity before initialisation:** for `production` and `staging`, the key's `project_id` is read and compared
  with the expected project **before** `credentials.Certificate` and `firebase_admin.initialize_app`; the running
  app's project is compared again afterwards. Error messages name variables only (no paths, project values or key
  contents).
- **Lifecycle unchanged:** Disable/Enable, Delete, self-deletion, backend registration and the strict student-data
  check remain emulator-only (their gates compare the mode with `emulator`).
- **Test isolation:** `core.firebase.read_service_account_project_id` is blocked in every test process
  (`backend/tests/isolation.py`); tests mock it. The real reader is exercised only on synthetic files.

**Startup.** Day-to-day (emulator; from `backend/`, in a new PowerShell window):

```powershell
# From backend/, in a NEW PowerShell window (values set with $env: persist for the whole session)
$env:ROUTE2UNIKL_FIREBASE_MODE = 'emulator'
$env:ROUTE2UNIKL_EMULATOR_PROJECT_ID = 'demo-route2unikl'
$env:FIREBASE_AUTH_EMULATOR_HOST = '127.0.0.1:9099'
$env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8080'
.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Production (**owner-authorized only**, never the default development command):

```powershell
# OWNER-AUTHORIZED ONLY: connects to the production Firebase project route2unikl.
# From backend/, in a NEW PowerShell window. Clears any emulator or staging setting, which production refuses.
Remove-Item Env:ROUTE2UNIKL_EMULATOR_PROJECT_ID, Env:FIREBASE_AUTH_EMULATOR_HOST, Env:FIRESTORE_EMULATOR_HOST, Env:ROUTE2UNIKL_STAGING_PROJECT_ID, Env:ROUTE2UNIKL_SERVICE_ACCOUNT_PATH -ErrorAction SilentlyContinue
$env:ROUTE2UNIKL_FIREBASE_MODE = 'production'
.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Staging has no start command until a staging project exists (M3D-1).

**Automated results.** M3D-0A automated results (27 Nov 2026; mocks and synthetic values only; test-isolation guards active; no Firebase connection, no credentials read): backend unit tests 335 passed; configuration tests (`test_firebase_config.py`) 61 passed; isolation tests (`test_isolation.py`) 21 passed; emulator integration tests 81 passed; direct emulator authentication tests (`test_auth_emulator.py` run directly) 14 passed. The full M3D-0A security review (read-only) returned PASS WITH LIMITATIONS; L1 was
then fixed (M3D-0A.2).

**Limitations**

| # | Status | Limitation |
|---|---|---|
| L1 | **Resolved (M3D-0A.2)** | An unset mode used to mean production. `ROUTE2UNIKL_FIREBASE_MODE` is now required; missing, blank or invalid values are refused |
| L2 | Open (Low, tests only) | A mutation harness that re-executes `core/firebase.py` would restore the real key-project reader in that process; `credentials.Certificate` and app creation stay blocked. Any harness must re-install or re-check the guards after re-executing a module |
| L3 | Open (Info) | The staging key-path check recognises only this repository: another clone of it, or a hard link into it, is not detected |
| L4 | Open (Info) | A key file swapped between the identity read and `credentials.Certificate` is caught only by the post-initialisation project check |
| L5 | Open (Info) | Production refuses a conflicting `GOOGLE_CLOUD_PROJECT` / `GCLOUD_PROJECT`; `GOOGLE_APPLICATION_CREDENTIALS` is still allowed (and ignored) in production and refused in staging |
| L6 | **Open: UNVERIFIED** | Whether `backend/serviceAccountKey.json` belongs to `route2unikl`. Not checked (that would require reading the key). If it does not, a production start refuses to initialise Firebase (fails closed, 503). Only an owner-authorized production start can settle it |

**Files (committed in `44991cb`, 6 files):** `backend/core/firebase.py`, `backend/tests/isolation.py`, `backend/tests/test_firebase_config.py`,
`backend/tests/test_isolation.py`; documentation (M3D-0A.3): `CLAUDE.md`, `docs/PROJECT_STATUS.md` (and the untracked
`HANDOFF.md`).

### O. M3D-0B.1 — Frontend Firebase Environment Isolation (Committed and Pushed)

> **Status (29 Nov 2026): COMPLETED, COMMITTED AND PUSHED as `ebaa089` (parent `44991cb`; `feat(firebase): enforce frontend
> environment isolation`; 10 files); local and remote level (0 ahead / 0 behind). M3D-0B.2: Step 2a committed and
> pushed (section P, `5adbd33`); Steps 2b–2d not started.** No staging or production Firebase deployment occurred; staging is
> neither enabled nor verified.
> No staging project exists. The backend, `firestore.rules`, `firebase.json`, registration, login, Profile and the
> account-lifecycle code are unchanged. Security audit (read-only, 29 Nov 2026): PASS WITH LIMITATIONS; L-A corrected
> afterwards.

**Purpose.** Prevent the React app from initialising Firebase with the wrong project: an explicit environment, validated
before Firebase is initialised, with the staging configuration kept apart from the production configuration.

**Environments** (`frontend/src/utils/firebaseEnvironment.js`; `VITE_ROUTE2UNIKL_ENV` is **required**):

| Environment | Use | Firebase configuration | Refused |
|---|---|---|---|
| `emulator` | Day-to-day development (Vite dev server only) | The fixed demo configuration (`demo-route2unikl`, placeholder key and app ID), the Authentication emulator on `127.0.0.1:9099` and the Firestore emulator on `127.0.0.1:8080`, unchanged since P1-B2B/C. Values in `frontend/.env` are ignored | A build (`DEV` not `true`); `VITE_USE_FIREBASE_EMULATORS` other than exactly `true`; any staging variable |
| `staging` | A future, separate real project (**not available yet**) | Only `VITE_STAGING_FIREBASE_API_KEY`, `_AUTH_DOMAIN`, `_PROJECT_ID`, `_STORAGE_BUCKET`, `_MESSAGING_SENDER_ID` and `_APP_ID` (all required), checked against the intended project `VITE_ROUTE2UNIKL_STAGING_PROJECT_ID` | `route2unikl` or a `demo-` project (intended or effective); an effective project different from the intended one; another project's auth domain or bucket; an app ID of another project number; any value equal to a production `VITE_FIREBASE_*` value; `VITE_USE_FIREBASE_EMULATORS` (any value) |
| `production` | The real project `route2unikl` (**owner-authorized start only**) | The six `VITE_FIREBASE_*` values from `frontend/.env`; the project ID exactly `route2unikl` | `VITE_USE_FIREBASE_EMULATORS` (any value); any staging variable; a missing or blank value |

- **Fail closed:** a missing, empty or invalid selector (exact match only: no trimming or case-folding) and every
  refusal above stop before the Firebase SDK is called. `auth` and `db` are `null`, and `main.jsx` renders only the
  "Route2UniKL cannot start" page (`frontend/src/components/FirebaseConfigurationError.js`) instead of the app, so no
  route, signed-in or not, is rendered. Messages name variables, never values.
- **Vite `.env` inheritance:** Vite loads `.env` in every mode and lets `.env.[mode]` override it key by key, so a
  staging build would inherit any production `VITE_FIREBASE_*` value that `.env.staging` does not override. Staging
  therefore never reads `VITE_FIREBASE_*`: a missing staging value is an error, never a production fallback, and a
  `.env.staging` that uses the production names is refused.
- **Firebase SDK failures (L-A, corrected):** if `initializeApp`, `getAuth`, `getFirestore` or an emulator connector
  throws or returns no client, or the app reports another project, Firebase counts as not initialised: a fixed, generic
  message (the SDK's own text is never shown, logged or attached), no `auth` or `db`, a best-effort `deleteApp` of the
  partly created app, and the error page instead of the app. There is exactly one `initializeApp` call, with the
  validated configuration: no retry and no fallback to another project.
- **Single creation point:** only `frontend/src/firebase.js` imports the SDK's app and client factories; a source-scan
  test (aliases, namespace, default and dynamic imports, re-exports, `require`) enforces it.
- **Unchanged behaviour:** `useEmulators` is true only in emulator mode, so staging and production use the existing
  production code paths (browser registration, no login access probe, Profile "not available yet"). No account-lifecycle
  feature is enabled in staging by the frontend or the backend (the backend gates remain emulator-only). The API base
  URL is still `http://localhost:8000` (M3D-0B.2 scope).

**Startup.** Day-to-day (emulator; from `frontend/`):

```powershell
# From frontend/, in a NEW PowerShell window
$env:VITE_ROUTE2UNIKL_ENV = 'emulator'
$env:VITE_USE_FIREBASE_EMULATORS = 'true'
node .\node_modules\vite\bin\vite.js --host=127.0.0.1 --port=5173 --strictPort
```

Open `http://127.0.0.1:5173`; the "Running in emulator mode" banner must appear. `$env:` values apply only to that
PowerShell window and to processes started from it after they were set. A running Vite server keeps the values it
started with, so stop and restart it after changing any of them. `--strictPort` keeps Vite on port 5173, the only port
the backend's CORS allows. Never set `VITE_ROUTE2UNIKL_ENV` in `frontend/.env`: it is loaded in every mode and would
become a silent default.

Production (**owner-authorized only**, never the default development command):

```powershell
# OWNER-AUTHORIZED ONLY: the browser connects to the production Firebase project route2unikl.
# From frontend/, in a NEW PowerShell window. Clears the emulator flag and any staging setting, which production refuses.
Remove-Item Env:VITE_USE_FIREBASE_EMULATORS, Env:VITE_ROUTE2UNIKL_STAGING_PROJECT_ID, Env:VITE_STAGING_FIREBASE_* -ErrorAction SilentlyContinue
$env:VITE_ROUTE2UNIKL_ENV = 'production'
node .\node_modules\vite\bin\vite.js --host=127.0.0.1 --port=5173 --strictPort
```

No emulator banner appears in production. This start has not been run since M3D-0B.1, and whether `frontend/.env`
passes the production checks is unverified (its values were not read). Staging has no start command until a staging
project exists (M3D-1). A build (`npm run build`) needs `VITE_ROUTE2UNIKL_ENV` set in the terminal; without it the build
succeeds but the bundle shows only the error page (L-B).

**Automated evidence** (29 Nov 2026; synthetic values and a mocked Firebase SDK only; no Firebase connection; `.env`
values not read):

| Check | Result |
|---|---|
| Frontend unit tests (`node --test "src/**/*.test.js"`) | 225/225 passed: `firebaseEnvironment` 53, `firebaseEmulator` 3, `FirebaseConfigurationError` 4 (rendered with `react-dom/server`); the other suites unchanged |
| Mutation testing (scratch copies of `frontend/src`) | 18 of 18 weakenings detected for the initial implementation; after the L-A correction, 21 of 21 (16 new: SDK-failure handling, exports, error page, aliased SDK import) |
| Lint of the changed files | Passed. Project-wide lint unchanged (21 errors, 2 warnings in untouched files, E6) |
| Production build (`vite build` into temporary directories outside the repository, deleted afterwards) | Initial implementation: 2 builds passed. **After the L-A correction (B14, 29 Nov 2026): 2 builds passed again**, with the full unit suite (225/225) and the changed-file lint re-run alongside: with `VITE_ROUTE2UNIKL_ENV=production` (inlined as `production`) and without the selector (inlined as `undefined`, so the bundle shows only the configuration error page at runtime; L-B). Inspection of both bundles (variable names and counts only; no configuration value printed): the Firebase environment validation and the SDK-failure handling (generic message, error page, `deleteApp`) are present; the emulator flag and every staging variable are undefined; no secret-like material was found (no private keys, service-account fields, provider tokens or provider-key variable names; one Google-API-key-shaped string, consistent with the public Firebase web API key only). Neither bundle was launched, and no Firebase service was contacted |

**Browser evidence** (owner-reported, 29 Nov 2026, emulator mode):

| # | Check | Result |
|---|---|---|
| B1 | Dev server without `VITE_ROUTE2UNIKL_ENV` | PASS: the Firebase configuration error page is shown |
| B2 | Dev server on port 5174 with the emulator selector | PASS: loads with the emulator banner |
| B3 | Dev server on port 5173, restarted with the explicit selector | PASS: loads with the emulator banner |
| B5 | Emulator frontend after the SDK error-handling correction (L-A) | PASS: loads |
| B6 | Existing student S3 signs in | PASS |
| B7 | A fictional student registers | PASS |
| B8 | The new student's Dashboard | PASS |
| B9 | Student Profile shows the Delete Account option | PASS |
| B10 | Administrator signs in and opens the Dashboard | PASS |
| B11 | Manage Users lists the new student as Active | PASS |

**Network observation** (owner-reported, 29 Nov 2026, emulator mode, browser developer tools during one inspected page
reload): the Firebase Authentication request's remote address was `127.0.0.1:9099`; Firestore requests went to the
local emulator at `127.0.0.1:8080`; no requests to `firestore.googleapis.com`, `identitytoolkit.googleapis.com` or
`securetoken.googleapis.com` were observed. This evidence applies only to that inspected browser session and those
requests; it does not show that every execution path is isolated.

No B4 result was recorded. **Not verified in this milestone:** network isolation beyond the one inspected session (for
example the requests of the error page, B1, and of other pages and flows); student deletion, Admin Disable/Enable and
account recovery (not retested); production and staging frontend starts; a built bundle in the browser.

**Findings** (security audit, 29 Nov 2026: PASS WITH LIMITATIONS; no Critical, High or Medium finding in M3D-0B.1 itself):

| # | Status | Finding |
|---|---|---|
| L-A | **Resolved** | A Firebase SDK error after validation left a blank page. It is now caught: generic error page, no client, no retry or fallback (above) |
| L-B | Open (Low) | A build without the selector succeeds but produces an unusable bundle (the check runs only in the browser). **Must be addressed before any hosting or deployment** (build-time validation) |
| L-C | Open (Low) | Production validation is incomplete: only the project ID is pinned to `route2unikl`; the API key, auth domain, bucket and app ID are not tied to it, so a foreign value under the production names would be accepted |
| L-D | Open (Low) | Staging compatibility is unverified (no staging project): the required storage bucket, the web app ID format, the sender/app-ID match and the refusal of custom auth domains could reject a real staging configuration (it would fail closed). Re-check in M3D-1 |
| L-E | Open (minor; partly resolved) | Resolved with L-A: aliased-import source scan, SDK-failure tests, export tests, rendered error page. Remaining: the leak check skips values shorter than 6 characters; Vite's real `.env` merge is simulated, not exercised; `firebase.js` and `main.jsx` are checked through their source only; no browser-level render test |
| P-1 | Open (Medium, pre-existing; outside M3D-0B.1; S12) | `frontend/index.html` loads `https://docs.opencv.org/4.10.0/opencv.js` without an integrity check. It came with the old OCR feature (`326aad5`) and appears unused. A third-party script runs with full access to the page and its Firebase sign-in state. Needs a separate security review and resolution **before any staging deployment** |
| I-1 | Info | "Emulator only in the dev server" relies on Vite's `DEV`, which follows `NODE_ENV`: `NODE_ENV=development vite build` can produce an emulator-mode build (loopback and demo only) |
| I-2 | Info | Frontend and backend modes are not cross-checked; the backend's token project checks reject mismatches. `API_BASE_URL` is hard-coded (M3D-0B.2) |
| I-3 | Info | The backend's CORS allows only port 5173, so backend calls fail from another port (B2 ran on 5174); `--strictPort` prevents a silent port change |
| I-4 | Info | Production web-configuration values are inlined into emulator and staging bundles (pre-existing; public by design; used for the mixed-value check) |
| I-5 | Info | The post-initialisation project check is defensive; with the real SDK a conflicting app throws instead, which L-A now handles |
| I-6 | Info | `.env.local` is loaded in every mode: staging variables placed there would block emulator and production starts (fail closed) |

**Files (committed in `ebaa089`, 10 files):** modified `frontend/src/firebase.js`, `frontend/src/main.jsx`, `frontend/src/utils/firebaseEmulator.js`,
`frontend/src/utils/firebaseEmulator.test.js`; new `frontend/src/utils/firebaseEnvironment.js`,
`frontend/src/utils/firebaseEnvironment.test.js`, `frontend/src/components/FirebaseConfigurationError.js`,
`frontend/src/components/FirebaseConfigurationError.test.js`; documentation: `CLAUDE.md`, `docs/PROJECT_STATUS.md` (and the
untracked `HANDOFF.md`).

### P. M3D-0B.2 Step 2a — Frontend Capability Separation (Committed and Pushed)

> **Status (30 Nov 2026): COMMITTED AND PUSHED as `5adbd33`** (parent `ebaa089`; `feat(firebase): separate frontend
> account capabilities`; 9 files; local and remote level). M3D-0B.2 is **not complete**: Steps 2b
> (backend environment endpoint), 2c (frontend/backend environment agreement) and 2d (documentation in `CLAUDE.md` and
> `HANDOFF.md`) and all staging integration are deferred. Not staging-ready. No staging project exists. The backend,
> `firestore.rules`, `firebase.json` and the admin pages are unchanged.

**Purpose.** Separate the Firebase SDK's emulator connection from account-management behaviour. Before Step 2a, one flag
(`useEmulators`) chose the SDK connection, backend registration, the login access probe and student self-deletion.

**Capabilities** (`frontend/src/utils/environmentCapabilities.js`; derived in `firebase.js` from the validated
`firebaseEnvironment`; frozen; exact own-key lookup, no fallback):

| Environment | backendRegistration | browserRegistration | loginAccessProbe | studentSelfDeletion | adminAccountActions |
|---|---|---|---|---|---|
| `emulator` | true | false | true | true | true |
| `staging` | false | false | false | false | false |
| `production` | false | true | false | false | false |
| missing, unknown or invalid | false | false | false | false | false |

- `useEmulators` now only connects the SDK to the emulators: it is no longer exported from `firebase.js`, and no other
  file uses it.
- **Registration:** `registrationPlan()` gives exactly one path (`backend`, `browser`) or `unavailable` (also for
  contradictory or non-boolean capabilities). `Register.jsx` refuses an unavailable plan first, shows a fixed message and
  disables the submit button; `registerWithPlan()` (`registrationApi.js`) calls only the dependencies of the selected plan.
  Staging and invalid environments reach no backend registration, no `createUserWithEmailAndPassword` and no profile write.
- **Login:** the access probe runs only through `shouldProbeAccountAccess()` (emulator students; never administrators).
- **Profile:** self-deletion is shown only where it is a capability, and the capability check is the first statement of
  `handleDeleteAccount`, before re-authentication or any request.
- **Admin account actions:** the capability is defined but **not used by any page** until Step 2c; the admin pages still
  rely on the backend (routes mounted only in emulator mode, `require_local_emulator`, `require_admin`).

**Automated evidence** (29 Nov 2026; mocks and synthetic values only): frontend unit tests 264/264; lint of the eight
changed files passed with zero warnings (the unused `React` imports in `Register.jsx` and `Profile.jsx` were removed,
reducing project-wide E6 to 19 errors and 2 warnings); 34 of 34 mutations executed and detected; two scratch production
builds passed (production selector and missing selector; bundles not launched; no secret-like material).

**Browser evidence** (owner-reported, emulator mode): registration through the backend passed; student login passed;
the student Profile shows the Delete Account button; administrator login and the Admin Dashboard passed; Manage Users
lists the test account as Active. No destructive test was performed: self-deletion, Disable/Enable and Delete were not
executed in this step.

**Limitations (open)**

- Step 2a does **not** establish frontend/backend environment agreement (Step 2c): an emulator frontend can still send
  requests to a mismatched backend, and the admin pages still call the lifecycle endpoints and rely on the backend's 404.
- In staging the Firebase SDK still initialises for the validated staging project; sign-in, password reset and a
  student's own profile edits are not account-lifecycle actions and are not blocked. Staging behaviour is covered only by
  unit, mock and source tests (no staging project exists).
- The production code path was not executed (owner approval required); it is covered by mock tests only.
- Page behaviour is verified through pure helpers, source-order checks and browser checks; there are no rendered-component
  tests.
- Minor behaviour change: a browser-registration failure without a usable message, or one repeating the password, now
  shows "Registration failed. Please try again."; Firebase error messages are otherwise shown unchanged.
- M3D-0B.1 findings L-B, L-C, L-D, L-E, P-1/S12 and I-1–I-6 remain open as recorded in section O.

**Files (committed in `5adbd33`, 9 files):** new `frontend/src/utils/environmentCapabilities.js`, `frontend/src/utils/environmentCapabilities.test.js`; modified `frontend/src/firebase.js`, `frontend/src/pages/auth/Register.jsx`, `frontend/src/pages/auth/Login.jsx`, `frontend/src/pages/user/Profile.jsx`, `frontend/src/utils/registrationApi.js`, `frontend/src/utils/registrationApi.test.js`; documentation: `docs/PROJECT_STATUS.md`.

### Q. M4-0 — Programme Data Foundation Audit (Read-Only; Complete)

> **Status (30 Nov 2026): COMPLETE (read-only).** No code, data, seeder, migration or index was changed. M4-1 followed
> (section R).

**Agreed architecture (owner and Student Module developer).** Firestore `programs` is the single source of truth;
FastAPI is the shared programme data-access layer; ChromaDB is a derived RAG index; the static JSON is retired from
runtime after migration verification. M4 owns programme information, M5 the embedded eligibility criteria, M6 the
preparatory resources (embedded structure kept initially) and M7 announcements (separate collections). No in-memory
caching initially; programmes are archived, never permanently deleted.

**Findings.**

- `frontend/src/assets/unikl_foundation_testplan.json`: 35 programmes (10 Foundation, 25 Diploma; 12 campuses), 18 fields
  each, no empty values; `program_id` slugs unique; 65 `alternative_pathway_ids` all resolve; 118 `preparatory_guideline`
  entries (`title`, `platform`, `subject`, `link`). `campuses` holds one campus; `min_math_grade` uses a `NONE` sentinel.
- Local Firestore emulator: `programs` is empty. Production Firestore was not accessed; its contents are unverified.
- ChromaDB (`unikl_programs`, read in read-only mode): 35 entries, exactly the JSON IDs.
- Consumers still reading the JSON: `PreparationPlan.jsx`, `Recommendation.jsx` (including a client-side fallback that
  marks every programme eligible), `recommendation_service.py`, `rag_orchestrator.py`, `seed_chroma.py`. `AllPrograms.jsx`
  and `Dashboard.jsx` read Firestore directly. No backend programme route exists.
- Data-integrity risks: **F1 (High once Firestore is the source of truth)** `scripts/seedPrograms.js` deletes every
  programme not in the JSON; **F2** `scripts/uploadPrograms.js` creates auto-ID duplicates; **F3** `seed_chroma.py` with
  the CSV option uses a different ID scheme; **F4** no ID-format or document-ID validation; **F5** renaming or archiving a
  programme breaks stored references. The rules-test fixture's resources use `url` instead of `link`.
- **Update (M4-2, section S):** F1–F3 are guarded: the two legacy programme scripts exit before loading anything, and
  the CSV path of `seed_chroma.py` is refused before ChromaDB is opened.

**Next:** M4-1 (implemented afterwards, section R), a read-only `program_repository.py` and read-only programme endpoints, with JSON parity,
fail-closed (no JSON fallback) and emulator tests; data migration, consumer changes and admin writes come in later steps.

### R. M4-1 — Shared Read-Only Programme Repository and API (Committed and Pushed)

> **Status (30 Nov 2026): COMMITTED AND PUSHED as `12e439e`** (parent `5adbd33`; `feat(programs): add read-only
> Firestore programme API`; 7 files). Backend only and read-only. No programme import,
> migration, seeder run or ChromaDB indexing was performed, and no production or staging Firebase was accessed.
> M4-2 followed (section S).

**Purpose.** The shared programme data-access layer for the Admin Module (M4–M6) and the Student Module, over Firestore
`programs` as the single source of truth (section Q).

**Repository** (`backend/services/program_repository.py`):

- `list_programs(include_archived=False, level=None)` and `get_program(program_id, include_archived=False)`. Read-only:
  there are no write functions (the Admin SDK bypasses the rules, so the absence of write code is the safeguard).
- Firestore is reached only through `core.firebase.initialize_firebase()`, i.e. the explicitly selected backend mode with
  its protections; nothing is contacted at import; no caching. **No JSON runtime fallback:** if Firestore cannot be read,
  `ProgramRepositoryUnavailable` is raised.
- Validation: the document ID must equal `program_id` (a lowercase slug); the **existing 18 fields with their exact names
  and types** are required (none renamed or restructured); grades come from the recommendation engine's scale or `NONE`;
  links must be `https`; alternative IDs must be well-formed, not the programme itself and not repeated; resources have
  exactly `title`, `platform`, `subject` and `link`; **`status` must be explicitly `active` or `archived`, and a missing
  status is invalid, never treated as active.** Invalid documents are never returned (their IDs are logged, never values).
- Ordering: by title (case-insensitive), then programme ID. Management metadata (`created_at`, `updated_at`,
  `updated_by`, `version`) is never part of the public programme.

**Endpoints** (`backend/routes/programs.py`, mounted in `backend/main.py` in every mode; public, like the existing
`programs` read rule):

| Request | Result |
|---|---|
| `GET /api/programs[?level=Foundation\|Diploma]` | 200 `{programs: [...], count}`: active, valid programmes only (the 18 fields plus `status`); 422 for any other level |
| `GET /api/programs/{program_id}` | 200 one active programme; 404 `PROGRAM_NOT_FOUND` if missing, archived or invalid; 422 for a malformed ID (Firestore not reached) |
| Firestore or configuration failure | 503 `PROGRAM_SERVICE_UNAVAILABLE`, with a fixed message (no details, no stack trace) |
| `POST`, `PUT`, `PATCH`, `DELETE` | 405: there are no write routes |

**Evidence** (30 Nov 2026; in-memory fake Firestore without write methods; isolation guards active): 47 new tests (32
repository, 15 route) covering normalisation, every required field, wrong types and values, missing or invalid status,
document-ID mismatch, invalid IDs, active/archived filtering, ordering, the level filter, the empty collection, no
caching, Firestore and configuration failures (503, no secret text), no JSON fallback, no Firestore contact at import,
and exactly two GET routes in `main.app`. The existing 35 JSON records (read as a test-only fixture) normalise unchanged
once `status` is set and round-trip through the API. Full backend unit suite: 382/382 `OK`. `tests/test_isolation.py`:
expected test-module count updated from 16 to 18 (owner-approved; the checks themselves are unchanged and pass for the
two new modules).

**With no programme data:** the local emulator's `programs` collection is empty, so `GET /api/programs` returns
`{"programs": [], "count": 0}` and every detail request returns 404.

**Limitations (open)**

- A formal automated emulator integration test and a separately running FastAPI server remain unverified (in-process
  checks against imported emulator data passed in M4-2, section S).
- No programme import yet. Documents written by the old `scripts/seedPrograms.js` have no `status` and would all be
  hidden; the M4-2 import must set `status` explicitly and must never delete documents (done for the local emulator
  in M4-2, section S; production is unchanged).
- Consumers are not switched yet: `recommendation_service.py`, `rag_orchestrator.py`, `PreparationPlan.jsx` and
  `Recommendation.jsx` still read the static JSON; `AllPrograms.jsx` and `Dashboard.jsx` still read Firestore directly.
- The old seeders remain unguarded (F1–F3, section Q).
- Alternative IDs are checked for format only, not for existence; links only for the `https` prefix.
- Invalid-document IDs are not exposed through an endpoint (an Admin view comes later).
- The public endpoints have no rate limiting (L7), and each request reads the whole collection (fine for 35 documents).
- The rules-test fixture's `url`/`link` drift is unchanged.

**Files (committed in `12e439e`, 7 files):** new `backend/services/program_repository.py`, `backend/routes/programs.py`,
`backend/tests/test_program_repository.py`, `backend/tests/test_programs_route.py`; modified `backend/main.py` (router
mount) and `backend/tests/test_isolation.py` (module count 16 → 18); documentation: `docs/PROJECT_STATUS.md`.

### S. M4-2 — Safe Emulator Programme Import (Committed and Pushed)

> **Status (1 Dec 2026): COMMITTED AND PUSHED as `6bc6c8d`** (parent `12e439e`; `feat(programs): add safe
> emulator-only programme importer`; 7 files). M4-2A (seeder safeguards and importer), M4-2B (read-only emulator dry
> run), M4-2C (one emulator-only, create-only import) and M4-2D (in-process repository and API checks against the
> imported data) passed. No production or staging Firebase data was inspected or modified, and ChromaDB was not
> touched. M4-3 followed (section T).

**M4-2A: legacy safeguards** (findings F1–F3, section Q). The scripts were not executed; their original code is kept
below the guards for reference.

| Finding | Path | Safeguard |
|---|---|---|
| F1 | `scripts/seedPrograms.js`: deleted every programme not in the JSON and merge-overwrote the rest with the production key | Exits with an error before any `require` or key read (`npm run seed` now fails closed) |
| F2 | `scripts/uploadPrograms.js`: auto-generated IDs, duplicates on every run | The same guard, before any `require` |
| F3 | `backend/seed_chroma.py` with the CSV option: title-based IDs | `seed_chroma(include_csv=True)` and `load_programs_from_csv()` raise before ChromaDB is opened; the default JSON indexing path is unchanged |

**M4-2A: importer** (`backend/scripts/import_programs_emulator.py`; from `backend/`:
`python -m scripts.import_programs_emulator`):

- **Emulator only:** `ROUTE2UNIKL_FIREBASE_MODE` exactly `emulator`, project exactly `demo-route2unikl`,
  `FIRESTORE_EMULATOR_HOST` exactly `127.0.0.1:8080`, plus every `core.firebase` emulator check (loopback hosts, no
  `GOOGLE_APPLICATION_CREDENTIALS`, no conflicting project, no staging settings). Production and staging are refused
  before anything is contacted. Firebase is reached only through `core.firebase.initialize_firebase()` with the
  anonymous emulator credential (no key is read), and the initialised configuration is re-checked. Nothing is
  contacted at import.
- **Dry run by default** (read-only report). Writing needs `--apply --confirm-project demo-route2unikl`.
- **Preflight of the whole catalogue before any write:** exactly the 18 fields, the M4-1 schema (`normalize_program`),
  every document stored unchanged (unexpected nested fields are rejected, never dropped), unique valid IDs, resolvable
  alternative pathways, exactly 35 programmes and 118 resources.
- **Create-only:** `program_id` as the document ID, an explicit `status: "active"`, one atomic batch of `create()`
  (rejected as a whole if any document exists). Never update, merge, overwrite or delete; no generated IDs. Output:
  IDs and counts only.
- **Tests:** `backend/tests/test_program_importer.py`, 35 tests (mocked Firestore); mutation testing 14 of 14
  detected; full backend unit suite 417/417 `OK` (`tests/test_isolation.py` expected module count 18 → 19,
  owner-approved; checks unchanged).

**M4-2B: read-only dry run** (local emulators: Firestore `127.0.0.1:8080`, Auth `127.0.0.1:9099`, project
`demo-route2unikl`; only the four non-secret emulator variables): 35 programmes (Foundation 10, Diploma 25), 118
resources, no duplicate IDs, 0 validation errors, 0 existing documents, no conflicts, import permitted. An independent
read-only count stayed at 0 (no writes). A first attempt stopped because the emulators were not running; nothing was
started.

**M4-2C: emulator import** (owner-authorized; run once, after a repeated dry run): `--apply --confirm-project
demo-route2unikl` created 35 documents in one atomic create-only batch. Read-only verification: exactly 35 documents
(independent REST count 35); document IDs equal `program_id` and are exactly the catalogue IDs; Foundation 10, Diploma
25; 118 resources, each with exactly `title`, `platform`, `subject` and `link`; every document equals its source record
plus `status: "active"`, with the same field types; all 65 alternative pathway references resolve, none to itself; no
unexpected documents or fields.

**M4-2D: in-process integration checks** (against the imported emulator data; no server started): `list_programs()`
returns 35 with no invalid documents (35 also with archived programmes included); the level filter gives 10 and 25;
ordering is by title, then ID; `get_program()` equals the source record plus status for all 35; a missing ID is not
found. The programme router in FastAPI's in-process test client: `GET /api/programs` 200 with count 35 and every
record unchanged plus status; `?level=` 10 and 25; one programme 200; a missing programme 404 `PROGRAM_NOT_FOUND`.

**Emulator data.** The local Firestore emulator now holds the 35 programmes and 118 resources. This data is temporary
(cleared when the emulators restart) and is not part of Git; a re-import needs a new dry run and the owner's approval.

**Limitations (open)**

- A separately running FastAPI HTTP server against the emulator data, and a formal automated emulator integration
  test, remain unverified.
- Student-side dependencies remain: `PreparationPlan.jsx` and `Recommendation.jsx` (and, on the backend,
  `recommendation_service.py`, `rag_orchestrator.py` and `seed_chroma.py`) still read the static JSON; `AllPrograms.jsx`
  and `Dashboard.jsx` still read Firestore directly.
- Production Firestore was neither inspected nor modified. Its programme documents, if any, have no `status` and are
  unverified; a production migration needs its own owner-approved plan.
- The legacy scripts' original code remains below the guards; removing a guard would re-enable it.
- ChromaDB was not re-indexed; it still holds the 35 JSON-derived entries.

**Next (as planned at the time): M4-3.** Migrate the backend recommendation data access (`recommendation_service.py`,
and the programme-ID list in `rag_orchestrator.py`) from the static JSON to the shared Firestore repository. M4-3
(section T) migrated `recommendation_service.py`; **the `rag_orchestrator.py` programme-ID list still reads the JSON**.

**Files (committed in `6bc6c8d`, 7 files):** modified `scripts/seedPrograms.js`, `scripts/uploadPrograms.js`,
`backend/seed_chroma.py` and `backend/tests/test_isolation.py` (module count 18 → 19); new
`backend/scripts/import_programs_emulator.py` and `backend/tests/test_program_importer.py`; documentation:
`docs/PROJECT_STATUS.md`.

### T. M4-3 — Firestore Recommendations, Strict Eligibility and 2027 Catalogue Preparation (Committed Locally as 4d35bd1; Not Pushed)

> **Status (1 Dec 2026): COMMITTED LOCALLY as `4d35bd1`** (parent `6bc6c8d`; `feat(programs): Firestore
> recommendations and 2027 catalogue planner`; 15 files) **as a development checkpoint, not production-ready; NOT
> PUSHED.** E1 and E2 were fixed afterwards in M4-3D1 (section U, `ea288c0`). Covers M4-3, M4-3A, M4-3B (with its read-only
> eligibility-correctness review) and M4-3C Steps 2/2A and Phases A, B1 and B2. Backend and data files only; no
> frontend change. **The 2027 catalogue migration is prepared and planned, but NOT implemented and NOT executed:**
> the planner is read-only, write execution does not exist, and the emulator still holds the 35 pre-2027 programmes
> unchanged. **T101 remains NOT FOR IMPORT.** No production or staging Firebase was accessed; no programme write,
> import, seeder run or ChromaDB indexing took place; no live AI call was made.

**M4-3: recommendations from Firestore.** `recommendation_service.load_active_programs()` reads programmes only
through the shared repository (`program_repository.list_programs(include_archived=False)`), active programmes only.
No JSON read, no cache, no fallback: a repository failure raises `RecommendationDataUnavailable` and an empty
catalogue `ProgramCatalogueEmpty`, both answered by `POST /api/assessment/recommend` with 503
`RECOMMENDATIONS_UNAVAILABLE` (fixed message). Scoring is unchanged; parity with the pre-M4-3 behaviour is pinned by
`backend/tests/fixtures/recommendation_baseline_m43.json` (three complete scenarios per programme, plus the no-input
case).

**M4-3A (owner decisions).** `tests/test_isolation.py` module count 19 → 20 (13 unit, 7 emulator integration modules).
Ranking **Option A:** match score descending, then title (case-insensitive), then programme ID; no Foundation-first
ordering, no catalogue-order field.

**M4-3B: strict eligibility and Top 3.**

- Each programme is `eligible`, `not_eligible` or `insufficient_information`. Missing grades never count as eligible;
  `NONE` minimums are kept; a failed requirement and a missing result are distinguished.
- Mathematics and Additional Mathematics are separate. Additional Mathematics stands in for Mathematics only where
  the requirement text says "Mathematics or Additional Mathematics" (today: MBBS and Pharmacy foundations).
- The science requirement is unchanged data (`requires_science`); its grade rule (B or better when the Mathematics
  minimum is B, otherwise a credit) is pre-existing logic.
- At most `MAX_RECOMMENDATIONS = 3` **eligible** programmes, ranked by Option A; never padded with ineligible ones.
- `recommendation_state`: `MATCHES_FOUND`, `NO_ELIGIBLE_PROGRAMMES`, `RESULTS_REQUIRED` (no usable result) or
  `RESULTS_INCOMPLETE` (none eligible, required results missing, listed in `missing_results`); plus
  `max_recommendations`, `message` and a `notice` that recommendations do not guarantee admission.
- A failure reading the student's own `users`, `results` or `ai_assessments` document answers 503
  `STUDENT_RECORDS_UNAVAILABLE`; it is never treated as missing data. Records are read only for the verified token's uid.

**M4-3B eligibility-correctness review (read-only; E1 and E2 fixed in M4-3D1, section U; E3 and E4 OPEN).** Mathematics/Additional Mathematics:
PASS. Science: PASS (pre-existing under-enforcement: one science subject checked where some texts need two or three;
keyword matching counts subjects such as Sains Sukan and misses the English name "Additional Science").

| ID | Finding | Status |
|---|---|---|
| E1 | Subject names are matched by substring: Kesusasteraan Melayu or Pengajian Malaysia are read as Bahasa Melayu, Literature in English or English for Science and Technology as Bahasa Inggeris; the last entry wins, so BM G plus Kesusasteraan Melayu A was evaluated as eligible (pre-existing) | **Fixed in M4-3D1 (`ea288c0`):** exact alias matching (section U) |
| E2 | Duplicate subjects are counted as extra credits (4 credits plus a repeated Mathematics A reached 5) (pre-existing) | **Fixed in M4-3D1 (`ea288c0`):** one grade per subject, lowest on conflict (section U) |
| E3 | Malformed entries are dropped silently, and an invalid stored `results` field is indistinguishable from missing results | **OPEN.** Since M4-3D1 a subject with an unrecognised grade is treated as not entered (fail closed, never eligible), but it is still reported as "not entered", not as invalid. Proposed fix: report invalid results separately |
| E4 | "Assessment metrics show strong aptitude…" is always added, and a default assessment score (85) is shown as if measured; defaults cannot override eligibility (filtering happens first) | **OPEN.** Proposed fix: neutral wording when no score exists |

**M4-3C: approved 2027 catalogue** (details: [CATALOGUE_2027_MIGRATION.md](CATALOGUE_2027_MIGRATION.md)).

- **Audit and manifest (Steps 2/2A):** `backend/data/catalogue/unikl_catalogue_2027_manifest.json`, from *UniKL List of
  Programmes Offered for Year 2027* (as at 26 Nov 2026): 35 unique codes, 9 Foundation and 26 Diploma; 33 keep,
  1 title change (M101, Aeroplane → Aircraft Maintenance, existing ID kept), 1 new (T101,
  `unikl_mestech_diploma_nursing`), and Foundation in Science and Arts proposed for **archive** (never deletion).
  Titles exactly as in the source document (ASCII hyphens); the only exception is U52 (online application name).
- **Phase A: optional metadata schema.** `program_repository.py` and `routes/programs.py` accept and validate
  `programme_code`, `institute`, `application_intakes`, `source_document` and `source_as_at` when present; documents
  without them are unchanged in output, and the API response of a legacy programme is byte-for-byte unchanged
  (`response_model_exclude_unset`). The fields are not required yet (Phase B of the schema follows a verified migration).
- **Phase B1: T101 draft** `backend/data/catalogue/drafts/T101_unikl_mestech_diploma_nursing.DRAFT_NOT_FOR_IMPORT.json`
  (**DRAFT — NOT FOR IMPORT**; read by no runtime code). Phase B2 source decisions (owner): T101 confirmed by the
  26 Nov 2026 list; February and July 2027 are the confirmed application intakes; the MESTECH poster's January 2027
  intake is kept as a separate, poster-only statement; five SPM credits including Bahasa Melayu, Mathematics, one
  accepted science (Additional Science explicitly included) and two other distinct subjects; English pass.
  **Unresolved:** Additional Mathematics substitution; medical screening; official MESTECH requirement wording,
  description, knowledge context and a verified campus-specific URL (none exists); alternatives, resources and
  categories. D05's rules and descriptions must not be copied. The decisions are recorded in the documentation only;
  the draft file is unchanged.
- **Phase B2: read-only migration PLANNER** `backend/scripts/migrate_catalogue_2027_emulator.py`. Emulator only
  (`demo-route2unikl`, Firestore exactly `127.0.0.1:8080`, Auth exactly `127.0.0.1:9099`, every `core.firebase`
  check, validated before initialisation and re-checked after); `--apply` refused before anything is read or
  contacted; no Firestore write call exists (`apply_plan()` always raises `WritesDisabled`); reads the manifest, the
  T101 draft and one `stream()` of `programs`; fail-closed checks for manifest validity, title/campus/level/status
  mismatches, code and metadata conflicts, missing and unexpected documents, Phase A validity of every future
  document, alternative pathways and missing `update_time` preconditions; T101 is blocked while its draft is
  incomplete and is never part of the planned writes. The M4-2 importer is unchanged and still create-only.
- **Not implemented:** migration execution (the planned single transaction with `update_time` preconditions and
  `create()` for T101), the post-migration check and Phase B of the schema.

**Evidence** (mocks and synthetic values only unless stated; isolation guards active; no Firebase contact in tests):

| Check | Result |
|---|---|
| M4-3/M4-3B: `test_recommendation_service.py` (40 tests) | Full suite 457/457 `OK`; mutation testing 8 of 8 |
| M4-3B read-only emulator check (35 programmes) | The three complete baseline scenarios matched per programme; no-input case gives `RESULTS_REQUIRED` |
| Phase A: 26 new tests (`test_program_repository.py` 50, `test_programs_route.py` 23) | Full suite 483/483 `OK`; mutation testing 9 of 9 |
| Phase B2: 40 new planner tests in `test_program_importer.py` | **75/75 `OK`** (35 importer + 40 planner) |
| `test_isolation.py` | **21/21 `OK`**; module count 20 (no new module in Phase A or B2) |
| Phase B2 mutation testing (planner guards) | **18 of 18 detected** (2 initially missed by weak tests; tests tightened) |
| Full backend unit suite | **523/523 `OK`** |

**Read-only emulator verification of the planner (1 Dec 2026, owner-approved, run once).** Prerequisites verified:
no reachable write call (AST review); `--apply` refused; Firestore emulator (Java `cloud-firestore-emulator`) on
`127.0.0.1:8080` and the Firebase CLI emulators on `127.0.0.1:9099`, both for `demo-route2unikl`, already running
(nothing started); 35 documents, all active, each identical to its JSON record plus `status: "active"`, no catalogue
metadata, no T101. Command (from `backend/`, emulator variables for that process only):
`python -m scripts.migrate_catalogue_2027_emulator`. Exit code 1 (blocked by T101, as expected). Result: 35 documents
read; **34 UPDATE** (33 metadata only; M101 title "…Aeroplane Maintenance" → "…Aircraft Maintenance" plus
metadata); **1 ARCHIVE** (Science and Arts, `status` only); **1 CREATE T101 BLOCKED** (5 conditions); 0 conflicts,
0 unexpected documents, 0 ID changes, 0 deletions; planned state 34 active + 1 archived (full target 35 + 1 = 36);
**FULL MIGRATION: BLOCKED**. The output was identical, line for line, to the plan computed in memory from the JSON;
all 35 planned future documents pass Phase A validation. **No data changed (verified):** read-only fingerprints of
`programs` before and after (IDs, create and update times, content hashes) were identical. Not fingerprinted: other
collections (the planner reads only `programs`).

**Limitations (open)**

- At this commit, findings E1–E4 (above) were open, and E1 and E2 could make an ineligible student appear eligible.
  E1 and E2 are fixed in M4-3D1 (section U, `ea288c0`); E3 and E4 remain open.
- `rag_orchestrator.py` still reads programme IDs from the JSON; `Recommendation.jsx` keeps its JSON fallback and
  does not show the new states or 503 details; `PreparationPlan.jsx` reads the JSON and falls back silently to the
  first programme for an unknown ID (M4-4).
- The catalogue migration is not executed: Firestore (emulator and production), the JSON and ChromaDB still hold the
  pre-2027 programmes; M101's stored title still says Aeroplane; Science and Arts is still active.
- T101 cannot be created: see the unresolved items above; the planner keeps reporting it as blocked until the draft
  itself is completed in an approved step.
- D05's stored requirements differ from the official Nursing Board criteria for UniKL RCMP (separate data review).
- The legacy science check under-enforces some programme texts (see the review above).
- Production Firestore is untouched; a production migration needs its own owner-approved plan.

**Files (committed in `4d35bd1`, 15 files):** modified `backend/services/recommendation_service.py`,
`backend/routes/assessment.py`, `backend/services/program_repository.py`, `backend/routes/programs.py`,
`backend/tests/test_isolation.py` (module count 19 → 20), `backend/tests/test_program_repository.py`,
`backend/tests/test_programs_route.py`, `backend/tests/test_program_importer.py`; new
`backend/tests/test_recommendation_service.py`, `backend/tests/fixtures/recommendation_baseline_m43.json`,
`backend/data/catalogue/unikl_catalogue_2027_manifest.json`,
`backend/data/catalogue/drafts/T101_unikl_mestech_diploma_nursing.DRAFT_NOT_FOR_IMPORT.json`,
`backend/scripts/migrate_catalogue_2027_emulator.py`; documentation: `docs/PROJECT_STATUS.md`,
`docs/CATALOGUE_2027_MIGRATION.md`.

### U. M4-3D1 — Eligibility Engine Correctness Fixes, E1 and E2 (Committed Locally as ea288c0; Not Pushed)

> **Status (1 Dec 2026): COMMITTED LOCALLY as `ea288c0`** (parent `4d35bd1`; `fix(recommendations): exact subject
> matching and one grade per subject (E1, E2)`; 4 files) as a corrective development checkpoint; **NOT PUSHED.** The
> audit that followed is M4-3D2 (section V). Fixes the two false-eligibility findings E1 and E2
> from the M4-3B review (section T) in `backend/services/recommendation_service.py` only. **Programme eligibility
> criteria, Firestore records, the 2027 manifest and the T101 draft are unchanged.** No Firestore, emulator or AI
> provider was accessed. **E3 and E4 remain OPEN.** **The official Firestore programme eligibility criteria have NOT
> yet been fully audited; that audit is the next required milestone, before M4-4.** E1 and E2 are fixed, but **overall
> eligibility correctness is NOT yet established** (see the remaining risks below).

**Root causes.**

- **E1:** `normalize_subject_name` matched by substring ("MELAYU"/"MALAYSIA" → Bahasa Melayu, "INGGERIS"/"ENGLISH" →
  Bahasa Inggeris, "MATH" → Matematik, "SEJARAH"/"HISTORY" → Sejarah), so unrelated subjects such as Kesusasteraan
  Melayu or Pengajian Malaysia became Bahasa Melayu; `evaluate_academic_match` then kept the **last** entry per
  subject (`grade_map[sub] = grd`), so the unrelated subject overwrote the real grade.
- **E2:** `evaluate_academic_match` counted credits, points and subjects **per raw entry**, so a repeated subject added
  a credit; `usable_results` silently dropped entries with unrecognised grades, so "Matematik A" plus "Matematik TH"
  counted as an A.

**Correction.**

- **Exact matching (E1):** names are upper-cased and whitespace-collapsed, then looked up in a controlled table,
  `SUBJECT_ALIASES`: Bahasa Melayu (`BAHASA MELAYU`, `BAHASA MALAYSIA`, `BM`); Bahasa Inggeris (`BAHASA INGGERIS`,
  `ENGLISH`, `ENGLISH LANGUAGE`, `BI`); Matematik (`MATEMATIK`, `MATHEMATICS`, `MATHS`, `MATH`); Matematik Tambahan
  (`MATEMATIK TAMBAHAN`, `ADDITIONAL MATHEMATICS`, `ADDITIONAL MATHS`, `ADD MATH`, `ADD MATHS`, `ADD. MATH`,
  `ADD. MATHS`, `ADDMATH`, `ADDMATHS`); Sejarah (`SEJARAH`, `HISTORY`). Every other name stays its own subject.
  Additional Mathematics is still never Mathematics.
- **One grade per subject (E2):** `resolve_results` returns one grade per canonical subject. Duplicates resolve to the
  **lowest** recognised grade; a subject with **any** unrecognised or missing grade is treated as **not entered**
  (fail closed: never a credit, never eligible); entries without a subject are ignored. Credits, points and the
  subject count use the resolved subjects. A student whose every subject is excluded gets `RESULTS_REQUIRED`.
- Unchanged: requirement rules, scoring weights, ranking, Top 3, result states and the API response shape.

**Behaviour changes (all fail closed).** Names that previously reached a compulsory subject only by substring are now
separate subjects, for example `MATEMATIK MODEN`, `BAHASA MELAYU 1103`, `ENGLISH 1119` or `SEJARAH ISLAM`; if such a
name is the only entry for a required subject, that subject counts as not entered (insufficient information), never
as eligible. The frontend's fixed rows (`BAHASA MELAYU`, `BAHASA INGGERIS`, `MATEMATIK`, `SEJARAH`) are recognised.
Whether `MATEMATIK MODEN` should be an alias of Matematik is an owner decision (not added).

**Evidence** (mocks only; isolation guards active; no Firebase, emulator or AI contact):

| Check | Result |
|---|---|
| Regression tests: 13 new in `test_recommendation_service.py` (12 service, 1 endpoint): BM G + Kesusasteraan Melayu A; BI G + Literature in English or EST; unrelated subject never fills a missing one; aliases incl. case and spacing; unrelated names kept separate; 4 credits + duplicate ≠ 5; same-subject records count once; conflicting grades → lowest; unknown or malformed grades; malformed entries never add credits; all-excluded results → `RESULTS_REQUIRED`; Top 3 and strict filtering intact; endpoint returns `NO_ELIGIBLE_PROGRAMMES` for E1/E2 inputs | 53/53 `OK` (40 existing unchanged, including baseline parity for the three complete scenarios) |
| New tests against the pre-fix code | 8 fail on behaviour (others fail on the new helpers), as expected |
| Mutation testing (substring rules restored, whitespace, highest or last grade, malformed grades dropped or counted, credits per raw entry) | 9 of 9 detected |
| Differential check, pre-fix vs fixed, 3,000 random clean result sets (unique recognised subjects, valid grades) | 105,000 programme evaluations and 3,000 full scoring runs: **0 differences** |
| `test_isolation.py` | 21/21 `OK`; module count unchanged at 20 |
| Full backend unit suite | **536/536 `OK`** |

**Remaining eligibility-correctness risks (open).**

- **E3, E4** (section T) remain open; an excluded (malformed or unrecognised) subject is reported as "not entered".
- **Programme criteria not fully audited:** the stored criteria and texts have not been checked against the official
  requirements for every programme (for example D05's Bahasa Melayu pass versus the Nursing Board credit; Foundation
  in Science and Arts' `requires_science`; MBBS/Pharmacy "grade B in Physics, Chemistry, Biology" checked as one
  science subject). **This audit is the next required milestone, before M4-4.**
- **Science check:** one science or technical subject is checked where some texts need two or three; keyword matching
  counts subjects such as Sains Sukan; the English name "Additional Science" is not recognised as science.
- **Self-asserted input:** grades are entered by the student and unverified (S2); there is no catalogue of valid SPM
  subjects, so an invented or unrecognised elective name with a credit grade still counts as a credit.
- **Subject aliases and subject-code variations:** the alias table is deliberately small. Legitimate variants that
  are not listed (for example `MATEMATIK MODEN`, `B. MELAYU`, or names with SPM subject codes such as
  `BAHASA MELAYU 1103`) are treated as separate subjects; this fails closed but can under-recommend. Additions need
  owner approval.
- **Additional Mathematics substitution** depends on the literal requirement-text phrase.
- **Browser verification pending:** the changed recommendation response (at most 3 results, result states, 503
  codes) has not been checked in the browser; `Recommendation.jsx` still has its JSON fallback (M4-4).

**Files (committed in `ea288c0`, 4 files):** modified `backend/services/recommendation_service.py`,
`backend/tests/test_recommendation_service.py`; documentation: `docs/PROJECT_STATUS.md`,
`docs/CATALOGUE_2027_MIGRATION.md` (one link updated to the renamed section T heading).

### V. M4-3D2 — Programme Eligibility Criteria Audit (Complete; Not Passed)

> **Status (1 Dec 2026): COMPLETE (read-only) — NOT PASSED; classification refined during the M4-3D3 design
> preparation (section W).** Full report: [PROGRAMME_ELIGIBILITY_AUDIT.md](PROGRAMME_ELIGIBILITY_AUDIT.md). No programme
> data, application code, test, Firestore document, manifest or T101 draft was changed. Overall eligibility
> correctness is **not established**.

**Scope and evidence.** 36 records: 34 programmes to remain active in 2027, Foundation in Science and Arts (proposed
archive) and T101 (blocked, NOT FOR IMPORT). Stored criteria from the JSON, confirmed identical in the local emulator
by a read-only fingerprint (35 documents; production Firestore not accessed). Official sources: the UniKL *Entry
Requirement* PDFs for Diploma and Foundation programmes (uploaded Dec 2025; local copies byte-identical to the
published files), 16 programme pages quoted verbatim (two more by search summary only) and the *List of Programmes
Offered for Year 2026* (as at 28 Aug 2026). The general admission-requirement documents on the admission site return
HTTP 404. Only the direct SPM route was assessed.

**Two separate axes.** *Source verification* (below) and *intake applicability*: no source states an intake year for
its entry requirements, so 2027 applicability is **unconfirmed for all 36 records** (D1: the sources are a
provisional development baseline, never presented as verified 2027 requirements).

**Refined primary status (mutually exclusive, 36):** MATCH 0; ENGINE LIMITATION ONLY 3 (A511, D06, T05); NOT
MENTIONED 20 (stored requirements absent from the sources checked, not disproved); INCOMPLETE SOURCE 2 (D01, D04);
CONFIRMED INCORRECT 4 (D50, D51, R03, R04); GENUINE CONTRADICTION 2 (D05, T07); UNVERIFIED 4 (R06, S01, S06, U03);
BLOCKED 1 (T101). (M101 moved from UNVERIFIED to NOT MENTIONED after owner decision D14.)

**Key findings.**

- Confirmed incorrect (false eligibility): D50/D51 need credits in Bahasa Melayu and English, grade B in Physics,
  Chemistry and Biology, and five subjects at B; R03/R04 need five credits including a Bahasa Melayu credit and
  "must not be colour blind"; T07 needs a Bahasa Melayu credit and accepts Additional Mathematics (both T07
  sources agree on these two points).
- Genuine contradictions: D05 (page: Mathematics credit; PDF Nursing Board: Elementary, Additional or Modern
  Mathematics, plus BM credit and health status) and T07 (page vs PDF subject grouping). Incomplete source: D01/D04
  (the PDF adds BM and English credits that the pages omit; compatible).
- Not mentioned (not removed): the English-pass minimum on 24 programmes and the three-credit minimum on the
  engineering (ETAC) diplomas. No general UniKL rule settling the English question was found (D3).
- M101 "Aircraft Maintenance" has code M101 in 2027; the 2026 list gives "Aeroplane Maintenance" code M06. **Owner
  decision D14:** same programme after a title and code change (requirements unchanged); existing document and
  references kept; not a migration blocker; an owner confirmation, not independent official evidence; its stored
  criteria still need review. **Owner decision D6:** D50 (MBBS) and D51 (Bachelor of Pharmacy) are separate codes
  with identical academic requirements and different progression pathways; both records kept, both may appear in
  the Top 3. A07 is verified by code, institute and title.

**Files (uncommitted):** new `docs/PROGRAMME_ELIGIBILITY_AUDIT.md`; documentation: `docs/PROJECT_STATUS.md`.

### W. M4-3D3 — Structured Eligibility Engine and SPM Subject Catalogue (Final Design; Not Implemented)

> **Status (1 Dec 2026): FINAL DESIGN — NOT IMPLEMENTED.** Document:
> [ELIGIBILITY_ENGINE_DESIGN.md](ELIGIBILITY_ENGINE_DESIGN.md). Documentation only; every programme example is
> illustrative, not a verified 2027 requirement. Next approved step: implementation phase B (subject catalogue).

- **Result states:** verified academic match, provisional academic match (published rules, 2027 applicability
  unconfirmed), conditional academic match, not met, insufficient or invalid student information, unverified or
  incomplete requirements, conflicting requirements, unsupported pathway. Unverified, incomplete or conflicting rules
  never produce a positive claim.
- **Top 3:** academic matches only, verified before provisional, each labelled (`match_basis`) with a response notice
  for provisional items; conditional matches in a separate list; never padded. Today every rule is provisional, so
  the Top 3 is a labelled provisional list (suitable for FYP demonstration; public use is owner decision D15).
- **Schema semantics:** SPM pathways (OR, at most 4) plus non-SPM routes recorded only; AND of requirement items;
  any-of with 2–4 alternatives (depth 2); groups with counts, minimum grades, explicit substitution and a wildcard for
  "other subjects"; exclusive groups allocated by an exact, order-independent bipartite matching; independent
  minimums may reuse a subject; conditions and bridging give a conditional match; malformed rules are never partially
  evaluated. The limits represent every audited requirement.
- **Compatibility:** the legacy evaluator stays only during development and is removed at cut-over (no permanent dual
  engine); an offline comparison classifies expected corrections, removed false eligibility/ineligibility and
  unexpected regressions; parity is required for inputs unaffected by approved corrections; cut-over needs a reviewed
  rule state for every active programme (unresolved states allowed, no invented rules); no fallback afterwards.
- **SPM subject sources:** official subject codes and Malay names for SPM from 2021 (Lembaga Peperiksaan letter
  KPM 600-7/1/1 Jld. 12, 29 May 2022, Lampiran 1; confirmed by the SPM 2026 timetable); English 1119 results report
  a CEFR level from 2021 (LP Surat Siaran Bil. 1/2022). Not found: official English names, Matematik Moden, pre-2021
  lists, an official grade-scale document (A+–G from secondary sources). Proposed aliases stay inactive until approved.
- **Owner decisions:** D6 (D50/D51) and D14 (M101) recorded as owner confirmations (section V).
- **Phases:** A design (this step) → B subject catalogue and normaliser → C schema validation → D evaluator → E E3/E4
  and integration with the comparison run → F reviewed programme rules → G planner extension and emulator migration,
  cut-over → H recommendation accuracy validation → I M4-4 frontend and browser verification; each with acceptance
  criteria and an approval gate.

**Files (uncommitted):** new `docs/ELIGIBILITY_ENGINE_DESIGN.md`; documentation: `docs/PROJECT_STATUS.md`,
`docs/PROGRAMME_ELIGIBILITY_AUDIT.md` (refined).

### X. M4-3D3A — SPM Subject Catalogue and Normalisation (Committed Locally as e5347b5; Not Pushed)

> **Status (2 Dec 2026): COMMITTED LOCALLY as `e5347b5`, not pushed** (owner verification "VERIFIED — COMMIT THIS
> MILESTONE"; seven files). The first implementation milestone of the
> structured eligibility architecture ([ELIGIBILITY_ENGINE_DESIGN.md](ELIGIBILITY_ENGINE_DESIGN.md) section 7.3).
> **Not connected to the live recommendation engine**; no Firestore, emulator, migration, manifest, T101 draft,
> planner, frontend or configuration change. Final owner decisions D1–D14, the U52 typo correction and T101's
> academic criteria (owner-supplied MESTECH poster requirements, kept separate from owner-approved additions) are
> recorded in the design document, section 0, with the final subject decisions (2 Dec 2026): 36 English aliases
> active, 2 pending; historical Applied Science (4581) for review only; direct-SPM scope from SPM 2021. **Open, not a
> blocker:** the MESTECH poster (inspected afterwards, in M4-3D3B: section Y).

**Sources.** Lembaga Peperiksaan, *Perubahan Syarat Mata Pelajaran Peperiksaan SPM Mulai Tahun 2021*, Lampiran 1
(KPM 600-7/1/1 Jld. 12, 29 May 2022): the official list of 95 SPM subjects with codes and Malay names, valid from
SPM 2021; confirmed by the *Jadual Waktu Peperiksaan SPM 2026* (LP/SPM/2026) for 76 timetabled subjects and by the
KMJ SPM 2025 page for eight; LP *Surat Siaran Bil. 1/2022* (English results also report a CEFR level). Owner
decisions (M4-3D1 aliases, D13, T101, and the 2 Dec 2026 English-alias approval) for the approved aliases; an SPM
registration notice of 4 Feb 2020 cited by the owner for "Science" = 1511 (historical; not independently inspected:
the hosting site's TLS certificate had expired and no archived copy exists); the UiTM subject database (SPM subject
group 39) for historical Applied Science, code 4581, marked disabled. The grade scale (A+ … G; credit C, pass E) is the
application's existing scale, consistent with secondary sources; no LP grading document was obtained.

**Catalogue** (`backend/data/subjects/spm_subject_catalogue.json`): 95 active canonical subjects, 95 codes (from
2021); 56 owner-approved aliases (20 earlier, 36 English aliases approved on 2 Dec 2026 as project-approved aliases,
not official English names); 2 pending aliases (General Science → Sains, Arabic Language → Bahasa Arab: suggestions
only, or accepted with the same subject's code); 1 historical subject (Applied Science, 4581, final examination year
unverified; review required; not in the active catalogue, not mapped to another subject); `name_en` null for all;
editorial categories not used for eligibility.

**Component** (`backend/services/subject_catalogue.py`): catalogue validation; deterministic normalisation and
exact matching by official name, approved alias, code (exam-year aware) or code with name (or with a pending alias
of the same subject); a name never overrides a conflicting code; historical subjects reported as review required;
code/name conflicts, pending aliases and unknown subjects reported with the original input and optional suggestions (never applied);
grade validation and ordering; grade statuses credit, pass, fail, absent (`TH` / `TIDAK HADIR`), missing, CEFR level
and invalid; one grade per subject (lowest on conflict; any absent, missing, CEFR or invalid value excludes the subject
and is reported, absent subjects separately).

**Evidence:** `test_subject_catalogue.py` 41/41 (names, aliases, codes, conflicts, BM vs Kesusasteraan Melayu,
English vs Literature in English, Mathematics vs Additional Mathematics, Matematik Moden, Additional Science,
Sains Sukan and Sains Komputer, unknown subjects, duplicates, conflicting/missing/malformed grades, absent (TH),
CEFR and invalid grade values, Science vs Additional/Sports/Computer/Home/Applied Science, Physics/Chemistry/Biology,
Malay Literature vs Bahasa Melayu, pending aliases with and without codes, historical Applied Science, alias duplicates
never adding credits, grade order,
order independence over 5,040 permutations, catalogue validation, no network or Firebase code, not used by the
live engine); mutation testing 10 of 10 detected, plus 8 of 8 for the grade-status correction and 8 of 8 for the
final alias and historical-subject changes; `test_isolation.py` 21/21 (module count 20 → 21); full backend unit suite
577/577 `OK`.

**Limitations (open):** no official English subject names (English names other than the approved aliases are
unrecognised); no pre-2021 subject lists (only Applied Science is recorded, as historical, with its final examination
year unverified; Modern Mathematics is an alias, not an examined subject); "General Science" and "Arabic Language"
remain pending; the 2020 Science evidence was not independently inspected; only direct-SPM eligibility from SPM 2021 is
evaluated (other qualifications are programme information, never ineligibility); the LP list was transcribed from a scanned
document (19 coursework/oral subjects have no second official source); no LP grading document; the "TH"
abbreviation is not verified against an LP document ("TIDAK HADIR" is, by LP-JWP26). Coverage targets SPM 2021 onwards
and does not claim per-year verification of every subject.

**Files (committed in `e5347b5`):** new `backend/data/subjects/spm_subject_catalogue.json`,
`backend/services/subject_catalogue.py`, `backend/tests/test_subject_catalogue.py`; modified
`backend/tests/test_isolation.py` (module count 20 → 21); documentation: `docs/PROJECT_STATUS.md`,
`docs/ELIGIBILITY_ENGINE_DESIGN.md`, `docs/PROGRAMME_ELIGIBILITY_AUDIT.md`.

### Y. M4-3D3B — Structured Eligibility Schema and Validation (Committed Locally as e75b6ee; Not Pushed)

> **Status (2 Dec 2026): COMMITTED LOCALLY as `e75b6ee`, not pushed** (owner verification "VERIFIED — COMMIT THIS
> MILESTONE"; eight files). Schema definition and validation only
> ([ELIGIBILITY_ENGINE_DESIGN.md](ELIGIBILITY_ENGINE_DESIGN.md) section 3). **No evaluator, no recommendation or
> repository change, no programme data change**; no Firestore, emulator, migration, manifest, T101 draft, planner,
> frontend or configuration change.

**Component** (`backend/services/eligibility_schema.py`): validates the optional `eligibility` object, schema version
1 (unknown versions rejected before anything is read): scope (SPM from 2021), verification status (`verified`,
`provisional`, `unverified`, `incomplete`, `source_conflict`) separate from intake applicability (`confirmed`,
`unconfirmed`), sources, owner-approved interpretations, explicit unresolved entries, 0–4 SPM pathways (`min_credits`,
`min_at_grade`, subject groups, any-of alternatives, conditions, bridging) and non-SPM `other_routes` (recorded, never
evaluated). Subject groups use only canonical active catalogue IDs or the wildcard; minimum grades only catalogue
grades from A+ to E (TH, CEFR, G and invalid values rejected); counts must fit their lists; exclusive groups must
admit a distinct-subject allocation for every combination of alternatives (Hall's condition; the allocation itself is
the evaluator's job). Substitutions are explicit with a cited basis; Applied Science (historical) and General Science
(pending) are preserved only as `published_references`. Unknown fields are rejected at every level. `rule_state()`
classifies an object (missing or invalid → unverified; only verified or provisional rules allow a positive claim;
no SPM pathway → `RULES_NO_SPM_PATHWAY`, distinct from failure).

**Shared policy** (`backend/data/eligibility/general_spm_policy.json`): `DIRECT_SPM_GENERAL` version 1, owner policy
D2 (pass in Bahasa Melayu and Sejarah); referenced by every object with SPM pathways; cannot be omitted, overridden or
weakened.

**Fixtures** (`backend/tests/fixtures/eligibility_schema_fixtures.json`, 13, labelled schema fixtures, not runtime
records): A01, B50, A511 (incomplete: science list undefined), D50/D51 (identical rules), D01, D06/T05, T07, R04 and
R03 with bridging (incomplete: technical subjects undefined), T101, D05, U50 (incomplete, D4) and an illustrative
non-SPM-only programme.

**Backward compatibility:** standalone; the repository ignores an `eligibility` field (all 35 legacy records produce
identical output with and without one); no legacy field is read or converted; nothing imports the module except its
tests; a missing object is `RULES_UNVERIFIED`, never a fallback.

**Poster inspection (T101):** UniKL MESTECH Diploma in Nursing, January 2027 intake, Kajang; "(N/0913/4/0085) (09/31)
(MQA/PA19087)"; inspected copy JPEG 1080 × 1920, 221,523 bytes, SHA-256
`85dea05323d5a72ea903a58924822eac8e7581f0adf1b2ebf0ac27cbd348f34f` (an attachment that may have been re-encoded).
DU011(W) is a separate poster identifier with unconfirmed meaning; T101 remains the application code from the 2027
list. Poster requirements and owner-approved additions stay separate; the T101 draft is unchanged.

**Evidence:** `test_eligibility_schema.py` 58/58; mutation testing 16 of 16 detected; `test_isolation.py` 21/21
(module count 21 → 22); subject catalogue, repository and recommendation tests 144/144; full backend unit suite
635/635 `OK`.

**Limitations (open):** undefined subject categories (ETAC "natural sciences or technical", MIMET "Science / Pure
Science / Technical", A511 "science subject", field-specific Foundation credits) can only be marked incomplete until a
source or owner decision lists them; historical and pending subjects can only be preserved for review; the
evaluator semantics are documented but not implemented (M4-3D3C).

**Owner review (2 Dec 2026):** the standalone validator, the shared versioned policy, the 13 fixtures and the
deferral of repository and API integration to the controlled integration milestone are accepted. **Recorded for
M4-3D4A (programme data, not schema):** (1) ETAC "natural sciences or technical based subjects"; (2) MIMET "Science /
Pure Science / Technical"; (3) A511's accepted science subjects; (4) specialised Foundation additional subject
requirements (D4). No subject list is invented; until resolved these programmes stay `incomplete`. **Documentation
debt:** `docs/CATALOGUE_2027_MIGRATION.md` section 3 still lists the T101 Additional Mathematics substitution and
medical screening as unresolved; the final owner decisions (ELIGIBILITY_ENGINE_DESIGN.md section 0) supersede it. To
be corrected in a later authorised documentation update.

**Files (committed in `e75b6ee`):** new `backend/services/eligibility_schema.py`, `backend/data/eligibility/general_spm_policy.json`,
`backend/tests/fixtures/eligibility_schema_fixtures.json`, `backend/tests/test_eligibility_schema.py`; modified
`backend/tests/test_isolation.py` (module count 21 → 22); documentation: `docs/PROJECT_STATUS.md`,
`docs/ELIGIBILITY_ENGINE_DESIGN.md`, `docs/PROGRAMME_ELIGIBILITY_AUDIT.md`.

### Z. M4-3D3C — Deterministic Eligibility Evaluator (Committed Locally as 5f519f4; Not Pushed)

> **Status (2 Dec 2026): COMMITTED LOCALLY as `5f519f4`, not pushed** (owner verification "VERIFIED — COMMIT THIS
> MILESTONE"; five files). A standalone evaluator
> ([ELIGIBILITY_ENGINE_DESIGN.md](ELIGIBILITY_ENGINE_DESIGN.md) sections 4 and 5.2). **Not connected to live
> recommendations, routes or the repository; no programme data change**; no Firestore, emulator, migration, manifest,
> T101 draft, planner, frontend or configuration change; no AI provider.

**Component** (`backend/services/eligibility_evaluator.py`): `prepare_student` validates and normalises raw input
(`qualification`, `exam_year`, `results`, `profile_complete`) with the subject catalogue into a sealed, immutable
profile (a fabricated profile cannot be supplied); `evaluate_programme` re-validates the eligibility object, applies
the shared policy file (never a caller argument) and evaluates every SPM pathway on the confirmed profile, with exact
maximum bipartite matching for exclusive groups and every combination of alternatives. Unknown, unrecognised,
pending-alias, absent, invalid, CEFR and historical results never count; where they, missing grades or an incomplete
profile could change a failed outcome, the result is invalid information, insufficient information or review
required instead of not met. Hypothetical grades never enter credit counts, evidence or claims. Outcomes keep student scope (unsupported qualifications and pre-2021 SPM are never
failures), rule state, intake applicability, conditions and bridging separate; `positive_claim` (`verified` |
`provisional` | null) and `conditional` let callers decide without parsing text. Reason codes are stable; output is
deterministic and JSON-serialisable.

**Owner pre-commit verification (2 Dec 2026):** a `verified` claim covers only the intakes in `rules.intakes` (the
evaluator takes no student intake; **M4-3D3D must match the intended intake explicitly**, otherwise present the claim
as provisional); Sejarah/BM pass, G, TH, missing grade, invalid grade, omitted from an incomplete profile and not
taken in a complete profile are all distinguished (only G, TH and not-taken-in-a-complete-profile are definite
failures); input issues are always reported, even beside a match, and M4-3D3D must not treat a profile needing
correction as final; no assessment score is accepted as input; the sealed profile is an internal correctness guard,
not a security boundary (API callers must use `prepare_student`). Checked by six targeted tests, including invariants
over 3,250 generated evaluations.

**Fixture results** (illustrative or provisional transcriptions; passing them does **not** establish any programme's
real eligibility): A01, B50, D50/D51, D01, D06/T05 → provisional academic match for qualifying profiles; T07, T101,
D05 → conditional (medical) provisional match; A511, R03, R04, U50 → requirements incomplete (academic evidence
reported, no claim); the non-SPM-only fixture → pathway unsupported. T07: Physics with a failed Biology → not met;
with a missing Biology grade → insufficient information; Sejarah not taken in a complete profile → not met, omitted
from an incomplete profile or without a grade → insufficient information; Applied Science → review required; "General Science" →
invalid information until confirmed; "1511 General Science" → Sains. D05 and T101 differ as their science lists do
(Sains: D05 match, T101 review; Additional Science: T101 match, D05 not met).

**Evidence:** `test_eligibility_evaluator.py` 58/58 (programme patterns, targeted owner checks, input handling, greedy counterexamples,
an exhaustive matching oracle over 1,500 generated cases, input- and rule-order independence, determinism, maximum
complexity); mutation testing 18 of 18 detected; `test_isolation.py` 21/21 (module count 22 → 23); schema and
catalogue tests 99/99; repository and recommendation tests 103/103; full backend unit suite 693/693 `OK`.

**Open for M4-3D4A (programme data, unchanged):** ETAC natural sciences or technical subjects; MIMET Science / Pure
Science / Technical subjects; A511 accepted science subjects; specialised Foundation requirements (D4); the exact R03
bridging wording (P14); the programme-specific General Science versus Sains (1511) mapping; the historical Applied
Science references; the complete T101 programme record. All fixtures remain illustrative or provisional, not approved
runtime programme records. `docs/CATALOGUE_2027_MIGRATION.md` still lists superseded T101 decisions (later authorised
documentation update).

**Files (committed in `5f519f4`):** new `backend/services/eligibility_evaluator.py`, `backend/tests/test_eligibility_evaluator.py`;
modified `backend/tests/test_isolation.py` (module count 22 → 23); documentation: `docs/PROJECT_STATUS.md`,
`docs/ELIGIBILITY_ENGINE_DESIGN.md`.

### AA. M4-3D3D — Controlled Structured Recommendation Path and E3/E4 (Committed Locally as 5622a29; Inactive)

> **Status (2 Dec 2026): COMMITTED LOCALLY as `5622a29`, not pushed; INACTIVE** (owner verification "VERIFIED —
> COMMIT THIS MILESTONE"; six files; E3/E4 remain open in the live application). Design sections 5.4 and 5.5. **No route or
> live service uses the new path** (tested); the live `/api/assessment/recommend` endpoint and
> `recommendation_service.py` are unchanged; no Firestore, emulator, programme data, manifest, T101 draft, migration
> script, Firebase configuration or frontend change; no AI provider.

**Traced live workflow (unchanged):** `Recommendation.jsx` reads `users`, `results` and `ai_assessments` in the browser,
computes an assessment score (default **85** when there is none) and POSTs interests, grades and `assessmentScore` to
`/api/assessment/recommend`; the route (`routes/assessment.py`) trusts the payload values and reads Firestore only for
missing ones (score from stored answers, else `None`); `recommendation_service.calculate_program_recommendations` loads
active programmes through the repository, evaluates them with the legacy criteria, defaults a `None` score to **85.0**,
adds "Assessment metrics show strong aptitude …" to every item and returns at most three eligible programmes.
**These E3/E4 defects remain in the live application** until the cut-over.

**Controlled path** (`backend/services/structured_recommendation.py`, response contract version 2): input contract
(verified uid, raw student input prepared once with `prepare_student`, interests, intended intake, the stored assessment
record, programmes from the repository opt-in or injected); evaluator outcomes as the only academic gate; readiness
(`ready`, `profile_incomplete`, `correction_required` — including conflicting duplicate grades —,
`qualification_unsupported`, `qualification_information_missing`, `invalid_student_input`); `recommendation_status`
`final` only with a ready profile **and** a valid intended intake (no intake: preliminary browsing; invalid intake:
request error); every input issue reported; student-data and programme-data exclusions separated. Repository:
`normalize_program` / `list_programs` gain `include_eligibility=False` (opt-in deep copy of `eligibility`; default output
unchanged and tested over all 35 legacy records).

**Final owner decisions applied (2 Dec 2026):**
- **Suitability index:** S = 0.35 × academic + 0.35 × interest + 0.30 × assessment over the available components only;
  no 50 floor, 98 ceiling, interest-linked +5 bonus, default interest 70, default assessment 85 or weight redistribution;
  components validated 0–100 (zero valid); bases `academic_interest_assessment` (max 100, `match_percentage`),
  `academic_interest` (70), `academic_assessment` (65), `academic_only` (35) — partial bases never shown as complete
  percentages; one basis per response; verified first, then S, then title and ID. S is a weighted index, not an
  admission probability or a validated aptitude measurement. The live formula is unchanged.
- **Assessment trust:** only a `server_validated` assessment (a sealed internal object; created by tests now, by a future
  server-side scoring service later) contributes. Stored `ai_assessments` answers are browser-scored: `self_reported`
  or `demo` (every current record), reported with `reported_score`, never ranked. No stored or client field can
  designate trust. The score is student-wide, not programme-specific (it never reorders candidates; no
  programme-specific aptitude is claimed). **Future requirement before trusted scores are used live:** server-side
  scoring with authenticated assessment sessions, server-held answer keys and validated submitted answers; field-specific
  assessment evidence needs separate review.
- **Intakes:** programmes with missing or empty `application_intakes` are listed in `availability_unconfirmed` (never the
  Top 3; programme-data issue). Applicability: `confirmed_for_intake`, `provisional_baseline` (unconfirmed rules whose
  documented baseline lists the intake), or review required (`covers_other_intake`, `baseline_other_intake`,
  `baseline_not_documented`: listed in `applicability_review`); `applicability_conflict` (confirmed for an intake the
  programme does not offer) is excluded with a programme-data issue. A January-confirmed rule never becomes a July
  recommendation. Exact token matching; nothing derived from registration dates; the 2027 mapping is decided in M4-3D4A.
- **Duplicates:** conflicting duplicate grades require correction (lower grade kept for the evidence); identical
  duplicates count once; a confirmed absence stays informational.

**Evidence:** `test_structured_recommendation.py` 46/46 (academic gating, student data, intake, assessment
trust, suitability index, compatibility and safety; Firestore access patched to fail in every test); mutation testing
24 of 25 detected, 1 equivalent (the applicability term of the `verified` expression is a redundant guard: no reachable
input distinguishes it); evaluator 58/58; schema and catalogue 99/99; repository, recommendation and programmes-route
tests 126/126; `test_isolation.py` 21/21 (module count 23 → 24); full backend unit suite 739/739 `OK`.

**Cut-over conditions:** reviewed eligibility objects (with documented intake applicability) and `application_intakes`
in Firestore with an intake-token convention based on the 2027 list's intake columns (not registration months; the T101
draft's `2027-02` to review); collection of qualification, SPM exam year, explicit profile-completeness confirmation and
intended intake (absent from current `results` documents and Firestore rules: M4-4 and a separately approved rules
change); a route building the input from the verified uid and stored records (never a client score); server-side
assessment scoring before any assessment contributes; the frontend contract (M4-4); the offline comparison run.
**Open for M4-3D4A (unchanged):** ETAC and MIMET science/technical subjects; A511 accepted sciences; specialised
Foundation requirements; exact R03 bridging wording; General Science versus Sains (1511) mapping; historical Applied
Science references; the complete T101 record; the 2027 intake-token mapping. Owner decisions preserved: U52 (Foundation
in Creative Art and Design, UniKL MIDI), M101 rename and code change, separate D50/D51 pathways, T101 MESTECH Nursing,
universal BM and Sejarah pass policy, direct-SPM-only scope. Outstanding runtime JSON dependencies (unchanged):
`rag_orchestrator.py`, `Recommendation.jsx`, `PreparationPlan.jsx`. `docs/CATALOGUE_2027_MIGRATION.md` still lists
superseded T101 decisions (authorised migration phase).

**Files (committed in `5622a29`):** new `backend/services/structured_recommendation.py`,
`backend/tests/test_structured_recommendation.py`; modified `backend/services/program_repository.py` (opt-in
`include_eligibility`), `backend/tests/test_isolation.py` (module count 23 → 24); documentation:
`docs/PROJECT_STATUS.md`, `docs/ELIGIBILITY_ENGINE_DESIGN.md`.

### AB. M4-3D4A.1 — Programme Criteria Source Review (Complete; Decisions Pending)

> **Status (2 Dec 2026): COMPLETE — documentation only.** The owner decisions listed below were given on 2 Dec 2026
> and applied in M4-3D4A.2 ([section 8 AC](#ac-m4-3d4a2--approved-programme-decisions-and-structured-catalogue-preparation-prepared-uncommitted)). Full review:
> [PROGRAMME_CRITERIA_2027_REVIEW.md](PROGRAMME_CRITERIA_2027_REVIEW.md). No application code, programme data, manifest,
> T101 draft, planner, importer, Firestore, configuration or frontend change.

- **Sources:** the 2027 list (text layer, table mode), the Diploma and Foundation PDFs, the MESTECH poster (the owner's
  local original is byte-identical, SHA-256 `85dea053…f34f`, to the copy inspected earlier), 16 programme pages read on
  1 Dec 2026 (P16 now 404) and 14 read on 2 Dec 2026. Unavailable: S01, C04, A511, D05 and A07 pages; an official MESTECH T101 page;
  any statement of 2027 requirement applicability.
- **Catalogue:** 35 active (9 Foundation, 26 Diploma); 34 updates (incl. M101 rename), 1 create (T101), 1 archive
  (Foundation in Science and Arts), 0 deletions → 36 documents; document IDs, relationships and resources unchanged.
- **Readiness:** 13 ready (U52, A52, B50, D50, D51, A01, A02, A04, A07, R05, Q02, T07, D05); 5 ready subject to GS-1
  (D01, D04, D06, T05, T101 rules); 14 awaiting subject-list decisions (11 ETAC diplomas, R03, R04, A511); 3 incomplete by
  design (U50, C50, H50; D4). T101's programme record stays blocked (description, knowledge context, link, requirement
  text).
- **Findings:** R03/R04 bridging wording transcribed (pages P14/P24): a Mathematics-pass route with a required
  Mathematics bridging course, which conflicts with the MIMET additional Mathematics-credit requirement (MIMET-2);
  five ETAC pages say "Mathematics and Natural Sciences" (narrower than the PDF's "natural sciences or technical");
  S06's page states three credits including Mathematics; L27 shows unexplained October ticks for D50, R05, D05 and T05.
- **Decisions pending (one table, review section 7):** INT-1, INT-2, INT-3, APP-1, ETAC-1 to ETAC-5, MIMET-1, MIMET-2,
  A511-1, FDN-1, GS-1, T101-1.

### AC. M4-3D4A.2 — Approved Programme Decisions and Structured Catalogue Preparation (Prepared; Uncommitted)

> **Status (2 Dec 2026): PREPARED — COMMITTED LOCALLY as `2f1bc1f` (combined M4-3D4A); NOT FOR IMPORT; validated in M4-3D4A.3 ([section 8 AD](#ad-m4-3d4a3--reviewed-catalogue-final-validation-validated-uncommitted)).** Details: [PROGRAMME_CRITERIA_2027_REVIEW.md](PROGRAMME_CRITERIA_2027_REVIEW.md)
> section 9 and [CATALOGUE_2027_MIGRATION.md](CATALOGUE_2027_MIGRATION.md) (corrections). No importer, planner, runtime
> catalogue, manifest, T101 draft, live recommendation, Firestore, configuration, frontend, RAG or ChromaDB change.

- **Artefact:** `backend/data/catalogue/reviewed/unikl_programmes_2027_reviewed.PREPARATION_NOT_FOR_IMPORT.json` —
  35 reviewed version-1 eligibility objects, corrected catalogue metadata (programme codes, institutes, intake tokens,
  source references), registration dates kept separately, the archive entry (Foundation in Science and Arts), the expected
  operations (34 updates, 1 create, 1 archive, 0 deletions → 35 active, 1 archived) and the T101 record proposal. No code
  reads it.
- **Decisions applied:** INT-1 (tokens `2027-JAN-FEB`, `2027-JUL`, `2027-OCT`); INT-2 resolved by rendering the 2027 list
  locally (the October cells of D50, R05, D05 and T05 are blacked out; only U03 is offered in October; counts 14 / 35 / 1);
  INT-3 (T101 Jan/Feb and July); APP-1 (every object `applicability: unconfirmed` for its own intakes; nothing verified);
  ETAC-1 to ETAC-5 (natural and technical subject sets as labelled project interpretations; S06 three credits); MIMET-1
  (R03, R04 science/technical set incl. Sains Tambahan); MIMET-2 (ordinary pathway automatic; disputed bridging route
  recorded for admissions review only); A511-1 (Mathematics + two of five natural sciences); FDN-1 (U50, C50, H50
  incomplete); GS-1 (SAINS in D01, D04, D06, T05, T101); T101 preparation (DU011(W) = UniKL's MOHE registration number).
- **Status:** 32 provisional, 3 incomplete. All 35 pass `validate_eligibility`; schema validity is **not** migration
  readiness.
- **Schema limitation (MIMET-2):** version 1 has no review-only pathway; a student who meets only the R03/R04 bridging
  route receives *academic requirements not met* for the ordinary pathway, with the route listed in `other_routes`. A
  future, separately approved schema/evaluator change is needed for a *review required* outcome.
- **T101:** record proposal passes the repository data contract; creation blocked on owner approval of the fields (the
  link is a general MESTECH admissions page that does not list the programme), a gate against the live legacy
  recommender, reconciliation of the planner-read draft (`2027-02`) and migration approval.
- **Evidence:** new `test_reviewed_catalogue_2027.py` 20/20; `test_isolation.py` 21/21 (module count 24 → 25);
  structured recommendation 46/46; evaluator 58/58; schema and catalogue 99/99; repository, recommendation, route and
  importer 201/201; full backend unit suite 759/759 `OK`.
- **Files:** new artefact and test module; modified `backend/tests/test_isolation.py`,
  `docs/PROGRAMME_CRITERIA_2027_REVIEW.md`, `docs/CATALOGUE_2027_MIGRATION.md`, `docs/ELIGIBILITY_ENGINE_DESIGN.md`,
  `docs/PROJECT_STATUS.md`.
- **Next:** M4-3D4A.3 migration-readiness review (owner approval of the artefact and the T101 fields; legacy
  compatibility of the 34 updates), then M4-3D4B/C.

### AD. M4-3D4A.3 — Reviewed Catalogue Final Validation (Validated; Uncommitted)

> **Status (2 Dec 2026): VALIDATED — COMMITTED LOCALLY as `2f1bc1f` (combined M4-3D4A, A.1–A.3), not pushed; NOT FOR
> IMPORT.** Details: [PROGRAMME_CRITERIA_2027_REVIEW.md](PROGRAMME_CRITERIA_2027_REVIEW.md)
> section 10; [CATALOGUE_2027_MIGRATION.md](CATALOGUE_2027_MIGRATION.md) section 3. No runtime catalogue, manifest,
> planner, live recommendation, schema, evaluator, subject catalogue, structured recommendation, Firestore, emulator,
> frontend, RAG or ChromaDB change.

- **T101:** all fields approved for preparation, including the link `https://mestech.unikl.edu.my/home/apply/`
  (labelled as the MESTECH general admissions page). The contract accepts it; there is no link-type field, so accurate
  interface labelling is a creation blocker.
  - **Draft reconciled:** same values as the artefact; intakes `2027-JAN-FEB` / `2027-JUL`.
  - **Protections kept:** `DRAFT_STATUS`; 14 fields and the intakes `approved_for_preparation`; four open owner items,
    so the planner reports four blockers.
  - **Remaining creation requirements:** a legacy-recommender exclusion mechanism, link labelling, draft acceptance
    (M4-3D4B) and migration approval.
- **Legacy-field preservation (owner-approved):** the 34 existing documents keep their IDs, legacy eligibility fields,
  resources, pathways, relationships and RAG knowledge. The migration only adds `eligibility` and the 2027 metadata,
  plus the approved M101 title. Nothing is derived or deleted. Recorded as `migration_policy` in the artefact.
- **Validation:**
  - Independent re-read of the 2027 list: 0 intake and 0 registration-date mismatches across 35 programmes.
  - Each rule set reconciled with the requirement matrix and the owner decisions.
  - No rule object changed. 32 provisional and 3 incomplete (U50, C50, H50); none is presented as a verified 2027
    requirement.
- **Limitations (live activation blockers, not implemented):**
  - **MIMET-2:** a Mathematics D/E bridging applicant gets *not met*. `other_routes` is missing from the
    recommendation response.
  - **Non-exhaustive subject lists:** no machine-readable review marker.
  - **Proposed fix:** an optional `admissions_review_only` pathway, a `non_exhaustive` group flag and an
    `admissions_review` response list (schema, evaluator and structured-recommendation change; separate approval).
- **Readiness:**

  | Operation | Status |
  |---|---|
  | 34 updates | Ready for read-only planning (M4-3D4B planner extension); not yet for emulator execution |
  | Archive | Ready for read-only planning; execution needs explicit authorisation; never a deletion |
  | T101 | A blocked create |
  | Structured activation | Blocked |
- **Evidence:**

  | Suite | Result |
  |---|---|
  | `test_reviewed_catalogue_2027.py` | 42/42 (169 hand-written cases) |
  | Mutation check | 27/27 (1 equivalent) |
  | `test_program_importer.py` | 75/75 |
  | Isolation | 21/21 (25 modules) |
  | Structured recommendation | 46/46 |
  | Evaluator | 58/58 |
  | Schema and catalogue | 99/99 |
  | Repository, recommendation, route and importer | 201/201 |
  | Full backend unit suite | 781/781 |
- **Files:**
  - **Modified this step:** `backend/data/catalogue/drafts/T101_unikl_mestech_diploma_nursing.DRAFT_NOT_FOR_IMPORT.json`,
    `backend/tests/test_program_importer.py`, `docs/CATALOGUE_2027_MIGRATION.md`,
    `docs/ELIGIBILITY_ENGINE_DESIGN.md`, `docs/PROJECT_STATUS.md`.
  - **Modified this step and still untracked:** the reviewed artefact, `test_reviewed_catalogue_2027.py` and
    `docs/PROGRAMME_CRITERIA_2027_REVIEW.md`.

### AE. M4-3D4B — Reviewed Catalogue Read-Only Migration Planner (Implemented; Uncommitted)

> **Status (3 Dec 2026): IMPLEMENTED — owner-verified and COMMITTED LOCALLY as `1774de4`, not pushed; READ-ONLY.** Details:
> [CATALOGUE_2027_MIGRATION.md](CATALOGUE_2027_MIGRATION.md) section 4.7. No Firestore write, no executor, no seeding
> or reset of the emulator, no runtime catalogue, schema, evaluator, recommendation, frontend, rules or RAG change. E3/E4
> remain open in the live application; structured recommendations stay inactive.

- **Planner:** `backend/scripts/migrate_catalogue_2027_emulator.py` was extended, not duplicated (version
  `M4-3D4B.1`). `--apply` and unknown arguments are refused before anything is read. A source test confirms there is
  no write call. `--json` prints the machine-readable plan to standard output.
- **Inputs:**
  - the manifest;
  - the reviewed artefact, explicitly and for planning only, accepted only if its canonical fingerprint equals the
    manifest binding;
  - the T101 draft;
  - the runtime JSON as the approved baseline;
  - the `programs` collection, read before and after planning.
  - The importer cannot read either preparation file (fixed input path, no path argument, preflight rejects both).
- **Manifest reconciliation:** the intake convention, expected intake counts (14/35/1) and rule-state counts
  (32/3/0), the artefact binding, and updated action texts and T101 note. Identities, titles, actions and the archive
  are unchanged.
- **Field allowlist:**
  - `title` (M101 only), `programme_code`, `institute`, `application_intakes`, `source_document`, `source_as_at`,
    `eligibility`;
  - the archive is `status` only;
  - registration dates are not migrated, because the record contract has no field for them (the smallest compatible
    approach is proposed in the migration document).
  - Legacy eligibility fields, resources, descriptions, knowledge context, pathways, relationships and unknown fields
    are preserved. Each operation lists its preserved fields.
- **Conflicts and drift:** both block the plan and are never overwritten (full list in the migration document,
  section 4.7).
- **Emulator dry run** (read-only, 2 Dec 2026; project `demo-route2unikl`; Firestore `127.0.0.1:8080`, Auth
  `127.0.0.1:9099`; environment verified before connecting):

  | Measure | Result |
  |---|---|
  | Documents | 35 (35 active, 0 archived) |
  | Operations | 34 UPDATE (M101 title), 1 ARCHIVE, 1 CREATE T101 blocked (four blockers); 0 deletions; 0 document-ID changes |
  | Findings | 0 conflicts; 0 drift |
  | Projected states | intermediate 34 + 1 = 35 documents; final target 35 + 1 = 36 |
  | Content fingerprint, before = after | `47ed9e182d2417438335e45e532e95f4dc9d52184a8a97bea3d51c12516983d7` (equal to the approved baseline computed offline) |
  | Update-time fingerprint, before = after | `25f7c86d96cf1c3cf3d264eb32267102b85f8a44a0273e8af3750ae036eaeb17` |
  | Plan fingerprint | `bbddbf73340f03cc209d7c0990f4962dece3b5a2bea23de6bc193145a467863e` (identical in two runs) |
  | Exit code | 1 (blocked by T101) |
  | Writes | none |

- **Dry-run evidence (owner-accepted 3 Dec 2026).** The complete machine-readable plan is kept as **local evidence
  outside the repository** (a `migration-evidence/M4-3D4B/` folder next to the working tree on the development
  machine, with an `EVIDENCE.txt` summary). It is deliberately not committed. Full fingerprints:

  | Item | SHA-256 |
  |---|---|
  | Plan (`plan_fingerprint`) | `bbddbf73340f03cc209d7c0990f4962dece3b5a2bea23de6bc193145a467863e` |
  | Reviewed artefact (canonical) | `f594a3dd4ea09c0afecb9dc5c07d3f048ed10667dc9e10e9145eab819f42a2b6` |
  | Manifest (canonical) | `a4f0ea3022c1573318151975c175a5fa37fe072a51bb73a1b4dfe738ea873716` |
  | Baseline collection content | `47ed9e182d2417438335e45e532e95f4dc9d52184a8a97bea3d51c12516983d7` |
  | Baseline update times | `25f7c86d96cf1c3cf3d264eb32267102b85f8a44a0273e8af3750ae036eaeb17` |
  | Operation set (35 planned writes) | `44aceb0e9cb96884975b5d0cf1ba9c7e812261fd59e1372e58c0d989fa69410a` |
  | Saved plan file (bytes) | `c7ff3ad2db210d7487155bc0e9fc86dab7921377fca356d50126b3675fb9e7b3` |

  Source checkpoint: `2f1bc1f` plus the M4-3D4B changes committed with this milestone (planner `M4-3D4B.1`). The **35
  executable operations are planned operations only**: no executor exists, and none is authorised for execution. T101
  stays outside the executable set with its four blockers. Registration dates stay in the reviewed artefact and are not
  migrated (owner-accepted limitation; no new contract field).
- **Evidence:**

  | Suite | Result |
  |---|---|
  | `test_program_importer.py` | 95/95 |
  | Planner mutations | 18/18 |
  | `test_reviewed_catalogue_2027.py` | 42/42 |
  | Isolation | 21/21 (25 modules) |
  | Repository, recommendation, route, structured, evaluator and schema | 288/288 |
  | Full backend unit suite | 801/801 |
- **Files:** modified `backend/scripts/migrate_catalogue_2027_emulator.py`,
  `backend/data/catalogue/unikl_catalogue_2027_manifest.json`, `backend/tests/test_program_importer.py`,
  `backend/tests/test_reviewed_catalogue_2027.py`, `docs/CATALOGUE_2027_MIGRATION.md`, `docs/PROJECT_STATUS.md`.
- **Next (M4-3D4C, separately approved):** an emulator executor that refuses any changed precondition (fingerprints,
  document IDs, update times), performs field-level updates of the allowlist only, archives by `status` only, never
  deletes, keeps T101 blocked, and runs a read-only post-check.
- **Still blocking live activation:** the MIMET-2 review-only pathway, non-exhaustive subject-group uncertainty,
  `other_routes` in responses, unranked admissions-review candidates, student qualification and intake collection
  (M4-4 and a rules change), the T101 gate and labelling, E3/E4 cut-over, `rag_orchestrator.py` programme IDs, and
  owner verification.

### AF. M4-3D4C.1 — Safe Emulator Migration Executor (Implemented; Not Run)

> **Status (3 Dec 2026): IMPLEMENTED AND TESTED OFFLINE — COMMITTED LOCALLY as `5052568`, not pushed. Its authorised
> run (M4-3D4C.2, section 8 AG) was rejected by the emulator; nothing was applied.**
> Details: [CATALOGUE_2027_MIGRATION.md](CATALOGUE_2027_MIGRATION.md) section 4.9. No Firestore or emulator access, no
> write, no change to the planner, manifest, reviewed artefact, T101 draft, runtime data, rules, frontend or RAG.

- **Module:** `backend/scripts/execute_catalogue_2027_emulator.py` (version `M4-3D4C.1`), separate from the read-only
  planner, reusing its environment guard, connection check, validators, fingerprints and `build_plan`.
- **Approval binding:** the approved fingerprints and the 35 baseline update times are constants. The saved plan must
  have the approved raw SHA-256, and its complete content must equal the plan rebuilt from the committed sources.
  Explicit checks follow: 34 updates + 1 archive, 35 approved IDs, the allowlist, title for M101 only, status-only
  archive, reviewed eligibility and intakes, provisional or incomplete rules, and T101 blocked.
- **Modes:**
  - `--offline` (files only);
  - the default read-only check;
  - `--execute`, which also requires `--approve-plan-fingerprint`, `--confirm-project demo-route2unikl` and
    `--backup-dir` outside the repository.
  - There is no force, bypass, retry or accept-stale option.
- **Safety:**
  - the planner's emulator guard, plus a check of the client's own project and emulator host;
  - fresh-baseline verification of IDs, contents and full-precision update times (changed-and-restored is stale;
    already-migrated is detected and refused);
  - a lossless, type-tagged backup written atomically without overwrite and verified by read-back;
  - one `WriteBatch` of 35 field-level updates, each with a `last_update_time` precondition, encoded writes inspected
    and size checked;
  - a final re-read, then one commit with `retry=None`;
  - definitive rejections are separated from unknown outcomes;
  - read-only verification of the whole collection against the exact expected post-state (fingerprint `37c8d150…`);
  - no automatic retry, repair or rollback; a manual recovery procedure is documented.
- **Offline evidence:** the saved M4-3D4B plan validates (`check_passed`; 34 updates, 1 archive, 0 creates,
  0 deletions), and the evidence file is unchanged (SHA-256 `c7ff3ad2…`).
- **Evidence:**

  | Suite | Result |
  |---|---|
  | `test_catalogue_executor.py` | 46/46 |
  | Executor mutations | 24/25 (1 equivalent) |
  | Planner/importer | 95/95 |
  | Reviewed catalogue | 42/42 |
  | Regressions | 288/288 |
  | Isolation (26 modules) | 21/21 |
  | Full backend unit suite | 847/847 |

  Fake-client and offline-SDK tests do not prove the emulator's atomicity.
- **Files:** new `backend/scripts/execute_catalogue_2027_emulator.py` and `backend/tests/test_catalogue_executor.py`;
  modified `backend/tests/test_isolation.py`, `docs/CATALOGUE_2027_MIGRATION.md`, `docs/PROJECT_STATUS.md`.
- **Next: M4-3D4C.2** (separately approved).
  - The owner approves the run.
  - Competing programme writers are stopped.
  - The read-only default check confirms the approved baseline.
  - The documented `--execute` command is run once, with the backup in an evidence folder outside the repository.
  - The owner verifies the result.
- **Unchanged:** T101 stays blocked, structured recommendations stay inactive, and E3/E4 stay open in the live
  application.

### AG. M4-3D4C.2 — Authorised Emulator Migration (Commit Rejected; Nothing Applied)

> **Status (3 Dec 2026): EXECUTED ONCE AS AUTHORISED — COMMIT REJECTED BY THE EMULATOR; DATABASE UNCHANGED; THE 2027
> CATALOGUE IS NOT MIGRATED.** Details: [CATALOGUE_2027_MIGRATION.md](CATALOGUE_2027_MIGRATION.md) section 4.10. No code,
> data, document or configuration change other than this documentation; nothing staged or committed.

- **Before execution (all passed):**
  - HEAD `5052568`; the executor, planner, manifest, reviewed artefact, T101 draft and runtime JSON identical to the
    committed blobs; the saved M4-3D4B evidence byte-identical.
  - Only the emulator processes running (no backend, Vite, Emulator UI, importer or seeder); a new backup folder
    outside the repository; no earlier attempt.
  - Offline check `check_passed` (34 updates, 1 archive, 0 creates, 0 deletions; expected post-state `37c8d150…0ce70`).
  - Read-only baseline check `check_passed` / `original_baseline`.
- **Execution:**
  - The backup (35 documents) was written outside the repository and verified by read-back. Offline re-verification
    gives fingerprints equal to the approved baseline; file SHA-256 `4e1dcfb1…6c70cd`.
  - **Exactly one** atomic commit of 35 field-level updates with update-time preconditions was attempted, and it was
    **rejected (`InvalidArgument`)**.
- **Reconciliation (read-only):** `original_baseline`. Content `47ed9e18…6983d7` and update times `25f7c86d…eaeb17`
  are unchanged; a later check is byte-identical to the pre-execution check.
  - The collection is unchanged: 35 active, 0 archived, no T101, no structured eligibility, no 2027 metadata, and M101
    still has its old title.
  - There was no retry, no rollback and no other write.
- **Cause:** the emulator reported *"Nested arrays are not allowed"* (*"Property eligibility contains an invalid nested
  entity"*).
  - T07's reviewed eligibility stores its three science alternatives (`any_of`) as an array of arrays: the schema
    version 1 shape, and the only occurrence among the 35 objects. Firestore cannot store it, and the atomic batch was
    rejected as a whole.
  - The client library does not check this, so the offline tests could not detect it.
  - The executor's safeguards behaved as designed: the backup came first, there was one attempt, the rejection was
    classified correctly, reconciliation was read-only, and there was no retry.
- **Remediation options (owner decision; nothing implemented):**
  - (1) Re-express T07's alternatives as three separate pathways, as eligibility revision 2, with no schema change and
    no change to the requirements. Smallest.
  - (2) Add a Firestore storability check to the reviewed-artefact validation and the executor's pre-commit checks, and
    record the server's error message.
  - (3) Longer term, change the stored shape of `any_of` in a schema version change.
  - Any fix changes the reviewed fingerprint, so it needs a re-bound manifest, a new read-only plan and dry run, updated
    executor approval constants, and a new approved run.
- **Evidence (outside the repository):** a `migration-evidence/M4-3D4C/` folder next to the working tree, holding the
  check outputs, the backup, the execution record, an emulator log excerpt and `EVIDENCE.txt`.
- **Unchanged:** T101 blocked; structured recommendations inactive; E3/E4 open in the live application. M4-3D5 cannot
  start until a migration has succeeded.

### AH. M4-3D4C-R1 — Firestore Storage Remediation (Corrected Plan Awaiting Approval)

> **Status (3 Dec 2026): REMEDIATION COMMITTED LOCALLY as `61676fda1c9fbf37398b485cd316d28f447446d7`; THE CORRECTED PLAN IS
> APPROVED FOR BINDING AND BOUND IN THE EXECUTOR (binding commit pending); MIGRATION RETRY NOT AUTHORISED; NOTHING
> WRITTEN.** Details:
> [CATALOGUE_2027_MIGRATION.md](CATALOGUE_2027_MIGRATION.md) section 4.11.

- **Root cause:** in M4-3D4C.2, Firestore refused T07's `eligibility.pathways[0].requirements[1].any_of[0..2]`, an
  array of arrays (*"Nested arrays are not allowed"*). The database remained at the original baseline, so the backup
  was not restored.
- **Correction:** T07 revision 2 has three complete SPM pathways, one per original science alternative. Every other
  requirement, the medical condition, the sources and the provisional state are unchanged. It is a storage
  representation only, and the other 34 rule objects are unchanged.
- **Equivalence (existing evaluator):**
  - 25 hand-written boundary cases, duplicates, intake applicability and recommendation buckets are identical;
  - 4,000 clean, complete generated profiles are fully identical;
  - in 6,000 noisy profiles, no eligibility decision differs.
  - **Documented difference:** when a profile has both an invalid grade and missing data, *insufficient information*
    may become *invalid information* (both "cannot decide yet"). This comes from the evaluator's cross-pathway
    precedence. Owner decision (3 Dec 2026): the diagnostic difference is **accepted as a documented limitation**. It cannot produce an inappropriate positive recommendation: the recommendation layer recommends only the three match outcomes, and both *invalid information* and *insufficient information* are excluded and require student correction. Diagnostic consistency is a future **M4-4 student-validation** consideration, not a migration blocker. The evaluator and schema stay unchanged. The replacement plan was approved for executor binding (a separate commit); the migration itself is still not authorised.
- **Storage validation:** new `services/firestore_storage.py`, applied by the planner (refusal, and blocking
  conflicts), the executor (before connecting, before building the batch, and on queued updates) and the importer.
  The rejected structure is caught offline. It covers nested arrays, value types, field names, sizes, depth and
  document size; it does not cover index or rate limits.
- **Executor:**
  - the rejected M4-3D4B plan is refused permanently (plan, file, operation set or approval);
  - `APPROVED = None` in the remediation commit; the binding commit sets it to the approved corrected plan (source
    checkpoint `61676fda1c9fbf37398b485cd316d28f447446d7`) and also enforces the expected post-state fingerprint;
  - rejected commits record the server status code and a sanitised, length-limited message;
  - no other behaviour changed.
- **Dry run (read-only):** 35 active documents. Content and update-time fingerprints are unchanged and equal to the
  original baseline. 34 UPDATE, 1 ARCHIVE, 1 CREATE T101 blocked, 0 deletions, conflicts, drift or storage problems.
  The expected post-state is 34 active and 1 archived, with 31 provisional and 3 incomplete rules, Jan/Feb 13,
  July 34, October 1 (U03), and T101 absent.
- **Approved and bound replacement plan (owner, 3 Dec 2026; executor binding only):**

  | Item | Value |
  |---|---|
  | Plan | `589add11f94b18e036a747f10560b3c52498dd9497003067eb76abb60600af01` |
  | File | `a7da96266a886797bc7ec0b42a761d141032d378a7c9ceb25e6eadaf2f85dc64` |
  | Reviewed artefact | `ed9ede0f160db2272d5792ecfbf9147eaebcaaba76e2627d3ada0e81fac9cef3` |
  | Manifest | `a87f5cc94875a94171d6595d4090ec9cf20be6942528b97ff576eaa02064e229` |
  | Operation set | `24cf1d1c71358439d7f751d86482fc323389d5edf6c28203ed97b28355c1b5b6` |
  | Expected post-state | `b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8` |

  The baseline values are unchanged. The evidence is in a `migration-evidence/M4-3D4C-R1/` folder outside the
  repository.
- **Unchanged:** T101 blocked; structured recommendations inactive; E3/E4 open in the live application. The migration
  has **not** succeeded.

### AI. M4-3D4C-R2 — Authorised Corrected Emulator Migration (Committed and Verified)

> **Status (3 Dec 2026): EXECUTED ONCE AS AUTHORISED — COMMITTED AND VERIFIED IN THE LOCAL EMULATOR.** Details:
> [CATALOGUE_2027_MIGRATION.md](CATALOGUE_2027_MIGRATION.md) section 4.12. No code, data-file, rules, frontend, RAG,
> production or staging change; this documentation is committed as `ddbe2d5`.

- **Commits used:**
  - remediation `61676fda1c9fbf37398b485cd316d28f447446d7`;
  - binding `943ca07282578820c788c3fae2214a420bf73783` (executor `M4-3D4C-R1.1`, plan `589add11…af01`).
- **Before the run:** all prerequisites passed; offline `check_passed` with no storage problem; read-only
  `check_passed` / `original_baseline`; backup written and verified before the commit.
- **Commit:** exactly one atomic commit (35 field-level updates with update-time preconditions), giving
  `committed_verified` / `expected_post_state`, at commit time `2026-12-03T04:31:08.342582Z`; no retry and no rollback.
- **Fingerprints:** content `47ed9e18…6983d7` → `b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8`
  (exactly the approved expected post-state); update times `25f7c86d…eaeb17` →
  `d78bb5458b5b80d4d5059c8132605b5099837c2a65e27553583b8f7c580ea82b`.
- **Verified state (independent read-only field check, no problem):**
  - **Documents:** 35 (34 active, 1 archived by `status` only); IDs unchanged; nothing deleted.
  - **Eligibility:** 34 objects, schema- and storage-valid: 31 provisional, 3 incomplete (U50, C50, H50), 0 verified.
  - **Programmes:** T07 is revision 2 with three pathways; M101 has its new title and code; U52 and the separate
    D50/D51 are preserved; T101 is absent.
  - **Intakes:** Jan/Feb 13, July 34, October 1 (U03 only).
  - **Preservation:** legacy eligibility fields, resources, relationships and knowledge context unchanged
    (206 changed-field and 663 preserved-field checks).
- **Evidence:** a `migration-evidence/M4-3D4C-R2/` folder outside the repository. The earlier M4-3D4B, M4-3D4C and
  M4-3D4C-R1 evidence is unchanged.
- **Still blocked:**
  - T101 creation (its four creation blockers);
  - structured-recommendation activation (MIMET-2 review outcome, non-exhaustive subject lists, `other_routes`,
    student data collection in M4-4, T101 gate, E3/E4 cut-over, `rag_orchestrator.py` IDs, owner verification).
- **Unchanged:** E3/E4 stay open in the live application, and structured recommendations stay inactive.
- **Next:** M4-3D5 accuracy validation (done; section 8 AJ).

### AJ. M4-3D5 — Read-Only Validation of the Migrated Emulator Catalogue (Passed)

> **Status (3 Dec 2026): PASSED; COMMITTED LOCALLY as `5727af6864c041f47fc531833bb7db8fb867ca6b`; ZERO DATABASE WRITES.** Details:
> [CATALOGUE_2027_MIGRATION.md](CATALOGUE_2027_MIGRATION.md) section 4.13. R2 documentation committed as
> `ddbe2d593cced038b993c8bdd0ca17065fbc9363`.

- **Scope:** read-only checks of the actual Firestore emulator data (`demo-route2unikl`), using synthetic SPM
  profiles only. No migration, seed, restart, endpoint activation, AI call, ChromaDB, rules, frontend or runtime JSON
  change.
- **Files:**
  - new `backend/integration_tests/test_migrated_catalogue_emulator.py` (15 tests);
  - `backend/tests/test_isolation.py` (module count 28 → 29: 21 unit and 8 emulator integration modules).
- **Fingerprints before = after:** content `b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8`;
  update times `d78bb5458b5b80d4d5059c8132605b5099837c2a65e27553583b8f7c580ea82b`; 35 documents (34 active, 1
  archived).
- **Results:**
  - repository retrieval correct (default without eligibility, opt-in eligibility, archived excluded, T101 absent,
    IDs preserved, no unknown fields);
  - all 161 programme scenarios hold on the stored rules;
  - all 18 recommendation-matrix profiles match the hand-written eligible sets and statuses;
  - untrusted assessments never score; the legacy recommender still works.
- **Findings for M4-4 (existing design, not defects):**
  - Top 3 falls back to alphabetical order when there are no interests and no trusted assessment (student-wide
    academic score);
  - the legacy interest matcher's STEM crossover scores most technical categories 75.
- **Known limitations unchanged:** MIMET bridging (unresolved, not ineligible), non-exhaustive subject groups,
  `other_routes` absent from responses, T101 blocked, missing student fields, E3/E4, runtime JSON and RAG programme
  IDs.
- **Persistence:** the emulator runs without `--import`/`--export-on-exit` and `firebase.json` has no import or
  export settings, so the migrated data is in memory only. Any export or restart needs separate approval.
- **Proposed sequence, each step separately approved:**
  1. Decide on emulator persistence (an approved native export, or a programmes-only snapshot of the migrated state).
  2. M4-4a: backend collection of qualification, exam year, intake and profile completeness (with the rules change).
  3. M4-4b: an authenticated recommendation endpoint behind a disabled flag, with `other_routes` and the
     ranking-quality fixes.
  4. M4-4c: frontend recommendation states, with no JSON fallback.
  5. Owner verification in the emulator; E3/E4 cut-over and `rag_orchestrator.py` IDs; ChromaDB re-index.
  6. Staging project (M3D-1) and a rehearsal of the import and migration there.
  7. Owner-authorised production backup and migration, with the same fingerprint gates.
- **Next:** M4-4, separately approved (plan in section 8 AK). Structured recommendations remain inactive.

### AK. M4-3D5 Follow-up — Migrated Catalogue Snapshot, Persistence and Ranking Decisions

> **Status (3 Dec 2026): SNAPSHOT SAVED AND VERIFIED (read-only, outside the repository) and ACCEPTED by the owner,
> with the corrected recovery limitation; NOTHING RESTORED OR EXPORTED; ranking decisions RECORDED as mandatory
> pre-activation work.**
> M4-3D5 is committed as `5727af6864c041f47fc531833bb7db8fb867ca6b`. Details:
> [CATALOGUE_2027_MIGRATION.md](CATALOGUE_2027_MIGRATION.md) section 4.14.

**Programmes snapshot:**

- **File:** `migration-evidence/M4-3D5-SNAPSHOT/programs-migrated-snapshot-20261203T051449982195Z.json`, SHA-256
  `d11a7ff015db4ebc159ec109e12c2a72202ac8e5cabd04642d679008b6904726`.
- **Verified:** 35 documents; content fingerprint `b2c34399…9fd8`; recorded update-time fingerprint `d78bb545…a82b`.
- **Database:** unchanged before and after, with zero writes.
- **Recovery:** a restore reproduces the content fingerprint but gets new update times. The procedure is in section
  4.14.

**Native emulator persistence (recommended commands, NOT run).** Keep exports outside the repository: `..\route2unikl-emulator-data` from the
repository root. Run each command from the repository root, in a terminal other than the one running the emulators:

```powershell
# 1. Export the running emulators once (needs separate approval: it includes the WHOLE Firestore database).
#    Firestore only (no Auth users):
firebase emulators:export ..\route2unikl-emulator-data\2026-12-03-post-m4-3d5 --only firestore --project demo-route2unikl
#    Firestore and Auth (test accounts included):
firebase emulators:export ..\route2unikl-emulator-data\2026-12-03-post-m4-3d5 --only "auth,firestore" --project demo-route2unikl

# 2. Future sessions (the import folder must already exist; export-on-exit runs only on a clean Ctrl+C):
firebase emulators:start --only "auth,firestore" --project demo-route2unikl `
    --import ..\route2unikl-emulator-data\current --export-on-exit ..\route2unikl-emulator-data\current
```

- **Before an approved export:**
  - Use a new folder name; `--force` is never needed.
  - Never put exports inside the repository; they would contain student and user data.
  - Expect a `firebase-debug.log` to be created and removed in the folder where a command runs.
- **Incident (3 Dec 2026):** read-only `firebase --version` / `--help` calls run from the repository root removed the
  owner's untracked `firebase-debug.log`. It held no credentials and was not evidence, but it is not recoverable. The
  emulator and its data were unaffected (fingerprints re-checked). The owner accepted the incident as non-blocking.
  The log was not recreated. CLAUDE.md (Windows environment notes) now requires Firebase CLI commands to run from a
  directory outside the repository, with an explicit, verified `--config` path where configuration is needed.

**Recommendation-ranking decisions (owner, 3 Dec 2026). MANDATORY before structured recommendations are activated;
recorded only, not implemented:**

1. Never present an alphabetical Top 3 as personalised when there is no meaningful distinguishing signal.
2. Interest-based ranking requires valid canonical interest selections (the interest-card categories).
3. With no meaningful ranking evidence, return an explicitly **unranked** eligible-programme list.
4. Replace the broad keyword matching (`evaluate_interest_match`'s STEM crossover) that gives unrelated categories high
   suitability.
5. Use an explicit, explainable mapping from canonical interest categories to programme suitability.
6. Academic eligibility stays a hard gate.
7. Never invent an assessment score.
8. Only server-validated assessment evidence may rank as a trusted assessment.
9. A single student-wide assessment (or academic) score applied identically to every programme cannot distinguish
   programmes, and must not be presented as if it did.
10. Admissions-review and conditional candidates stay separate from the primary Top 3.

**M4-4 implementation plan (proposed; each step separately approved; reuse first):**

- **M4-4A to M4-4E were DEFERRED to the Student Module developer on 3 Dec 2026** (M4-4A was stopped during
  inspection; nothing was implemented). Handover, findings and the proposed `academicProfile` / `ocrDraft` storage:
  [STUDENT_MODULE_HANDOVER.md](STUDENT_MODULE_HANDOVER.md). The plan below is kept as proposed.
- **M4-4A — Student academic profile (backend first):**
  - Add an authenticated `PUT`/`GET /me/results` FastAPI route. It takes identity from the token, never from a client
    user ID. It stores qualification type (SPM only for now), SPM exam year, intended intake (one of the catalogue's
    intake codes) and the grades.
  - Profile completeness is computed **server-side**.
  - Validation is shared by manual entry and the future OCR path. It reuses `services/subject_catalogue.py` and
    `eligibility_evaluator.prepare_student`: canonical subjects, controlled grades (the existing `VALID_GRADES`), and
    duplicate and conflicting entries rejected.
  - OCR results become an `ocr_unconfirmed` draft that the student must confirm. No browser-asserted `verified`
    status. OCR stays deferred (M1.5C).
- **M4-4A rules:** the browser no longer writes `results` (Admin-SDK writes through FastAPI), or `isValidResults` gains
  the new fields. Owner choice; the server-only route is recommended. Follows the FIRESTORE_BASELINE change procedure,
  with rules tests.
- **M4-4B — Frontend entry:** reuse `ManualGradeEntry.jsx` and `utils/gradeEntry.js`:
  - a searchable canonical subject picker fed by a backend subject list;
  - a grade drop-down;
  - duplicate prevention in the UI (the server stays authoritative);
  - qualification, exam year and intake selectors in `Profile.jsx` / `ProfileIngestion.jsx`;
  - interest cards kept as canonical categories.
- **M4-4C — Recommendation endpoint:** authenticated `POST /me/recommendations`, behind a disabled feature flag:
  - reads the caller's own results and interests server-side and uses `structured_recommendation.recommend()`;
  - adds `other_routes` and an admissions-review section;
  - implements ranking decisions 1–10, including an explicit interest mapping and the unranked state;
  - the assessment component is `not_used` until server-validated assessments exist.
- **M4-4D — Frontend recommendation states:**
  - `Recommendation.jsx` and `PreparationPlan.jsx` consume the endpoint;
  - states: final, preliminary, not available, unranked, conditional, admissions review;
  - remove the `unikl_foundation_testplan.json` imports, with no JSON fallback;
  - `AllPrograms.jsx` uses `/programs`.
- **M4-4E — Backend cut-over:**
  - `routes/assessment.py` and `rag_orchestrator.py` read programmes and IDs through the repository;
  - E3/E4 resolved;
  - ChromaDB re-index from Firestore (`seed_chroma.py`, separately approved);
  - legacy recommender retired after owner verification.
- **T101 prerequisites (unchanged):**
  - excluded from the legacy recommender;
  - accurate link labelling;
  - the owner accepts the record;
  - a separately approved migration;
  - after M4-4E.
- **Then:** owner emulator walkthrough → staging project (M3D-1) and rehearsal → owner-authorised production backup and
  migration with the same fingerprint gates.

### AL. Admin Batch 1 — Manage Programmes (Committed Locally; Browser Verification Pending)

> **Status (3 Dec 2026): IMPLEMENTED; automated validation accepted by the owner; COMMITTED LOCALLY as `38a9e86`
> (`feat(admin): implement programme catalogue and eligibility management`), not pushed. Browser verification PENDING.** Programme writes exist only
> when the backend runs in Firebase emulator mode. No production or staging access, deployment, rules change,
> migration, seeding, ChromaDB re-index, AI call or structured-recommendation activation. The migrated emulator
> catalogue was not touched (tests use synthetic data in memory).

**Gap analysis before the batch:** authentication/admin access, Dashboard and Manage Users (M3A, M3B, M3C)
complete; programme management, intake, resource, archive/reactivate and structured-eligibility management
missing (only public read-only `/api/programs` and offline scripts); programme audit missing (account audit only).

**Implemented:**

- `backend/services/program_admin_service.py`, `backend/routes/admin_programs.py` (mounted in `main.py`):
  - read (every mode, `require_admin`): `GET /api/admin/programs` (archived included; search, level, status,
    institute and rule-state filters; catalogue counts; invalid document IDs), `/reference-data`, `/{id}` (eligibility
    object, rule state and validation errors, version token, alternatives and back-references, allowed actions,
    intake warnings), `/{id}/audit`;
  - write (emulator mode only; 404 otherwise, before authentication): `PATCH /{id}/details` (short description,
    knowledge context, campuses, link), `PUT /{id}/resources`, `PUT /{id}/intakes` (manifest tokens with the citing
    source document and date), `POST /{id}/eligibility/check` (dry run), `PUT /{id}/eligibility`,
    `POST /{id}/archive`, `POST /{id}/reactivate`.
- Safeguards: stable IDs; field-level updates only (no create, set or delete call); version token +
  last-update-time precondition (`PROGRAM_CHANGED`); whole prospective document re-validated with
  `normalize_program` and `firestore_storage`; mandatory reason; audit record in `programme_audit/{operationId}`
  committed in the same atomic batch (actor uid, changed fields, before/after, status and rule state); unknown commit
  outcomes reported as `WRITE_OUTCOME_UNKNOWN`. Programme documents get `updated_at` only: no administrator uid is
  written to the publicly readable `programs` collection, and responses say only "by you" / "by another
  administrator".
- Eligibility guards: schema v1 validation; storage checks (nested arrays refused); `verified` verification and
  `confirmed` applicability cannot be introduced; existing sources and owner interpretations immutable; a move into
  a positive-claim state needs an explicit acknowledgement; revision set by the server (stale editor refused).
- Gated (disabled by design): editing title, level, categories, specialisation, legacy criteria, programme code,
  institute and alternative pathways (live legacy vs structured consistency); programme creation (a new programme
  would enter the live legacy recommender; T101 remains blocked). Reactivation requires a valid eligibility object,
  programme code, institute and at least one intake (Foundation in Science and Arts therefore stays archived).
- Frontend: Manage Programmes list (`AdminProgrammes.jsx`) and Programme Details (`AdminProgrammeDetail.jsx`)
  with edit forms, readable structured rules, JSON rule editor with check, archive/reactivate confirmation and change
  history; navigation enabled; dashboard catalogue summary; shared helpers and badges.

**Evidence:** `tests/test_admin_programs.py` 38/38; `adminProgrammes.test.js` 12/12; `adminNavigation.test.js` 13/13;
full results in the batch report. `tests/test_isolation.py` module count 29 → 30 (22 unit, 8 emulator integration).

**Pending:** owner browser walkthrough of the list, detail, every edit form, archive/reactivate, the concurrent-edit
refusal and the read-only mode (non-emulator backend). **Pre-existing, unrelated:** `npm run lint` reports 20 errors
and 2 warnings in untouched student pages (`Footer`, `Header`, `Layout`, `Stepper`, `LandingPage`, `Register`,
`ForgotPassword`, `AllPrograms`, `Dashboard`, `DummyAI`, `PreparationPlan`, `ProfileIngestion`, `Recommendation`);
every file changed in this batch lints clean.

**Limitations (open):** student pages still read the bundled JSON, so admin edits are not visible there until M4-4D;
`knowledge_context` edits reach the AI assessment only after an approved ChromaDB re-index; admin writes change the
migrated-catalogue fingerprints, so `test_migrated_catalogue_emulator.py` fails after any manual write (by design);
the eligibility editor is JSON-based; audit entries are listed newest-first in memory (fine for the current volume);
no production write path exists.

### AM. Admin Batch 2 — Drafts, Form Editor, M5, M6, Dashboard, Audit and M7 (Implemented; Uncommitted)

> **Status (3 Dec 2026): IMPLEMENTED, UNCOMMITTED; browser verification pending.** Batch 1 is committed as `38a9e86`.
> Writes only in Firebase emulator mode. No production or staging access, deployment, rules change, migration,
> seeding, ChromaDB re-index, AI call, structured-recommendation activation or student-module change (M4-4A–E).

- **Programme drafts** (`services/program_draft_service.py`, `routes/admin_programme_drafts.py`): every `programs`
  reader was inspected first. `programs` is public-read in `firestore.rules` and read directly by `AllPrograms.jsx` /
  `Dashboard.jsx`, so drafts live in `programme_drafts/{program_id}` (denied to browsers by the catch-all rule, read by
  no public API, recommender, RAG or ChromaDB code; a source test enforces it). Create, edit, withdraw (never
  delete); stable IDs; unique programme code across programmes and live drafts; full programme contract,
  catalogue metadata, intake tokens, active alternatives, storage checks; eligibility with the Batch 1 guards and a
  dry-run check; preconditions and atomic audit (`target: draft`). **Publication is not implemented** (gated: the live
  legacy recommender cannot exclude a new programme; same blocker as T101). T101's ID and code are refused.
- **Form-based eligibility editor** (`components/admin/EligibilityFormEditor.jsx`, `RulesEditor.jsx`,
  `utils/eligibilityForm.js`): verification status (never `verified`) and notes, applicability intakes, pathways,
  minimum credits and grades, subject groups from the canonical catalogue (search, wildcard, count, minimum grade,
  distinct subjects), substitutions, conditions, bridging, unresolved items, non-SPM routes, new sources and owner
  interpretations; existing sources and interpretations locked. Any-of alternatives and published references are
  read-only and preserved; "Duplicate as alternative" expresses alternatives as separate pathways. The JSON editor
  remains as the labelled advanced mode. All server guards unchanged.
- **M5 Programme Criteria** (`GET /api/admin/criteria`, `AdminCriteria.jsx`): rule state, verification,
  applicability, pathways, conditions, unresolved items and validation errors across programmes, with the legacy
  criteria for comparison; editing per programme. **Legacy-criteria editing stays gated** (approved M5 roadmap
  wording; live legacy vs structured consistency).
- **M6 Preparatory Resources** (`GET /api/admin/resources`, `AdminResources.jsx`): all resources with search,
  subject and platform filters, shared-link and missing-resource checks; edit and remove reuse the Batch 1 resource
  endpoint after re-reading the programme version (a changed resource is never overwritten).
- **Dashboard** (`GET /api/admin/dashboard`, `services/admin_dashboard_service.py`): programme counts, rule states,
  resources, drafts; aggregate student-profile counts by type, journey step and progress, results-record and
  assessment counts (field masks; no name, email, uid, grade or answer); announcements; latest changes. A failed
  section is `null` ("unavailable"), never estimated.
- **Change History** (`GET /api/admin/audit`, `AdminAudit.jsx`): combined programme and draft audit, filters for
  change type, record type, date range, own changes and search; no administrator uid or field values.
- **M7 System Information** (`services/system_service.py`, `routes/admin_system.py`, `AdminSystem.jsx`): backend
  mode, write capability, reference-data versions and feature states (no project ID or secret); announcements
  (`announcements`, `announcement_audit`) with create, edit, publish, unpublish, archive and restore, preconditions
  and atomic audit, never deleted; public `GET /api/announcements` (published only). Showing announcements to
  students is Student Module work.
- **Navigation:** every module available; new Programme Drafts and Change History entries.

**Evidence:** `tests/test_admin_batch2.py` 24/24; `tests/test_admin_programs.py` 38/38; disposable-emulator write
integration (`integration_tests/test_admin_writes_disposable_emulator.py`, project `demo-route2unikl-disposable`,
Firestore `127.0.0.1:8181`, started with `firebase emulators:exec` from outside the repository and discarded) 7/7,
including a real `FailedPrecondition` race with no programme change and no audit record, and a real `AlreadyExists`;
`eligibilityForm.test.js` round-trips all 35 reviewed rule objects unchanged. `tests/test_isolation.py` module count
30 → 32 (23 unit, 9 emulator integration). The main development emulator was not running and was not touched.

**Limitations (open):** publication from drafts; legacy-criteria editing; alternative-pathway editing for existing
programmes; draft code uniqueness is checked by reading (not a transactional reservation); the combined audit reads
the whole audit collection (fine at the current volume); announcements are not yet shown to students; the form
editor cannot edit any-of items or published references (advanced JSON only).

### AN. Admin Batch 3 — Fixes, Catalogue Restore and Local Demonstration Setup (Implemented; Uncommitted)

> **Status (3 Dec 2026): IMPLEMENTED, UNCOMMITTED; owner browser verification pending.** No production or staging
> access, deployment, rules change, migration plan, ChromaDB re-index, AI call, draft publication or T101 creation.

**Fixes.**

- **Atomic programme-code uniqueness for drafts:** `programme_code_claims/{code}` (`code`, `draft_id`, `active`) is
  created, or re-activated with an update-time precondition, in the same batch as the draft and its audit record;
  withdrawal and code changes release it in that batch. A concurrent second claim fails the whole batch (no draft,
  claim or audit record) and answers 409 `PROGRAMME_CODE_IN_USE`. Verified with two simultaneous requests held at a
  barrier after their reads: in the fake and against a disposable emulator, exactly one commits.
- **Batch 2 source-guard failures** (`test_program_importer`, `test_reviewed_catalogue_2027`): false positives (a
  docstring containing the T101 file marker and a dashboard key `"drafts"`); both modules contain no file read (now
  tested). T101 protection is tested behaviourally: its ID and code are refused, and it never appears in
  `programs`, drafts, claims, audit records or the public API.

**Catalogue restore (owner-authorised, 3 Dec 2026).** New `backend/scripts/restore_programs_snapshot_emulator.py`
(emulator `demo-route2unikl` only; reuses the planner's checks and fingerprints and the executor's `decode_value`;
dry run by default; refuses a non-empty `programs`; one create-only atomic batch; full read-back; never-overwriting
evidence file outside the repository). Snapshot SHA-256 `d11a7ff0…6904726` verified (also against `SHA256SUMS.txt`).
Result: content fingerprint `b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8` (exact); 35 documents,
34 active, 1 archived, 34 eligibility objects, T101 absent. **New update-time fingerprint (restoration evidence)**
`eaef945d2b512f0cee844f353b7eda0f63af04f0521d3ed222bdf7058ffcff13`; evidence file
`migration-evidence/ADMIN-B3-RESTORE/programs-restore-evidence-20261203T133536735622Z.json`. A second run was refused
(collection not empty). `integration_tests/test_migrated_catalogue_emulator.py`, unchanged: 14 of 15 pass; the
update-time check fails by design (`d78bb545…` recorded vs `eaef945d…`); its constant was **not** changed.

**Emulator persistence (native import/export; data outside the repository).** Folders next to the working tree:
`route2unikl-emulator-run` (working directory for every Firebase CLI command), `route2unikl-emulator-data\baseline-2026-12-03`
(pristine export: the restored catalogue plus one synthetic administrator; never imported with export-on-exit) and
`route2unikl-emulator-data\current` (the working copy). Verified before export: Firestore holds only `programs`, Auth
only `admin.demo@example.test` (claim `admin: true`). Re-import verified: content fingerprint unchanged; each import
assigns new update times (`87a318fa…` on the verification start). Daily start (stop with Ctrl+C to save):

```powershell
Set-Location <workspace>\route2unikl-emulator-run
firebase emulators:start --only "auth,firestore" --project demo-route2unikl `
  --config <repo>\firebase.json `
  --import <workspace>\route2unikl-emulator-data\current `
  --export-on-exit <workspace>\route2unikl-emulator-data\current
```

Reset to the baseline: stop the emulators, delete `current`, copy `baseline-2026-12-03` to `current`. Programmes only:
start without `--import` and run the restore script (section 4.14 of CATALOGUE_2027_MIGRATION.md).

**Demonstration administrator:** `admin.demo@example.test`, created in the Auth emulator with the documented REST
procedure (section 8 K) and the claim `admin: true`; the password is not stored in the repository.

**Evidence:** `test_admin_batch2.py` 31/31; `test_restore_programs_snapshot.py` 11/11; disposable-emulator writes 8/8;
`test_isolation.py` module count 32 → 33 (24 unit, 9 emulator integration).

### AO. Admin Module — Owner UAT, UI Refinement and Acceptance Preparation (Implemented; Uncommitted)

> **Status (3 Dec 2026): IMPLEMENTED, UNCOMMITTED; final owner browser re-check pending.** No new feature milestone,
> dependency, student-module change, cloud access, deployment, AI call or ChromaDB indexing.

**Owner UAT (manual, local emulators, 3 Dec 2026) — passed as reported by the owner:** admin login and dashboard
statistics; student registration and retrieval in Manage Users; student disable, enable and deletion; administrator
self-account protection; student access refused on admin pages; programme catalogue and details; archive and
reactivation (34/1 → 33/2 → 34/1); structured eligibility editing with audit records; draft creation; duplicate
programme-code rejection; draft withdrawal with audit records; Programme Criteria; resource editing and removal;
System Information; announcement creation, publication and public API retrieval. **Defects reported:** responsive
layout problems on several pages and draft operations labelled "Other change" in Change History (both fixed below).

**UI refinement (shared layout and components first):**

- Layout: the content area no longer clips wide content (`overflow-x-hidden` removed; `min-w-0`); wide tables scroll
  inside their card (`TableScroller`); scroll padding keeps headings clear of the sticky header; header controls never
  shrink; the sidebar's navigation scrolls so the Log out button stays visible on short screens; long emails and IDs
  wrap (`wrap-anywhere` instead of `break-all`).
- Terminology: milestone codes removed from every admin screen and backend message shown to admins; intakes shown as
  "January/February 2027", "July 2027", "October 2027" (stored tokens unchanged); statuses capitalised; feature states
  Available / Not active yet / Restricted / Unavailable / Read-only; grades as "Credit (C or above)" / "Pass (E or
  above)"; links as "Open programme page" / "Open resource" (same destinations); IDs, versions, schema and policy
  references in collapsible "Technical information"; plain explanations that admin changes are not yet visible on
  student pages and why publishing and legacy-criteria edits are unavailable.
- Pages: compact dashboard banner, responsive statistic grids, "Not available" distinct from 0; numbered, collapsible
  academic pathways with source descriptions; form-editor options show readable grades, statuses and subject names;
  drafts form in six labelled groups with required markers, existing-category suggestions (free text still allowed;
  contract unchanged), searchable alternative-programme picker and programme-ID suggestion with an availability hint;
  draft status shown separately from validation; duplicate-code errors name the conflicting programme or draft
  title; Resources page with a programme filter, pagination (20 per page), shared and possible-duplicate flags and an
  Add resource action (same validated endpoint); Change History labels "Programme draft created / edited /
  withdrawn" with draft titles; System Information split into configuration and feature availability; Manage Users
  shows the email once and keeps the user ID in technical information.

**Data-quality findings (preparation resources; accepted baseline snapshot, read-only; nothing changed):** 118
resources, 36 distinct platform names with no spelling or case variants (24 used once; mostly site or channel names;
YouTube 38, OpenStax 29); 9 titles occur more than once: 8 are genuine shared resources (same link; 18 links are shared,
up to 7 programmes each) and 1 is a likely accidental duplicate (“Principles and Timing I (YouTube)”, twice in Diploma
in Animation with two different videos); no link repeated within one programme; all links https. Owner decision
needed before any cleanup.

**M4-3D5 verification of a restored catalogue:** `integration_tests/test_migrated_catalogue_emulator.py` keeps the
strict original check by default (content **and** the original update-time fingerprint `d78bb545…`). A restored
catalogue is verified only when declared explicitly (`ROUTE2UNIKL_CATALOGUE_STATE=restored_snapshot` and
`ROUTE2UNIKL_RESTORE_EVIDENCE=<restore evidence file>`): the evidence must name the accepted snapshot (SHA-256
`d11a7ff0…`) and content (`b2c34399…`), and the live content fingerprint must equal it exactly; update times are not
compared. No fingerprint constant was replaced. Not yet run live: the working emulator holds UAT edits, so its
content correctly no longer matches.

**Safe reset after the final browser checks (owner):**

1. Optional, to keep the UAT state and its audit evidence: in a terminal other than the emulators',
   `Set-Location <workspace>\route2unikl-emulator-run` then
   `firebase emulators:export <workspace>\route2unikl-emulator-data\uat-2026-12-03 --project demo-route2unikl --config <repo>\firebase.json`.
2. Stop the emulators with Ctrl+C (export-on-exit saves `current`).
3. Rename `route2unikl-emulator-data\current` to `uat-final-2026-12-03` (kept as evidence), then copy
   `baseline-2026-12-03` to a new `current`. Never modify `baseline-2026-12-03`.
4. Start the emulators with the daily command (section 8 AN) and verify read-only from `backend\` with the emulator
   variables plus `$env:GCLOUD_PROJECT='demo-route2unikl'`,
   `$env:ROUTE2UNIKL_CATALOGUE_STATE='restored_snapshot'`,
   `$env:ROUTE2UNIKL_RESTORE_EVIDENCE='<workspace>\migration-evidence\ADMIN-B3-RESTORE\programs-restore-evidence-20261203T133536735622Z.json'`:
   `.venv\Scripts\python.exe -m unittest integration_tests.test_migrated_catalogue_emulator` (expected 15/15).

**Final owner desktop UAT (4 Dec 2026): satisfactory** (after a backend restart picked up the new System Information
wording). Two follow-ups, fixed:

- **412 px Manage Programmes blank space (root cause confirmed):** measured on a harness rendering the real page and
  header with the app's compiled CSS in headless Edge (synthetic catalogue rows; no login, no emulator): document width
  846 px against a 489 px viewport. Cause: the screen-reader-only text inside table row links is absolutely positioned
  with no positioned ancestor, so it escaped the horizontal table scroller and widened the page. Fix: the shared
  `TableScroller` is now `relative` (the containing block), with no hidden overflow added. After the fix the document
  width equals the viewport at every measured width (489, 723, 979, 1235 and 1395 px viewports).
- **Draft and programme rule labels:** "No rules yet" (no rules object stored) is now shown separately from
  "Unverified" (an existing unverified or invalid object) through a display-only `rules_present` flag; the rule-state
  filter reads "Unverified or no rules". Draft audit labels verified: "Programme draft created / edited / withdrawn".

**Responsive testing limitations:** headless Edge cannot render narrower than about 500 px, so widths below that
(375 and 412 px) were checked only by the positioning mechanism (width-independent), not by a direct render; only the
Manage Programmes page was measured automatically; the other pages, real devices and touch behaviour rely on the
owner's browser checks.

**Incident (3 Dec 2026, 21:44–21:45 MYT):** an emulator session started with the repository root as its working
directory overwrote the untracked `firestore-debug.log` (56,181 bytes from 13:18 → 1,130 bytes). The earlier
content is not recoverable and was not recreated. None of the assistant's emulator runs used the repository root.
Section J's outdated "from the repository root" instruction was corrected to point to section 8 AN.

**Evidence:** backend 969/969; frontend 287/287; build passes; changed-file lint clean; disposable-emulator writes
8/8. Follow-ups (4 Dec 2026): relevant backend tests (admin programmes, drafts, public programme routes) pass;
frontend 287/287; build passes; changed-file lint clean.

### AP. Admin Module Closure (Accepted by the Owner; Uncommitted)

> **Status (4 Dec 2026): ADMIN MODULE ACCEPTED (owner UAT and final desktop walkthrough); clean development database
> restored and verified; awaiting "VERIFIED — COMMIT THIS MILESTONE".** Batch 1 is committed (`38a9e86`); Batches 2–3
> and the UI refinement are uncommitted. Placeholders: `<repo>` is the repository root, `<workspace>` the folder that
> contains it.

**Completed admin functionality (all writes local-emulator only; reads in every mode; `require_admin` everywhere):**
dashboard statistics; Manage Users with disable, enable and delete; Manage Programmes (details, intakes, resources,
structured eligibility with form and advanced JSON editors, archive/reactivate, per-programme history); programme
drafts with atomic code claims (publishing not available); Programme Criteria (M5) and Preparatory Resources (M6)
across programmes; combined Change History; System Information and announcements (M7). Sections 8 AL–AO.

**Results.** Automated: backend unit suite, frontend unit tests, build and changed-file lint pass (final figures in the
closure report); disposable-emulator write tests 8/8; restored-catalogue verification 15/15. Manual (owner, local
emulators): every workflow listed in section 8 AO passed; final desktop walkthrough satisfactory; the 412 px fix was
reviewed in the browser.

**Clean database restoration (4 Dec 2026).** UAT data exported natively to `<workspace>\route2unikl-emulator-data\uat-2026-12-04`
(one synthetic `example.test` administrator; programmes with UAT edits; 10 programme and 3 account audit records; one
draft and one announcement; SHA-256 manifest `SHA256SUMS.txt` beside it). The previous working copy is kept as
`current-before-reset-2026-12-04`; `baseline-2026-12-03` is unchanged and was copied byte-identically to a new
`current`. Verified after a persistent start: 35 programmes (34 active, 1 archived), 34 eligibility objects (31
provisional, 3 incomplete), 118 resources, T101 absent, only the `programs` collection (no drafts, announcements or
audit records), the demo administrator present with `admin: true`, content fingerprint
`b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8` exact. `test_migrated_catalogue_emulator.py`:
restored mode 15/15; default (original migration) mode still fails only its update-time check, as designed.

**Remaining testing limitations:** no automated browser tests (component rendering, keyboard and focus behaviour are
owner-checked only); automated responsive measurement covered Manage Programmes only, and headless rendering below
about 500 px was not possible; real mobile devices not tested; staging and production never exercised (by design);
owner UAT used one synthetic administrator and one synthetic student.

**Restrictions that remain:** draft publication (a published programme would enter the current legacy recommender,
which cannot exclude it; possible after the structured-recommendation switch, M4-4E); T101 creation (same blocker plus
its outstanding record acceptance); legacy-criteria and alternative-pathway editing; all admin writes are emulator-only;
nothing has been deployed (no hosting, no rules deployment); production Firestore has never been migrated or written;
no staging project exists (M3D-1); ChromaDB has not been re-indexed from Firestore.

**Local startup (each in a new PowerShell window).**

1. Emulators — always from `<workspace>\route2unikl-emulator-run`, never from `<repo>`; stop with Ctrl+C to save:
   `firebase emulators:start --only "auth,firestore" --project demo-route2unikl --config <repo>\firebase.json --import <workspace>\route2unikl-emulator-data\current --export-on-exit <workspace>\route2unikl-emulator-data\current`
2. Backend from `<repo>\backend`: clear `GOOGLE_APPLICATION_CREDENTIALS`, `GOOGLE_CLOUD_PROJECT`, `GCLOUD_PROJECT`; set
   `ROUTE2UNIKL_FIREBASE_MODE=emulator`, `ROUTE2UNIKL_EMULATOR_PROJECT_ID=demo-route2unikl`,
   `FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099`, `FIRESTORE_EMULATOR_HOST=127.0.0.1:8080`; run
   `.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000`.
3. Frontend from `<repo>\frontend`: set `VITE_ROUTE2UNIKL_ENV=emulator`, `VITE_USE_FIREBASE_EMULATORS=true`; run
   `node .\node_modules\vite\bin\vite.js --host=127.0.0.1 --port=5173 --strictPort`; open `http://127.0.0.1:5173`.

**Database recovery.** To return to the clean catalogue: stop the emulators (Ctrl+C), rename `current` (keep it as
evidence), copy `baseline-2026-12-03` to a new `current`, start as above, then verify read-only with
`ROUTE2UNIKL_CATALOGUE_STATE=restored_snapshot`, `ROUTE2UNIKL_RESTORE_EVIDENCE=<the restore evidence file>` and
`GCLOUD_PROJECT=demo-route2unikl` set: `.venv\Scripts\python.exe -m unittest integration_tests.test_migrated_catalogue_emulator`
(15/15). Without a baseline export, the programmes can be rebuilt from the accepted snapshot with
`scripts/restore_programs_snapshot_emulator.py` (STUDENT_MODULE_HANDOVER.md section 9).

**Student-module priorities and shared contracts:** STUDENT_MODULE_HANDOVER.md sections 5, 6, 6a and 9.

### AQ. Student Batch 1 — Academic Profile and OCR-Draft Review, M4-4A/B (Accepted and Committed)

> **Status (5 Dec 2026): accepted by the owner and committed on `feature/student-module` (from `32bee7b`), not
> pushed; rules changed in the repository and NOT deployed.**

**Contract.** `results/{uid}` is written only by FastAPI (`services/academic_profile_service.py`); identity comes only
from the verified token (`require_student_data_access`, which also applies the emulator-mode account-access guard). The
document holds `academicProfile` (`schemaVersion`, `qualification`, `examYear`, `intendedIntake`,
`results [{subjectId, grade}]`, `declarationComplete`, `source` `manual_entry`|`ocr_confirmed`, `revision`,
`updatedAt`), an optional `ocrDraft` (`status: ocr_unconfirmed`, `origin`, `entries [{text, grade}]`, `createdAt`,
`expiresAt` = 14 days) and, on every save, the legacy mirror (`userId`, `email`, `results [{subject, grade}]`, `status:
manual_entry`, `recordType`, `verificationMethod`, `updatedAt`) so the AI assessment, the legacy recommender and the
admin summary keep working. Routes under `/api/me`: `GET academic-reference`, `GET`/`PUT academic-profile`,
`POST academic-profile/ocr-draft/confirm|discard`; `POST academic-profile/ocr-draft/simulate` is mounted only in
emulator mode. No route takes a user ID. Saves need the current `expected_revision` and use a last-update-time
precondition (409 `PROFILE_CHANGED` otherwise).

**Validation and readiness.** One validator for manual entry and confirmed readings: canonical subject IDs from the
M4-3D3A catalogue (no historical or unknown subjects, no duplicates), grades A+…G or TH, at most 20 results, exam year
1990…current+2, intake tokens from the catalogue manifest, qualification SPM or a listed other route (no grades). The
server computes readiness: `not_started`, `incomplete` (with the missing checks: results, BM, Sejarah, exam year,
declaration; since the UAT corrections also evidence type, and no longer intake), `unsupported_qualification`, `unsupported_exam_year` (before 2021), `needs_correction`, `ready`.
`ready` means complete, never eligible or verified. Existing legacy `results` are offered for review, never back-filled.

**Rules.** `match /results/{uid}`: owner `get` only (experimental rules: active owner); every browser create, update
and delete refused, including valid payloads and forged `academicProfile`/`ocrDraft` fields. Rules suites on an isolated
emulator: production 44/44, experimental 104/104; negative control against the previous rules: 6 expected failures.

**Frontend.** `UploadResults.jsx` (SPM leavers) and `ManualGradeEntry.jsx` (Form 4/5) wrap
`components/student/AcademicProfilePage.jsx`: searchable subject picker fed by the backend catalogue, controlled grade
lists, duplicate prevention, qualification/exam-year/intake selectors, declaration, server readiness panel, legacy
review prompt and OCR-draft review (upload stays unavailable; a "sample reading" button only in emulator mode,
capability `ocrSimulation`). Structured recommendations remain inactive.

**Tests.** `tests/test_academic_profile.py` (unit, 20), `integration_tests/test_student_profile_disposable_emulator.py`
(7, disposable emulator `demo-route2unikl-disposable` on port 8181), `frontend/src/utils/academicProfile.test.js` (10);
isolation module count 33 → 35.

**OCR provider still required before activation:** provider-terms and privacy review (users under 18, personal data on
result slips), consent and age-policy decision, rotation of the previously exposed key, an authenticated upload
endpoint (size/type limits, no image retention, rate limits, strict output schema) that calls `store_ocr_draft(uid,
entries, "provider")`, and explicit owner approval.

**Owner UAT (4 Dec 2026, local emulators): the 10 core workflows passed**, with four observations, corrected as follows.

1. *Evidence integrity.* The backend did not distinguish SPM results from Form 4/5 school grades. Now
   `academicProfile.evidenceType` is set by the server from `users/{uid}.role` (`spm_leaver` → `actual_spm`,
   `form_4_5` → `current_school_grades`), never from the request; a missing or unknown role refuses the save (409
   `STUDENT_TYPE_UNKNOWN`). School grades are SPM-track only, with a present or future expected SPM year; SPM results
   cannot have a future examination year. The role is chosen by the student at registration and cannot be changed by
   a browser update (`firestore.rules`), but it is self-declared, and under the deployed rules an owner can still
   delete and recreate `users/{uid}` (W1): it is account context, never proof of a qualification. Profiles saved
   before the correction have no `evidenceType`; they are reported (check `evidence_type`, assessment blocked) and
   never re-classified; a stored type that no longer matches the account is `needs_correction`.
2. *Exam year and intake.* Intake is no longer a completeness check. A separate `readiness.intake` reports
   `not_selected`, `not_listed` (new value `NOT_YET_LISTED`: grades can be saved for guidance, no admission claim),
   `possible` (intake year after the SPM year; result-release and admission dates are explicitly not checked) or
   `incompatible` (intake year ≤ SPM year: refused on save; stored UAT records are reported). The UAT case (expected
   SPM 2027, July 2027 intake) is now refused. No official date is assumed.
3. *Navigation.* `readiness.assessment` = complete profile + an intake that is chosen and not incompatible. The page
   disables "Continue to AI assessment" (with the reason) for unsaved changes, an unresolved conflict (new "Reload
   latest saved results" action), a save in progress, a reading under review, or a closed gate. The assessment page
   checks the gate before requesting questions, and `POST /api/assessment/generate-questions` now refuses with 409
   `ACADEMIC_PROFILE_NOT_READY` before any ChromaDB or provider call (503 if the profile cannot be read). The page
   shows that refusal instead of fallback questions.
4. *UI.* Form 4/5 pages say "current school grades … predictive preparation guidance only" with no result-slip
   wording, and offer no reading panel. "Gred" is now "Grade". The qualification field has its own full-width row.
   Unrecognised reading text gets abbreviation suggestions (`PEND. ISLAM` → Pendidikan Islam), shown as "Did you
   mean", never assigned; otherwise "Not recognised: choose the subject yourself".

Tests after the corrections: backend unit 1005/1005; `test_academic_profile.py` 35; disposable emulator 8/8;
frontend 302/302; build passes; changed-file lint clean except four pre-existing findings in `DummyAI.jsx` (identical
at `32bee7b`). Main development emulator: a rules probe confirmed owner `results` writes are refused (403), owner
reads allowed and anonymous reads refused; nothing was written and the programme catalogue was not touched.

**AI assessment inspection for Student Batch 2 (read-only; no change, no provider call).**
- *Starts automatically:* `DummyAI.jsx` requests questions as soon as `/ai-assessment` opens (now only after the
  academic-profile gate allows it). Each opening calls the live providers again.
- *Provider order* (`rag_orchestrator.generate_rag_assessment`): OpenAI (`OPENAI_MODEL`, if `OPENAI_API_KEY`) →
  `call_gemma_cloud` with `GEMINI_API_KEY`, trying `GEMMA_CLOUD_MODEL`, `gemma-4-31b-it`, `gemma-4-26b-a4b-it` and then
  `gemini-2.5-flash` in turn → Ollama Cloud (`OLLAMA_MODEL`, `gemma4:31b`) → static fallback questions.
- *Label mismatch:* `source` is fixed per provider function (`GEMMA_4_31B_CLOUD_RAG` for any success of
  `call_gemma_cloud`), while `model_used` is the model that answered. The UAT log (`gemini-2.5-flash` with
  `GEMMA_4_31B_CLOUD_RAG`) means OpenAI was not configured or failed, and both Gemma models failed or returned
  unusable output before the Gemini fallback answered. The source label is misleading.
- *Matched programme:* one nearest ChromaDB neighbour (`n_results=1`) for the student's interests text, filtered by
  `pathway_category` and then by the programme IDs in the bundled JSON; hard-coded Foundation in Computer Technology
  if the query fails. Grades, eligibility and intake are not used.
- *Data:* ChromaDB (seeded by `seed_chroma.py` from `frontend/src/assets/unikl_foundation_testplan.json`) plus that
  JSON for the ID filter; not Firestore. The page reads `users` and the legacy `results` mirror in the browser and
  saves `ai_assessments` with `academicSnapshot` = the legacy list and `isDemoMode: true`; on non-auth errors other
  than 409 it still falls back to locally generated questions.

**Final acceptance (owner, 5 Dec 2026): VERIFIED — COMMITTED.**
- *Manually verified in the browser (owner, local emulators):* the 10 core workflows (UAT, 4 Dec); and after the
  corrections: current school grades clearly distinguished from actual SPM results; predictive preparation guidance
  correctly explained; a "Not listed yet" intake can be saved; the qualification label is fully visible; the Form 4/5
  declaration is appropriate; "Continue to AI assessment" is disabled while unsaved changes exist.
- *Covered by automated tests only (not re-checked manually after the corrections):* refusal of incompatible intakes
  and future SPM years, unknown student types, evidence mismatch and unclassified legacy profiles; the conflict,
  saving, draft-review and server-gate blocks on Continue; the assessment route's 409 gate; abbreviation suggestions;
  Firestore rules. Accepted results: backend 1005/1005, frontend 302/302, disposable emulator 8/8, rules 44/44 and
  104/104, frontend build passed.

**Remaining limitations:** student type is self-declared; feasibility uses only calendar years; legacy profiles need
one re-save; the assessment remains a demo flow (above) for Batch 2; OCR has no provider, upload, consent or age
handling (Student Batch 1B); the rules change is not deployed; no automated browser tests.

### AR. Student Batch 1B — Result-Slip OCR Recovery, Consent and Secure Pipeline (Accepted and Committed)

> **Status (10 Dec 2026): ACCEPTED by the owner after live browser UAT (AR.4) and committed on
> `feature/student-module` (not pushed). Student-facing OCR remains OFF for real students and every cloud deployment;
> Gemini is reachable only through the local, adult-developer-only demonstration with approved fictional slips.**
>
> *Original status (5 Dec 2026): implemented on `feature/student-module` (from `2c2e1ad`), uncommitted. Student-facing
> OCR remained OFF. No external call was made; the live developer test was not yet approved.*

**Original implementation (recovered from Git).** `326aad5` (May 2026) added browser OCR to
`frontend/src/pages/user/UploadResults.jsx` with `@google/generative-ai`; it was removed in `35e75d6`. Model
`gemini-2.5-flash` first, then `gemini-2.5-pro`, `gemini-flash-latest` and `gemini-3.8-flash` on 503/429 errors;
`responseMimeType: application/json`; the extraction prompt (subject separation for Matematik / Matematik Tambahan,
Malay normalisation, grade letters only, JSON array `[{subject, grade}]`); no image preprocessing (FileReader base64 of
the chosen file, `accept="image/*"`, no size limit); `JSON.parse` of the reply and a substring merge into four default
rows. Weaknesses: the key in `VITE_GEMINI_API_KEY` (delivered to every browser; it must be treated as exposed),
direct browser-to-provider calls, no consent, no age policy, the browser wrote `status: "verified"`,
`recordType: "OFFICIAL_SPM_CERT"`, `verificationMethod: "AI_OCR_GEMINI"` to Firestore, the substring merge (B1:
Matematik Tambahan overwrote Matematik), no output validation, raw provider errors logged to the console.
`VITE_GEMINI_API_KEY` is no longer present in `frontend/.env` (checked by name only).

**Reused:** the prompt (plus a rule forbidding personal identifiers), the model, JSON response mode, the subject
catalogue and abbreviation suggestions, `store_ocr_draft` and the Batch 1 review/correct/confirm/discard flow.
**New:** `services/ocr_providers.py` (provider interface, policy register, server-side Gemini adapter: key in the
`x-goog-api-key` header, one model, no retries, timeout, code-only errors); `services/ocr_service.py` (consent,
policy, image checks, rate limits, output filtering, pipeline); `routes/student_ocr.py`; frontend
`OcrConsentModal.jsx`, `ResultSlipReader.jsx`, `utils/ocr.js`, `utils/ocrApi.js`; developer harness
`backend/scripts/ocr_dev/` (fictional fixtures and scorer).

**API (identity from the token only; no route takes a user ID):**
- `GET /api/me/ocr/status` returns `enabled`, `reason`, `consent` (`decision`, `valid`, `outdated`, `recorded_at`),
  `notice` (version, purpose, provider, sections) and `limits`.
- `POST /api/me/ocr/consent` takes `{version, purpose, provider, accepted}`. It must name the current notice
  (otherwise 409 `OCR_CONSENT_OUTDATED`); extra fields are refused (422).
- `POST /api/me/ocr/result-slip` takes the raw image body (`image/jpeg`, `image/png`, `image/webp`) and returns the
  academic-profile view with a new `ocrDraft` (`origin: "provider"`).
- Refusals use 409/413/415/422/429/502/503/504 with a code and a message that offers manual entry, never 401/403
  (which mean sign-in problems).

**Database:** `ocr_consents/{uid}` = `{version, purpose, provider, decision: accepted|declined, recordedAt (server
timestamp)}`, written only by FastAPI. `firestore.rules` already deny it to browsers (default deny); the rules are
unchanged. The reading is stored only as `results/{uid}.ocrDraft`; `academicProfile` and the legacy mirror never change
until the student confirms.

**Security controls:**
- **Provider:** disabled by default (`ROUTE2UNIKL_OCR_PROVIDER` unset). Even when a provider is configured, the
  policy register permits no provider for students. Credentials are server-side only (`ROUTE2UNIKL_OCR_GEMINI_API_KEY`
  for a future approved backend use; the developer harness uses `ROUTE2UNIKL_OCR_DEV_GEMINI_API_KEY`).
- **Who may upload:** SPM-leaver accounts only, with consent recorded for the current version, purpose and provider.
  A changed notice or provider makes earlier consent outdated.
- **Rate limits:** 5 uploads per student per 15 minutes and 60 per hour server-wide, held in memory per process.
- **Images:** a streaming 5 MB cap; type allow-list; the signature and structure must match the declared type (PNG
  IHDR CRC and IEND, JPEG SOF and EOI, WebP RIFF/VP8 headers); 300–8000 px per side (at most 24 MP since AR.1).
  Since AR.1 the image is also fully decoded and re-encoded without metadata before any provider call.
- **Provider call and output:** 30-second overall deadline (one 503 retry since AR.1); the output must be an array of
  `{subject, grade}` strings (plus `grade_status` since AR.1);
  everything else is ignored. Entries that look like names, identity card or index numbers, emails, schools or
  addresses are removed, and grades containing digits are blanked.
- **Storage and logs:** images are never written to Firestore, disk or logs. Logs carry the uid, provider, image size
  and counts only.
- **Never automatic:** suggestions are never applied, and the profile changes only on confirmation.

**Tests (mocked providers, no network):**
- `tests/test_student_ocr.py`, 32 tests: disabled provider, Gemini blocked even with a key, consent accepted, declined,
  missing and outdated, provider change, browser-supplied consent fields refused, unauthenticated 401, identity from
  the token, invalid formats, oversized, dimensions, provider timeout, failure and invalid output, personal-data
  filtering, image not stored, existing profile preserved until confirmation, manual entry without consent, Form 4/5
  refused, rate limit, the Gemini adapter against `httpx.MockTransport`, and the harness scoring.
- Disposable emulator: `test_09` covers the consent record with a server timestamp and a reading stored beside an
  unchanged profile; 9/9 pass.
- Backend 1037/1037; frontend 306/306; build passes; changed-file lint clean; isolation module count 35 → 36.

**Gemini API compared with Google Cloud Vision** (official pages read 5 Dec 2026):
- **Gemini API** (terms effective 23 March 2026):
  - Users must be 18 or older, and the API must not be used in a service "directed towards or likely to be accessed
    by individuals under the age of 18".
  - Unpaid use (free quota or AI Studio): content may be used to improve Google's products and read by human
    reviewers, and personal information must not be submitted.
  - Paid use (a Cloud project with billing): content is not used to improve products but is logged for a limited
    period to detect abuse.
  - Malaysia is a listed region. The terms describe the API as for professional or business use, not consumer use.
  - Gemini 2.5 Flash no longer appears on the current pricing page, so the model's availability must be confirmed
    before a live run.
  - Strength: it understands layouts and returns structured JSON directly. Blocking problem: the age clause, which
    consent cannot override.
- **Google Cloud Vision API:**
  - Setup: a Cloud project with billing, the Vision API enabled, and authentication by ADC/user credentials locally
    or a service account for the server (the setup guide does not cover API keys).
  - Data: "processed in memory and not persisted to disk" for online calls, not used to train its models, not shared
    with third parties, and covered by the Cloud Data Processing Addendum.
  - Age: no under-18 clause was found in the Google Cloud terms. The 18+ clause in the service-specific terms applies
    to "Generative AI Services"; whether Vision is listed as one could not be confirmed because the services listing
    page returned no content.
  - Cost: the pricing page returned no content; check free units and per-1,000 prices for `DOCUMENT_TEXT_DETECTION`
    in a browser.
  - Suitability: `DOCUMENT_TEXT_DETECTION` returns raw text with positions, not subjects and grades. Our own parser
    would have to rebuild the subject/grade table, which is more work and more brittle on rotated or blurry slips.
    It is the more defensible choice for a service used by under-18s, subject to a privacy review, the DPA, a billing
    account and owner approval.
  - Not implemented; no provider was switched.

**Live developer test (needs separate owner approval; adult developer; fictional slips only):** see the exact
PowerShell steps in the Batch 1B report and in `backend/scripts/ocr_dev/run_ocr_dev_harness.py`. Revoke the
previously exposed Gemini key first and use a new key held only in the terminal session.

**Restrictions that remain:**
- Student-facing OCR stays off until a provider is approved for under-18 users, with a privacy review, the PDPA
  position, the consent wording reviewed by the supervisors, and paid/billing terms.
- The rate limiter is per process (a shared store is needed before scaling).
- Nothing is deployed, and the `results` rules change from Batch 1 is still not deployed.

#### AR.1 Live benchmark corrections (6 Dec 2026; implemented; uncommitted)

**Owner's live developer benchmark** (5 Dec 2026, 23:15–23:27 MYT; fictional slips only; reports kept outside the
repository, unchanged):

| Model | Requests succeeded | Result |
|---|---|---|
| `gemini-2.5-flash` | 0/5 | HTTP 404 for every request (model not served) |
| `gemini-3.5-flash-lite` | 4/5 (one HTTP 503) | 31/31 subjects exact, 28/28 readable grades correct, but only 1/3 ambiguous grades left unresolved: Pendidikan Moral "B?" became B and Matematik "A/B" became A; mean 3,936 ms; no extra subjects; no identifiers |
| `gemini-3.8-flash` | 1/5 | four timeouts at about 60 s; the one success took 55,760 ms; rejected for OCR |

**Corrections:**
1. **Model.** `GEMINI_DEFAULT_MODEL = "gemini-3.5-flash-lite"`. It can be changed with `ROUTE2UNIKL_OCR_GEMINI_MODEL`
   or the harness's `--model` flag. The model ID is validated (it goes into the URL path), and an invalid ID is
   refused rather than replaced. There is never a fallback model. Gemini stays blocked for students by the policy
   register.
2. **Prompt v2** (`PROMPT_VERSION = "spm-slip-v2-2026-12-06"`):
   - every row carries `grade_status` `clear` | `unclear` | `missing`;
   - rows with uncertain grades are kept;
   - unclear grades are copied exactly as printed, including `?` and `/`;
   - no grade is ever inferred, completed or chosen from several;
   - Matematik and Matematik Tambahan stay distinct, and a grade is never moved or copied between them;
   - the v1 instruction to "strip out" text around grades is gone.

   The server does not rely on the prompt. A grade is resolved only if the status is `clear` (or absent, for the v1
   output shape) **and** the text is exactly one valid grade or TH. `B?`, `A/B`, `A (CEMERLANG)`, an empty grade,
   any non-`clear` status or an unknown status all stay unresolved. The printed text is kept for the student to see.
3. **Reliability.**
   - At most one retry, and only for HTTP 503, after 2 s. It is skipped if fewer than 5 s would remain.
   - 400, 401, 403, 404, 429, 500 and every other status fail at once.
   - One overall deadline covers every attempt, the wait between them and reading the response (`asyncio.timeout`;
     30 s, the backend's `PROVIDER_TIMEOUT_SECONDS`).
   - **Why about 60 s was seen:** the harness had its own `--timeout` default of 60 s. It used that for both its
     `wait_for` and the httpx client, so the backend's 30 s never applied to the benchmark. In addition, httpx's
     timeout is per operation (connect, each read), not a total. The harness now defaults to the backend's 30 s.
4. **Benchmark report (format 2).** It records:
   - the model requested, the model version the API reported, the prompt version, the deadline and the retry policy;
   - attempts, HTTP statuses and duration per fixture;
   - successful-request accuracy and overall coverage separately: failed fixtures count in the coverage
     denominators (40 subjects, 37 readable grades, 3 unresolved grades);
   - readable grades wrong or left unresolved, unresolved grades wrongly resolved, dropped rows and failed requests,
     each listed by name;
   - successful latency separately from total request duration (failures, timeouts and retries included).

   Existing reports are preserved: `--report` must name a new file, which is opened with mode `x`.
5. **Actual decoding.** Pillow is declared in `backend/requirements-ocr.txt` (`pillow==12.0.0`, installed in the
   backend venv). `ocr_service.prepare_image`:
   - runs the header checks first (type, 5 MB, 300–8000 px per side, now at most 24 MP);
   - decodes with the declared format's decoder only;
   - checks that the decoded size equals the header size, and refuses animated or multi-frame images;
   - decodes every pixel (corrupt or truncated data is refused), at most 2 at a time, in a worker thread;
   - applies the EXIF orientation and re-encodes without EXIF, GPS, XMP, ICC or text metadata (JPEG stays JPEG at
     quality 92; PNG and WebP become PNG);
   - fails closed if Pillow is missing: status says reading is unavailable, and an upload is refused with
     `OCR_UNAVAILABLE`.

   The harness sends the same prepared image as the backend would.
6. **Retention and deletion.**
   - `ocr_consents` is in `account_action_service.STUDENT_DATA_COLLECTIONS`, so admin deletion and self-service
     deletion both delete it in the same atomic batch and verify that it is gone. The deletion warnings now name it.
   - The actual behaviour is as follows.
     - Image: memory only.
     - Unconfirmed reading: kept until it is confirmed (consumed in the same write), discarded or replaced by a
       new upload, or the account is deleted. An expired reading (after 14 days) cannot be confirmed, stays visible
       with a Discard button, and is removed by the student's next manual save. There is no scheduled deletion: a
       Firestore TTL policy on `expiresAt` would be a deployment decision for the owner.
     - Consent: only the latest decision is kept; withdrawing records `declined`.
   - The consent notice now says this, and that metadata inside the photo file is removed. The notice version is now
     `ocr-consent-2026-12-06-v2`, so earlier consents are outdated.
7. **Review interface.**
   - Draft entries carry `gradeUnresolved`; the view returns `grade_needs_correction` per entry and
     `grades_needing_correction` per draft.
   - An unresolved grade is never pre-filled. Its row is highlighted in amber with "read as ..." and the grade
     select is marked invalid.
   - A summary counts the grades that need correction, and "Confirm these results" stays disabled until each is chosen
     or its row removed.
   - A reviewed row with nothing usable is no longer dropped silently.
   - The server still refuses any grade outside the list (`A/B` gives 422; the reading is kept for correction).

**Tests:**
- `tests/test_student_ocr.py`: 51 tests (32 before). New coverage:
  - real decoding and metadata removal, EXIF orientation;
  - images whose headers are valid but cannot be decoded (bad pixels, no scan data, empty WebP, damaged IDAT,
    animated PNG);
  - Pillow missing, and the decode concurrency limit;
  - grade-status filtering, rows kept, Matematik distinct, a confirmation needing correction;
  - expired readings, and consent records in account deletion;
  - 503 retried once, at most one retry, no retry for permanent errors or when the deadline is short, one deadline
    for every attempt;
  - model configuration without silent replacement, the prompt's rules;
  - report coverage denominators, and refusal to overwrite a report.
- The deletion unit tests now include `ocr_consents`.
- Backend 1056/1056. Frontend 308/308. Build passes.
- Disposable emulator (ports 8181/9199, `demo-route2unikl-disposable`):
  - student profile and OCR 9/9 (`test_09` now uploads a decodable image and checks `gradeUnresolved`);
  - account deletion 14/14 (consent record seeded and deleted).
- Account lifecycle 10/12: 2 failures (`generate-questions` returns 409, the Batch 1 assessment gate, because the
  fixture has no academic profile). The same 2 failures occur on the committed `2c2e1ad` (checked with a `git archive`
  export outside the repository). They predate this batch and are not caused by it; the fixture needs a ready profile.
  **Fixed in AR.2.**

**Next benchmark (owner-run, fictional slips only, new key in the terminal session):** use the backend venv and write
to a new report file, for example `gemini-35-flash-lite-v2-report.json`. The earlier reports are kept. **Run on
6 Dec 2026; see AR.2.**

#### AR.2 Live benchmark v2 passed; closure (6 Dec 2026; implemented; uncommitted)

**Live developer benchmark v2.** The owner ran it on 6 Dec 2026 at 00:48 MYT: an adult developer, the five fictional
slips, a new dedicated key held in the terminal session. Values are taken from the report itself, `report_format` 2.
- Model requested `gemini-3.5-flash-lite`, model version reported `gemini-3.5-flash-lite`, prompt
  `spm-slip-v2-2026-12-06`, overall deadline 30 s, retry policy one retry on HTTP 503.

| Measure | Result |
|---|---|
| Requests | 5/5 succeeded; every one HTTP 200 on the first attempt (no retry used) |
| Subjects | 40/40 found, all exact catalogue matches (none needed a suggestion); 0 missing; 0 extra entries |
| Readable grades | 37/37 correct; 0 wrong; 0 left unresolved |
| Deliberately missing or ambiguous grades | 3/3 left unresolved for the student (`""`, `B?`, `A/B`); 0 wrongly resolved; 0 rows dropped |
| Overall coverage (failed requests count) | identical to the above, because no request failed |
| Fictional identifiers | none in the raw output, none after filtering |
| Latency (successful requests) | mean 1,945 ms, median 1,967 ms, max 2,526 ms |
| Total request duration (all fixtures) | 9,725 ms |

**What this result does and does not show.** It is **synthetic benchmark accuracy**: five computer-generated fictional
slips. Each was rendered with the same layout and fonts, from three row sets (40 subject rows in total), with clean
typography and a known answer key; the "rotated" and "blurry" variants are mild, generated distortions. It shows that the pipeline:
- works end to end (decode, re-encode, provider call, filtering, scoring);
- reads this layout correctly;
- now leaves uncertain grades for the student instead of guessing them.

It is **not** a measure of real-world OCR accuracy on actual SPM result slips. Real slips differ in layout and print
quality, and phone photos bring perspective, glare, shadows, folds, handwriting or stamps and low resolution.
- Five images are far too few for an accuracy rate or a confidence interval.
- One run says nothing about variation between runs or changes in the provider's model.
- Latency was measured from one developer machine at one time.

Real-world accuracy has not been measured. Measuring it would need real slips, which raises the same consent, age and
provider-terms questions that keep student-facing OCR off. Whatever the accuracy, every reading stays an unconfirmed
draft that the student checks, corrects and confirms.

**Reports preserved outside the repository** (`%USERPROFILE%\route2unikl-ocr-dev\`; never committed; SHA-256 recorded
6 Dec 2026):

| Report | Run (MYT) | Bytes | SHA-256 |
|---|---|---|---|
| `gemini-report.json` (`gemini-2.5-flash`, prompt v1) | 5 Dec 23:15 | 1,610 | `689a26c0…06bf2d` |
| `gemini-35-flash-lite-report.json` (prompt v1) | 5 Dec 23:16 | 9,054 | `15dc1e39…ef15a5` |
| `gemini-38-flash-report.json` (prompt v1) | 5 Dec 23:27 | 3,682 | `872d6776…89d1de` |
| `gemini-35-flash-lite-v2-report.json` (prompt v2) | 6 Dec 00:48 | 17,175 | `875f6ca6…14e24a` |

**Closure work:**
- **Lifecycle fixtures fixed.** `integration_tests/test_account_lifecycle_emulator.py`:
  - `registered_student()` saves a complete SPM academic profile (SPM 2025, intake `2027-JUL`, Bahasa Melayu and
    Sejarah included, declaration) through `academic_profile_service.save_profile`, the same validation as the API,
    instead of writing a legacy `results` list. It then asserts that the gate is open.
  - `test_01` now also checks that an active student **without** a profile is refused with
    `409 ACADEMIC_PROFILE_NOT_READY` (reason `profile_not_ready`) before any AI stub is reached.
  - The readiness gate (`routes/assessment.require_ready_academic_profile`) and assessment generation are unchanged.
- **OCR dependency documented.**
  - `backend/requirements-ocr.txt` (`pillow==12.0.0`) is listed in CLAUDE.md (commands and technology table) and in
    section 4.
  - Install it with `.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt` from `backend/`.
  - Without it, OCR reports itself unavailable (fail closed) and the OCR tests fail.
  - Any future backend deployment must install it, together with the still-missing full dependency manifest.
- **Prompt v2 and OCR features unchanged** in this closure step.

**Verification (no external provider, cloud Firestore, deployment or programme change):**

| Requirement | Evidence |
|---|---|
| Account deletion removes `ocr_consents` | Unit: deletion timeline includes `ocr_consents`; `dataPresentBefore`/`After` include it. Emulator: admin deletion (`test_account_deletion_emulator`, 14/14) and self-service deletion (`test_account_lifecycle_emulator`, 12/12) seed a consent record and verify every student document, including it, is gone; a deleted student's old token gets 403 on `ocr_consents` |
| Consent handling | Unit `ConsentTests`: accepted and declined are recorded with a server timestamp; browser-supplied fields are refused; missing, outdated, other-version and provider-change cases; manual entry needs no consent. Emulator `test_09`: a real server-timestamped record; upload refused before consent |
| Expired-draft retention | Unit `RetentionTests`: an expired draft is shown as expired, cannot be confirmed (`OCR_DRAFT_EXPIRED`) and is not deleted by reading; it is removed by the next manual save. A current draft survives a manual save; an expired one can be discarded. The notice states this behaviour |
| Provider disabled | Unit `DisabledByDefaultTests` and `GeminiBlockedForStudentsTests`: with no provider, a mis-cased provider name, or Gemini configured with a key, uploads return `503 OCR_UNAVAILABLE`, the provider is never built and nothing is stored; the real policy register permits no provider for students; without Pillow, status reports unavailable |

**Final test results (6 Dec 2026):**
- Backend unit 1056/1056.
- Disposable emulator (`demo-route2unikl-disposable`, ports 8181/9199, each module in its own process): 107 tests in 9
  modules, all passing.
  - account access service 9; account actions 10; account deletion 14; account lifecycle 12 (previously 10/12);
  - admin writes 8; auth 14; local account flow 9; registration 13; student profile and OCR 9.
- `test_migrated_catalogue_emulator` was not run. By design it is a read-only check of the restored catalogue in
  `demo-route2unikl` on port 8080 and refuses the disposable project, and this batch does not touch programme data.
- Frontend 308/308; build passes.

**Still restricted:**
- Student-facing OCR is off: no provider is permitted for under-18 users, and Gemini remains blocked by its terms.
- Enabling it needs an approved provider, a privacy review and the PDPA position, supervisor review of the consent
  wording and paid/billing terms, and a deployment with `requirements-ocr.txt`.
- The rate limiter is per process.
- Nothing is deployed.

#### AR.3 Google AI Studio OCR: local developer demonstration (7 Dec 2026; implemented; uncommitted)

**Provider decision (owner and FYP supervisor, recorded 7 Dec 2026).** After consultation with the FYP supervisor, the
owner decided to keep Google AI Studio (the Gemini API) as the OCR provider, with an explicit student privacy consent
form:
- model `gemini-3.5-flash-lite`, prompt `spm-slip-v2-2026-12-06`, 30 s overall deadline;
- no switch to Tesseract, Google Cloud Vision or any other provider;
- no further model benchmarking (AR.2 results stand).

**Outstanding provider-terms limitation (separate, and NOT resolved by the decision above).** The Gemini API Additional
Terms (effective 23 March 2026) require users to be 18 or older and do not allow use in a service "directed towards or
likely to be accessed by individuals under the age of 18". Unpaid use must not receive personal information.
- Route2UniKL serves Form 4/5 students and SPM leavers, many of them under 18.
- Neither the supervisor's approval nor a student's consent changes Google's terms.
- Therefore `ocr_providers.POLICIES["gemini"].student_use_permitted` stays `False`. Live OCR stays **off for real
  students and for every cloud deployment** (staging, production, hosting) until the terms question is resolved, for
  example by written confirmation from Google, a different contractual basis, or an adults-only deployment.
- Resolving it is an owner decision outside this code.

**What was built: a local, adult-developer-only demonstration.** It reuses the whole existing pipeline. A separate,
server-controlled path in `services/ocr_service.py` (`demo_access`, `access_for`) is **off by default**. It is
available only when every one of these holds, checked on every request:

| Condition | Enforced by |
|---|---|
| `ROUTE2UNIKL_OCR_DEMO_MODE` is exactly `fictional_slips_gemini` | server environment |
| Firebase was initialised in **emulator** mode with a `demo-` project and loopback emulator hosts | `core.firebase.initialized_config()` (the process's real configuration); staging and production can never enable it |
| the caller's verified uid is listed in `ROUTE2UNIKL_OCR_DEMO_DEVELOPER_UIDS` | server environment, set by the adult developer; never an email, role, consent answer, age claim or browser value. Other accounts see the ordinary "switched off" status and are not told the demonstration exists |
| `ROUTE2UNIKL_OCR_DEMO_FIXTURES` is an absolute folder outside the repository; every file listed in its manifest is a known fixture name and matches its SHA-256 | `demo_fixture_hashes()` |
| a valid key in `ROUTE2UNIKL_OCR_GEMINI_API_KEY` (server only) and Pillow installed | `providers.valid_api_key` (printable ASCII, no whitespace or control characters; refused, not stripped) |
| the upload is **byte-identical** to one of the approved fictional fixtures | SHA-256 check before decoding; anything else gets `422 OCR_DEMO_FIXTURE_ONLY` and never reaches Gemini |

All existing safeguards still apply unchanged:
- the uid comes from the verified token; SPM-leaver accounts only;
- consent is required, for the current version and provider, with a server timestamp; withdrawal is recorded;
- rate limits, image decoding, metadata removal, the 30 s deadline and the single 503 retry;
- output filtering; the reading is an unconfirmed draft (now with `origin: "developer_demo"`);
- explicit confirmation is required, and unresolved grades must be corrected;
- manual entry; account deletion removes `ocr_consents`.

The key never reaches the browser: there is no `VITE_*` variable, and the build was checked for key and setting names.

**Browser workflow:**
- The reader shows a "Developer demonstration (local emulators)" notice only when the server reports
  `mode: "developer_demo"`.
- The consent modal is unchanged.
- The selected image is previewed locally, and a loading indicator shows while the slip is read.
- After a successful reading, the review opens immediately, with unresolved grades highlighted.
- Confirming saves the profile, after which Continue to AI assessment is enabled if the profile is ready.

**Verification (no live Gemini call; your running backend, frontend and emulators were not touched):**
- Backend unit tests 1066/1066, including 61 OCR tests. Ten are new demonstration tests:
  - off by default, exact mode value;
  - listed developer only; others not told; never by email;
  - consent still required;
  - an approved slip gives a `developer_demo` draft, while any other image is refused before the provider;
  - the rate limit and the Form 4/5 refusal still apply;
  - misconfiguration fails closed (relative or in-repository fixture folder, missing key, key with a control
    character or a trailing newline, another provider configured, no Pillow);
  - tampered or unknown fixture sets are refused;
  - emulator only (not initialised, production, staging, non-demo project and remote host all refused);
  - students remain blocked, and the fixture names match the generator.
- Frontend 308/308; lint clean; build passes.
- Disposable emulator: student profile and OCR 9/9, account deletion 14/14, account lifecycle 12/12.
- **Mocked browser run, 21/21 checks.** Setup:
  - headless Edge over the DevTools protocol;
  - a separate fresh emulator (9199/8181, no import or export);
  - a test backend on 8010 with a local mock Gemini endpoint and the assessment AI stubbed;
  - a second Vite instance on 5199 whose local addresses were rewritten in memory only.

  It covered: the demonstration notice; the consent modal (checkbox unticked, Agree disabled, Gemini and retention
  text); consent recorded server-side; preview; loading indicator; a `developer_demo` draft in the emulator with the
  identifier filtered out; two unresolved grades highlighted, with Confirm disabled until corrected; the profile
  saved (`ocr_confirmed`, draft consumed); Continue enabled; a non-fixture image refused without a provider call;
  consent withdrawn; and an unlisted student who sees no demonstration and cannot upload after consenting. There was
  exactly one provider call: model `gemini-3.5-flash-lite`, prompt v2, key in the header only. The harness lives
  outside the repository.

**Startup commands:** see the Batch 1B report of 7 Dec 2026. The key is set from the clipboard, validated and never
displayed; `ROUTE2UNIKL_OCR_PROVIDER` stays unset.

#### AR.4 Owner browser UAT and acceptance (10 Dec 2026; committed)

**Live browser UAT (performed by the owner, an adult developer, with the local demonstration).** Setup: local
emulators (`demo-route2unikl`), backend in emulator mode with the demonstration enabled for the owner's listed uid, the
key set from the clipboard in the server environment only, an approved fictional result slip from
`%USERPROFILE%
oute2unikl-ocr-devixtures`. Claude made no live Gemini call. Result: **passed.**

| Check | Result |
|---|---|
| Google AI Studio integration, model `gemini-3.5-flash-lite`, prompt `spm-slip-v2-2026-12-06` | Passed |
| Privacy consent modal (explicit consent before upload) | Passed |
| Upload and extraction of an actual fictional result slip | Passed |
| Subjects recognised | All six correctly |
| Ambiguous grades | All three highlighted and left unresolved (not filled in) |
| Manual correction and explicit confirmation | Passed |
| Academic profile persisted after a browser refresh | Passed |

This is one demonstration on a synthetic fictional slip; it is not a measure of real-world accuracy on actual SPM slips
(see AR.2).

**Correction after UAT: consent notice v3.** The notice said an unclear grade "is never guessed", which guaranteed
the AI's behaviour. It now says the reading is automated and can be wrong, that an unclear grade should be marked for
the student to choose, and that the student must check every subject and grade against the slip. `CONSENT_VERSION` is
now `ocr-consent-2026-12-10-v3`, so v2 consents are outdated and the modal is shown again. The review form's amber
notice no longer says "Grades are never guessed"; it asks the student to check the other grades too. New test:
`test_notice_does_not_guarantee_accuracy_and_v2_consent_is_outdated`.

**Unchanged:** `POLICIES["gemini"].student_use_permitted` is `False`; live OCR stays off for real students and every
cloud deployment until the provider-terms limitation (AR.3) is resolved by the owner. The supervisor's decision and
student consent do not resolve it.

**Verification for the commit:** backend unit tests, frontend unit tests, lint and build (results in the Batch 1B
commit report). Benchmark reports and fixtures stay outside the repository.

### AS. Student Batch 2 — AI Assessment Integrity and Structured Recommendations, M4-4C (Accepted; Committed)

> **Status (10 Dec 2026): accepted after owner browser UAT and committed on `feature/student-module` (from `2b3bad7`; not pushed). The structured
> endpoint is DISABLED by default and cannot be enabled outside emulator mode; the recommendation page still uses the
> legacy endpoint. No live AI call, no cloud Firestore, no ChromaDB re-index, no programme-data change.**

**Assessment (replaces `/api/assessment/generate-questions` and `services/rag_orchestrator.py`, both removed).**
- Explicit start: `POST /api/assessment/start` (academic-profile gate first, 409 before any provider call), `POST
  /api/assessment/submit` (option indices only; `extra="forbid"` refuses scores and keys), `GET /api/assessment/current`.
- Server-owned sessions `assessment_sessions/{uid}` (browser-denied by the catch-all rule; included in account
  deletion). Answer keys never leave the server before submission; one submission (update-time precondition, atomic
  batch); an unexpired in-progress session is resumed (no re-rolling); five generations per day; two-hour expiry.
- Context: the student's canonical interest fields (at most two) and the active Firestore programmes of those fields
  (titles and summaries as reference data). Blueprint: 3 questions per field, the rest general reasoning; MQF C1–C3
  only (keyed personal/ethics items are not generated: an MCQ cannot measure them). Strict validation of every field.
- Providers (`services/assessment_providers.py`, separate from OCR): exactly one from `ROUTE2UNIKL_ASSESSMENT_PROVIDER`
  with an explicit `ROUTE2UNIKL_ASSESSMENT_MODEL`; **none configured by default**; no fallback chain, retry with another
  model or static questions; the answering model must be the requested one (dated snapshot allowed). Gemini/Gemma via
  the Gemini API is not permitted for students. `synthetic_demo` = fixed labelled demonstration bank, emulator only.
- A legacy-shaped `ai_assessments/{uid}` (server-scored answers) is written in the same batch so the current
  recommendation page keeps working; the structured path never trusts that collection.
- Frontend `/ai-assessment` (`DummyAI.jsx`): Start button, no generation on page load, no browser scoring or
  `ai_assessments` write, provider/model label, demonstration label, clear failure messages, "Skip for now".

**Structured recommendations (`GET /api/me/recommendations`, contract v3).** Flag `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS
=enabled` AND emulator mode (404 otherwise) *(as of 10 Dec 2026; later: staging when listed in
`ROUTE2UNIKL_STAGING_CAPABILITIES` (M5-2), and production only when listed in `ROUTE2UNIKL_PRODUCTION_CAPABILITIES`
(M6-4 P0A, uncommitted; section 8 BC))*. Inputs read server-side for the verified uid: the confirmed
`academicProfile` (readiness must be `ready`; 409 otherwise; an OCR draft is never used), canonical interests, the
server-scored session, and Firestore `programs` on every request.
- Eligibility: `eligibility_evaluator` unchanged (canonical subjects, BM + Sejarah policy incl. TH, provisional vs
  verified vs incomplete rules). Lists: `recommendations` (≤3, ranked), `unranked_eligible`, `conditional_alternatives`,
  `availability_unconfirmed`, `applicability_review`, `admissions_review`, `more_information_needed`,
  `requirements_not_established`, `other_routes`, `predictive_guidance`, `excluded` (definitive only, with
  `unmet_requirements`), plus intake checks, score components, missing evidence, explanations and `resources`.
- Ranking (owner decisions 1–10): S = 0.35 academic + 0.35 interest + 0.30 assessment over the components available
  for every compared candidate (no default, no 85, no redistribution; maximum stated). Academic = mean grade points of
  the subjects that met the programme's own requirements (best results for credits-only rules). Interest = explicit
  mapping (`services/interest_mapping.py`: the programme's `pathway_category` vs the eight interest cards; 100/0/None).
  Assessment = field score only (the overall score never differentiates). Equal scores share a rank (no alphabetical
  tie-break); a tie is never split at the limit; no distinguishing component → `unranked`; fewer than three when fewer
  are supported.
- Form 4/5 (`current_school_grades`): `predictive_guidance` only (on track / with conditions / below published minimum
  / more information / admissions review / requirements not established / other routes); no scores or eligibility
  claims. `NOT_YET_LISTED`: preliminary, no availability claimed.

**Remaining limitations:** the legacy `/recommend` still accepts a client score and defaults to 85 (E4, retired at the
Batch 3 cut-over); MIMET-2 (no admissions-review-only pathway in schema v1); all rules provisional or incomplete; the
synthetic bank and any short quiz are indicative only; the assessment provider/model for students is an owner decision.

**Verification:** see the Student Batch 2 report of 10 Dec 2026 (backend unit, frontend, disposable emulator, build).

#### AS.1 Browser UAT corrections (10 Dec 2026; uncommitted)

Owner browser UAT confirmed profile retrieval, synthetic generation, submission, score calculation, persistence of a
completed result and retake. It found that a refresh during an unfinished assessment lost the selected answers.
Corrections:
- **Autosave and resume.** `PUT /api/assessment/progress` saves the selections so far (option index or null per
  question, never scored) in `progress {answers, revision, savedAt}` of the caller's own `assessment_sessions/{uid}`
  document (so account deletion already removes it). The browser sends the revision it last saw; an older revision, or
  a concurrent write caught by the update-time precondition, is refused with 409 `ASSESSMENT_PROGRESS_STALE` and the
  newer progress, which the stale tab adopts. `POST /submit` accepts the same optional `revision`. Submitted or
  expired sessions refuse changes; saving never generates questions, counts as a generation or extends expiry. The page
  restores the selections and resumes at the first unanswered question, shows Saving / Answers saved / Not saved (Try
  again) / changed in another window, warns before leaving with unsaved answers and disables Submit while saving.
- **Result design (approved).** "Assessment completed!", performance by area (percentage and bar per assessed field,
  then general reasoning), brief learning notes without pass/fail or aptitude labels, a caveat that each area had few
  questions, how the result is used, Continue to recommendations (primary) and Take a new assessment (secondary). The
  overall score and marks stay in the server result for calculations but are not shown. Demonstration label kept.
- **Relevance.** With selected interests, only the eligible programmes in those categories are ranked (at most three,
  fewer when fewer match); other eligible programmes go to `explore_other_programmes` (unranked, with components and
  `EXPLORE_OTHER_PROGRAMME`). No related-interest mapping or partial interest score. Without a selected interest every
  eligible programme is ranked (`ranking.scope`). Eligibility, intake, conditional and admissions-review lists unchanged.
- **Assessment evidence.** Comparability is evaluated within the interest-matched group, so unrelated programmes no
  longer remove the assessment; if a selected field has candidates but no assessment score, the assessment is reported
  `not_comparable` rather than mixing bases. Within one field all programmes share the field score: it orders fields,
  not programmes of one field. Weights unchanged (35/35/30); no redistribution. Each score has a `breakdown` (weight,
  value, used, points). Demonstration scores: `ranking.assessment_basis = "demonstration_field_scores"`,
  `assessment_demonstration` flags. New ranking state `all_tied`: nothing distinguishes the group but it fits the limit,
  so all share rank 1 (a larger undistinguished group stays `unranked`).
- Synthetic Student B now receives Q02 and B50 only; R05 (Marine & Maritime) is listed to explore.

#### AS.2 Owner browser UAT and acceptance (10 Dec 2026; committed)

Owner local browser UAT (emulator mode, `synthetic_demo` provider, structured endpoint flag enabled) passed:
assessment generation, submission and server scoring; completed result persists after a hard refresh; retake;
autosave and recovery of an in-progress assessment after a hard refresh; the approved performance-area results page
(no overall score or raw marks); and `GET /api/me/recommendations` for the existing synthetic student with Sejarah TH:
HTTP 200, readiness `ready`, recommendation status `final`, ranking `no_candidates`, 0 recommended, 0 unranked
eligible, 0 to explore, 0 conditional alternatives, 31 excluded, 3 requirements not established (counts of the other
lists were not part of the check). No programme requiring a Sejarah pass was reported as eligible.

Regression results: backend unit 1129/1129; frontend unit 317/317; frontend build PASS (`VITE_ROUTE2UNIKL_ENV=emulator`);
lint clean on every changed file. Full `npm run lint` still reports **17 pre-existing problems (16 errors, 1 warning) in
legacy files this batch did not change** (down from 21 before Batch 2). Disposable emulator (`demo-route2unikl-disposable`,
ports 8181/9199): 9 modules, 100/100. `test_migrated_catalogue_emulator` was **not run there**: by design it refuses
any project other than `demo-route2unikl` (`PlannerRefused`), so the runner exits 1 for that module alone; it was not
run against the day-to-day emulator data in this batch.

Accepted by the owner ("VERIFIED — COMMIT THIS MILESTONE") and committed locally as `feat(student): implement
persistent assessments and structured programme recommendations` (not pushed). Remaining blockers for Batch 3: the
assessment provider/model for students (owner decision; none configured by default), MIMET-2, all programme rules
provisional or incomplete, the legacy `/recommend` (client score, default 85) and the JSON imports in
`Recommendation.jsx` / `PreparationPlan.jsx` until the Batch 3 cut-over.

### AT. Student Batch 3 — Recommendation Interface, Preparation Plan and RAG, M4-4D/E (Accepted; Committed)

> **Status (11 Dec 2026): accepted by the owner and committed on `feature/student-module` (parent `80800ed`); not pushed. No live AI call, no
> cloud Firebase, no programme-data change, no ChromaDB re-index; `backend/chroma_db/` and `backend/.cache/` untouched.**

**Baseline (read-only).** `integration_tests/test_migrated_catalogue_emulator` was run against the main emulator with the
documented restored-snapshot settings (section 8 above: `ROUTE2UNIKL_CATALOGUE_STATE=restored_snapshot`, the
ADMIN-B3-RESTORE evidence file). The catalogue matched the accepted snapshot and was unchanged afterwards; 14/15 passed.
**Discrepancy:** the recommendation-matrix test still expected the pre-Batch-2 contract (top three always filled, even
by an arbitrary pick from a tie). It could not run in the disposable project, so Batch 2 never updated it. Its
expectations were updated to the current contract (every ordinary eligible programme listed once across ranked,
unranked and explore lists; no Top 3 when unranked or tied at the top; eligibility sets unchanged); now 15/15.

**Recommendation interface.** `Recommendation.jsx` uses only `GET /api/me/recommendations`: recommended cards
(programme details, institute, intake, eligibility claim, interest, assessment, score shown as value / its own maximum
with a weight breakdown, explanations, preparation-plan action) and grouped, collapsible sections (other suitable
options; needs checking; not assessed for you; requirements not met). Honest states: `ranked`, `all_tied`,
`tied_at_top`, `unranked`, `no_candidates`, preliminary, demonstration label, Form 4/5 predictive guidance grouped by
status. With no eligible programme the page explains the most common unmet requirements (BM + Sejarah pass rule, TH
and G are not passes), separates programmes whose rules are not established, and offers next actions. Errors are
explicit (disabled, profile not ready, unavailable); nothing falls back.

**Preparation plan.** `GET /api/me/preparation-plan?programId=` (same flag and emulator-only gate; 404
`PROGRAMME_NOT_AVAILABLE` for invalid, unknown or archived IDs) computes, on every request from the caller's current
evidence, `services/preparation_plan.build_plan`: standing (never upgraded: conditional, review, unmet and predictive are
labelled), formal entry-requirement gaps (selected pathway, BM + Sejarah policy) with the notice that courses never
satisfy them, then ordered learning priorities with reasons. Resources are only the programme's stored, repository-
validated `preparatory_guideline` entries; a resource is linked to a gap only when the subject catalogue resolves its
subject EXACTLY to a gap subject; `link_status: not_checked` (no verification claimed). Trusted field assessment results
add context. `PreparationPlan.jsx` shows standing, gaps, conditions, priorities and resources; no JSON.

**RAG (assessment generation).** `services/programme_retrieval.py`: passages of current active Firestore programmes
(`short_description`, `knowledge_context`) with passage IDs and SHA-256 content hashes; default deterministic BM25
retriever; optional isolated ChromaDB vector adapter over a separate development index (refuses `backend/chroma_db`,
uses the locally cached MiniLM model read-only and refuses to download, telemetry off, every hit checked against the
current passage hash: stale or archived hits are dropped and reported). The assessment session records the retrieval
provenance (method, programme IDs, hashes, passage IDs), assesses only fields with retrieved context (`missing_fields`
otherwise, never invented), puts the passages in the prompt (prompt v2) and requires every external-provider field
question to cite retrieved programme IDs of its field (`source_program_ids`); retrieval failure is 503
`ASSESSMENT_CONTEXT_UNAVAILABLE` before any provider call. The previous ChromaDB index was built from the retired JSON and
cannot be opened without risking writes to a protected directory, so it is not reused. **Evidence is retrieval-only and
mocked-generation only:** retrieval on the 35 reviewed records (both retrievers; all eight fields served; an edited
record's stale passages dropped; no network attempt) and unit tests with mocked providers. **Live RAG with a real
provider has NOT been verified** (no provider approved or called).

**Synthetic isolation and stale evidence.** `assessment_evidence` (server) excludes a demonstration score
(`demonstration_excluded`) unless the local demonstration workflow is active (emulator mode AND `synthetic_demo`
configured; `assessment_service.demonstration_workflow_active`), and marks an assessment generated for other interests
than the current ones `stale`; neither enters ranking or plan context. Contract version 4.

**MIMET-2 representation.** Optional pathway flag `review_only: true` (schema v1, must be explained in `notes`): a
satisfied review-only pathway yields `REVIEW_REQUIRED` / `REVIEW_ONLY_PATHWAY`, never a match; ordinary pathways keep
precedence; tested with fixtures. **No catalogue record was changed**: applying it to R03/R04 needs the bridging wording
verified against P14/P24 and a separately approved emulator catalogue migration (until then R03/R04 keep
`DISPUTED-BRIDGING` in `other_routes`).

**Legacy cut-over.** `POST /api/assessment/recommend` answers 410 `LEGACY_RECOMMENDATIONS_RETIRED` after the access
checks and computes nothing; no route imports the legacy scoring (tested). `services/recommendation_service.py` stays
unrouted as a regression harness for catalogue and importer tests (its default-85 path is unreachable). The
`ai_assessments` mirror stays (server-written) for the Admin overview counts and account detail; no recommendation path
reads it. Admin publication safeguards unchanged.

**Verification (11 Dec 2026):** backend unit 1149/1149 (new: `test_programme_retrieval` 13, `test_preparation_plan` 16); frontend unit 326/326; changed-file lint clean (full `npm run lint`: 13 pre-existing problems in untouched files, down from 17); build PASS (no catalogue JSON, answer keys or provider key names in the bundle); disposable emulator: account_access 9, account_actions 10, deletion 14, lifecycle 12, admin_writes 8, auth 14, local_account_flow 9, registration 13, student_profile 11 (all pass; the migrated-catalogue module refuses the disposable project by design); main emulator read-only `test_migrated_catalogue_emulator` 15/15 with the restored-snapshot settings (collection unchanged). Owner browser UAT: section AT.1.

#### AT.1 Browser UAT Results and Corrections (11 Dec 2026)

**Owner browser UAT (recorded as reported).** Core functionality works:
- Sejarah TH student: 31 excluded programmes and 3 programmes with incomplete rules; preparation guidance correctly
  identified the unmet Sejarah requirement; a tested OpenStax resource opened successfully.
- Stronger synthetic SPM results produced suitable programmes; more than three top-score ties were handled without
  arbitrary ranking.
- Business Management & Logistics interests: Q02 and B50 were the two ranked recommendations. Stale assessment evidence
  was excluded (Q02 70/70, B50 68.6/70); a relevant demonstration assessment at 66.67% gave Q02 90/100 and B50 88.6/100;
  disabling `synthetic_demo` restored Q02 70/70 and B50 68.6/70.
- Invalid programme handling passed.
- Presentation and mobile responsiveness needed correction (below).

**Corrections (no change to eligibility, ranking rules, weights, tie handling, assessment security, resource selection
or retrieval).**
- *Wording.* No internal profile revision number on either page; "suitability index" replaced by "Programme matching
  score" (also in the backend explanation messages; codes unchanged); provisional and confirmed requirements shown as
  distinct badges, with ONE page-level explanation of "Provisional" instead of the same reasons on every card (per-card
  explanations omit provisional, tie and demonstration reasons already stated once); the BM + Sejarah sentence is scoped
  to "programmes with established entry requirements"; the ranking introduction names only the evidence the server
  actually used (`ranking.components_used`) and, when the assessment is not part of the score, why (stale, demonstration
  excluded, not attempted, not covering every compared field); intakes shown as "July 2027" (the token `2027-JUL` is kept
  as the element title and in the data).
- *Ties.* When the backend leaves a score group unsplit (`tied_at_cutoff`, or an `unranked` group whose scores are all
  equal), those programmes are shown prominently as full cards ("Tied for the highest matching score" / "Tied for the
  next place") with a message that the available evidence cannot tell them apart. Lower-scoring unranked programmes stay
  in "Also eligible in your interests" and are never called equal. Every programme with a calculated score (ranked,
  tied, unranked, explore, conditional) shows the same score breakdown with its real maximum and component values.
- *Navigation to plans.* Text links replaced by consistent buttons: "View preparation plan" for lists whose academic
  requirements are met (recommended, unranked eligible, explore, conditional); "View preparation guidance" for unmet or
  uncertain lists (excluded, review, information needed, not established, other routes, availability or intake
  unconfirmed, Form 4/5). The destination is titled accordingly and states "not an eligibility decision" for guidance.
- *Preparation plan* (contract version 2). No revision number; `standing.requirements` states whether the requirements
  used are confirmed for the intake, provisional (not yet confirmed, may change) or not established; entry gaps, study
  support for gaps and optional "Suggested preparation" (alphabetical, no evidence-based prioritisation claimed) are
  separate sections; the field assessment insight appears ONCE above the resources and states that a field result does
  not identify weaknesses in specific topics (the per-item `assessment_context` was removed).
- *Defect: demonstration label on an outside-interest plan.* Cause: the plan set `assessment.demonstration` from the
  session alone (trusted + demonstration), even when the session had no score for the programme's field (Chemical
  Engineering Technology, outside the student's Business interest). Fix: `assessment.used` is true only when a trusted
  score exists for THIS programme's field, and `demonstration` / `insight` only then. Stale and excluded demonstration
  sessions are untrusted, so the plan never uses them (tested). Verified on the 35 reviewed records: the Chemical
  Engineering Technology plan now reports `used: false, demonstration: false`; the Q02 plan reports the demonstration
  insight.
- *Mobile.* Shared `Header.jsx`: below 640 px a compact, accessible menu button (`aria-expanded`, `aria-controls`,
  Escape closes it); the desktop row is unchanged. Shared `Stepper.jsx`: below 768 px a "Step X of 5" line, the current
  step title and a progress bar (`role="progressbar"`); the desktop stepper is unchanged (applies to every student
  workflow page). Cards, buttons and long names stack and wrap; the score breakdown is a stacked list that fits 320 px;
  responsive heading sizes; responsive card padding on the recommendation, plan, assessment, results and interest pages.
  The Firebase SDK emulator banner stays visible (12 px text, compact padding) and the page gets bottom padding so it
  never covers content. Unused imports removed in the touched `Header`, `Stepper` and `ProfileIngestion` files.

**Mobile browser evidence (headless Chrome over the DevTools protocol, local harness).** The real `Layout`, `Header`,
`Stepper`, `Recommendation` and `PreparationPlan` components were rendered with fixtures computed by the real backend
services over the 35 reviewed records (top-score tie of four with two lower programmes, a cut-off tie of eight after one
ranked programme, Business with a demonstration assessment, Sejarah TH with zero eligible, three plans), Firebase and the
API replaced by fixtures, and the SDK's emulator banner reproduced. At 320, 375, 390, 768 and 1280 px, 8 pages × 5 widths
(all `<details>` opened): document scroll width equal to the viewport everywhere (no horizontal overflow, no element
outside the viewport); the mobile menu and compact stepper visible below their breakpoints and the desktop stepper at
768 / 1280 (inside the card); navigation items at least 92 px apart (0 px before, with a 409 px wide document at 320–390
px caused by the navigation row); h1 20 px on phones (24–36 px before); emulator banner 26 px tall at 375 px (42 px at
320 px); menu opens with `aria-expanded="true"` and closes on Escape; 14 consecutive Tab stops all showed a visible focus
ring; no "revision", "suitability index" or "Every programme requires" text. Harness and screenshots are scratchpad-only
(not in the repository). This is layout evidence, not a replacement for owner UAT on a real device.

**Verification (11 Dec 2026, corrections):** backend unit 1152/1152 (`test_preparation_plan` 19: insight shown once and
only from trusted current-field evidence, demonstration in another field not described as used, provisional /
confirmed / not established requirements, suggested-preparation order); frontend unit 334/334 (new: evidence-aware
ranking text, tie split, intake names, provisional consolidation, button labels, no revision text, shared mobile
navigation and stepper); changed-file lint clean (full lint: 9 pre-existing problems in untouched files, down from 13);
build PASS (no catalogue JSON, legacy endpoint, answer keys or "suitability index" in the bundle); disposable emulator
100/100 across nine modules (migrated-catalogue refuses the disposable project by design); main emulator read-only
`test_migrated_catalogue_emulator` 15/15 (restored-snapshot settings). Owner final UAT: section AT.2.

#### AT.2 Owner Final Browser UAT and Acceptance (11 Dec 2026; committed)

**Accepted by the owner ("VERIFIED — COMMIT THIS MILESTONE", 11 Dec 2026).** Verified in the browser (local emulators,
emulator mode, synthetic students):
- negative and positive academic eligibility scenarios; Sejarah TH regression: 31 programmes with unmet requirements and
  3 with requirements not established;
- interest-scoped ranking without a forced top three; fair handling of ties: eight joint top matches shown at 70/70
  while the assessment evidence was stale; score breakdown available for ranked and tied programmes;
- Q02 90/100 and B50 88.6/100 with relevant demonstration evidence, restored to 70/70 and 68.6/70 when the synthetic
  evidence was excluded;
- preparation plans with programme-specific Firestore resources; the relevant assessment insight shown once; the
  Chemical Engineering Technology plan excludes the unrelated Business assessment evidence; provisional requirements
  clearly communicated; invalid programme handling;
- corrected mobile navigation, compact progress indicator and responsive score breakdown; no student-facing revision
  numbers.

**Automated verification (as reported in AT.1):** backend unit 1152/1152; frontend unit 334/334; disposable emulator
100/100; main emulator migrated catalogue 15/15 (read-only); production build PASS; changed-file lint PASS.

**Known limitations at acceptance:**
- Full `npm run lint` reports **9 pre-existing problems in untouched legacy files** (`Footer.jsx`, `Layout.jsx`,
  `LandingPage.jsx`, `Register.jsx`, `ForgotPassword.jsx`, `AllPrograms.jsx`, `Dashboard.jsx`); not addressed in Batch 3.
- Mobile layout was verified in desktop browser device emulation and headless Chrome measurements; **no real-device
  testing** has been done.
- **Live RAG generation is unverified:** retrieval was verified on the reviewed records and generation only with mocked
  providers; no student assessment provider is approved and none was called.

Committed on `feature/student-module` as `feat(student): integrate explainable recommendations, preparation plans and
grounded retrieval` (parent `80800ed`); not pushed or merged.

### AU. M5-1 — Full Admin–Student Integration Verification (Accepted; Committed)

> **Status (11 Dec 2026): accepted by the owner and committed** on `feature/student-module` (parent `1be7653`); not
> pushed. No deployment, rules deployment, cloud Firebase, production credentials, catalogue change, ChromaDB
> re-index or AI provider call. The day-to-day emulator catalogue and UAT accounts were read only (migrated-catalogue
> check); every write ran in the disposable project `demo-route2unikl-disposable`.

**Baseline.** `feature/student-module` at `1be7653` (`80800ed` → `1be7653`); the accepted admin work (`38a9e86`,
`32bee7b` = `feature/admin-module` = `origin/feature/admin-module`) and `main` (`66550b7`) are ancestors of HEAD.
Protected files, emulator data, migration evidence and `stash@{0}` unchanged.

**New evidence.**
- `integration_tests/test_admin_student_integration_emulator.py` (14 tests, disposable project only; refuses to run
  otherwise because the shared set-up wipes its emulators): the REAL `main.app` in emulator mode, REAL Auth-emulator
  tokens (administrator with the `admin: true` claim; two students registered through the real registration route),
  every admin change through the admin HTTP API, every observation through the student HTTP API, browser checks through
  the Firestore REST API against the repository `firestore.rules`.
- `tests/test_integration_invariants.py` (8 unit tests): every student-data route applies
  `require_student_data_access` and no admin dependency; every admin route requires the claim; admin writes, account
  actions and self-deletion exist only in emulator mode; public routes are GET-only; the recommendation routes read the
  server sessions, never the browser-writable mirror; admin status texts (below).
- `tests/test_preparation_plan.py`: the plan endpoint answers 503 on programme or student-record read failures.

**Admin–student integration matrix** (disposable emulator unless stated).

| Scenario | Result | Evidence |
|---|---|---|
| Programme information update (description, knowledge context) | PASS | next recommendation and plan show it (test_04) |
| Archive and reactivation | PASS | absent from every list, plan 404, public API and retrieval; returns after reactivation (test_09) |
| Drafts and publication safeguard | PASS (safeguard) / BLOCKED (publication) | draft never in `programs`, recommendations, plans, public API, retrieval or browser reads; no publish route (test_11). Publication needs an approved process (below) |
| Eligibility requirement change | PASS | stricter rules exclude on the next request with the new revision, plan shows the gap; a stale-revision edit is refused (409); restore works (test_05) |
| Intake availability change | PASS | removing the intake gives `availability` exclusion and `not_offered` plan standing; restore works (test_06) |
| Learning resources create / update / remove | PASS | plan and recommendation item show exactly the stored set; a removed resource never reappears (test_07). "Archival" of a resource is removal from the list (no archived state exists) |
| Announcements | PASS (API) / NOT IMPLEMENTED (student UI) | draft hidden, published visible on public `GET /api/announcements`, archived hidden (test_12); no student page shows announcements (open since Admin Batch 2) |
| Account disable and enable | PASS (backend) / KNOWN GAP (rules) | every student endpoint (recommendations, plan, profile, reference, OCR status, assessment start/progress/submit/current, retired recommend) refuses a disabled account and an earlier session after Enable (401); a fresh sign-in works (test_13). Repository rules still let the disabled token read its own `users` doc (the guard exists only in the experimental rules, which refuse it) |
| Student account deletion | PASS | `users`, `results`, `ai_assessments`, `ocr_consents`, `assessment_sessions` (a real submitted session) removed; record `deleted`; every endpoint refuses; other student and catalogue untouched (test_14) |
| Admin authorisation and student restrictions | PASS | student → admin routes 403; admin claim → student data 403; client-supplied user ID refused; no browser programme writes, Admin included (test_01, test_02, unit invariants) |
| Assessment context after catalogue changes | PASS | retrieval reads current active programmes; an edit changes the content hash of the next retrieval; archived and draft programmes are not retrieved (test_08, 09, 11) |
| Recommendation and plan recalculation | PASS | every scenario above is observed on the next request, without cache |
| Completed sessions keep provenance | PASS | the stored session context is unchanged after later edits and archiving (test_08, 09) |
| Stale and synthetic evidence after catalogue changes | PASS | interests changed → `stale`, no assessment component, plan `used: false`; outside the demonstration workflow → `demonstration_excluded` (test_10) |
| Retired JSON and legacy scores | PASS | no student route imports the JSON or legacy scoring; `/recommend` 410; bundle free of the JSON (unit, build) |
| Firestore rules vs backend-managed records | PASS | own `results` readable, others' denied, browser writes to `results` / `assessment_sessions` denied; `ocr_consents`, `account_access`, drafts, announcements, audit unreadable; the Batch 3 progress flags writable; `role` immutable (test_02) |
| Safe failure (Firestore unavailable) | PASS (unit) | recommendations and plan 503, never empty or default results; assessment 503 codes |
| Stale vector passages | PASS (unit, Batch 3) | `VectorIndexRetriever` drops hash-mismatched hits; not exercised against an emulator index |
| Read-only migrated catalogue (main emulator) | PASS | 15/15, restored-snapshot settings |

**Defects found and corrected (small, intended behaviour already established).**
1. **Archived programmes visible to students** in All Programmes and the Dashboard (both read the public `programs`
   collection directly and listed every document; the main emulator catalogue contains the archived
   `unikl_msi_foundation_science_arts`). New `frontend/src/utils/programmeCatalogue.js` (`activeProgrammes`, same rule
   as the repository: status exactly `active`) used by both pages; unit-tested.
2. **Inaccurate admin status after the cut-over.** System Information said students receive recommendations from the
   original minimum-grade criteria and that eligibility-rule recommendations were "not active"; the programme detail,
   criteria overview, draft form and draft list said the structured rules are "not used for students yet"; the draft
   publication gate said publishing becomes possible "once recommendations use the structured eligibility rules". Texts
   corrected (behaviour unchanged): System Information reports the real switch (`available` only when the structured
   recommendations are enabled on this server, otherwise `not_active`) and the retired minimum-grade path; publication
   stays `restricted` with its remaining dependency. Stale docstrings in `structured_recommendation.py`,
   `program_admin_service.py` and `program_draft_service.py` updated.
3. Test hygiene: the route-usage check in `test_structured_recommendation.py` now matches the module import (System
   Information reads only the on/off switch); `test_isolation` module count 40 → 42.

**Security and lifecycle findings (not changed; owner decision or procedure required).**
- *F-1 (medium, production blocker):* repository `firestore.rules` have no account-access guard; a disabled or deleted
  student's unexpired ID token (≤ 1 h) can still read their own `users` / `results` / `ai_assessments` directly. The
  backend refuses them. Adoption of the experimental guard needs the production `account_access` backfill (FL5) and the
  `FIRESTORE_BASELINE.md` change procedure.
- *F-2 (low):* `ai_assessments/{uid}` is still browser-writable under the rules, but no page writes it any more (the
  server writes the mirror since Batch 2). Recommendations ignore it, but the admin dashboard count and user detail read
  it, so a student could make their own admin summary show a forged "completed" assessment. Proposed: deny browser writes
  (rules procedure) and base the admin summaries on `assessment_sessions`.
- *F-3 (low, accepted W1):* the owner may still delete their own `users` document from the browser (Profile.jsx);
  production self-deletion is not mounted.
- *F-4:* `require_student_data_access` reads the access record only in emulator mode; production relies on
  `verify_id_token(check_revoked=True)` until the backfill.
- *F-5:* the structured path reuses only constants and exception types from the unrouted legacy module.
- The shared emulator set-up (`test_auth_emulator`) wipes the emulators of the project it is given; it is safe only
  with `emulators:exec` (fresh, separate instances). The new module adds an explicit disposable-project check.

**Production configuration audit (nothing enabled).**
- Student recommendations and preparation plans: both need `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled` AND
  emulator mode (404 otherwise). Staging needs an explicit decision to allow `staging` mode for them.
  *(Later: M5-2 allowed staging when listed in `ROUTE2UNIKL_STAGING_CAPABILITIES`; M6-4 P0A (uncommitted, section 8
  BC) allows production only when `ROUTE2UNIKL_PRODUCTION_CAPABILITIES` lists `structured_recommendations`.)*
- Admin writes (programmes, drafts, announcements), account actions, registration, self-deletion, OCR simulation:
  emulator-only routers. Draft publication: not implemented; its original blocker (legacy recommender) is gone; it now
  needs an approved publication process. Title, level, category and code edits: still refused (original reason gone;
  owner decision). Legacy-criteria editing: refused (no student effect any more).
- Frontend: `VITE_ROUTE2UNIKL_ENV` required (L-B: a build without it shows only the error page); API base URL
  hard-coded to `http://localhost:8000`; backend CORS allows only `localhost:5173` / `127.0.0.1:5173`.
- Backend environment: `ROUTE2UNIKL_FIREBASE_MODE` (+ `ROUTE2UNIKL_STAGING_PROJECT_ID`,
  `ROUTE2UNIKL_SERVICE_ACCOUNT_PATH` for staging); `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS`;
  `ROUTE2UNIKL_ASSESSMENT_PROVIDER`, `ROUTE2UNIKL_ASSESSMENT_MODEL` and the provider key (`OPENAI_API_KEY` or
  `OLLAMA_API_KEY`, server only); optional `ROUTE2UNIKL_ASSESSMENT_RETRIEVER`, `ROUTE2UNIKL_RETRIEVAL_INDEX_PATH`; OCR
  variables stay unset for students. Frontend: the six `VITE_FIREBASE_*` (or `VITE_STAGING_FIREBASE_*` with
  `VITE_ROUTE2UNIKL_STAGING_PROJECT_ID`), never a secret.
- Identity isolation: staging must be a separate project (never `route2unikl`, never `demo-…`), its service account
  outside the repository; production checks `serviceAccountKey.json` → `route2unikl`.
- Coordinated deployment: rules (account-access guard, `ai_assessments` write removal) must ship with the backend that
  writes those records and after the backfill; the frontend must ship with the API URL and CORS for its origin.
- Catalogue: all rules provisional or incomplete (U50, C50, H50 not established); T101 absent (record acceptance);
  R03/R04 MIMET-2 `review_only` needs P14/P24 verification and an approved migration.
- Assessment: no provider approved for students (under-18 terms); live RAG generation unverified (needs an approved
  provider, a fixed evaluation set of fictional students and owner review of generated questions against retrieved
  passages). The default BM25 retriever needs no index; the optional ChromaDB index has no build/refresh lifecycle and
  must never use `backend/chroma_db`.

**Recommended staging and real Firebase sequence (each step separately approved).**
1. Commit M5-1; owner UAT of the two corrections.
2. Configuration work (no cloud contact): API base URL and CORS from the environment; finding L-B; a staging switch for
   recommendations and plans; decide the production path for account actions, registration and self-deletion.
3. Rules hardening in the emulator (guard adoption design, `ai_assessments` browser writes removed, admin summaries on
   `assessment_sessions`), via the `FIRESTORE_BASELINE.md` procedure; rules tests.
4. M3D-1: create the staging project (owner), fictional accounts only; staging Firestore seeded from the reviewed
   catalogue through the approved migration tooling; `account_access` backfill rehearsal.
5. Deploy rules, backend and frontend together to staging; run the integration matrix there with fictional data.
6. Provider decision; live RAG validation in staging only; owner review.
7. Catalogue source verification (provisional rules, T101, R03/R04) and the publication process.
8. Production: backup, backfill, catalogue migration, rules, backend, frontend — owner-authorised, with rollback.

**Verification (11 Dec 2026):** backend unit 1161/1161; frontend unit 336/336; disposable emulator 114/114 across
ten modules (new module 14/14; migrated-catalogue refuses the disposable project by design); main emulator read-only
`test_migrated_catalogue_emulator` 15/15 (restored-snapshot settings); changed-file lint clean (full lint: 5
pre-existing problems in untouched files, down from 9); build PASS.

#### AU.1 Owner Browser UAT and Acceptance (11 Dec 2026; committed)

**Accepted by the owner ("VERIFIED — COMMIT THIS MILESTONE", 11 Dec 2026).** Verified in the browser (local
emulators): backend and frontend restart successfully; the archived Foundation in Science and Arts
(`unikl_msi_foundation_science_arts`) is hidden from the student programme catalogue; Admin System Information reports
structured recommendations and preparation plans as available; the Programme Details, Eligibility Criteria and Programme
Drafts descriptions are corrected. Automated verification as above (backend 1161/1161, frontend 336/336, disposable
emulator 114/114 including the 14 new admin–student tests, main emulator 15/15, build PASS, changed-file lint PASS).

**Limitations retained at acceptance:** five pre-existing lint problems in untouched files (`Footer.jsx`, `Layout.jsx`,
`LandingPage.jsx`, `Register.jsx`, `ForgotPassword.jsx`); draft publication remains blocked (approved process needed);
announcements are not shown to students; security findings F-1 to F-4 unresolved; production configuration and staging
not ready (staging project absent, API base URL and CORS hard-coded, L-B, emulator-only recommendation and admin
routes); live AI question generation unverified (no approved provider).

Committed as `test(integration): verify admin-student data flow and correct catalogue visibility` (parent `1be7653`);
not pushed or merged. M5-2 not started.

### AV. M5-2 — Production Configuration, Security Hardening and Release Readiness (Accepted; Committed)

> **Status (11 Dec 2026): implemented and verified LOCALLY ONLY** on `feature/student-module` (HEAD `f071258`),
> uncommitted. No cloud Firebase project was created or contacted, no rules or code deployed, no production
> credential used, no programme record changed, no AI provider called, ChromaDB untouched. Staging and production
> behaviour is verified with environment mocks, local builds with placeholder values and disposable emulators only.
> Runbook: [RELEASE_READINESS_RUNBOOK.md](RELEASE_READINESS_RUNBOOK.md); placeholder configuration:
> `docs/config-examples/`.

**Environment configuration.**
- Backend `core/environment_policy.py`: capability policy per mode (emulator: every gated workflow, recommendations
  still behind `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled`; staging: only workflows listed in
  `ROUTE2UNIKL_STAGING_CAPABILITIES`, an invalid list disables all; production and an invalid mode: none). Every gate
  (admin catalogue writes incl. publication, account actions, registration, self-deletion, recommendations / plans,
  OCR simulation) now uses it; development tools stay emulator-only; readiness also requires Firebase initialised in
  the same mode. `ROUTE2UNIKL_STAGING_CAPABILITIES` is a staging-only variable (refused by emulator and production
  Firebase modes). Existing project-identity checks unchanged (staging never `route2unikl` or `demo-…`; cloud modes
  refuse emulator settings).
- CORS from `ROUTE2UNIKL_CORS_ORIGINS`: emulator default the two local dev-server origins; staging/production require
  exact `https://` public origins; wildcard, path, credentials, loopback or any invalid entry → no origin (fail
  closed); explicit methods and headers. Startup report (mode, enabled capabilities, origin count, problems; never a
  value).
- Frontend `VITE_ROUTE2UNIKL_API_BASE_URL` (`utils/apiBaseUrl.js`), validated before Firebase initialisation:
  emulator default `http://localhost:8000` (loopback with port if set); staging/production require an exact https
  origin; otherwise the "cannot start" page. **L-B resolved:** `vite build` validates the environment, API address and
  Firebase values first and refuses invalid, missing, emulator or production-targeting-staging configurations.
- Frontend staging capabilities: backend registration, login access probe, self-deletion and account actions are
  offered in the UI; the backend policy decides (404 when off). Production unchanged.

**Security findings.**
- **F-1 resolved in the repository (not deployed):** the account-access guard is adopted in `firestore.rules`; the
  test-only experimental rules and suite are retired; `firestore-tests/rules.test.mjs` runs the hardened suite
  (107 tests: active, disabled, deleting, deleted, missing, malformed and re-enabled records; old sessions; admin claim;
  cross-account; backend-only `account_access`).
- **F-2 resolved:** no browser `ai_assessments` create/update (rules); the admin dashboard counts completed
  assessments from `assessment_sessions` (`submitted`, server-scored) and reports legacy `ai_assessments` without a
  submitted session as "legacy, unverified"; the user detail shows the server session (submitted time, attempt,
  demonstration) and flags an unverified legacy record. Historical records are preserved; the server mirror write is
  kept.
- **F-3 resolved in the repository:** no browser delete of `users`; deletion only through the backend workflows
  (admin delete, self-service delete); `role`, `email`, `createdAt` and `account_access` remain browser-immutable.
- **F-4 resolved:** `require_student_data_access` reads and enforces `account_access/{uid}` in EVERY mode (previously
  emulator only); a missing record denies (403), an unreadable one 503; previously issued tokens of disabled/deleted
  accounts are refused immediately (unit tests per mode; disposable emulator: every student endpoint). Admin routes
  keep `require_admin` (claim + revocation check); administrators are excluded from account actions by design.
- Negative controls: re-adding the owner delete (5 failures), `ai_assessments` writes (5) or removing the guard from
  one `users` read (35) fails the rules suite; the suite refuses rules without the guard.

**Account-access backfill.** `backend/scripts/account_access_backfill.py`: dry run by default; explicit
`--expect-project` identity check and `--apply --confirm-project`; reconciles Firebase Authentication, `account_access`
and `users`; reports missing, inconsistent, malformed, deletion-in-progress, orphaned records and profiles and
tombstones (uid digests only); creates only missing records through the create-only `provision_access_record` (state
from Auth; no reactivation; no privilege); safe re-runs; JSON report outside the repository; readiness gate
(`ready_for_hardened_rules`). Rehearsed on a disposable emulator (6 tests): dry run writes nothing; confirmation
required; three records created; existing ones unchanged; re-run creates nothing; backfilled student and
administrator regain browser access under the hardened rules; ready after the downgrade-only reconciliation.

**Controlled draft publication** (`POST /api/admin/programme-drafts/{id}/publish`, admin catalogue write capability).
Requires the admin claim, a reason, the typed programme ID and code, a live draft at the expected version, the full
record validation (fields, institute, level, category, intake tokens, catalogue source, active alternatives, unique
ID and code), valid eligibility rules in a VERIFIED or PROVISIONAL state (unverified, incomplete, conflicting or
no-SPM rules blocked), no existing programme with that ID. One atomic batch creates the programme, marks the draft
`published` (update-time precondition) and writes a draft and a programme audit record; a concurrent creation writes
nothing. T101 stays protected; R03/R04 (MIMET-2) are existing programmes and unaffected. Admin UI: readiness panel,
typed confirmation, confirmation dialog. Verified: 9 unit tests and the disposable integration test (published
programme immediately in the public API, recommendations, preparation plan and assessment retrieval; wrong
confirmation 422; student 403; three audit records). No existing draft or real programme was published.

**Student announcements.** The Dashboard shows published announcements from the public API (drafts and archived are
never sent by the server), newest first, at most five, as text (no HTML), with loading, empty and unavailable states.
No audience or scheduling fields exist in the data model.

**Lint.** The five legacy problems (unused `React` imports in Footer, Layout, LandingPage, `pages/Register.jsx`,
ForgotPassword) removed without rule changes: full `npm run lint` clean.

**Verification (11 Dec 2026).** Backend unit 1193/1193 (new: `test_environment_policy` 12, `test_account_access_backfill`
9, `test_draft_publication` 9; 179 s when run alone); frontend unit 343/343; full lint 0 problems; Firestore rules
107/107 (+ three mutation runs, all detected); disposable emulator 120/120 across 11 modules (new
`test_account_access_backfill_emulator` 6; `test_admin_student_integration_emulator` 14 under the hardened rules,
including publication; migrated-catalogue refuses the disposable project by design); main emulator read-only
`test_migrated_catalogue_emulator` 15/15; builds: no selector / emulator / production without API address / staging
targeting `route2unikl` all refused; staging and production placeholder builds pass. One disposable run showed a
1208 s duration for `test_local_account_flow` that did not reproduce (9/9 in 7.6 s alone); a full unit run that
overlapped the rules emulator took 1256 s (179 s alone). **Not verified:** any cloud staging or production behaviour,
hosting, HTTPS, real devices, live AI.

**Remaining blockers.** No staging project (M3D-1); production policy decisions (which workflows production enables,
backend registration with rate limiting and bot protection — required in the same release as the hardened rules,
because browser registration cannot create the first profile under the guard); backfill in each cloud project before
the rules / backend; hosting, HTTPS, monitoring; no approved assessment provider, live RAG unverified; provisional and
incomplete catalogue rules, T101 and R03/R04 source verification; the staging bundle still embeds the (public)
production web configuration used for its mixed-configuration check (M3D-0B.1 design); real-device testing.

#### AV.1 Local Account-Access Backfill and Administrator Authorisation Correction (11 Dec 2026; uncommitted)

**Local backfill (owner-authorised, `demo-route2unikl` emulator only).** Fresh export
`route2unikl-emulator-data/backup-before-m52-backfill-20261211T182402` (SHA-256 verified; 3 Auth accounts, all
Firestore collections); previous accepted rules from `f071258` preserved in `m52-backfill-evidence-20261211T182516/`
(outside the repository, with the apply and verification reports and before/after fingerprints). Result: exactly one
record created (the administrator, `active`), 0 failed, 0 existing records modified, 3 valid records, ready for the
hardened rules; a second dry run confirmed consistency and idempotency; programmes, profiles, results, assessment
sessions, assessments, consents and all Auth accounts unchanged (fingerprints). The day-to-day emulators were not
restarted.

**Administrator finding (F-4 for administrators).** Root cause: `require_admin` trusted the `admin: true` claim INSIDE
the verified token and never read the current status. Firebase revocation and disabling were honoured (via
`check_revoked=True`), but removing the claim left an earlier token fully privileged until it expired (up to one
hour), a token issued in the same second as a revocation survived (second-granularity revocation), and the
account-access record was ignored for administrators.

**Correction.** `core/auth.verify_current_admin`, called by `require_admin` on every request (no cache): live Firebase
Authentication lookup (exists, enabled, still holds `admin: true` as a strict boolean) and the same account-access
decision as the student-data check; unreadable status → 503 (`AUTH_SERVICE_UNAVAILABLE` / `ACCOUNT_STATUS_UNAVAILABLE`),
never 403 and never allowed. Applies to every admin endpoint (one shared dependency) in every mode. Firestore rules
audit: no rule grants anything for the admin claim (the claim only ever named the token's own documents), so a stale
admin token has no direct privilege; nothing to remove, no permission added.

| Previously issued admin token, scenario | Before | After |
|---|---|---|
| Active administrator, active record | 200 | 200 |
| Auth account disabled / deleted | 403 / 401 | 403 / 401 |
| Claim removed, no revocation | **200** (up to 1 h) | 403 |
| Claim removed, same-second revocation | **200** | 403 |
| Claim no longer a strict boolean (`"true"`) | **200** | 403 |
| Access record disabled / deleting / deleted | **200** | 403 |
| Access record missing / malformed / unknown state | **200** | 403 |
| Status unreadable (Auth / Firestore failure) | 200 (not checked) | 503 |
| Non-administrator | 403 | 403 |
| Forged unsigned token with `admin: true` (emulator limitation) | **200** | 403 (identity still accepted for `/api/auth/me`, documented) |
| Admin disabling / deleting another admin | 403 `ADMIN_TARGET_FORBIDDEN` | unchanged |

**Verification (11 Dec 2026).** Unit `test_admin_authorisation` 8 tests (states, failures as 503, no caching, writes
without side effects); disposable `test_admin_authorisation_emulator` 10 tests with real Auth-emulator tokens (all rows
above, refused writes leave no announcement, stale admin tokens denied direct Firestore writes and other students'
documents, student access unchanged); emulator fixtures now provision administrators' access records. Backend unit
1201/1201; disposable emulator 130/130 across 12 modules (migrated-catalogue refuses the disposable project by design);
Firestore rules 107/107 (rules unchanged); main emulator read-only migrated catalogue 15/15. No frontend change.
**F-4 is resolved for students and administrators in the repository.** Procedure for provisioning and removing
administrators: RELEASE_READINESS_RUNBOOK.md section 6.

#### AV.2 Browser UAT, Final Corrections and Student Announcements Page (16 Dec 2026; uncommitted)

**Accepted browser UAT (owner, local emulators with the hardened rules).** Existing administrator and student accounts
accessed the system under the hardened Firestore rules; the local account-access backfill created exactly one missing
administrator record and all three access records are valid; the emulator restart (12 Dec; working data
`route2unikl-emulator-data/current-m52-20261212T000736`, fresh verified backup
`backup-before-m52-restart-20261212T000736`) preserved all academic and programme data; announcement creation,
publication, student dashboard visibility and archival passed; the fictional programme draft **Z98** was created
without structured eligibility rules and its publication was correctly blocked; disabling the synthetic SPM student
redirected the authenticated session to login, login while disabled was rejected, re-enabling restored access through
a fresh login, and the student's academic data remained accessible. The test announcement is archived. **The
fictional Z98 draft must remain unpublished and must never be included in cloud migration data.**

**Defect: "Assessments: Not available" on the Admin Dashboard.** Root cause: a tile labelled "Assessments" reading
`students.assessment_records` exists only in the committed `f071258` dashboard; M5-2 replaced that backend field with
`students.assessments` (server-scored counts), so a browser still running the pre-M5-2 dashboard module against the
new backend showed the missing field as "Not available". The current backend response was verified correct on the
emulator (`completed` 1, `completed_demonstration` 1, `legacy_unverified` 0), and the working-tree page already read
the new fields; the underlying weaknesses were an unversioned field change with no shared mapping or rendering test,
and a tile that cannot tell a missing field from an unavailable section. Correction: `utils/adminStatistics.js` maps
the exact response fields; the backend adds `completed_genuine`; the dashboard shows four separate tiles (completed
server-scored genuine, synthetic demonstration, in progress, legacy unverified — never counted as completed); a
genuine zero shows 0 and only a missing value shows "Not available"; the user detail uses the same wording
(`assessmentKind`: genuine or synthetic demonstration). Tests: backend counts (unit and real emulator), frontend
mapping of the recorded response shape, stale shapes, and source checks of both pages.

**Student announcements (owner-approved enhancement).** Public API `GET /api/announcements?offset=&limit=` (limit
1-20, default 20; `total`, `next_offset`; published only, newest first, ties by ID; 422 for invalid paging). Dashboard:
the three latest plus "View all announcements". New signed-in page `/announcements` (desktop navigation and mobile
menu): titles, publication dates and full messages as plain text, ten at a time with "Load more", loading / empty /
error states. No read tracking, notifications, categories or search.

**Wording.** System Information explains where students see announcements (new "Student announcements" feature line
and section description); availability notes follow the capability policy (local development setup or an approved
staging setup; production read-only); the draft blocker reads "Structured eligibility rules must be added before this
programme can be published."; the programme-details description no longer claims that students use a separate copy of
the catalogue (inaccurate since Student Batch 3).

#### AV.3 Owner Acceptance (16 Dec 2026; committed)

**Accepted by the owner ("VERIFIED — COMMIT THIS MILESTONE").** M5-2 Production Configuration, Security Hardening and
Release Readiness. Evidence by kind:

- **Local browser UAT (owner, local emulators with the hardened rules):** administrator and student login under the
  hardened rules; student account disable, rejection of the existing session, rejected login while disabled and
  recovery through a fresh login after re-enabling; controlled publication safeguards (fictional draft Z98 blocked
  because structured eligibility rules were missing); corrected admin assessment statistics (genuine 0, demonstration
  1, in progress 0, legacy 0); announcement creation, publication, student visibility and archival; dashboard showing
  the latest three announcements; Announcements page showing all four test announcements newest first; unauthenticated
  `/announcements` redirected to login; mobile layout and navigation.
- **Owner-confirmed (not re-checked by an automated test):** the Z98 draft was withdrawn after the blocked
  publication; all test announcements are archived.
- **Verified by the assistant on the local emulator (read-only or owner-authorised):** the account-access backfill
  created exactly one missing administrator record; all three accounts have consistent active records; verified
  backups (`backup-before-m52-backfill-20261211T182402`, `backup-before-m52-restart-20261212T000736`) and an emulator
  restart without data loss; the running emulators import and export
  `route2unikl-emulator-data/current-m52-20261212T000736` (the old `current` is not used).
- **Automated:** backend unit 1203/1203; frontend unit 350/350; Firestore rules 107/107 (+ three mutation runs);
  disposable emulator 131/131; main emulator read-only migrated catalogue 15/15; full frontend lint 0 problems;
  staging and production configuration builds pass with placeholder values.

**Limitations retained at acceptance:** cloud staging not established; production capability activation blocked;
cloud account-access backfill not executed; production registration safeguards and a coordinated release still
needed; hosting, HTTPS and monitoring outstanding; live assessment provider and RAG generation unverified; catalogue
source verification, T101 and MIMET-2 unresolved; physical-device testing outstanding; fictional Z98, synthetic
accounts, test announcements and all other UAT records must be excluded from cloud migration.

Committed as `feat(security): harden account access and prepare staging configuration` (parent `f071258`); not pushed
or merged. M6-1 not started.

### AW. M6-1 — Real Firebase Read-Only Inspection (16 Dec 2026; complete; uncommitted)

**Owner-authorised, strictly read-only inspection of the production project `route2unikl`** for migration planning.
Nothing was written, deployed, created or reconfigured. Evidence (sanitised aggregates, schema summaries, public
programme comparison and the inspection scripts): `m61-cloud-inspection-20261216T125832Z` (next to the working tree, outside the repository; `SHA256SUMS.txt`).

**Credential and isolation.**
- Identity: impersonated credentials for the dedicated service account
  `route2unikl-readonly-inspector@route2unikl.iam.gserviceaccount.com`, loaded explicitly from an isolated
  credential file outside the repository. Google's token information confirmed the identity of the access token.
  The credential carried no quota project and no delegates. No default credentials, no Admin SDK key, and not the
  owner's own identity.
- Process: a separate subprocess with every emulator, credential, project, proxy and `ROUTE2UNIKL_*` mode variable
  removed. A request guard allowed only HTTPS to `firestore`, `identitytoolkit`, `cloudresourcemanager` and `oauth2`
  `googleapis.com`, only for project `route2unikl`, and only GET plus the non-mutating `testIamPermissions`,
  `listCollectionIds`, `runAggregationQuery` and `tokeninfo` calls.
- Guard self-test: 16 of 16 mutating, emulator and foreign-project requests were refused before sending.
- Firebase Admin SDK: never initialised.
- Effective permissions, checked with `testIamPermissions` (no write was attempted):
  - **granted:** Firestore database and document get/list, index list, statistics; Firebase Auth `users.get` and
    `configs.get`; `resourcemanager.projects.get`;
  - **denied:** all 35 tested write permissions:
    - Firestore document create, update and delete; database create, update, delete, export and import; index changes;
    - Auth user create, update and delete; Auth config changes;
    - Rules ruleset and release changes;
    - project IAM policy, update and delete; service-account `actAs`, token, signing and key creation;
    - API enable and disable; Storage object and bucket writes; Hosting updates.
- Also denied: `getIamPolicy` and `serviceusage.services.use`.

**Cloud project.** One Firestore database `(default)`:
- Native mode, Standard edition, `asia-southeast1`, created 30 Apr 2026;
- **point-in-time recovery disabled, delete protection disabled**, version retention 1 hour;
- no composite indexes.

Firebase Authentication:
- Email/Password only; email enumeration protection on; MFA disabled;
- no reCAPTCHA enforcement, sign-up quota or blocking functions configured;
- 3 authorised domains (localhost, `firebaseapp.com`, `web.app`).

**Firestore inventory** (exact counts; no subcollections; no missing parent documents):

| Collection | Docs | Schema finding |
|---|---|---|
| `programs` | 35 | Identical to the legacy pre-2027 JSON on all 18 legacy fields (35/35; 118 resources; every alternative resolves). **No `status`, `programme_code`, `institute`, `source_document`, `source_as_at`, `application_intakes` or `eligibility`.** All 35 fail the current repository validation (`status must be 'active' or 'archived'`), so the current backend would list no programmes. |
| `users` | 7 | 4 field-set variants. All 7 have `name`, `email` (matching Auth for 7/7), `role` (`spm_leaver` 4, `form_4_5` 3) and `createdAt`. Progress flags vary. 1 legacy document also has `interests` and `latestAssessmentId` (not in the current allow-list). |
| `results` | 6 | All legacy (no `academicProfile`). `userId` equals the document ID (6/6). 3 carry self-asserted `verified` / `OFFICIAL_SPM_CERT` / `AI_OCR_GEMINI` (S2), 3 `manual_entry`. 1 has no `users` profile. |
| `ai_assessments` | 11 | Legacy browser-written records, all `isDemoMode: true`, with client `isCorrect` flags. No server session. **3 belong to deleted Auth accounts**, and 2 more to accounts without a profile. |
| `assessment_sessions` | 5 | **Pre-Student-Batch-2 schema.** Auto IDs, not uid-keyed; `uid` field; no `schemaVersion`; Gemini model names; stored `answer_index`. 4 `in_progress`, 1 `completed`, all one existing account. The current admin dashboard would count them as 4 in progress and 1 other. |
| `spm_results` | 2 | Obsolete collection, not referenced by any code; browser access denied by the rules catch-all. Self-asserted `verified`. Both owners exist. |
| `account_access`, `ocr_consents`, `announcements`, `announcement_audit`, `programme_drafts`, `programme_code_claims`, `programme_audit`, `account_audit`, `account_operations` | 0 | Absent (never created in production). |

**Authentication and account-access reconciliation** (in memory; counts only):
- **Accounts:** 11 total; 1 administrator (claim exactly `true`, no claim anomalies) and 10 others; all enabled; all
  password provider; 4 with verified email; created Apr–Nov 2026.
- **Profiles:** 7 accounts have a `users` profile. 4 do not: the administrator and 3 others.
- **Account access:** no `account_access` records exist. The backfill's own pure classifier (`build_plan`, run on the
  inspected data) reports `create_missing_record` 11 (all `active`, 1 administrator); no inconsistent, malformed or
  orphaned records; no orphaned profiles; `ready_for_hardened_rules: false`.
- **Orphaned records:** 3 `ai_assessments` documents (owners deleted, S4). No orphaned `users`, `results`,
  `assessment_sessions` or `spm_results`.

**Catalogue comparison with the accepted 2027 catalogue** (M4-3D5 snapshot, SHA-256 verified; manifest):
- **Identity:** the same 35 document IDs; no additional or missing programmes; no duplicate IDs, codes or titles;
  `program_id` equals the document ID everywhere; T101 absent.
- **Differences from the accepted state are exactly the approved migration:**
  - the 7 catalogue fields above on 33 programmes;
  - M101 additionally needs the title rename (stored title = manifest `current_title`);
  - Foundation in Science and Arts differs only by `status` (`archived`).
  Applying the approved migration to the cloud's current content therefore reproduces the accepted catalogue.
- **Fields to preserve:** the 18 legacy fields (except M101's title) and the document IDs.
- **Fields to migrate:** `status` (34 active, 1 archived), `programme_code`, `institute`, `source_document`,
  `source_as_at`, `application_intakes`, `eligibility` (34 objects: 31 provisional, 3 incomplete), M101 title.
- **Manual review, not resolved by guessing:** T101 (creation blocked), MIMET-2 (R03/R04) source verification,
  catalogue source verification and provisional rules, D05 data review.
- **Never migrate:** catalogue edits made in the local emulator after the snapshot (UAT); Z98.
- **Tooling:** the existing executor is emulator-only and bound to the emulator import's update times. A cloud
  migration needs a separately approved, cloud-capable executor bound to the inspected cloud update times.

**Cloud usage.** About 94 API requests:
- 91 document reads (25 of them field-masked);
- 6 count aggregations and 67 `listCollectionIds` calls;
- 2 Auth list pages and 1 Auth configuration read; 3 database/index metadata reads;
- 3 `testIamPermissions` and 3 token checks.

That is well under 200 billable reads. No export was made.

**Limitations.**
- The deployed Firestore rules, the project IAM policy, Cloud Storage, backup schedules, Hosting and the billing plan
  could not be read with these roles (the rules deployment of 22 Nov is owner-reported).
- The account-access backfill script itself was not run; its classifier was applied in memory.
- The local emulator was not compared (by design).

**Migration requirements, blockers, sequence, backup and rollback:**
[RELEASE_READINESS_RUNBOOK.md section 9](RELEASE_READINESS_RUNBOOK.md#9-production-inspection-findings-and-migration-plan-m6-1-16-dec-2026).
Nothing implemented or migrated; M6-2 not started.

### AX. M6-2 — Production Migration Preparation and Legacy Data Compatibility (16 Dec 2026; implemented; uncommitted)

**Scope:**
- local implementation and a rehearsal on a disposable emulator;
- **no cloud contact** (no Firebase, staging, billing, IAM, deployment, AI call or migration);
- the M6-1 inspection documentation is committed separately as `b64d630`.

**Legacy assessment compatibility** (`services/legacy_records.py`, `assessment_service.py`, `admin_dashboard_service.py`,
`user_admin_service.py`):
- **What counts as current:** only a session passing `is_current_session` is ever resumed, saved, submitted, shown,
  counted as in progress or completed, or used as recommendation or preparation-plan evidence. It needs:
  - an explicit `schemaVersion` 1;
  - the verified uid as both the document ID and `uid`;
  - a well-formed session ID and a known status;
  - provider provenance;
  - a complete question set.
- **Legacy sessions:** pre-Batch-2 sessions (production: 5, under auto IDs, Gemini-generated) are legacy history, never
  current and never evidence. A legacy session never blocks a new assessment.
- **Preservation:**
  - A legacy document at `assessment_sessions/{uid}` is copied verbatim into `legacy_archive/{uid}` in the same atomic
    batch that replaces it.
  - The same applies to a browser-written `ai_assessments/{uid}` before the server mirror replaces it.
  - Both documents carry update-time preconditions, so a concurrent change fails the whole batch.
  - The mirror now carries provenance (`source`, `sessionId`, `schemaVersion`), so it is never mistaken for a legacy
    record or counted twice.
  - A full (40 records; since 8 AY also 900,000 estimated bytes) or unreadable archive refuses the replacement rather
    than losing data.
- **Admin statistics:**
  - The dashboard reports completed genuine and completed demonstration assessments separately, plus in-progress
    (current sessions only), `legacy_unverified` (browser records in place or archived) and `legacy_sessions`
    (pre-Batch-2 sessions in place or archived).
  - A new `results_confirmation` splits confirmed academic profiles from legacy results awaiting reconfirmation.
  - The user detail adds counts of legacy sessions and archived records; contents are never shown.
- **`legacy_archive/{uid}` design:**
  - Fields: schemaVersion, uid, records [kind, sourceCollection, sourceDocumentId, sourceUpdateTime, archivedAt,
    reason, data].
  - Backend only; the rules catch-all denies all browser access (asserted in rules section 19).
  - Removed by account deletion.
- **Account deletion** now also removes `legacy_archive/{uid}`, `spm_results/{uid}` and the student's auto-ID legacy
  sessions, all in the same fenced batch.

**Legacy student compatibility** (`academic_profile_service.py`, `registration_service.py`, `routes/registration.py`,
frontend `CompleteProfile.jsx`):
- **Results:** existing profiles and results are preserved. Legacy results are offered for review and replaced only
  after an explicit reconfirmation, with the original fields archived verbatim in the same batch. Self-asserted
  `verified` or OCR labels are never trusted, and they never imply OCR consent (consent comes only from
  `ocr_consents`).
- **Accounts without a profile** (production: 3 non-admin) complete their profile through the backend:
  - the name and student type come from the student;
  - the email comes from Firebase Authentication;
  - the write is create-only;
  - there is a Dashboard prompt and a `/complete-profile` page.
- **Administrators** are never asked to create a student profile, and the backend refuses them.
- **Left in place for a retention decision:** the 3 orphaned `ai_assessments` and the 2 obsolete `spm_results` are not
  deleted.

**Catalogue release tool** (`scripts/catalogue_2027_release.py`; CATALOGUE_2027_MIGRATION.md section 4.16): it extends
the approved planner and executor, and its production apply is locked in code. Safety controls:
- dry-run plan by default;
- explicit project and database confirmation;
- emulator, staging and production modes, with credential and endpoint isolation;
- exact source and destination fingerprints (`9ba7d591…` → `b2c34399…`);
- a field-level change plan;
- ID and code uniqueness;
- update-time preconditions;
- stale and divergent sources refused;
- no document replacement and no field deletion (except in rollback);
- idempotent reruns;
- a verified lossless backup and a never-overwritten record;
- post-verification against the accepted catalogue;
- a targeted rollback.

**Registration readiness** (`core/registration_protection.py`; runbook section 11):
- **Rate limiting:** per client (5 per hour) and global (30 per hour); configurable; an invalid value fails closed.
- **Bot protection:** Firebase App Check verification, required outside the emulator; otherwise registration answers
  503.
- **Frontend:** handles 429 and 403, and attaches an App Check token only when a provider is configured.
- **Production capabilities** stay blocked.

**Disposable rehearsal:** `integration_tests/test_production_rehearsal_disposable_emulator.py`, with fictional records
in the M6-1 production shapes and counts. Steps, all passing:
1. legacy catalogue validation (the current backend lists 0 programmes);
2. dry run (writes nothing);
3. injected concurrent write at commit time, rejected atomically by the emulator;
4. stale plan refused;
5. apply, verified exactly, with no change outside `programs`;
6. idempotent rerun;
7. rollback, restoring the exact source, then re-migration;
8. rollback refused after a later edit;
9. backfill: 11 active records, including the administrator and the profile-less accounts;
10. hardened rules: legacy, archive, `spm_results`, auto-ID sessions and orphans are denied to the browser;
11. profile completion;
12. legacy results reconfirmation with archiving;
13. a new assessment over legacy history, with the browser record archived and the mirror marked;
14. admin statistics: completed 1 (demonstration), legacy_unverified 11, legacy_sessions 5, confirmed 2, legacy 4;
15. recommendations use the current session only;
16. account deletion removes the legacy history and nothing else.

A finding from the rehearsal: Firestore keeps a document's update time when a write leaves the content unchanged, so
the concurrency check concerns content changes. When the commit is rejected after another writer's change, the tool
now reports `commit_rejected` with a note, not an unknown outcome.

**Verification:**

| Check | Result |
|---|---|
| Backend unit | 1264/1264 |
| Frontend unit | 359/359 |
| Firestore rules | 109/109 (new section 19) |
| Disposable emulator | 147/147 across 13 modules, including the rehearsal |
| Main emulator | read-only migrated catalogue 15/15 (restored-snapshot mode; content `b2c34399…`) |
| Frontend lint | 0 problems |
| Staging and production builds | pass with placeholder values; an emulator build is refused |

**Observation (pre-existing, not changed):** the staging bundle also carries the public production Firebase web
configuration (`frontend/.env` is loaded in every mode). It is public and not a secret, but it should be separated
before staging. **Resolved in section 8 AY.**

**Owner decisions still required:**
- retention or clean-up of the 3 orphaned `ai_assessments`, the 2 `spm_results`, and the 5 Gemini-generated legacy
  sessions (privacy review);
- `spm_results` and `legacy_archive` deletion with the account (implemented; veto possible);
- the billing plan, export bucket, PITR and delete protection;
- App Check enablement and provider;
- the rate-limit infrastructure;
- the migration service account;
- the maintenance window;
- the staging project;
- hosting, HTTPS and monitoring.

Nothing was committed (M6-2), pushed, deployed or run against a cloud project.

### AY. M6-2 completion patch (16 Dec 2026; implemented and verified; uncommitted)

Targeted fixes before closing M6-2; no new feature. No cloud contact, no billing, staging, IAM, deployment or AI
provider call; no local service stopped; protected files, evidence, ChromaDB, emulator data and `stash@{0}` untouched.

**1. Strict frontend environment isolation** (`frontend/src/utils/browserEnvironment.js`, `vite.config.js`,
`src/firebase.js`, `src/utils/firebaseEnvironment.js`):
- Vite's `envPrefix` now matches no variable, so Vite exposes nothing by itself; `import.meta.env` holds only Vite's
  built-ins.
- `vite.config.js` validates the COMPLETE environment in Node (all cross-environment checks) and defines one constant,
  `__ROUTE2UNIKL_BROWSER_ENV__`, with only the selected environment's variables (emulator: selector, emulator flag,
  optional loopback API address; staging: selector, API address, staging project ID and the six
  `VITE_STAGING_FIREBASE_*`; production: selector, API address and the six `VITE_FIREBASE_*`).
- A refused configuration fails the build; in the dev server it exposes no variable, only the reason
  (`__ROUTE2UNIKL_BROWSER_ENV_ERROR__`), and the browser shows the "cannot start" page. `firebase.js` validates again.
- Production now gets the same project-consistency check as staging (own auth domain and bucket, web app ID of the same
  project number): a mixed or mismatched production configuration is refused. The real `frontend/.env` passes (checked
  locally, values never printed).
- `frontend/.env` was not modified. The running day-to-day dev server (port 5173) reloaded the new configuration by
  itself and serves the emulator selection; it was not stopped.

**Bundle evidence** (counts only; built into the scratchpad, never `frontend/dist`; staging with placeholder values):

| Bundle | Production API key / auth domain / bucket / sender / app ID | Staging values | `VITE_FIREBASE_` names |
|---|---|---|---|
| Staging, before (M6-2 build) | 1 / 1 / 1 / 2 / 1 (present) | 0 | 7 |
| Staging, after | **0 / 0 / 0 / 0 / 0** | present | 1 (an error message) |
| Production, after | present | **0** | 7 |

The string `route2unikl` remains in every bundle only as validation code constants (the rule that refuses the
production project in staging, and the `demo-route2unikl` emulator constant), never as configuration. Dev server
(transformed in middleware mode, no port): emulator mode delivers `{VITE_ROUTE2UNIKL_ENV, VITE_USE_FIREBASE_EMULATORS}`
and 0 production values; an emulator configuration with a staging variable, or without a selector, delivers no
variable and the reason. Refused builds (exit 1): emulator; staging without its values (would have inherited
production); production with a staging variable.

**2. Disposable integration runner** (`backend/scripts/run_disposable_integration.py`, unit tests
`tests/test_disposable_runner.py`): the scratch batch file returned 1 on every run because it included
`test_migrated_catalogue_emulator`, which refuses the disposable project by design. The runner classifies every module
(13 required; 1 excluded with its reason; an unclassified module refuses the run), runs each in its own interpreter,
keeps each module's output and prints a summary table. Exit 0 only when every required module ran ≥ 1 test, passed and
skipped nothing; 1 on any failure, error, empty or skipped module, crash or timeout; 2 when refused (day-to-day ports
8080/9099, another project, missing emulator variables, inventory or argument problems). Evidence through
`firebase emulators:exec`:

| Run | Result | Exit (runner → emulators:exec) |
|---|---|---|
| Full run | 13/13 modules, 147 tests, `RESULT: PASSED` | 0 → 0 |
| Injected failure (`ROUTE2UNIKL_REGISTRATION_MAX_PER_CLIENT_PER_HOUR=1`) | 7/13 passed; the 6 registering modules failed with 429 `REGISTRATION_RATE_LIMITED`, each reported separately | 1 → 1 |
| Script path wrong (an operator error during the work) | nothing ran | 1 → 1 |
| Final full run after all fixes | 13/13 modules, 147 tests | 0 → 0 |

Unit tests use real child interpreters on a temporary package: pass, failure, setUpModule error, no tests, skipped,
import crash and timeout are each detected, and the other modules keep their own results.

**3. Legacy archive review** (owner retention decisions recorded in RELEASE_READINESS_RUNBOOK.md section 12):
- Atomicity and concurrency: the archive append and the replacing write share one batch with update-time
  preconditions on both documents; two concurrent first archivals cannot both create the archive; a concurrent change
  fails everything (unit and rehearsal tests).
- Repetition: a record is archived only while its source is legacy, and the same batch makes the source current, so a
  retry, a lost response or a later workflow never archives it twice (tests: retake does not re-archive the mirror).
- In production the 5 legacy sessions have auto IDs, so they are never replaced and never archived; per student at
  most one `ai_assessments` and one `results` record will be archived (a few KB).
- **Defect fixed (size):** the 40-record cap does not bound bytes; a document over Firestore's 1 MiB limit would be
  rejected at commit as a generic "unavailable" that no retry can fix. `queue_archive` now estimates the stored size
  (Firestore's published storage-size rules; checked against the documented example) and refuses above 900,000 bytes
  with `LEGACY_ARCHIVE_FULL` before anything is sent; the original stays in place.
- **Defect fixed (availability):** an unreadable archive made the whole admin user detail answer 503, hiding an account
  the administrator may need to act on. It is now reported (`legacy_archive_unreadable`, with a note in the detail
  page); its content is never returned and workflows that would extend it still refuse.
- Account deletion: `legacy_archive`, `spm_results` (production documents are keyed by the uid: 2/2) and auto-ID legacy
  sessions in one fenced batch of at most 408 writes (limit 500); more than 400 legacy sessions refuses instead of
  splitting. Client access: denied (rules section 19, 109/109). Deletion never parses the archive, so an unreadable one
  cannot block it.
- No bulk clean-up; no existing production record is deleted.

**4. Minimal staging checklist:** RELEASE_READINESS_RUNBOOK.md section 13 (mandatory vs optional, roles, APIs,
estimated costs: USD 0 on Spark with a free backend host, ≈ USD 0–5/month on Blaze with Cloud Run).

**Documentation housekeeping:** `CLAUDE.md` command rows had escape-damaged paths (a form feed and a line break inside
the committed rules-test command); both command rows are corrected. Similar pre-existing control characters remain in
this file (one) and STUDENT_MODULE_HANDOVER.md (one), outside this patch's scope.

**Verification:**

| Check | Result |
|---|---|
| Backend unit | 1279/1279 (+11 runner, +4 archive/admin) |
| Frontend unit | 368/368 (+9: 8 browser-selection, 1 production consistency; the unreadable-archive note is asserted in an existing test) |
| Firestore rules | 109/109 (rules unchanged) |
| Disposable emulator (runner) | 13/13 modules, 147/147 tests, exit 0; injected failure exit 1 |
| Frontend lint | 0 problems |
| Builds | staging and production pass (placeholder staging values); emulator, inherited-production staging and mixed production builds refused |

Not re-run: the main-emulator read-only catalogue module (15/15 in 8 AX); nothing it exercises changed.

**Remaining genuine release blockers:** no staging project (and so no cloud rehearsal); the frontend does not initialise
App Check, so registration cannot work in staging or production (backend requires it); no staging seeder yet; the
production policy enables no gated workflow until an authorised release changes it *(M6-4 P0A, 22 Dec 2026,
uncommitted, section 8 BC: production may now enable only structured recommendations, through two explicit settings;
nothing by default)*; hardened rules not deployed (backfill first); owner decisions on billing/backup (export, PITR, delete protection), maintenance window, migration
service account and rate-limit infrastructure (in-memory per process); hosting, HTTPS and monitoring; no assessment
provider approved for students; T101 and MIMET-2 source verification; real-device testing.

Nothing was committed, pushed, deployed or run against a cloud project.

### AZ. M6-3B completion and M6-3C — staging preflight and data preparation (17 Dec 2026 MYT; implemented; uncommitted)

M6-2 was accepted and committed as `213dcf9` (with its completion patch, section 8 AY). M6-3B (owner): the staging
project `route2unikl-staging` (number `<staging project number>`, Spark, Firestore `(default)` Native/Standard in `asia-southeast1`,
delete protection on, PITR off, Email/Password, one web app) and three impersonated identities without keys
(`staging-inspector`: Datastore Viewer + Firebase Auth Viewer; `staging-migrator` and `staging-runtime`: Datastore
User + Firebase Auth Admin), each in an isolated ADC folder outside the repository.

**Cloud activity (owner-authorised, strictly read-only, `route2unikl-staging` only).** Isolated `python -I`
subprocesses with emulator, credential, project, gcloud-config and proxy variables removed; credentials loaded only
from the named ADC file (class, exact target identity and quota project checked before the token refresh); a request
guard allowing only Google endpoints, the staging project and non-mutating methods (self-test: 23/23 forbidden
requests refused per identity, 0 sent). Requests: 3 × 44 `testIamPermissions`/tokeninfo, 9 for the inventory, plus
read-only compatibility runs (release `plan`, backfill dry run, seeder `plan`, a refused seeder `apply`). Nothing was
written; no IAM, API, billing, rules or production request. Evidence outside the repository:
`m63c-staging-preflight-20261216T172107Z` (scripts, JSON results, `SHA256SUMS.txt`).

| Check | Result |
|---|---|
| Identities | each token belongs to exactly the expected service account (`impersonated_credentials.Credentials`, no quota project, no delegation) |
| Inspector | Firestore read 8/8, Auth read 2/2; NO data, account or configuration write |
| Migrator / runtime | Firestore read and create/update/delete; Auth account create/update/delete; ALSO Auth configuration create/update and hash-config/secret reads (part of Firebase Auth Admin: finding) |
| All three | NO IAM administration, impersonation, key, rules, database admin/export/import, index, API, storage, hosting, App Check or Firebase management write |
| Not established | service-account-level impersonation bindings (IAM API disabled; not enabled); billing plan and web-app values (owner-attested) |
| Inventory | exactly `(default)`; 0 collections; 0 composite indexes; 0 Auth accounts; Email/Password only, enumeration protection on, MFA off, authorised domains `localhost` + the two staging Firebase domains |

**Credential compatibility (finding, fixed locally).** The catalogue release tool already accepted impersonated ADC
files. The backend's staging mode — and so `account_access_backfill.py` — accepted only `type: service_account` keys.
`core/firebase.py` now also accepts, in STAGING only, an impersonated-service-account file whose target belongs to the
staging project (identity read before any credential object; no delegation chain; no foreign quota project; the loaded
credential must impersonate exactly that account; app created with the explicit project). Production still accepts
only its key (unchanged path and tests). `tests/isolation.py` blocks the new reader like the key reader. The backfill
apply now also requires `--expect-service-account` outside emulator mode (exact writer identity). Verified read-only
against staging with the inspector: release `plan` connected (0 programmes, `divergent` as expected for an empty
database); backfill dry run in staging mode (0 accounts, ready).

**Staging seeder** (`backend/scripts/staging_seed.py`; RELEASE_READINESS_RUNBOOK.md section 16): fictional,
deterministic records with the M6-1 counts and shapes (programs 35 = original pre-2027 catalogue `9ba7d591…`, users 7,
results 6, ai_assessments 11 incl. 3 orphans, assessment_sessions 5, spm_results 2, account_access 0; Auth 11: 1
administrator with the claim and no profile, 7 with profiles, 3 without). Every field set, field-type count and value
distribution was cross-checked against the sanitised M6-1 inventory (all equal). Dry run by default; staging mode pinned
to `route2unikl-staging` / `(default)`; production and the day-to-day emulator refused; implicit credentials refused;
apply only as the migrator, with the plan fingerprint (`d7f11961…4072`) and project/database confirmation; create-only;
unexpected or different data stops it (exit 3, nothing written); passwords generated and stored once outside the
repository, never printed; resume by re-running with the same passwords file; reports hold counts, fingerprints and
uid digests only. Read-only `plan` against staging with the inspector: `planned`, `empty`, 11 accounts and 66 documents
to create; an `apply` with the inspector credential was refused locally.

**Configuration:** `docs/config-examples/backend-staging.example.ps1` (updated) and `staging-tools.example.ps1` (new),
placeholders only; filled local copies without secrets outside the repository (`m63c-staging-config-local`). The
planned staging frontend values pass the committed browser-selection validation (synthetic API key). `frontend/.env`
and `frontend/dist` untouched; no staging backend or build started.

**Verification:**

| Check | Result |
|---|---|
| Backend unit | 1312/1312 (+33: 21 seeder, 9 impersonated credential / reader / verifier, 2 backfill identity, 1 isolation inventory) |
| Disposable emulator (runner) | 14/14 modules, 156 tests, exit 0 (new module: unsafe targets refused, dry run writes nothing, interrupted Auth step resumed, structure and original catalogue fingerprint, fictional passwords sign in, rerun writes nothing, conflict stops it, release tool sees the source catalogue, backfill sees 11 accounts, interrupted batch writes nothing and is resumed, no production identifier) |
| Frontend unit / lint | 368/368 / 0 problems (no frontend code changed) |
| Firestore rules | not re-run (rules unchanged; 109/109 in 8 AY) |

**Remaining blockers:** (the seed itself was approved and applied afterwards: AZ.1) hosted-backend credential path
(an impersonated ADC file works only on the owner's machine); App Check in the frontend; staging hosting/HTTPS and the
backend origin; staging backfill before any staging rules deploy; IAM API disabled (service-account-level bindings
unverified); Firebase Auth Admin broader than needed (custom role for production); unchanged production items.

**AZ.1 Approved staging seed executed (17 Dec 2026 MYT).** The owner approved the plan fingerprint
`d7f11961…4072` for `route2unikl-staging` / `(default)`. Final preflight (inspector and migrator re-verified; staging
empty; production, the day-to-day emulator and other projects refused locally; inspector `plan` equal to the approved
fingerprint), then `apply` as `staging-migrator`: `seeded_verified`, uninterrupted, 11 accounts, administrator claim,
66 documents in one batch. Independent inspector verification (a guarded REST script separate from the seeder, the
seeder's `verify`, `inventory.py`): exactly 66 documents in the six collections (35/7/6/11/5/2), no `account_access`,
no subcollection; 11 enabled accounts, exactly one with `{"admin": true}`, 10 without claims; 7 students with
profiles, 3 without, administrator without; 3 orphaned ai_assessments; fictional identities only; original catalogue
fingerprint `9ba7d591…`; Authentication and database settings unchanged. Dry runs only: catalogue release `plan` =
`planned` (34 updates + 1 archive, expected post `b2c34399…`); backfill = 11 × `create_missing_record`, no issue,
`ready_for_hardened_rules: false`. Cloud usage ≈ 250 document reads, ≈ 210 `listCollectionIds`, 66 writes, 12 Auth
writes (USD 0). Evidence: `m63c-staging-seed-20261216T175919Z` (outside the repository, `SHA256SUMS.txt`); passwords
in a separate file outside the repository. RELEASE_READINESS_RUNBOOK.md section 16.9.

Owner decisions: Firebase Authentication Admin accepted temporarily for staging only; unverified service-account-level
impersonation bindings recorded as a limitation (IAM API not enabled; no role change); hosted runtime identity
deferred to M6-3D. Real staging web configuration values are kept out of the committed documentation (placeholders);
the project ID stays where the safety checks need it.

Nothing was committed, pushed, merged or deployed; the only cloud writes were the approved fictional staging seed.

### BA. M6-3D — Staging hosting, HTTPS, runtime authentication and App Check preparation (17 Dec 2026 MYT; implemented; uncommitted)

M6-3C was accepted and committed as `2d6f32c` ("feat(staging): add verified cloud seeding and keyless credential
support"). M6-3D is local implementation, documentation and testing only: no cloud contact, billing, API, IAM,
Cloud Run, Artifact Registry, Secret Manager, App Check, Hosting or rules action; no AI provider call; no local
service stopped; the day-to-day emulator untouched. Plan and details: RELEASE_READINESS_RUNBOOK.md section 17.

**Architecture:** Firebase Hosting (frontend) + Cloud Run `asia-southeast1` (FastAPI) + the attached staging runtime
service account + existing staging Firestore/Auth + App Check (reCAPTCHA Enterprise) and the per-process rate limit.
Cloud Run needs a billing account (the project becomes Blaze); estimate USD 0–2/month for FYP traffic with a USD 5
budget alert (alerts do not cap spending). Official pricing pages read on 17 Dec 2026; the `docs.cloud.google.com`
pages (service identity, request headers, timeouts) could not be fetched in this session and are marked unverified.

**Implemented:**
- `core/firebase.py`: hosted staging identity `ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE=attached` +
  `ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT`: the metadata server must report exactly the staging project and the
  expected account before any credential/app exists; tokens only from the metadata server (no ADC fallback chain);
  tool identities (`-inspector`, `-migrator`) refused; production and emulator refuse the settings; the local
  impersonated-file path unchanged. `tests/isolation.py` blocks the metadata reader.
- `main.py`: `X-Firebase-AppCheck` added to the CORS allowed headers (finding: a cross-origin browser could never have
  sent the App Check token); `GET /api/health` and `/api/health/ready` (no configuration revealed); SDK startup errors
  logged by type only.
- `backend/Dockerfile` (python:3.12-slim, non-root, one worker, `$PORT`, no proxy headers), allowlist `.dockerignore`,
  pinned `requirements.txt` (45 packages; no ChromaDB, ONNX, Pillow or AI SDK).
- Frontend App Check: `src/utils/appCheck.js`, `src/appCheckClient.js` (reCAPTCHA Enterprise, lazy initialisation on
  the first protected request, auto-refresh off, no debug token); `VITE_STAGING_APP_CHECK_SITE_KEY` (public, optional,
  validated; refused in emulator and production); registration and profile completion are not sent without a token
  where one is required. `firebase.js` is unchanged.
- Firebase Hosting: `firebase.json` hosting block (`frontend/dist-hosting`, SPA rewrite, cache and security headers);
  build manifest written by `vite.config.js`; predeploy guard `frontend/scripts/verify-hosting-deploy.mjs` +
  `src/utils/buildManifest.js` (a build deploys only to its own project; production Hosting deploys locked);
  `frontend/.gitignore` ignores `dist-hosting`.
- Templates: `docs/config-examples/backend-cloud-run-staging.env.yaml.example`, `staging-hosting-deploy.example.ps1`;
  updated `frontend-staging-build.example.ps1`, `backend-staging.example.ps1`.

**Assessments (documented, no code change):** rate limiting is per process and, behind Cloud Run's front end, most
likely keyed on one shared peer address (stricter, not spoofable); staging: one worker, max 1 instance, App Check,
10 per client / 30 per hour; a durable shared limiter (Firestore counters) is a production blocker. Firebase
Authentication Admin on the runtime identity accepted temporarily for staging; custom role proposed for production.

**Verification:**

| Check | Result |
|---|---|
| Backend unit | 1326/1326 (+14: 6 attached identity, 3 metadata reader, 2 health/CORS, 3 real App Check token verification) |
| Disposable emulator (runner) | 14/14 modules, 156 tests, exit 0 (unchanged count; the new identity settings are removed from the child environments) |
| Frontend unit / lint | 383/383 / 0 problems |
| Placeholder builds | staging and production built into the scratchpad (never `frontend/dist`); refused: emulator build, production with the staging App Check key, staging with a malformed key |
| Bundle scan | staging: 0 real production values, 0 production placeholders; production: 0 staging values and no App Check key; the only `FIREBASE_APPCHECK_DEBUG_TOKEN` text is the App Check SDK's own check (never set) |
| Predeploy hook (real build in the git-ignored `dist-hosting`, removed after) | own staging project: pass; `route2unikl`, another staging project, no target: refused (exit 1) |
| Container dependency check | the app imports and starts (fails closed, unconfigured) with ChromaDB, ONNX, Pillow and every optional extra blocked; every loaded third-party module belongs to `requirements.txt` |
| Cloud Run template | accepted by the backend's own validation (staging mode, 2 origins, no capability, protection configured, no problem) |
| Not executed | Docker image build/start (Docker not installed); any cloud command; Firestore rules tests (rules unchanged) |

Nothing was committed, pushed, deployed or provisioned.

**BA.1 Conditional acceptance and final deployment readiness (17 Dec 2026 MYT).** The owner approved the architecture
(Firebase Hosting; Cloud Run `asia-southeast1`; attached `staging-runtime`; App Check with reCAPTCHA Enterprise; exact
CORS; one worker, max 1 / min 0 instances; lexical retrieval) and conditionally accepted M6-3D; billing, APIs,
provisioning and deployment are not yet authorised. Targeted review, two defects fixed: (1) **critical** — Cloud Build
uploads follow `.gcloudignore`, not `.dockerignore`; without one the upload of `backend/` would have included 15,703
files with `serviceAccountKey.json` (production key), `.env`, `.venv`, `chroma_db` and `.cache`; `backend/.gcloudignore`
(allowlist) now limits it to 53 files (checked offline with `gcloud meta list-files-for-upload`, isolated empty
configuration); (2) the attached identity now mints tokens for the verified metadata `default` account. Verified
locally: all 45 pins resolve for Linux CPython 3.12 (manylinux wheels; identical closure); the app starts from a copy of
the image layout and fails closed (unconfigured; attached identity off Google Cloud); keyword retrieval 9/9 and
recommendation / preparation-plan / eligibility 209/209 with ChromaDB, ONNX and Pillow absent; attached-identity,
metadata and isolation tests 30/30. **Acceptance gates still open:** the first Cloud Build, and `/api/health/ready` = 200
on the deployed revision. Limitations: per-process registration limiter (production blocker: durable limiter), lexical
retrieval only (vector retrieval and live AI/RAG validated in M7), reCAPTCHA privacy notice and under-18 decision,
staging rules unknown. Cost: USD 0–2/month (about MYR 0–9), USD 5 budget alert (not a cap). Revised sequence A–N and the
exact first manual step (billing): RELEASE_READINESS_RUNBOOK.md sections 17.13–17.14.

### BB. Revised roadmap — M6-3E/M6-3F preparation: real staging Firebase before hosting (17 Dec 2026 MYT; prepared; uncommitted)

Owner decision: public hosting, Cloud Run and billing are postponed; staging stays on Spark. Roadmap: M6-3E (real staging
migration + rollback rehearsal, backfill, rules) → M6-3F (local React 5174 / FastAPI 8001 against REAL staging Firebase;
full CRUD and security acceptance) → M7 (live AI, RAG) → production migration → hosting. Plan, commands and matrix:
docs/STAGING_ACCEPTANCE_PLAN.md; runbook section 18.

- **Checkpoint:** the uncommitted M6-3D work was snapshotted outside the repository (patch of 38 files, SHA-256 list;
  applies cleanly to `2d6f32c`) before any change, so it can be committed alone (`git apply --cached`) on approval.
- **Read-only staging checks (inspector):** seed baseline `verified` (66 documents, 11 accounts, `d7f11961…`,
  `9ba7d591…`); the inspector holds no `firebaserules.*` permission (rules must be inspected in the console).
- **Local staging was unsupported** (staging CORS and API address are https/public only). Added a narrow local-staging
  mode (backend loopback CORS only, file credential + pinned runtime identity required; frontend dev-server only, loopback
  API, App Check debug token only there; builds, hosted staging, emulator and production refuse it; separate Vite cache so
  the running emulator dev server is never disturbed).
- **Defect fixed:** the catalogue release tool's `apply`/`rollback` accepted any writing service account of the project
  (e.g. the runtime account); `--expect-service-account` is now required outside emulator mode (production procedure
  updated). The runtime identity can be pinned with a credential file and is required in local staging.
- **App Check locally:** the official debug provider (owner registers a debug token; revoked after testing); no backend
  bypass; registration and profile completion stay unavailable until it works.
- Verification: backend unit 1333/1333 (+7: release-tool writer identity, local staging, pinned file identity); disposable emulator 14/14 modules, 156 tests; frontend 388/388 (+5) and lint clean; offline validation of the exact local-staging configuration (backend: staging, runtime identity file, 2 loopback origins, 4 capabilities, App Check required, no AI provider; frontend dev server accepted, the same values refused for a build).

Nothing was written to staging, deployed, committed or stashed; production was not contacted.

### BC. M6-4 P0A — Production FYP demonstration configuration (22 Dec 2026 MYT; implemented and verified; uncommitted)

Purpose: prepare the code for the FYP demonstration on the real production project `route2unikl` (whose data is
fictional development test data), run from the owner's machine. **Implementation completed and verified locally;
conditionally accepted by the owner after a read-only code review; UNCOMMITTED.** Production and staging Firebase were
not contacted; nothing was deployed, migrated or written. Production migration and deployment remain pending, each gate
separately approved (RELEASE_READINESS_RUNBOOK.md section 19).

- **Backend policy (`core/environment_policy.py`, `core/firebase.py`):** production enables NOTHING by default.
  `ROUTE2UNIKL_PRODUCTION_CAPABILITIES` may list only `structured_recommendations`, which also needs
  `ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled`; any other, unknown, empty or duplicated entry disables the whole list.
  Registration, account actions, self-deletion, admin catalogue writes and the development tools stay disabled in
  production. Emulator and staging modes refuse both production-only settings.
- **Local production:** backend `ROUTE2UNIKL_LOCAL_PRODUCTION=enabled` (exact value; refused when a hosted-runtime
  variable such as `K_SERVICE` is present) requires exact loopback CORS origins with a port; frontend
  `VITE_ROUTE2UNIKL_LOCAL_PRODUCTION=true` is accepted by the Vite dev server only (every build refuses it) and requires a
  loopback API address with a port; separate Vite cache. Planned servers: backend `127.0.0.1:8002`, frontend
  `127.0.0.1:5175`. The code does not choose the bind address: the start commands must bind exactly `127.0.0.1` (never
  `0.0.0.0`, a LAN or a public interface, never `backend/Dockerfile`). Not run yet; each run needs the owner's approval.
- **Registration and login:** the production frontend has no registration path (the login page says new registration is
  unavailable; `/register` refuses to submit); the backend registration route stays unmounted in production. Existing
  accounts still sign in. Production students go through the login access probe (it reads the student's own
  `users/{uid}`: under the deployed M1.5B rules it passes; under the hardened rules it reports a missing, disabled or
  deleted access record). Administrators are unchanged (`/api/admin/verify`, which needs an active access record, so the
  production backfill must include them). **Limitation:** this closes registration in the application only; Firebase
  Authentication's sign-up API stays enabled at project level. An account created through it gets no access record
  (refused by the backend; refused by the hardened rules once deployed; under the M1.5B rules it could still create its
  own profile documents). Disabling sign-up in Firebase Authentication is a separate, owner-approved production decision.
- **Files (15):** 14 modified (`backend/core/environment_policy.py`, `backend/core/firebase.py`, three backend test files,
  `Login.jsx`, `apiBaseUrl.js`, `browserEnvironment.js`, `environmentCapabilities.js`, `firebaseEnvironment.js`,
  `vite.config.js`, three frontend test files) and 1 new (`frontend/src/utils/localProduction.test.js`).
- **Verification (local; no real Firebase):** backend unit tests 1,365/1,365 (+12); frontend unit tests 443/443; ESLint
  clean; a placeholder production build succeeded and a build with the local-production flag was refused. Disposable
  integration tests: **164 tests passed across TWO runs, not one uninterrupted run.** The full run passed 14/15 modules
  (148 tests); `test_production_rehearsal_disposable_emulator` failed in `setUpModule` (HTTP read timeout while resetting
  the disposable Firestore emulator) because Windows entered Modern Standby during emulator setup (Kernel-Power events
  from 04:41 MYT; resumed 19:43); a targeted rerun of that module passed 16/16. The same standby stretched
  `test_admin_authorisation_emulator` to about 15 hours of wall-clock time (passed).
- **Outstanding testing defect (pre-existing; not P0A; NOT fixed):** in `test_account_lifecycle_emulator` test 12 (ML10
  lock contention) a worker thread's `assertTrue(actions._release(...))` raised `AssertionError` ("lock not released …
  Aborted" under emulator contention). unittest does not propagate assertions raised in threads, so the module still
  reported PASS. Production account actions remain disabled (not in the production allowlist).
- **P3 conditions from the review:** bind both servers to `127.0.0.1`; `ROUTE2UNIKL_ASSESSMENT_PROVIDER` unset in the
  window AND in `backend/.env` (which the backend reads without overriding the shell).
- **Documentation (P0A-D, uncommitted):** CLAUDE.md, this section and the current-state rows of section 1,
  RELEASE_READINESS_RUNBOOK.md section 19, `docs/config-examples/backend-production.example.ps1`, and the docstring of
  `backend/routes/student_recommendations.py`.
- *Later (22 Dec 2026):* P0A and P0A-D were committed together as `97a0567` (20 files; not pushed).

### BD. M6-4 P0B — Production catalogue authorisation hardening (22 Dec 2026 MYT; implemented and tested offline; uncommitted)

Purpose: prepare the catalogue release tool (`backend/scripts/catalogue_2027_release.py`, now tool version `M6-4.1`)
for ONE separately approved production catalogue migration, without unlocking it. **Production apply and rollback
remain LOCKED: `PRODUCTION_RELEASE_AUTHORISATION = None`.** P0B adds no bypass, environment-variable route, override or
wildcard. Owner decisions applied: a strict schema; the writer identity bound in the commit; a UTC expiry with a
48-hour window; plan-bound rollback; a separate re-lock commit immediately after P1. **P1 has not started.**

- **Authorisation (fail closed):** exactly `id`, `plan_fingerprint` (64 hex), `writer_service_account`
  (`@route2unikl.iam.gserviceaccount.com` only) and `expires_at` (`YYYY-MM-DDTHH:MM:SSZ`). It is valid only before
  `expires_at` and at most 48 hours before it. Missing, extra, malformed or wrong-domain values keep the lock closed.
- **Apply:** `--release-authorisation` = `id`; `--expect-service-account` = `writer_service_account`, and the
  existing credential check still requires the loaded credentials to be exactly that account; the plan fingerprint =
  `plan_fingerprint`. Every check runs before any read, backup or write.
- **Plan-bound production rollback:** the authorisation names the backup's plan; the run-time
  `--approve-backup-sha256` is still required. New: the backup's recorded content fingerprint and update times must
  match its content, and its apply record must show `committed_verified` for the same plan, backup name and SHA-256.
  The catalogue must still be exactly the migrated one; update-time preconditions apply; no retry; only `programs`.
- **Emulator and staging:** unchanged, except that `--release-authorisation` is now refused there.
- **Tests (offline, in-memory fake Firestore):** `tests/test_catalogue_release.py` 33/33 (24 existing + 9 new).
  Seven in-memory mutations of the lock were all detected. Full backend unit suite: 1,374/1,374 (1,365 + 9).
- **Disposable emulator integration tests: NOT run in P0B.** The disposable runner starts the emulators through the
  Firebase CLI (`firebase emulators:exec`), which the P0B approval prohibits. The changed production paths cannot run
  on an emulator anyway (production mode refuses emulator settings); the emulator path is unchanged apart from the
  `--release-authorisation` refusal.
- **Later gates (each separately approved by the owner; none started):**
  - **P1-ID:** the owner creates the migration identity (Cloud Datastore User; impersonation only; no key file).
  - **P1a:** read-only production dry run with the read-only inspector; the plan is reviewed (operation set
    `32f53cff…`, 34 updates / 1 archive / 0 creates, as rehearsed on staging on 17 Dec).
  - **P1b:** authorisation commit (plan fingerprint, writer identity, `expires_at` 48 hours ahead).
  - **P1c:** apply.
  - **P1d:** independent read-only verification (`b2c34399…`, 34 active / 1 archived, other collections unchanged).
  - **P1e:** re-lock commit (`None`), and the writer grant removed.
- Files: the tool, its tests, CATALOGUE_2027_MIGRATION.md section 4.17, RELEASE_READINESS_RUNBOOK.md sections 10.1,
  10.8, 10.12 and 19.2, and this section. No Firebase contact, Firebase CLI, IAM or credential change.

### BE. Repository cleanup C1 and UI/UX onboarding (23 Dec 2026 MYT; implemented and verified locally; uncommitted)

Owner-approved minimal cleanup before the UI/UX teammate starts. No application behaviour, Firebase configuration,
rules, backend code, catalogue data or migration tool changed. Nothing was committed or pushed, and no Firebase project
was contacted.

- Untracked from Git (local files kept): the root `node_modules/` (319 files, `@google/generative-ai`, `tesseract.js`
  and their dependencies; unused since the browser OCR was removed).
- Removed (unreferenced): the root `package.json` and `package-lock.json`; the Vite template assets
  `frontend/src/assets/{hero.png,react.svg,vite.svg}` and `frontend/public/{favicon.svg,icons.svg}` (the favicon is
  `logo1.svg`); the unused duplicate `frontend/src/pages/Register.jsx`.
- `frontend/index.html`: removed the unused external `opencv.js` script (loaded from docs.opencv.org on every page;
  nothing used it).
- Onboarding: new root `README.md` and `UIUX_START_HERE.md` (branch, staging dev-server setup, editable vs protected
  files, tests, pull-request workflow; no configuration values or credentials); `frontend/README.md` points to them.
- C2A (same day, owner-approved): `scripts/node_modules/` (5,609 files) removed from the Git index only
  (`git rm -r --cached`; local copy kept, now untracked and ignored). A clean checkout reinstalls exactly the same
  files with `npm ci --ignore-scripts` in `scripts/` from the tracked manifest and lockfile (verified; no seeder run).
- Not in scope (candidates for later cleanup): `backend/.cache/` (the redundant `onnx.tar.gz`),
  `.vscode/settings.json`, the server-only packages in `frontend/package.json`, `.gitignore` improvements.

### Future Admin Module report

A comprehensive Admin Module Development and Testing Report will be prepared after all Admin Module
milestones are completed. The report will consolidate implementation decisions, architecture, security
controls, test cases, results, defect history, limitations and supporting evidence from the milestone records.
