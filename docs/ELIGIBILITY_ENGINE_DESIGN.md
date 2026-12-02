# Structured Eligibility Engine: Final Design (M4-3D3)

| | |
|---|---|
| Status | **FINAL DESIGN; implementation in progress.** M4-3D3A (SPM subject catalogue and normaliser) implemented and tested, uncommitted (section 7.3). Schema, evaluator and integration not implemented. Every milestone still needs owner approval under the CLAUDE.md workflow. Final owner decisions: section 0 |
| Date | 1 December 2026 |
| Basis | [PROGRAMME_ELIGIBILITY_AUDIT.md](PROGRAMME_ELIGIBILITY_AUDIT.md); provisional decisions D1–D13; owner decisions D6 and D14 (section 2) |
| Code baseline | `ea288c0` (`recommendation_service.py` with M4-3D1 exact subject matching) |

**Every programme example and every test scenario based on programme criteria is ILLUSTRATIVE**: it quotes the
provisional sources of the audit and is not a verified 2027 requirement (D1).

## 0. Final project-owner decisions (2 Dec 2026) — supersede all provisional decisions below

These decisions are **project policy approved by the owner**. Where they go beyond the published sources they are
recorded as owner decisions, never as independently verified university requirements.

**Approved sources and precedence.** (1) *List of Programmes Offered for Year 2027* (as at 26 Nov 2026; local file
`List-Programme-Offered-2027-26Nov26-.pdf`): availability, official names, codes, institutes, intakes and
registration dates. (2) *Entry Requirements for Diploma Programmes* and (3) *Entry Requirements for Foundation
Programmes* (the owner-approved PDFs; local copies byte-identical to the published files): the primary academic
baseline, with programme-specific exceptions applied before the general standard. (4) Official programme pages
supplement missing details. (5) The **UniKL MESTECH January 2027 Diploma in Nursing promotional poster**, supplied
by the project owner, for T101. The poster contains the academic entry requirements (see the T101 row). **The poster
image is not available in the local workspace and has not been inspected by this documentation**: its requirements
are recorded as supplied by the owner from the poster. The related public post
(`https://www.threads.com/@uniklpage/post/DgXZG-Tk7OU`) was read only for its caption (new programme, 3 years, Kajang,
MQA and LJM accreditation); its images could not be read online, which does not mean the requirements originate from
owner decisions. The PDFs are **not** treated as verified 2027-specific requirements.
Direct-SPM requirements are kept separate from international, SVM, STPM, certificate and other routes.

**Qualification scope (final).** Route2UniKL evaluates **direct-SPM eligibility only**, initially for SPM examination
years **2021 onwards**. No SVM, SKM, STPM, STAM, O-Level, Matriculation or other qualification evaluator is
implemented; official alternative admission pathways are kept as programme information (`other_routes`). An
unsupported qualification is **never described as academically ineligible**: the student is told that the route is
outside what the system evaluates.

