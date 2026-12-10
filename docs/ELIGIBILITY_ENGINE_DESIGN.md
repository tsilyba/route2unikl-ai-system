# Structured Eligibility Engine: Final Design (M4-3D3)

| | |
|---|---|
| Status | **FINAL DESIGN; implementation in progress.** M4-3D3A (SPM subject catalogue and normaliser) committed locally as `e5347b5` (section 7.3). M4-3D3B (eligibility schema version 1 and validation) committed locally as `e75b6ee` (section 3). M4-3D3C (deterministic evaluator) committed locally as `5f519f4` (section 4). M4-3D3D (controlled structured recommendation path with E3/E4, inactive) implemented and tested, uncommitted (sections 5.4 and 5.5). Not activated for live requests. Every milestone still needs owner approval under the CLAUDE.md workflow. Final owner decisions: section 0 |
| Date | 1 December 2026 |
| Basis | [PROGRAMME_ELIGIBILITY_AUDIT.md](PROGRAMME_ELIGIBILITY_AUDIT.md); provisional decisions D1–D13; owner decisions D6 and D14 (section 2) |
| Code baseline | `5f519f4` (M4-3D3C evaluator; `recommendation_service.py` unchanged since M4-3D1 `ea288c0`) |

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
by the project owner, for T101. **Inspected on 2 Dec 2026** (a copy attached by the owner): "DIPLOMA IN NURSING
(N/0913/4/0085) (09/31) (MQA/PA19087)"; "JANUARY 2027 INTAKE IS NOW OPEN AT UNIKL MESTECH, KAJANG, SELANGOR!"; MQA and
Nursing Board accreditation marks. Inspected copy: JPEG 1080 × 1920, 221,523 bytes, SHA-256
`85dea05323d5a72ea903a58924822eac8e7581f0adf1b2ebf0ac27cbd348f34f`; the attachment **may have been re-encoded**, so the
owner's original file can have a different fingerprint. The poster also shows the identifier **DU011(W)**, whose
meaning is unconfirmed; **T101 remains the application code** from the 2027 programme list. The related public post
(`https://www.threads.com/@uniklpage/post/DgXZG-Tk7OU`) was read only for its caption (new programme, 3 years, Kajang,
MQA and LJM accreditation). The PDFs are **not** treated as verified 2027-specific requirements.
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
| T101 | Diploma in Nursing, UniKL MESTECH. **Poster requirements (owner-supplied MESTECH January 2027 poster, inspected; source (5)):** "SPM / SVM / equivalent qualifications" with five credits; Bahasa Melayu credit; Mathematics credit; one accepted Science credit — General Science, Biology, Chemistry, Physics, Applied Science or Additional Science; credits in two other distinct subjects; English pass; subject to the requirements of the Nursing Board Malaysia (Lembaga Jururawat Malaysia) and other relevant authorities. **Owner-approved additions:** Additional Mathematics may substitute for Mathematics; medical screening equivalent to RCMP Nursing (a non-academic condition: no medical data is collected or inferred; the student is told that medical clearance and Nursing Board conditions are confirmed separately); the general Sejarah pass (D2). **Subject mapping:** Applied Science stays an accepted subject in the published requirement text; it is a historical SPM subject (code 4581, final examination year unverified; row "Applied Science") recorded for review only and never mapped to another subject. General Science stays a pending alias of Sains (row "Aliases"). Registration dates **2 Jan 2027** and **3 Jul 2027** (2027 list; intake columns "Jan/Feb" and "July"); the poster advertises January 2027. The draft stays **NOT FOR IMPORT** until programme data, resources and references are complete and reviewed; no description, URL, syllabus, knowledge context or resources are invented. Note: the draft's `application_intakes` value `2027-02` must be reviewed against the 2027 list (Jan/Feb intake, registration 2 Jan 2027) in M4-3D4A |
| Aliases | **36 of the 38 proposed English aliases are active** (section 7.4) as **project-approved aliases** (exact matching only; not official English subject names): the 35 recommended plus **Science → Sains (1511)**. Supporting evidence for Science: an SPM registration notice of **4 February 2020** cited by the owner as an official Lembaga Peperiksaan document listing 1511 as Science (`LP-REG20`; historical, for this alias only; it does not establish current official English names; not independently inspected here because the hosting site's TLS certificate had expired and no archived copy exists). **Pending automatic recognition:** General Science → Sains (1511) and Arabic Language → Bahasa Arab (2361): offered as suggestions requiring student confirmation, or accepted together with the same subject's code; a generic or ambiguous name never overrides a conflicting code. Science, Additional Science, Sports Science, Computer Science, Home Science and Applied Science remain distinct identities; recognising a subject never establishes programme-specific science eligibility |
| Applied Science | Historical SPM subject **Applied Science, code 4581** (UiTM subject database, SPM subject group 39, where it is marked as disabled; `UITM-SG39`, a university database, not an LP document). **Final examination year unverified.** Recorded under `historical_subjects`, outside the active 2021-onwards catalogue (still **95** subjects); not in the subject selector; not mapped to Sains or Sains Tambahan; no examination-year applicability invented. An entered Applied Science result receives `historical_subject` (**review required**: neither automatic eligibility nor ineligibility). The FYP scope is not extended to historical qualifications. Applied Science stays in published programme requirement text (e.g. T101) |

**Programme-data decisions (owner, 2 Dec 2026; applied in M4-3D4A.2).** Recorded in full in
[PROGRAMME_CRITERIA_2027_REVIEW.md](PROGRAMME_CRITERIA_2027_REVIEW.md) sections 7 and 9; applied only to the
preparation artefact `backend/data/catalogue/reviewed/unikl_programmes_2027_reviewed.PREPARATION_NOT_FOR_IMPORT.json`
(NOT FOR IMPORT). They are project interpretations, not independently verified university requirements.

| Decision | Content |
|---|---|
| INT-1 | Intake tokens follow the 2027 list's intake columns: `2027-JAN-FEB`, `2027-JUL`, `2027-OCT`; never derived from registration dates, which are kept separately |
| INT-2 | Resolved by rendering the 2027 list: the October cells of D50, R05, D05 and T05 are blacked out (not offered); October is offered only by U03. Counts: Jan/Feb 14, July 35, October 1 |
| INT-3 | T101: `2027-JAN-FEB` (registration 2 Jan 2027) and `2027-JUL` (3 Jul 2027) |
| APP-1 | Every reviewed rule: `applicability: unconfirmed` for its own L27 intakes; no rule is `verified` until UniKL confirms 2027 applicability |
| ETAC-1, ETAC-2 | "Natural sciences" = Fizik, Kimia, Biologi, Sains, Sains Tambahan; "technical based subjects" = Lukisan Kejuruteraan, Pengajian Kejuruteraan Mekanikal / Awam / Elektrik dan Elektronik, Reka Cipta, Grafik Komunikasi Teknikal; project interpretations, not exhaustive official lists |
| ETAC-3 to ETAC-5 | The Diploma PDF rule (Mathematics credit + one natural-science or technical credit) applies to the ETAC diplomas, including those whose pages say "Natural Sciences"; S06 adds the page's three-credit minimum; S01 and C04 use the PDF rule with their pages unavailable |
| MIMET-1 | R03, R04 "Science / Pure Science / Technical" = the five natural sciences + the six technical subjects |
| MIMET-2 | The ordinary pathway is evaluated automatically; the published Mathematics-pass bridging route is disputed, recorded for admissions review and never recommended automatically |
| A511-1 | A511 "two science subjects" = two of the five natural sciences, with a Mathematics credit and an English pass |
| FDN-1 | U50, C50, H50 remain `incomplete` (field-specific credits, D4) |
| GS-1 | For D01, D04, D06, T05 and T101, published "General Science" is satisfied by Sains (1511); the global alias stays pending |
| T101 metadata | **DU011(W)** is UniKL's registration number with the Ministry of Higher Education (an institutional, not programme, identifier); the programme duration is taken from the poster caption; only official MESTECH URLs; no syllabus, placements or learning outcomes invented |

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

## 3. Structured eligibility object (schema version 1, implemented in M4-3D3B)

Implemented by `backend/services/eligibility_schema.py` (validation only; no evaluator) with the shared policy
`backend/data/eligibility/general_spm_policy.json` and the schema fixtures
`backend/tests/fixtures/eligibility_schema_fixtures.json`. It is an **optional** `eligibility` map that will later be
stored on `programs/{program_id}`; today nothing stores, reads or evaluates it at runtime. **A valid object is
well-formed; it is not a claim that the requirements are officially verified** (see `verification` and
`applicability`). Every object, at every level, rejects unknown fields; every identifier is upper case
(`A-Z`, `0-9`, `-`, `_`); texts are 1–1000 characters.

**Top level**

| Field | Req. | Definition and validation |
|---|---|---|
| `schema_version` | Yes | Integer `1`. Any other value (including `"1"`, `1.0`, `true`, missing) is rejected **before anything else is read**: an unknown version is never interpreted |
| `revision` | Yes | Positive integer, incremented on every approved change |
| `scope` | Yes | `{qualification: "SPM", from_exam_year}`; only SPM; `from_exam_year` ≥ 2021 (direct-SPM scope) |
| `general_policy` | For SPM pathways | `{id: "DIRECT_SPM_GENERAL", version: 1}` — must equal the current shared policy exactly. **Required whenever `pathways` is non-empty**; there is no field to omit, override or weaken it |
| `verification` | Yes | `{status, notes?, source_ids?, interpretation_ids?}`; `status`: `verified` \| `provisional` \| `unverified` \| `incomplete` \| `source_conflict` |
| `applicability` | Yes | `{status: confirmed \| unconfirmed, intakes?, notes?}`; intakes are the repository's intake tokens (same pattern), distinct, ≤ 24; `confirmed` must name its intakes. **Independent of `verification`** |
| `sources` | Yes | 1–20 `{id, kind: official \| owner_supplied \| secondary, title, reference?, url? (https), as_at?, accessed? (ISO dates), notes?}` |
| `interpretations` | No | 0–20 project-owner interpretations `{id, decision?, text, approved_by: "project_owner", approved_on}` (e.g. D10, D11, the T101 additions) |
| `unresolved` | No | 0–20 `{id, kind, text, decision?, refers_to?}`; `kind`: `missing_information` \| `ambiguous_wording` \| `source_conflict` \| `undefined_subject_group` \| `unmapped_subject`; `refers_to` names pathways, items, conditions or routes |
| `pathways` | Yes | 0–4 **SPM pathways** (OR between them) |
| `other_routes` | No | 0–12 non-SPM admission routes `{id, qualification, text, source_ids}`, `qualification` in `SPMV`, `SVM`, `SKM`, `STPM`, `STAM`, `O_LEVEL`, `A_LEVEL`, `MATRICULATION`, `CERTIFICATE`, `DIPLOMA`, `APEL`, `INTERNATIONAL`, `OTHER`. **Information only; never evaluated** |
| `notes` | No | Display text; never evaluated |

**Status consistency (validated):** `verified`/`provisional` → no `unresolved` entries, and at least one SPM pathway
or a recorded non-SPM route; `verified` → at least one `official` source; `incomplete` → at least one `unresolved`
entry (an incomplete object may have **no pathways**: no fabricated criteria are needed); `source_conflict` → an
`unresolved` entry of kind `source_conflict`. Owner-approved interpretations are explicit `interpretations` cited by
the items they shape; they never change a status by themselves.

**SPM pathway** `{id, label, requirements, conditions, min_credits?, min_at_grade?, bridging?, notes?, source_ids?,
interpretation_ids?}` — must cite at least one source or interpretation; must contain at least one academic constraint
(an empty pathway would match everyone); `min_credits` 1–20 (distinct recognised subjects at or above the catalogue
credit grade); `min_at_grade` 1–3 `{min_grade, count}` with distinct grades; `requirements` 0–12 items, at most 3 of
them any-of; `conditions` 0–8 `{id, kind: medical | colour_vision | interview | regulatory | other, text, source_ids?,
interpretation_ids?}` (text only, must cite a basis); `bridging` `{text, source_ids?, interpretation_ids?}` (must cite a
basis).

**Group** `{id, subjects, min_grade, count, exclusive, label?, substitutions?, published_references?, source_ids?,
interpretation_ids?}`:

- `subjects`: distinct **canonical catalogue IDs of active subjects**, or exactly `["*"]` (any recognised subject).
  Names, aliases (approved or pending), codes, keywords and historical subjects are rejected; no list is expanded.
- `min_grade`: a catalogue grade **at or above the pass grade** (`A+` … `E`); `G`, `TH`, CEFR levels and anything
  else are rejected. `count`: 1–20 and never more than the number of listed subjects. `exclusive`: boolean.
- `substitutions` (1–4): `{subject_id, replaces}`, both listed in the group, different, each citing a source or owner
  interpretation (e.g. Additional Mathematics for Mathematics: by source for D50/D51, T07, D05; by owner decision for
  T101). Not allowed on the wildcard.
- `published_references` (1–6): requirement text that is **not an active subject**, preserved without mapping:
  `historical` (`historical_subject_id` from the catalogue, e.g. Applied Science → `APPLIED_SCIENCE_HISTORICAL`;
  never `candidate_subject_ids`) or `unmapped` (a name that is not a recognised subject, e.g. the pending alias
  "General Science"; requires a `note`; optional `candidate_subject_ids` of active subjects not already listed). Not
  allowed on the wildcard.

**Any-of** `{id, any_of, label?, source_ids?, interpretation_ids?}`: 2–4 alternatives, each an AND list of 1–4 groups;
no nesting; duplicate alternatives rejected.

**Feasibility (validated, no student evaluated):** every group's `count` fits its list; for every combination of
any-of alternatives (≤ 4³) the exclusive groups (≤ 8) satisfy **Hall's condition** — every subset of them lists at
least as many distinct subjects as it has slots — so a distinct-subject allocation exists. Overlap between groups is
never prohibited.

**Shared general policy** (`general_spm_policy.json`, `DIRECT_SPM_GENERAL` version 1, `status: owner_policy`, basis
D2): non-exclusive groups requiring a pass (`E`) in `BAHASA_MELAYU` and in `SEJARAH`; validated with the same group
rules (no wildcard, never exclusive). It is ANDed with every SPM pathway; programme rules may be stricter (e.g. a BM
credit), and no grade below a pass can be expressed, so nothing can weaken it.

**How the audited patterns are represented** (fixtures; all labelled schema fixtures, not runtime records):

| Pattern | Fixture | Representation | State |
|---|---|---|---|
| Minimum credit count (A01) | `A01-MIN-CREDITS` | `min_credits: 3`; MBOT non-SPM routes in `other_routes` | Provisional |
| Five-credit Foundation (B50) | `B50-FIVE-CREDITS` | `min_credits: 5`; source P2 with owner interpretation D5 | Provisional |
| Two science credits (A511) | `A511-TWO-SCIENCES` | Exclusive science group `count: 2`; list illustrative → `undefined_subject_group` | Incomplete |
| D50/D51 | `D50-D51-MEDICAL` (both codes, identical rules) | `min_at_grade` B×5; exclusive B groups: Mathematics/Additional Mathematics (source substitution), Physics, Chemistry, Biology, one other (`*`); non-exclusive BM and English credits | Provisional |
| Compulsory subjects + five credits (D01) | `D01-COMPULSORY` | Five exclusive groups (BM, English, Mathematics, science list, `*`); General Science unmapped, Applied Science historical; "priority Chemistry" kept as a note | Provisional |
| Restricted science group (D06/T05) | `D06-T05-HEALTH` | Science group Biology/Physics/Chemistry only (+ references); D10 as a `{BM, English}` credit group; English pass | Provisional |
| T07 science alternatives | `T07-SCIENCE-ALTERNATIVES` | Any-of: Biology-or-Chemistry credit │ Physics credit + Biology pass (non-exclusive) │ Sains credit (+ references); Mathematics/Additional Mathematics; medical condition; D11 | Provisional |
| R03/R04 + colour vision | `R04-MIMET-COLOUR` | Five exclusive credit slots; `colour_vision` condition; "Technical" list undefined | Incomplete |
| R03 bridging alternative | `R03-BRIDGING` | Second pathway with a Mathematics pass and `bridging`; wording to transcribe | Incomplete |
| Nursing (T101, D05) | `T101-NURSING`, `D05-NURSING` | Poster requirements; owner substitution and medical interpretation (T101); SD substitution and health status (D05); `regulatory` Nursing Board condition | Provisional |
| Unresolved programme (U50) | `U50-UNRESOLVED` | Explicit `missing_information` (D4) | Incomplete |
| Unsupported non-SPM pathway | `NON-SPM-ONLY` (illustrative) | No SPM pathway; `other_routes` only | No SPM pathway |

**What the schema cannot yet represent, and why that is data, not structure:**

- **Undefined subject categories** — "natural sciences or technical based subjects" (ETAC diplomas), "Science / Pure
  Science / Technical" (R03/R04), "two (2) science subject" (A511) and field-specific Foundation credits (D4): the
  schema can express any explicit list, but the sources do not define one. Until a source or owner decision does,
  such programmes are `incomplete` (`undefined_subject_group` / `missing_information`), never guessed. The owner
  accepted these as programme-data limitations to be resolved in **M4-3D4A** (2 Dec 2026), together with the exact
  wording of R03's bridging route (P14), which the `R03-BRIDGING` fixture only illustrates; the programme-specific
  General Science versus Sains (1511) mapping; the historical Applied Science references; and the complete T101
  programme record.
  **Resolved by owner decision in M4-3D4A.2** (ETAC-1/2, MIMET-1, A511-1, GS-1; section 0); D4 remains `incomplete`
  (FDN-1).
- **Review-only pathways (MIMET-2):** *Student Batch 3 (10 Dec 2026, uncommitted):* schema version 1 now accepts an optional pathway flag `review_only: true` (must be exactly true and explained in `notes`); the evaluator turns a satisfied review-only pathway into `REVIEW_REQUIRED` (reason `REVIEW_ONLY_PATHWAY`), never a match, and an ordinary met pathway still wins. **No catalogue record was changed:** applying it to R03/R04 needs the bridging wording verified against P14/P24 and a separately approved catalogue migration. *Original note:* version 1 could not mark an SPM pathway whose
  satisfaction should yield *review required*. R03/R04's disputed Mathematics-pass bridging route is therefore recorded
  verbatim in `other_routes` (not evaluated), and a student who meets only that route receives *academic requirements
  not met* for the ordinary pathway. A future, separately approved schema and evaluator change (for example a
  review-only pathway flag) is required before such students can receive *review required*; until then the
  recommendation layer must show `other_routes` and must not present the outcome as definitive ineligibility.
  **M4-3D4A.3 findings (live activation blockers):** `structured_recommendation.recommend()` does not pass
  `other_routes` into its response, so such a student is listed under `excluded` (`student_data`,
  `ACADEMIC_NOT_MET`) with no machine-readable review marker; likewise a student relying on a recognised subject
  outside a non-exhaustive interpretation list (ETAC, MIMET, A511) gets only `ACADEMIC_NOT_MET` (the "may warrant
  admissions review" signal is free text). No data-only workaround is acceptable (an unmapped published reference
  would attach a false explanation; free text is never parsed). Proposed smallest correction, for separate approval
  ([PROGRAMME_CRITERIA_2027_REVIEW.md](PROGRAMME_CRITERIA_2027_REVIEW.md) section 10): an optional
  `admissions_review_only` pathway object (met → *review required*, reason `ADMISSIONS_REVIEW_ROUTE`, evaluated
  independently of the ordinary pathway), an optional group flag `non_exhaustive` (explanatory reason
  `SUBJECT_LIST_NOT_EXHAUSTIVE`, outcome unchanged), and an unranked `admissions_review` list plus `other_routes` on
  excluded items in the recommendation response.
- **Subjects outside the active catalogue** — Applied Science (historical) and General Science (pending) can only be
  preserved as `published_references`; the evaluator must report "review required", not a result.
- **Selection preferences** ("priority Chemistry"), institutional discretion ("minimum" requirements) and SPM
  certificate award rules beyond D2 are deliberately not rules; they stay in notes or the shared policy.
- **Non-SPM and international requirements** are recorded (`other_routes`) and never evaluated.

## 4. Evaluation semantics (implemented in M4-3D3C: deterministic, order-independent)

Implemented by `backend/services/eligibility_evaluator.py`: a pure function of (eligibility object, student
results) with no AI, network, Firestore or environment access, not yet used by recommendations, routes or the
repository. The shared policy is always the policy file and the catalogue is always the M4-3D3A catalogue; neither
can be supplied by a caller.

**Input contract.** `prepare_student({qualification, exam_year, results, profile_complete})` → an immutable, sealed
`PreparedStudent` (it cannot be constructed or altered by a caller, so a fabricated "normalised" profile is
impossible). Unknown fields — including any medical or condition data — make the input invalid. `results` (≤ 30
entries of `{subject, grade}`) are normalised only by the catalogue (exact matching, one grade per subject, lowest on
conflict, the seven grade statuses). `profile_complete: true` means a subject not entered was not taken;
`false` means results may still be missing. `evaluate_programme(eligibility, student)` re-validates the eligibility
object every time; `evaluate_programmes` prepares the student once for several programmes (no ranking).

**Evaluation sequence.**

1. **Student scope** (identical for every programme, so it comes first): malformed input → *invalid student
   information*; missing qualification or exam year → *insufficient student information*; a qualification other than
   SPM, or SPM before 2021 → *qualification unsupported* (an alternative route, never "not met").
2. **Rules:** an unavailable shared policy, a missing or invalid object (including unsupported versions and an omitted
   or altered policy reference) → *requirements unverified*, never partially evaluated; then `source_conflict` →
   *conflict*; `unverified` → *unverified*; `incomplete` → *incomplete*; no SPM pathway → *pathway unsupported*.
   For valid rules the academic evaluation still runs (e.g. U50's published minimum is reported) but no claim is
   made.
3. **Academic evaluation** per SPM pathway, ANDed with the shared policy groups (BM and Sejarah pass), on the
   **confirmed profile**: recognised subjects with valid grades only. Unknown, unrecognised, pending-alias, conflicting,
   absent (TH), missing-grade, invalid-grade, CEFR and historical entries never count. Grade comparison uses the
   catalogue's ordinal scale (A+ > A > … > G; A+ and A distinct).
   - `min_credits` / `min_at_grade` count distinct subjects; non-exclusive groups count qualifying subjects
     independently (a Mathematics credit satisfies a Mathematics group and counts towards `min_credits`).
   - Exclusive groups of the chosen any-of alternatives are filled by an **exact maximum bipartite matching**
     (Kuhn's augmenting paths; a free subject is tried before re-routing, most-constrained slots first — affecting
     only which subject the explanation names). A subject fills at most one exclusive slot; a slot accepts only a
     subject in its list (or any subject for `*`) at or above its minimum grade. Every combination of alternatives
     (≤ 4³) is tried; satisfied if any combination is.
   - **Missing, invalid or review-dependent information.** If the confirmed profile does not satisfy the pathway, it
     is re-checked with every unknown resolved in the student's favour: *missing* = missing grades and, for an
     incomplete profile, every subject not entered (at A+); *invalid* = invalid/CEFR grades (at A+) and unrecognised
     entries (each "could be" any subject not otherwise entered, at its entered grade); *review* = historical subjects
     (only where a requirement names them, plus wildcard and counts) and the candidate subjects of unmapped published
     references (e.g. Sains for "General Science"). Still unsatisfied → **not met** (definitive). Otherwise the
     outcome is *invalid information* if the invalid unknowns alone could satisfy it, else *insufficient
     information* if the missing ones could, else *review required*. Absent (TH) is a confirmed non-result: an absent
     compulsory subject is not met, never unknown. This replaces the earlier per-group approximation and is exact for
     the confirmed profile; it is conservative for unknowns (it may report uncertainty, never a false match).
4. **Conditions and bridging** never satisfy or block anything academically: a satisfied pathway with either is
   *met with conditions*. They are reported, never inferred (no medical, colour-vision or interview data is accepted).
5. **Best pathway:** met > met with conditions or bridging > invalid > insufficient > review > not met; ties: no
   bridging first, then fewer conditions, then pathway ID (never declaration order). A successful pathway is never
   rejected because another alternative fails, and an unused alternative's historical reference never blocks it.
6. **Claim:** only VERIFIED or PROVISIONAL rules (section 5.1) with a met pathway give a positive claim:
   `positive_claim` `verified` (verified sources **and** confirmed intake) or `provisional`; `conditional` true when
   conditions or bridging apply. Intake applicability is always reported separately.

**Scope of a claim and obligations of future callers (owner verification, 2 Dec 2026).**

- **Intake.** The evaluator takes no student intake. `positive_claim: verified` means verified sources **and**
  applicability confirmed **only for the intakes in `rules.intakes`**; it is never a claim for any other intake.
  Verified rules with unconfirmed applicability, and provisional rules with confirmed applicability, are
  `provisional`. **M4-3D3D must match the student's intended intake explicitly**: if the intake is not listed, or no
  intake is selected, the claim may only be presented as provisional (or with the covered intakes named).
- **Hypothetical grades** (the favourable re-check) only decide between not met and invalid / insufficient / review.
  They never enter credit counts, evidence, the confirmed profile or a claim, and one uncertain entry is one
  hypothetical subject. Tested: removing every uncertain entry never removes a claim.
- **Issues are always reported.** A match can coexist with recorded input issues (e.g. an unknown subject or Applied
  Science that the confirmed grades did not need). M4-3D3D must show every `student.issues` entry and must not treat
  a profile that still needs correction (any issue other than `duplicate_subject` / `conflicting_grades`) as final.
- **Sejarah / BM states:** pass → met; G or TH (absent) → not met; not taken in a complete profile → not met;
  missing grade or omitted from an incomplete profile → insufficient information; invalid grade → invalid
  information.
- **No assessment score** (or any non-result field) is accepted as input, so it cannot influence eligibility.
- **The sealed profile** is an internal Python correctness guard, not a security boundary; API callers must build
  profiles from request data with `prepare_student`.

**Output** (a JSON-serialisable dict, deterministic order): `evaluator_version`; `outcome` (section 5.2);
`positive_claim` (`verified` | `provisional` | null); `conditional`; `academic_outcome` (`met` | `met_conditional` |
`invalid_information` | `insufficient_information` | `review_required` | `not_met` | `not_evaluated`);
`selected_pathway`; `reasons` (stable `code`, message, optional `refs`); `student` (scope status, exam year, profile
completeness, confirmed credit count and subjects, every normalisation issue with the original input); `rules` (rule
state and reason, schema version, revision, verification and applicability status, intakes, validation errors);
`general_policy` (ID, version, outcome, per-requirement evidence); `pathways` (each with outcome, uncertainty
categories, unmet requirement IDs, `min_credits`/`min_at_grade` evidence, per-requirement evidence with the subjects
used, the selected any-of alternative, the exclusive allocation, conditions and bridging); `conditions`, `bridging`
and `uncertainty` of the selected pathway; `other_routes` (information only). No ranking or assessment score.

**Complexity.** Bounded by the schema limits: ≤ 4 pathways × ≤ 64 combinations × ≤ 5 profile scenarios; a matching
of ≤ 160 slots (8 exclusive groups × count 20) against ≤ about 125 holdings. Measured: the 13 fixtures with an
incomplete profile (the largest scenario) evaluate in about 40 ms in total.

## 5. Result states and Top 3

### 5.1 Rule state (data)

| State | Condition |
|---|---|
| `RULES_VERIFIED` | `verification.status = verified` **and** `applicability.status = confirmed` |
| `RULES_PROVISIONAL` | `verified` or `provisional` sources, applicability **unconfirmed** (every programme today, D1) |
| `RULES_UNVERIFIED` | No `eligibility` object (after cut-over), `unverified`, or failed validation |
| `RULES_INCOMPLETE` | `incomplete` or any `unresolved` entry |
| `RULES_CONFLICT` | `source_conflict` |
| `RULES_NO_SPM_PATHWAY` | Valid `verified`/`provisional` object with no SPM pathway (only `other_routes`): the programme is entered through other qualifications; never "academically ineligible" |

Implemented as `eligibility_schema.rule_state()` (data only, no student evaluated); `allows_positive_claim()` is true
only for `RULES_VERIFIED` and `RULES_PROVISIONAL`.

### 5.2 Programme outcome (student × programme)

| Outcome | Meaning | Positive claim allowed? |
|---|---|---|
| `VERIFIED_ACADEMIC_MATCH` | Academic rules met under VERIFIED rules; no conditions or bridging | Yes: "meets the confirmed academic requirements" |
| `PROVISIONAL_ACADEMIC_MATCH` | Academic rules met under PROVISIONAL rules; no conditions or bridging | Only labelled: "matches the published requirements; 2027 requirements not yet confirmed" |
| `CONDITIONAL_ACADEMIC_MATCH` | Academic rules met (verified or provisional), but conditions or bridging apply | Only labelled, with the conditions; never as unconditional |
| `ACADEMIC_REQUIREMENTS_NOT_MET` | Every SPM pathway fails with valid input | No |
| `INSUFFICIENT_STUDENT_INFORMATION` | No pathway failed definitively; a needed result is missing (missing grade, profile incomplete) or the qualification/exam year is missing | No |
| `INVALID_STUDENT_INFORMATION` | Malformed input, or an invalid grade or unrecognised subject could change the outcome | No |
| `REVIEW_REQUIRED` | Only a historical subject or an unmapped published reference (e.g. General Science → Sains) could change the outcome | No ("needs review") |
| `QUALIFICATION_UNSUPPORTED` | Not SPM, or SPM before 2021: outside the evaluated scope, never a failed requirement | No ("alternative route") |
| `REQUIREMENTS_UNVERIFIED` | Rules missing, invalid, unverified, or the shared policy unavailable | No ("requirements being confirmed") |
| `REQUIREMENTS_INCOMPLETE` | Rule state INCOMPLETE (academic evidence still reported) | No ("requirements being confirmed") |
| `REQUIREMENTS_CONFLICT` | Rule state CONFLICT | No ("official sources differ") |
| `PATHWAY_UNSUPPORTED` | No SPM pathway (only other qualifications) | No ("entry through other qualifications") |

Precedence (implemented): student scope first (invalid input, missing qualification information, unsupported
qualification or year — the same for every programme); then rule states (unverified/invalid/missing, CONFLICT,
UNVERIFIED, INCOMPLETE, no SPM pathway: never a positive claim); then the best SPM pathway outcome: match (verified or
provisional, unconditional) → conditional match → otherwise INVALID → INSUFFICIENT → REVIEW → NOT MET.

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

### 5.4 E3 and E4 (implemented in the controlled path, M4-3D3D; the live path is unchanged)

**E3 — student data.** The controlled path (section 5.5) reports every catalogue/evaluator issue with the original input
(`student.issues`) and derives `student.readiness`: `invalid_student_input` | `qualification_information_missing` |
`qualification_unsupported` (no academic evaluation; never "not met") | `correction_required` (any issue except
`duplicate_subject` and `absent_result`, e.g. unknown subjects, pending aliases, historical subjects, invalid or CEFR
grades, missing grades, code/name conflicts and **conflicting duplicate grades** — the lower grade is still used for the
evidence, but the student must resolve the conflict) | `profile_incomplete` (the student has not confirmed the profile
complete) | `ready`. A confirmed absence (TH) is informational, never an unfinished field; an identical duplicate counts
once. `recommendation_status` is `final` only when the profile is `ready` **and** a valid intake is selected; otherwise
`preliminary` (confirmed academic evidence kept, never presented as final). Completeness is never invented:
`profile_complete` must be stated explicitly (legacy `results` documents have no such field). Student-data exclusions
(`student_data`) are separate from programme-data exclusions (`programme_data`, listed in `programme_data_issues`).

**E4 — assessment evidence.** Previously (live path, unchanged): `Recommendation.jsx` defaults the score to **85** when
there is no assessment and sends it as `assessmentScore`; the route trusts that client value and, when it is absent,
computes it from the stored answers or leaves it `None`; `evaluate_programs` then defaults `None` to **85.0**; and every
item receives "Assessment metrics show strong aptitude for …" regardless of evidence. The controlled path accepts **no
numeric score** from the caller, and **only a server-validated assessment is trusted**:

| State | Source | Used in the suitability index? |
|---|---|---|
| `server_validated` | A `ServerValidatedAssessment` for this student (score 0–100; zero valid). Created only through an explicit internal boundary — today by tests, in future only by a server-side scoring service | Yes (`score`) |
| `self_reported` | A complete stored `ai_assessments/{uid}` record of this student: `isCorrect` is computed in the browser | No (`reported_score` shown, never ranked) |
| `demo` | The same, with `isDemoMode: true` (every current record) | No |
| `not_attempted` / `incomplete` / `unavailable` | No record; no answers, unanswered items or no completion time; the record could not be read | No |
| `invalid` | Malformed, unexpected fields, another student's record, an out-of-range or forged trusted object | No |

No stored or client field can designate trust (unknown fields make a record invalid). The assessment score is
**student-wide, not programme-specific**: under an additive formula a common score cannot differentiate programmes
(tested: it never reorders candidates), so no programme-specific aptitude is ever claimed. **Future requirement before
any trusted assessment score is used live:** server-side scoring with authenticated assessment sessions, server-held
answer keys and validated submitted answers (a separately approved milestone); field-specific assessment evidence is a
further, separately reviewed improvement.

### 5.5 Controlled structured recommendation path (implemented in M4-3D3D; inactive)

`backend/services/structured_recommendation.py`, `recommend(*, uid, student_input, interests, intended_intake,
assessment_record, programs=None)`, response contract version 2. **Activation:** none — no route, request handler or live
service imports it (tested), so no request can enable it; there is no feature flag. The live `/api/assessment/recommend`
endpoint still uses `recommendation_service.py` unchanged. Programmes come from `program_repository.list_programs(
include_eligibility=True)` (Firestore only; an opt-in deep copy of the stored `eligibility` object; the default output
used by every live caller is unchanged) or are injected in the repository's output format; there is no JSON fallback.

**Sequence:** request validation (`uid` from the verified token; interests: list of ≤ 20 short strings; intended intake:
a valid intake token or none) → `prepare_student` **once** → readiness (E3) → assessment evidence (E4) → for each
active programme (title, then ID): `evaluate_programme` (rules re-validated; shared BM + Sejarah policy) → intake check →
placement → suitability index → at most three recommendations and, separately, at most three conditional alternatives.

**Intake matching.** Intake identifiers are the repository's opaque `application_intakes` tokens (pattern shared with the
eligibility schema), matched **exactly**; nothing is derived from registration dates or months (registration dates are
not part of the programme record). The 2027 token mapping was decided in M4-3D4A.2 (INT-1: `2027-JAN-FEB`, `2027-JUL`,
`2027-OCT`; section 0).

| Dimension | Values |
|---|---|
| Student selection | `selected`; `not_selected` (preliminary browsing only, never a final intake-specific recommendation); `invalid` (request error `intended_intake_invalid`: must be corrected, no evaluation) |
| Programme availability | `offered`; `not_offered` (excluded); `unconfirmed` (the record lists no intakes: listed separately in `availability_unconfirmed`, never in the Top 3, with a programme-data issue); `not_checked` (no intake selected) |
| Rule applicability | `confirmed_for_intake` (confirmed applicability listing the intake); `provisional_baseline` (applicability unconfirmed, but the rule documents the intake as its provisional baseline); `covers_other_intake` (confirmed only for other intakes); `baseline_other_intake`; `baseline_not_documented` (unconfirmed, no intake documented); `applicability_conflict` (confirmed for the intake but the programme record does not offer it: excluded, programme-data issue); `intake_not_selected` |

A rule confirmed only for January is **never** downgraded into a provisional July recommendation: `covers_other_intake`,
`baseline_other_intake` and `baseline_not_documented` place the academic match in `applicability_review` (review
required, with a programme-data issue). **Claims:** `verified` only when the evaluator's claim is verified, the rule is
confirmed for the selected intake and the programme is offered for it; `provisional` for a confirmed intake under
provisional sources, a documented provisional baseline, or preliminary browsing without an intake.

**Gate and placement.** `recommendations`: `VERIFIED_ACADEMIC_MATCH` / `PROVISIONAL_ACADEMIC_MATCH` that are available
and applicable as above. `conditional_alternatives`: `CONDITIONAL_ACADEMIC_MATCH` under the same rules (conditions and
bridging retained), never used to fill the Top 3. `availability_unconfirmed` and `applicability_review`: academic
matches kept with their evidence, never ranked as recommendations. `excluded`: everything else, with outcome, reason
codes, unmet requirements and category (`student_data`, `programme_data`, `availability`, `other_qualification_routes`).
Scores never change these decisions.

**Suitability index (final policy).** `S = 0.35 × academic + 0.35 × interest + 0.30 × assessment`, summed over the
**available** components only: no 50 floor, no 98 ceiling, no interest-linked assessment bonus, no default interest (70)
or assessment (85), no weight redistribution. Components are validated to 0–100 (zero valid). Academic = the existing
component on catalogue-confirmed grades (mean legacy grade points, +5 Mathematics A-/A/A+, +4 English A-/A/A+, capped at
100); interest = the existing rule (98 / 92 / 75 / 58) **only when interests are declared**; assessment = the trusted
score only. Bases: `academic_interest_assessment` (maximum 100: `match_percentage` = S), `academic_interest` (70),
`academic_assessment` (65), `academic_only` (35); partial bases set `partial_score` and leave `match_percentage` null.
Interests and assessment are per student, so every compared candidate has the same basis (`ranking.basis`). Order:
verified before provisional, then S descending, then title and programme ID. S is a weighted suitability index, **not
an admission probability or a validated aptitude measurement**. The live formula (`clamp(round(0.35a + 0.35i +
0.30a′), 50, 98)` with the +5 bonus and the 70/85 defaults) is unchanged in the live path.

**Response contract (version 2, for the future frontend; not implemented in React):** `contract_version`, `mode`
(`structured_inactive`); `student` (status, errors, qualification, exam year, profile_complete, readiness, every issue
with original input, `requires_correction`, `informational`, confirmed credit count); `request_errors`;
`intended_intake` (value, status); `recommendation_status` (`final` | `preliminary` | `not_available`);
`recommendations` and `conditional_alternatives` (programme ID, title, level, code, institute, `claim`, `conditional`,
conditions, bridging, `intake` (intended, availability, programme intakes, rule applicability status, rule intakes,
applicability), `rules` (rule state, schema version, revision, verification, applicability, intakes, general-policy
version), `evaluation` (outcome, academic outcome, pathway, unmet, uncertainty, reason codes, policy outcome), `score`
(basis, maximum, complete, value, match_percentage or null, partial_score or null, components), `explanations` (code +
message)); `availability_unconfirmed`; `applicability_review`; `excluded`; `programme_data_issues` (issue:
`rules_not_usable` | `application_intakes_missing` | `applicability_review_required` | `applicability_conflict`);
`assessment` (status, trusted, score or null, reported_score or null, reason, scope `student_wide`, provenance);
`ranking` (basis, maximum, formula, interpretation, interest basis, assessment basis); `notice` (guidance only, no
admission guarantee). No email, name or uid is returned.

**Firestore storage (M4-3D4C-R1).** The schema version 1 `any_of` shape (a list of alternatives, each a list of
groups) is an array of arrays, which **Firestore cannot store** (M4-3D4C.2 rejection). Until a separately approved
schema change gives `any_of` a storable shape, rule objects destined for Firestore must express alternatives as
separate pathways (as T07 revision 2 does), and every stored object passes `services/firestore_storage.py`. Note
the evaluator nuance: within one pathway it reports the data problem that alone could satisfy it, while across
pathways it ranks *invalid* above *insufficient* information, so the two representations can differ in that
"cannot decide yet" classification for profiles with several data problems (never in an eligibility decision).

**Remaining cut-over conditions:** (1) reviewed eligibility objects (with documented intake applicability) and
`application_intakes` in Firestore (M4-3D4A, M4-3D4B/C), with an intake-token convention based on the 2027 list's intake
columns (Jan/Feb, July, October), never on registration months (decided in M4-3D4A.2; the T101 draft was reconciled in
M4-3D4A.3); (2) the
student's qualification, SPM exam year, explicit profile-completeness confirmation and intended intake must be collected
(absent from current `results` documents and Firestore rules: M4-4 and a separately approved rules change); (3) a route
that builds the input from the verified uid and stored records (never a client score); (4) server-side assessment
scoring before any assessment contributes to a live index; (5) the frontend contract (M4-4); (6) the offline comparison
run against the legacy engine (section 6); (7) a machine-readable admissions-review outcome for review-only routes
and non-exhaustive subject lists, with `other_routes` in the response (M4-3D4A.3 findings, section 3); (8) an
approved mechanism that keeps T101 out of the legacy recommender until activation.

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

### 7.3 Implementation status (M4-3D3A, 2 Dec 2026; committed locally as `e5347b5`, not pushed)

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

Milestone names (owner, 2 Dec 2026): **M4-3D3A** = phase B (subject catalogue, committed `e5347b5`); **M4-3D3B** =
phase C (schema and validation, committed `e75b6ee`); **M4-3D3C** = phase D (evaluator, committed `5f519f4`); **M4-3D3D** = phase E (controlled recommendation integration, E3/E4: implemented, inactive, uncommitted);
**M4-3D4A** = phase F (reviewed programme criteria, T101 preparation); **M4-3D4B** = phase G read-only planner extension
(including U52 and M101 review); **M4-3D4C** = phase G emulator migration and cut-over; **M4-3D5** = phase H; **M4-4** =
phase I. Each starts only with separate approval.


| Phase | Scope | Acceptance criteria | Gate |
|---|---|---|---|
| **A** Design and source research | This document | Owner approval | — (this step) |
| **B** SPM subject catalogue and normaliser | Catalogue JSON (LP-S21 subjects; approved aliases), loader, validator, normaliser replacing `SUBJECT_ALIASES`; reporting of unknown/invalid entries | No invented codes; every code cites LP-S21; proposed aliases inactive; current baseline and M4-3D1 tests pass (after alias approval); unknown subjects never counted; full suite green | Owner approves the aliases and grade-scale basis |
| **C** Schema validation | **Implemented as a standalone validator** (`eligibility_schema.py`), shared policy file and fixtures. Repository/API integration deliberately deferred to the cut-over (phase G): adding it now would change which documents the repository accepts without any benefit | Legacy documents' API output byte-identical (tested: an `eligibility` field is ignored by the repository); malformed objects → unverified; limits enforced (section 3) | Approval |
| **D** Evaluator | **Implemented (M4-3D3C):** pure structured evaluator (section 4) evaluated against the 13 schema fixtures and synthetic profiles; order-independence, greedy counterexamples and an exhaustive matching oracle | All section 9 synthetic cases pass; permuting subjects or rules never changes outcomes; no wiring into recommendations | Approval |
| **E** E3/E4 and integration | **Implemented (M4-3D3D) as a controlled, inactive path** (sections 5.4, 5.5): result states, Top 3, conditional alternatives, intake matching, E3, E4. The comparison run (section 6) needs reviewed rule files and is deferred to the cut-over | Comparison: zero unexpected differences; every expected difference registered; legacy parity for unaffected inputs; provisional labels always present | Approval |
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