| ID | Final decision |
|---|---|
| D1 | The 2027 programme list plus the approved entry-requirement PDFs are the baseline; implementation does not wait for a 2027 requirement document. Results are labelled provisional (section 5) |
| D2 | **General project policy for every direct-SPM programme: a valid pass in Bahasa Melayu AND Sejarah.** Missing grade → insufficient information; invalid grade → invalid information; confirmed fail → not eligible. Stricter programme rules apply on top (e.g. a BM credit). Owner policy, not a verified university-wide rule |
| D3 | No blanket English pass. Keep English requirements where the applicable source states them; where the applicable source is sufficiently complete and silent, do not add one from the legacy fields; where the source is incomplete, record the uncertainty |
| D4 | Foundations: evaluate the published minimum; record field-specific requirements that a source mentions but does not define; never require Mathematics/Science credits for every foundation; an incomplete mandatory requirement never gives an unconditional match |
| D5 | B50: the official programme page is supplementary programme-specific evidence; D2 applies |
| D6 | D50 (MBBS) and D51 (Bachelor of Pharmacy): identical academic rules from the Foundation PDF supplemented by the official page (grade B in Mathematics or Additional Mathematics, Physics, Chemistry, Biology and one other subject; credits in BM and English), modelled with overlapping independent requirements (not seven separate subjects); separate records, codes, pathways, contexts and resources; both may appear in the Top 3; no admission guarantee |
| D7 | A07 Diploma in Networking Technology (MIIT): identity preserved; SD MBOT requirements apply (mapping documented in the audit) |
| D8 | Engineering diplomas follow SD per standard: BEM ETAC, MQA engineering/engineering technology, and programme exceptions (MIMET marine). No universal three-credit or English requirement; MQA rules never applied to ETAC programmes; unclear accepted science/technical subject groups are recorded |
| D9 | Bridging-course pathways are conditional, never unconditional matches |
| D10 | Medical and health science wording "any other three subjects including Bahasa Malaysia and/or English": BM and English both pass; at least one of them a credit; Mathematics and the required science at their credit; five distinct credit subjects. Not applied where a programme requires credits in both BM and English |
| D11 | The detailed PDFs take precedence, supplemented by programme sources (e.g. the RCMP additional requirements for Pharmacy and Physiotherapy are kept). T07 follows the Medical Assistant rule with its science alternatives (including Physics only with a Biology pass). Incompatible pathways are never silently combined; remaining ambiguity is documented |
| D12 | Unknown, invented or unrecognised subjects never count; the original input is preserved and reported |
| D13 | Matematik Moden and Modern Mathematics are aliases of Mathematics (owner approval). Additional Mathematics is a separate subject and substitutes only where a programme rule says so |
| D14 | M101 is M06 after a title and code change; existing document, resources, context, assessment configuration and references kept; official 2027 title and code used; stored eligibility still to be reviewed |
| U52 | **The 2027 list's title for U52 ("Foundation in Science and Technology") is a typo (owner correction).** U52 remains *Foundation in Creative Art and Design*, UniKL MIDI, with its existing document, code, identity and references; not merged with U50. The approved manifest already uses the correct title. Target: 35 active (9 Foundation, 26 Diploma) + 1 archived |
| T101 | Diploma in Nursing, UniKL MESTECH. **Poster requirements (owner-supplied MESTECH January 2027 poster):** five credits; Bahasa Melayu credit; Mathematics credit; one accepted Science credit — General Science, Biology, Chemistry, Physics, Applied Science or Additional Science; credits in two other distinct subjects; English pass; subject to the requirements of the Nursing Board Malaysia (Lembaga Jururawat Malaysia) and other relevant authorities. **Owner-approved additions:** Additional Mathematics may substitute for Mathematics; medical screening equivalent to RCMP Nursing (a non-academic condition: no medical data is collected or inferred; the student is told that medical clearance and Nursing Board conditions are confirmed separately); the general Sejarah pass (D2). **Subject mapping:** Applied Science stays an accepted subject in the published requirement text; it is a historical SPM subject (code 4581, final examination year unverified; row "Applied Science") recorded for review only and never mapped to another subject. General Science stays a pending alias of Sains (row "Aliases"). Registration dates **2 Jan 2027** and **3 Jul 2027** (2027 list; intake columns "Jan/Feb" and "July"); the poster advertises January 2027. The draft stays **NOT FOR IMPORT** until programme data, resources and references are complete and reviewed; no description, URL, syllabus, knowledge context or resources are invented. Note: the draft's `application_intakes` value `2027-02` must be reviewed against the 2027 list (Jan/Feb intake, registration 2 Jan 2027) in M4-3D4A |
| Aliases | **36 of the 38 proposed English aliases are active** (section 7.4) as **project-approved aliases** (exact matching only; not official English subject names): the 35 recommended plus **Science → Sains (1511)**. Supporting evidence for Science: an SPM registration notice of **4 February 2020** cited by the owner as an official Lembaga Peperiksaan document listing 1511 as Science (`LP-REG20`; historical, for this alias only; it does not establish current official English names; not independently inspected here because the hosting site's TLS certificate had expired and no archived copy exists). **Pending automatic recognition:** General Science → Sains (1511) and Arabic Language → Bahasa Arab (2361): offered as suggestions requiring student confirmation, or accepted together with the same subject's code; a generic or ambiguous name never overrides a conflicting code. Science, Additional Science, Sports Science, Computer Science, Home Science and Applied Science remain distinct identities; recognising a subject never establishes programme-specific science eligibility |
| Applied Science | Historical SPM subject **Applied Science, code 4581** (UiTM subject database, SPM subject group 39, where it is marked as disabled; `UITM-SG39`, a university database, not an LP document). **Final examination year unverified.** Recorded under `historical_subjects`, outside the active 2021-onwards catalogue (still **95** subjects); not in the subject selector; not mapped to Sains or Sains Tambahan; no examination-year applicability invented. An entered Applied Science result receives `historical_subject` (**review required**: neither automatic eligibility nor ineligibility). The FYP scope is not extended to historical qualifications. Applied Science stays in published programme requirement text (e.g. T101) |

**Runtime sources.** Firestore is the authoritative runtime programme catalogue; the local programme JSON files are
migration inputs, seed data, documentation and test fixtures only. The SPM subject catalogue is version-controlled
local JSON. Remaining JSON runtime dependencies to remove in approved later work: `backend/services/rag_orchestrator.py`
(programme-ID list) and `frontend/src/pages/user/Recommendation.jsx` (fallback); `PreparationPlan.jsx` also reads the
JSON.

**Future M4-4 manual entry (recorded, not implemented):** a **read-only FastAPI subject-catalogue endpoint** serves
the validated catalogue (approved names, aliases, codes, grades) to React, so the frontend never keeps its own hard-coded
subject catalogue; searchable subject selector backed by that endpoint;
canonical subject IDs and verified codes assigned automatically; no free-text subject or code entry for eligibility;
grade drop-down with SPM grades; no duplicate subjects; BM and Sejarah as required inputs; live credit and pass counts;
clear validation messages; approved aliases searchable; student review and confirmation before submission; one shared
validation and review interface for OCR and manual entry, with unknown or uncertain OCR subjects corrected by the
student; backend validation authoritative; accessible, responsive and mobile-friendly.

**Future Admin programme management (recorded, not implemented):** structured eligibility editing, source references,
validation, eligibility preview, controlled publishing, authorisation and audit history.

## 1. Principles

1. **No text parsing.** Eligibility uses structured rules only; requirement text is display-only.
2. **Fail closed.** Missing, invalid, unverified, incomplete or conflicting information never produces a positive
   eligibility claim.
3. **Three kinds of positive result, never confused:** a *verified* match, a *provisional* match (published rules,
   2027 applicability unconfirmed) and a *conditional* match (non-academic conditions or bridging).
4. **Never pad.** Only programmes whose academic rules are satisfied are recommended.
5. **Minimal.** Only constructs needed by the audited programmes.
6. **Separate axes.** Rule verification, intake applicability and student evaluation are independent.
7. **Stable identity.** Document IDs, codes and alternative-pathway references are never changed by a migration.

## 2. Owner decisions recorded (1 Dec 2026)

**D14 — M101 identity (resolved by project-owner confirmation).** M06 "Diploma of Engineering Technology in Aeroplane
Maintenance" and M101 "Diploma of Engineering Technology in Aircraft Maintenance" are the **same academic programme**
after a title and application-code change; syllabus and entry requirements are unchanged. Consequences:

- Keep document `unikl_miat_diploma_aeroplane_maintenance`, its preparation resources, knowledge context, assessment
  configuration and alternative-pathway references; no new document; M101 and the new title for the 2027 catalogue
  (as already planned by the manifest).
- D14 is **no longer a migration blocker**. It is recorded as an **owner confirmation, not independently verified
  official evidence** (the 2026 list shows M06; the 2027 list shows M101).
- M101's **stored eligibility criteria still need review** under the structured rules: unchanged official
  requirements do not prove the stored criteria are correct (audit: English pass and credit count *not mentioned*).

**D6 — D50 and D51 (resolved by project-owner confirmation).** Both codes are Foundation in Medical Sciences with
**identical academic entry requirements**; they differ in the intended degree progression (MBBS or Bachelor of
Pharmacy). Code-to-pathway mapping verified against the catalogue sources: L26 (2026 list) "Foundation in Medical
Sciences - (MBBS)" = **D50**, "… - (Bachelor of Pharmacy)" = **D51**; the 2027 manifest and the existing documents
(`unikl_rcmp_foundation_medical_mbbs` = D50, `unikl_rcmp_foundation_medical_pharmacy` = D51) agree. Consequences:

- Keep both codes and both records; **identical structured academic rules**; distinct progression pathways.
- No merging, deletion or automatic de-duplication by title. **Both may appear in the Top 3** when academically
  suitable and relevant; ranking, interests, assessment context and preparation resources may differ.
- Presentation must show the progression pathway clearly, and must state that foundation eligibility does **not**
  guarantee admission to the MBBS or Pharmacy degree.

## 3. Structured eligibility object

An optional `eligibility` map on `programs/{program_id}` (Phase A pattern: optional until a verified migration).

| Field | Meaning |
|---|---|
| `schema_version` | `1`; unknown versions are rejected |
| `revision` | Rule revision, incremented on every approved change |
| `verification` | `status`: `verified` \| `provisional` \| `unverified` \| `incomplete` \| `source_conflict`; `sources` (`{id, title, reference, published, accessed}`); `notes`; `reviewed_by`, `reviewed_at` |
| `applicability` | `intakes` (Phase A intake identifiers); `status`: `confirmed` \| `unconfirmed` |
| `pathways` | 1–4 **SPM pathways** (evaluated; OR between them) |
| `other_routes` | 0–10 non-SPM admission routes recorded for information only: `{qualification, text}` with `qualification` in `SPMV`, `O_LEVEL`, `STPM`, `MATRICULATION`, `A_LEVEL`, `CERTIFICATE`, `SKM`, `SVM`, `STAM`, `APEL`, `OTHER`. **Never evaluated** |
| `unresolved` | `{decision_id, text}`; any entry forces `incomplete` |

**SPM pathway:** `id`, `label`; optional `min_credits` (distinct recognised subjects at or above the catalogue credit
grade); optional `min_at_grade` (list of `{min_grade, count}`); `requirements` (AND list of items); `bridging`
(`{required, text}`); `conditions` (`{id, kind, text}`, `kind`: `medical` \| `colour_vision` \| `interview` \| `other`).

**Requirement items** (depth fixed at two levels):

- **Group** `{id, label, subjects, min_grade, count, exclusive}` — `subjects` is a list of catalogue subject IDs or the
  wildcard `["*"]` (any recognised catalogue subject; needed for "two other subjects").
- **Any-of** `{id, label, any_of: [[group, …], …]}` — 2–4 alternatives; each alternative is an AND list of groups. No
  any-of inside an any-of.

**Can the limits represent the audited requirements?**

| Programme | Needs | Fits |
|---|---|---|
| Foundation in Science and Arts | 4 SPM pathways | Yes (4) |
| R03/R04 | MIMET pathway + bridging pathway (2 SPM) + 4 non-SPM routes | Yes (non-SPM in `other_routes`) |
| T07 (SD) | Science any-of with 3 alternatives, one of them two groups (Physics credit **and** Biology pass) | Yes |
| D05 (SD) | BM, Mathematics group (Elementary/Additional/Modern — subject to D13), science group, two other distinct credits | Yes (wildcard, exclusive) |
| D50/D51 | Grade B in each of three sciences, five subjects at B, BM and English credits | Yes |
| Others | Credit totals and single subject groups | Yes |

## 4. Evaluation semantics (deterministic, order-independent)

1. **Student results:** catalogue normalisation (section 7); one resolved grade per subject (lowest recognised grade on
   conflict; any invalid entry excludes the subject, M4-3D1); unknown subjects never count (D12).
2. **Grade comparison:** by the catalogue's ordinal scale (A+ > A > A- > B+ > B > C+ > C > D > E > G). A+ and A are
   distinct ordinals (unlike the legacy points table, where both score 100).
3. **Pathway** satisfied ⇔ `min_credits` ∧ every `min_at_grade` ∧ every requirement item. **Programme** academically
   satisfied ⇔ any SPM pathway satisfied.
4. **Any-of:** satisfied if at least one alternative is satisfied together with the pathway's other items.
5. **Independent requirements** (`min_credits`, `min_at_grade`, non-exclusive groups) are evaluated separately; a subject
   may count towards several of them (e.g. a Mathematics credit counts for both the Mathematics group and the total).
6. **Exclusive allocation:** all exclusive groups in the chosen combination of any-of alternatives must be satisfiable
   **simultaneously with distinct subjects**. Each group contributes `count` slots; a subject can fill a slot if it is in
   the group's list (or the wildcard) and meets its `min_grade`. The engine computes a **maximum bipartite matching**
   (augmenting paths) between qualifying subjects and slots; satisfied ⇔ every slot is filled. This is exact and
   independent of subject and rule order (no greedy allocation). Any-of combinations are enumerated (at most
   4 × 4 per pathway in practice).
7. **Explicit substitution** only through group membership (e.g. Additional Mathematics in a Mathematics group).
8. **Missing vs not met (per group):** if the student entered fewer valid subjects from the group's list than `count`
   (counting only subjects that are not excluded) → *insufficient information* for that group; otherwise, if the
   group cannot be satisfied → *not met*. For the wildcard, "entered" means all valid subjects entered. If an excluded
   (invalid) subject could have changed the result → *invalid information*.
9. **Conditions and bridging** never block or satisfy anything academically; a satisfied pathway with either is a
   *conditional* match. Non-SPM routes are listed, never evaluated, and never applied to SPM results.
10. **Malformed or invalid rules** (failed validation) are never partially evaluated: the programme's rule state becomes
    *unverified*.

## 5. Result states and Top 3

### 5.1 Rule state (data)

| State | Condition |
|---|---|
| `RULES_VERIFIED` | `verification.status = verified` **and** `applicability.status = confirmed` |
| `RULES_PROVISIONAL` | `verified` or `provisional` sources, applicability **unconfirmed** (every programme today, D1) |
| `RULES_UNVERIFIED` | No `eligibility` object (after cut-over), `unverified`, or failed validation |
| `RULES_INCOMPLETE` | `incomplete` or any `unresolved` entry |
| `RULES_CONFLICT` | `source_conflict` |

### 5.2 Programme outcome (student × programme)

| Outcome | Meaning | Positive claim allowed? |
|---|---|---|
| `VERIFIED_ACADEMIC_MATCH` | Academic rules met under VERIFIED rules; no conditions or bridging | Yes: "meets the confirmed academic requirements" |
| `PROVISIONAL_ACADEMIC_MATCH` | Academic rules met under PROVISIONAL rules; no conditions or bridging | Only labelled: "matches the published requirements; 2027 requirements not yet confirmed" |
| `CONDITIONAL_ACADEMIC_MATCH` | Academic rules met (verified or provisional), but conditions or bridging apply | Only labelled, with the conditions; never as unconditional |
| `ACADEMIC_REQUIREMENTS_NOT_MET` | Every SPM pathway fails with valid input | No |
| `INSUFFICIENT_STUDENT_INFORMATION` | No pathway failed definitively; a needed result is missing | No |
| `INVALID_STUDENT_INFORMATION` | A needed subject was excluded as invalid, unknown or unresolvable | No |
| `REQUIREMENTS_UNVERIFIED_OR_INCOMPLETE` | Rule state UNVERIFIED or INCOMPLETE | No ("requirements being confirmed") |
| `REQUIREMENTS_CONFLICT` | Rule state CONFLICT | No ("official sources differ") |
| `PATHWAY_UNSUPPORTED` | No SPM pathway (only other qualifications) | No ("entry through other qualifications") |

Precedence: rule states first (CONFLICT, then UNVERIFIED/INCOMPLETE: never a positive claim); then the best SPM pathway
outcome: match (verified or provisional, unconditional) → conditional match → otherwise INVALID → INSUFFICIENT → NOT MET.

### 5.3 Top 3 and response

- **`recommendations` (Top 3, academic matches only):** `VERIFIED_ACADEMIC_MATCH` programmes first, ranked by the
  existing match score; remaining slots filled by `PROVISIONAL_ACADEMIC_MATCH` programmes, ranked by score. Each item
  carries `match_basis` (`verified` | `provisional`) and its label. Never padded; fewer than three is a valid result.
- **`conditional_recommendations`:** up to three `CONDITIONAL_ACADEMIC_MATCH` programmes, each with its conditions;
  never merged into `recommendations`.
- **`recommendation_basis`:** `verified` | `provisional` | `mixed` | `none`, with a response-level notice whenever
  any provisional item is present: "These recommendations are based on published UniKL requirements that have not been
  confirmed for the 2027 intake."
- Unverified, incomplete, conflicting and unsupported programmes are never listed as matches; the student can be told
  how many programmes could not be assessed.
- **Usefulness today:** every rule is provisional (D1), so the Top 3 will consist of clearly labelled provisional
  matches. That is suitable for FYP development and demonstration and never claims confirmed 2027 eligibility. Whether
  a future public deployment may show provisional matches is an owner decision (D15).
- **D50/D51:** treated as two programmes; both may appear; each item shows its progression pathway (from the title)
  and the no-admission-guarantee notice.
- Existing response keys are kept; the new keys are additive. `recommendation_state` gains `RESULTS_INVALID`.

### 5.4 E3 and E4

- **E3:** `invalid_results` and `unrecognised_results` list each problem entry with the original text and a reason
  (`unknown_subject`, `invalid_grade`, `conflicting_grades_resolved`, `code_name_mismatch`); a programme blocked only
  by them is `INVALID_STUDENT_INFORMATION`, never "not entered".
- **E4:** `assessment_basis`: `measured` (stored answers) | `unavailable` | `default`. Without a measured score: no
  aptitude sentence; `score_breakdown.assessment` is `null` or explicitly marked default; reason text "No assessment
  result was available; a neutral value was used for ranking." AI explanations may cite only measured data and entered
  results, never invented aptitude evidence.

## 6. Backward compatibility, comparison and cut-over

| Topic | Design |
|---|---|
| Development | The structured evaluator is a pure function (rules, resolved results → outcome), developed and tested against synthetic fixtures and reviewed rule files **without** being wired into recommendations |
| Legacy evaluator | Kept unchanged during development for controlled compatibility; **removed at cut-over** (no permanent dual engine) |
| Offline comparison | A development-only comparison run (test module or script, no Firebase): legacy vs structured over (a) the baseline scenarios, (b) generated clean result sets, (c) adversarial sets, for every reviewed rule file. Each difference is classified: **expected** (linked to an approved correction ID in an *expected-differences register*, e.g. `CI-D50-BM-CREDIT`), **false eligibility removed** (legacy eligible, structured not), **false ineligibility removed** (legacy not, structured eligible) or **unexpected** (fails the run) |
| Parity criterion | For inputs not affected by an approved correction, E3/E4 change or intentional rule correction, the structured outcome category must equal the legacy outcome; any other difference blocks cut-over |
| Precedence before cut-over | Legacy decides recommendations; structured results are computed only in tests and comparison runs |
| Coverage for cut-over | **Every active programme has an explicitly reviewed rule state** (verified, provisional, incomplete, conflict or unverified). Coverage never means inventing rules to make programmes eligible |
| After cut-over | Only the structured path; a missing, invalid, incomplete or conflicting structured object is never replaced by legacy rules; the legacy fields remain in documents and API responses until a separately approved retirement |
| Planner | A later milestone adds reviewed rule files (e.g. `backend/data/eligibility/`) and extends the read-only planner to plan `eligibility` additions with `update_time` preconditions; execution stays separately approved |
| Identity | IDs, codes and `alternative_pathway_ids` unchanged (D6, D14) |
| Environments | Emulator first, read-only verification before and after; staging when it exists; production only with explicit owner approval |

## 7. SPM subject catalogue and source research

### 7.1 Authoritative sources found (accessed 1 Dec 2026)

| ID | Source | Applies to | What it establishes | Limitations |
|---|---|---|---|---|
| LP-S21 | Lembaga Peperiksaan, KPM, letter ref. KPM 600-7/1/1 Jld. 12, 29 May 2022, *Perubahan Syarat Mata Pelajaran Peperiksaan Sijil Pelajaran Malaysia (SPM) Mulai Tahun 2021*, **Lampiran 1**; `https://lp.moe.gov.my/files/spm/2022/SKM_458e22053115120.pdf` (linked from the LP SPM page) | SPM from 2021 (KSSM) | The official list of **95 SPM subjects with subject codes (Kod MP) and Malay names**, paper codes and candidate conditions, e.g. 1103 Bahasa Melayu, 1119 Bahasa Inggeris, 1249 Sejarah, 1449 Matematik, 1511 Sains, 2216 Kesusasteraan Melayu Komunikatif, 3472 Matematik Tambahan, 3759 Lukisan Kejuruteraan, 3760–3762 Pengajian Kejuruteraan (Mekanikal, Awam, Elektrik dan Elektronik), 3763 Reka Cipta, 3769 Sains Rumah Tangga, 3770 Sains Komputer, 3771 Grafik Komunikasi Teknikal, 4531 Fizik, 4541 Kimia, 4551 Biologi, 4561 Sains Tambahan, 4572 Sains Sukan | Scanned image (no text layer; transcription must be checked); **Malay names only**; no grading scale |
| LP-JWP26 | LP, *Jadual Waktu Peperiksaan SPM 2026* (LP/SPM/2026), 18 Aug 2026; `https://lp.moe.gov.my/files/JWP/2026/JWP%20SPM%202026%2018%20OGOS%202026.pdf` | SPM 2026 | The same subject codes and Malay names are examined in 2026 (paper codes `NNNN/n`); a candidate who misses a paper is recorded as **"TIDAK HADIR"** for that subject | Malay names only; timetable, not a subject register |
| LP-KMJ25 | LP, *KMJ SPM 2025* page, `https://lp.moe.gov.my/index.php/kmj-spm/1453-kmj-spm-2025` | SPM 2025 | Codes and names for a subset (1103, 1119, 1249, 1449, 1511, 3472, 4541, 6351) | Subset |
| LP-SS1-22 | LP *Surat Siaran Bil. 1 Tahun 2022*, ref. KPM.100-1/3/2 Jld. 5 (54), 14 Jun 2022 | SPM from 2021 | Bahasa Inggeris (1119) results include a **result statement reporting a CEFR level**; the 1119 GCE O-Level certificate was discontinued from SPM 2021 | — |
| NEWS | Bernama, The Star (2009), others | — | The grade scale A+, A, A-, B+, B, C+, C, D, E, G (A+ introduced 2009; earlier scale 1A–9G); credit = C or better, pass = E or better | **Secondary sources**, not an LP document |

**Not found / unverified:** official **English** subject names; **Matematik Moden** (no source found; whether it is
an older name of Matematik is unconfirmed); subject lists and codes for **SPM before 2021** (KBSM); an official LP
statement of the grade scale; the abbreviation "TH".

### 7.2 Catalogue design

- **Storage:** version-controlled JSON (e.g. `backend/data/subjects/spm_subject_catalogue.json`), loaded and validated
  by the backend; changed only by reviewed commits that cite a source. Firestore storage deferred (would add a write
  path); the current Python alias table is replaced.
- **Header:** `catalogue_version`; `qualification: "SPM"`; `grade_scale` (ordered) with `credit_grade: "C"`,
  `pass_grade: "E"` and `grade_scale_status: "secondary_source"` until an LP document is supplied; `sources`.
- **Subject entry:** `id` (internal canonical ID, e.g. `BAHASA_MELAYU`; not an official code); `names.ms` (official,
  from LP-S21); `names.en` (`null` until an official English name is sourced); `codes`: `[{code, from_exam_year,
  to_exam_year, source}]` (e.g. `1449`, from 2021, LP-S21); `aliases`: `[{text, language, status: verified |
  proposed, source}]`; `categories` (e.g. `language`, `mathematics`, `science`, `technical`, `vocational` — assigned
  by owner review, not by keywords); `status`.
- **Verified vs proposed aliases:** verified = the official Malay name and code (LP-S21). Proposed (inactive until
  approved): English names such as "Mathematics", "Additional Mathematics", "Physics", "English"; "BM", "BI";
  "Additional Science"; "Matematik Moden". **Proposed aliases are not used for matching** unless the owner approves
  them; an entry matching only a proposed alias is reported as unrecognised, not guessed. Because the current app and
  baselines use English names (e.g. "English", "Mathematics", "History"), approving their aliases (with the owner as
  the stated authority, or an official English source) is an acceptance gate of milestone B.
- **Exam years:** codes and names carry validity ranges so that results from different SPM years can be mapped;
  results from years without catalogue coverage (pre-2021) are unrecognised unless covered by a sourced entry.
- **Grades:** only the catalogue scale; "TIDAK HADIR"/"TH" and anything else is not a grade (invalid → excluded).
  English 1119 may come with a CEFR level; CEFR is not an SPM grade and is ignored for eligibility.
- **Matching:** upper-case and collapse whitespace; exact match on approved names, aliases or codes; a code combined
  with a name must agree. Unknown subjects never count (D12) and are returned with the original text. OCR and manual
  entry share the normaliser; fuzzy matching may only suggest.

**Evidence needed from the owner:** (1) approval of English and short-form aliases (or an official English subject
list); (2) the official SPM grading scale document, or approval to rely on the secondary sources; (3) whether
pre-2021 results must be supported and, if so, the corresponding LP subject lists; (4) evidence for Matematik Moden
(D13).

### 7.3 Implementation status (M4-3D3A, 2 Dec 2026; uncommitted)

- **Files:** `backend/data/subjects/spm_subject_catalogue.json` (catalogue), `backend/services/subject_catalogue.py`
  (loader, validator, normaliser, resolver), `backend/tests/test_subject_catalogue.py` (41 tests).
- **Year coverage:** the catalogue targets **SPM 2021 onwards** (the current FYP audience). It does not claim that
  every subject was independently verified for every examination year: codes and names come from LP-S21 (valid from
  2021), with 76 subjects also confirmed by the 2026 timetable. Historical subjects that appear in published programme
  requirements are recorded separately under `historical_subjects` (currently Applied Science, 4581) with unverified
  examination years; they are never active and resolve to `historical_subject` (review required).
- **Coverage:** all **95** subjects of LP-S21 Lampiran 1 (core, languages, literature, humanities, mathematics, science,
  technical, computing, business, arts, religious/moral and vocational MPV subjects), **95** official codes valid from
  SPM **2021** (76 also confirmed by LP-JWP26; the other 19 — coursework/oral subjects 2711–2743 and 5301 — are not
  timetabled papers); `name_en` is `null` for every subject (no official English names found).
- **Aliases:** **56 owner-approved**: 20 earlier (M4-3D1 alias table: BM, Bahasa Malaysia, BI, English, English
  Language, Mathematics, Maths, Math, History, eight Additional Mathematics spellings; D13: Matematik Moden, Modern
  Mathematics; T101: Additional Science) and **36 English aliases approved on 2 Dec 2026** (`OWNER-EN-ALIASES`;
  Science also cites `LP-REG20`). **2 pending** (General Science, Arabic Language): suggestions only, or accepted with
  the same subject's code (`code_and_pending_alias`).
- **Behaviour:** deterministic normalisation (NFKC, straight apostrophes, dashes as spaces, collapsed spaces, upper
  case) and **exact** matching by official name, approved alias, code (valid for the exam year when given), or code with
  a name of the same subject (or a pending alias of that subject); code/name disagreement → conflict (a name never
  overrides a conflicting code); pending alias alone → `unapproved_alias` with a suggestion; historical subject (name
  or code) → `historical_subject`, review required (`ResolvedResults.requires_review`), never a grade; anything else →
  `unknown_subject` (suggestions via `difflib` only, never applied). Grades validated against the scale
  (A+ … G, credit C, pass E; case-insensitive); one grade per subject (lowest on conflict); a missing or invalid grade
  on any entry excludes the subject; every issue keeps the original input. The catalogue validator rejects duplicate
  IDs, codes, names and aliases (including historical subjects), unknown sources and alias evidence, malformed codes,
  year ranges and grade scales.
- **Grade handling** (`grade_status`): *credit* (A+ … C), *pass* below credit (D, E), *fail* (G), *absent* (`TH`,
  `TIDAK HADIR`), *missing* (no value), *CEFR level* (`Pre-A1` … `C2`; English proficiency, not an SPM grade) and
  *invalid* (anything else). Only credit, pass and fail are grades. In `resolve_results` an absent, missing, CEFR or
  invalid entry **excludes the subject** (reported as `absent_result`, `missing_grade`, `cefr_level_not_spm_grade` or
  `invalid_grade`; absent subjects are also listed in `absent_subjects`), so none of them can create eligibility. The
  evaluator (M4-3D3C) will treat an absent compulsory subject as not met (the candidate did not sit), never as passed.
  **Source limitations:** the A+ … G scale (credit C, pass E) is the application's existing scale, consistent with
  secondary sources; no Lembaga Peperiksaan grading document was obtained; "TIDAK HADIR" is stated by LP-JWP26, the
  abbreviation "TH" is a common convention not verified against an LP document; CEFR reporting for English is stated by
  LP-SS1-22.
- **Not connected** to the live recommendation engine (a test asserts this). Missing coverage: official English names,
  pre-2021 subject lists (only Applied Science is recorded, as historical), an LP grade-scale document, the final
  examination year of Applied Science, evidence for the two pending aliases.

### 7.4 English aliases: final decisions (owner, 2 Dec 2026)

**36 active, 2 pending.** Exact matching only; recognising a subject never decides whether it counts as a science or
technical subject for a programme (that is the programme rule's explicit subject list). Approved aliases are recorded
as **project-approved aliases** (`OWNER-EN-ALIASES`), not as official English subject names. No alias collides exactly with another subject's name
or alias (checked by the validator); "similar" names are fuzzy-suggestion neighbours only.

| Code | Subject ID | Official Malay name | Alias | Unambiguous? | Collision / risk | Final status |
|---|---|---|---|---|---|---|
| 1103 | BAHASA_MELAYU | Bahasa Melayu | Malay Language | Yes | None | Active |
| 1223 | PENDIDIKAN_ISLAM | Pendidikan Islam | Islamic Education | Yes | Other Islamic subjects have distinct names (Tasawwur Islam, Pendidikan Syari'ah Islamiah) | Active |
| 1225 | PENDIDIKAN_MORAL | Pendidikan Moral | Moral Education | Yes | None | Active |
| 1511 | SAINS | Sains | Science | Generic | Generic word; distinct from Additional, Sports, Computer, Home and Applied Science by exact matching | **Active** (owner approval; supporting evidence LP-REG20, 4 Feb 2020) |
| 1511 | SAINS | Sains | General Science | **Unverified** | Programme texts list "General Science" separately; equivalence with Sains (1511) not established; eligibility-relevant (T101, health programmes) | **Pending** (suggestion, or with code 1511) |
| 2206 | KESUSASTERAAN_INGGERIS | Kesusasteraan Inggeris | Literature in English | Yes | Distinct from English (BI) by exact matching | Active |
| 2206 | KESUSASTERAAN_INGGERIS | Kesusasteraan Inggeris | English Literature | Yes | As above | Active |
| 2216 | KESUSASTERAAN_MELAYU_KOMUNIKATIF | Kesusasteraan Melayu Komunikatif | Communicative Malay Literature | Yes | Must not be confused with the older "Kesusasteraan Melayu" (not in the 2021 list) | Active |
| 2280 | GEOGRAFI | Geografi | Geography | Yes | None | Active |
| 2361 | BAHASA_ARAB | Bahasa Arab | Arabic Language | **No** | Other Arabic subjects: 5403 Al-Lughah Al-Arabiah Al-Mu'asirah, 5305 Turath Bahasa Arab | **Pending** (suggestion, or with code 2361) |
| 2611 | PENDIDIKAN_SENI_VISUAL | Pendidikan Seni Visual | Visual Arts Education | Yes | None | Active |
| 2621 | PENDIDIKAN_MUZIK | Pendidikan Muzik | Music Education | Yes | None | Active |
| 3729 | PERTANIAN | Pertanian | Agriculture | Yes | None | Active |
| 3754 | PENGAJIAN_KEUSAHAWANAN | Pengajian Keusahawanan | Entrepreneurship Studies | Yes | None | Active |
| 3756 | PRINSIP_PERAKAUNAN | Prinsip Perakaunan | Principles of Accounting | Yes | None | Active |
| 3756 | PRINSIP_PERAKAUNAN | Prinsip Perakaunan | Accounting | Yes (only accounting subject) | Generic but unique within SPM | Active |
| 3759 | LUKISAN_KEJURUTERAAN | Lukisan Kejuruteraan | Engineering Drawing | Yes | None | Active |
| 3760 | PENGAJIAN_KEJURUTERAAN_MEKANIKAL | Pengajian Kejuruteraan Mekanikal | Mechanical Engineering Studies | Yes | None | Active |
| 3761 | PENGAJIAN_KEJURUTERAAN_AWAM | Pengajian Kejuruteraan Awam | Civil Engineering Studies | Yes | None | Active |
| 3762 | PENGAJIAN_KEJURUTERAAN_ELEKTRIK_DAN_ELEKTRONIK | Pengajian Kejuruteraan Elektrik dan Elektronik | Electrical and Electronic Engineering Studies | Yes | None | Active |
| 3763 | REKA_CIPTA | Reka Cipta | Invention | Yes | Uncommon English usage | Active |
| 3766 | PERNIAGAAN | Perniagaan | Business | Yes | None | Active |
| 3767 | EKONOMI | Ekonomi | Economics | Yes | None | Active |
| 3769 | SAINS_RUMAH_TANGGA | Sains Rumah Tangga | Home Science | Yes | Not a natural science; recognition does not make it one | Active |
| 3770 | SAINS_KOMPUTER | Sains Komputer | Computer Science | Yes | Distinct from "Science" by exact matching | Active |
| 3771 | GRAFIK_KOMUNIKASI_TEKNIKAL | Grafik Komunikasi Teknikal | Technical Communication Graphics | Yes | None | Active |
| 4531 | FIZIK | Fizik | Physics | Yes | None | Active |
| 4541 | KIMIA | Kimia | Chemistry | Yes | None | Active |
| 4551 | BIOLOGI | Biologi | Biology | Yes | None | Active |
| 4572 | SAINS_SUKAN | Sains Sukan | Sports Science | Yes | Recognition does not make it an accepted science | Active |
| 6351 | BAHASA_CINA | Bahasa Cina | Chinese Language | Yes | Distinct from Chinese Literature | Active |
| 6354 | BAHASA_TAMIL | Bahasa Tamil | Tamil Language | Yes | Distinct from Tamil Literature | Active |
| 6356 | BAHASA_IBAN | Bahasa Iban | Iban Language | Yes | None | Active |
| 6357 | BAHASA_KADAZANDUSUN | Bahasa Kadazandusun | Kadazandusun Language | Yes | None | Active |
| 6358 | BAHASA_SEMAI | Bahasa Semai | Semai Language | Yes | None | Active |
| 9216 | KESUSASTERAAN_CINA | Kesusasteraan Cina | Chinese Literature | Yes | None | Active |
| 9217 | KESUSASTERAAN_TAMIL | Kesusasteraan Tamil | Tamil Literature | Yes | None | Active |
| 9378 | BAHASA_PUNJABI | Bahasa Punjabi | Punjabi Language | Yes | None | Active |

Final: **36 active** (the 35 recommended plus Science), **2 pending** (General Science, Arabic Language). Changing a
pending alias's status requires a further owner decision with evidence.

## 8. Implementation milestones and acceptance criteria

Milestone names (owner, 2 Dec 2026): **M4-3D3A** = phase B (subject catalogue, implemented); **M4-3D3B** = phase C
(schema and validation); **M4-3D3C** = phase D (evaluator); **M4-3D3D** = phase E (recommendation integration, E3/E4);
**M4-3D4A** = phase F (reviewed programme criteria, T101 preparation); **M4-3D4B** = phase G read-only planner extension
(including U52 and M101 review); **M4-3D4C** = phase G emulator migration and cut-over; **M4-3D5** = phase H; **M4-4** =
phase I. Each starts only with separate approval.


| Phase | Scope | Acceptance criteria | Gate |
|---|---|---|---|
| **A** Design and source research | This document | Owner approval | — (this step) |
| **B** SPM subject catalogue and normaliser | Catalogue JSON (LP-S21 subjects; approved aliases), loader, validator, normaliser replacing `SUBJECT_ALIASES`; reporting of unknown/invalid entries | No invented codes; every code cites LP-S21; proposed aliases inactive; current baseline and M4-3D1 tests pass (after alias approval); unknown subjects never counted; full suite green | Owner approves the aliases and grade-scale basis |
| **C** Schema validation | Optional `eligibility` validation in the repository and API | Legacy documents' API output byte-identical; malformed objects → unverified; limits enforced (section 3) | Approval |
| **D** Evaluator | Pure structured evaluator (section 4) with synthetic fixtures; property tests for order-independence and exclusive allocation | All section 9 synthetic cases pass; permuting subjects or rules never changes outcomes; no wiring into recommendations | Approval |
| **E** E3/E4 and integration | Result states, Top 3 handling (section 5), E3, E4, comparison run (section 6) | Comparison: zero unexpected differences; every expected difference registered; legacy parity for unaffected inputs; provisional labels always present | Approval |
| **F** Programme rules | Reviewed rule files for all 36 records with sources and states (unresolved where needed) | Every audit finding represented or marked unresolved; D50/D51 identical rules; no invented criteria | Owner review of each file |
| **G** Planner extension and emulator migration | Read-only plan for `eligibility` (+ 2027 catalogue), then owner-approved emulator write and read-only verification; cut-over | IDs and references unchanged; preconditions; diff reviewed; legacy evaluator removed | Owner approval of the dry run, then of the write |
| **H** Recommendation accuracy validation | Scenario review against the rule files and sources | Owner-reviewed scenario set; no false eligibility in the reviewed set | Owner sign-off |
| **I** M4-4 frontend | States, labels, conditional list, invalid-input correction, progression pathways; browser verification | Owner browser checks | Approval |

## 9. Test plan (illustrative criteria labelled)

| Area | Cases |
|---|---|
| D50/D51 (illustrative) | B in Physics, Chemistry, Biology + five at B + BM and English credits → match for **both** D50 and D51 (identical rules); Biology C → not met; Additional Mathematics B with Mathematics D → met; BM D → not met |
| R03/R04 (illustrative) | Five credits incl. BM, Mathematics, Physics + English pass → conditional (colour vision); three credits → not met (MIMET pathway); Mathematics pass + science credit → conditional (bridging) |
| D06/T05 (illustrative) | Biology C → science met; Sains Sukan only → not met; Sains Komputer only → not met |
| T07 | `source_conflict` → never positive; after resolution (illustrative): Additional Mathematics accepted only if the chosen source lists it |
| Exclusive allocation | Two exclusive groups competing for one subject → correct outcome for every permutation; greedy-failure example (subject order that would mislead a greedy allocator) → satisfied |
| Overlap | Mathematics credit counts for both the Mathematics group and `min_credits` |
| Invented subjects | "XYZ" A as fifth credit → not counted; listed in `unrecognised_results` |
| Aliases and codes | Approved alias → same as official name; proposed alias → unrecognised; "1449" → Matematik; code with a mismatching name → invalid |
| Duplicates/invalid | Same subject twice → once; A and G → G; "TH" → excluded → invalid information |
| Missing/conflicting rules | No object after cut-over → unverified; `unresolved` → never positive; malformed → unverified |
| Conditional | Never in `recommendations`; only in `conditional_recommendations` |
| Alternative pathways | SKM-only programme → unsupported pathway; STPM rules never applied to SPM results |
| Top 3 | Verified before provisional; never more than three; never padded; provisional labels and response notice present; D50 and D51 may both appear |
| Missing assessment | `assessment_basis: default`; no aptitude sentence |
| Legacy compatibility | Before cut-over, recommendations identical to today for the baseline scenarios |
| Firestore unavailable | 503 as today; no cached or fallback rules |

## 10. Risks and alternatives

| Risk | Mitigation |
|---|---|
| Provisional rules mistaken for 2027 requirements | Separate applicability; per-item and response labels; owner decision D15 for public use |
| Transcription errors from the scanned LP list | Catalogue entries cite LP-S21 and are reviewed against the scan; a test pins the code-name pairs |
| English aliases without an official source | Inactive until approved; unknown entries reported, not guessed |
| Matching errors | Exact bipartite matching; permutation property tests |
| Empty or poor recommendations before full data | Cut-over only at full reviewed coverage; legacy behaviour unchanged until then |

Alternatives rejected: extending the legacy fields (cannot express groups, OR, counts at grade, pathways, conditions);
a general rule language (unnecessary power, harder to validate); per-programme code (not data-driven); parsing text;
greedy subject allocation (order-dependent false negatives); a permanent dual engine (two sources of truth).
