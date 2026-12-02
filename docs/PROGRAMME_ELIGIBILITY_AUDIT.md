# Programme Eligibility Criteria Audit (M4-3D2, refined)

| | |
|---|---|
| Milestone | M4-3D2 read-only audit (1 Dec 2026), refined in the M4-3D3 design preparation (1 Dec 2026) |
| Code baseline | `feature/admin-module` at `ea288c0` (M4-3D1) |
| Scope | 36 records: 34 existing programmes to remain active in 2027, Foundation in Science and Arts (proposed archive) and T101 (blocked, **NOT FOR IMPORT**) |
| Result | **NOT PASSED.** No programme is a confirmed match. 4 programmes have **confirmed incorrect** stored requirements, 2 have **genuinely contradictory** official sources, 2 rely on an **incomplete** source, 20 store requirements **not mentioned** in the sources checked, 3 have engine limitations only, 4 are unverified and 1 is blocked. (Owner decisions D6 and D14 recorded 1 Dec 2026, section 7.) **2027 applicability is unconfirmed for every programme.** |
| Architecture | Proposed separately: [ELIGIBILITY_ENGINE_DESIGN.md](ELIGIBILITY_ENGINE_DESIGN.md) |

Nothing in this audit changed programme data, application code, tests, Firestore, the 2027 manifest or the T101 draft.

## 1. Method and evidence rules

- **Stored criteria:** `frontend/src/assets/unikl_foundation_testplan.json`, confirmed identical in the local Firestore
  emulator (`demo-route2unikl`) by a read-only fingerprint (35 documents = JSON record plus `status: "active"`).
  **Production Firestore was not accessed.**
- **Only official sources count.** A programme is never treated as verified because its stored fields match the code.
- **Absence is not evidence.** A requirement that a source does not mention is recorded as *not mentioned*, never as
  *confirmed incorrect*. A stored requirement is *confirmed incorrect* only when an official source states a different
  requirement explicitly.
- **Two separate axes** are recorded for every programme:
  1. **Source verification**: how the stored requirements compare with the official sources (section 4).
  2. **Intake applicability**: whether those sources are known to apply to the 2027 intake. **No source checked states
     an intake year for its entry requirements**, so applicability is **UNCONFIRMED** for all 36 records. The offering
     lists only confirm that a programme code is offered (2026 list: published; 2027 list: owner copy).
- Only the **direct SPM route for Malaysian students** is assessed. Other qualifications (O-level, SPMV, STPM,
  matriculation, A-level, certificates, SKM, SVM, STAM, APEL) and international requirements are recorded as
  alternative pathways and never applied to SPM applicants.
- The UniKL entry-requirement PDFs label their requirements as **minimum** requirements "based on" professional-body
  standards; UniKL may select on higher criteria. A stricter stored rule is therefore not automatically wrong.

## 2. Source register

| ID | Source | Date | Accessed | Status |
|---|---|---|---|---|
| SD | *ENTRY REQUIREMENT - DIPLOMA*, `https://www.unikl.edu.my/wp-content/uploads/2025/12/Entry-Requirements-for-Diploma-Programmes.pdf` (23 pp.); local copy byte-identical (SHA-256) | Uploaded Dec 2025; no intake year | 1 Dec 2026 | Official, current publication; intake applicability unconfirmed |
| SF | *ENTRY REQUIREMENT - FOUNDATION*, `https://www.unikl.edu.my/wp-content/uploads/2025/12/Entry-Requirements-for-Foundation-Programmes.pdf` (3 pp.); local copy byte-identical (SHA-256) | Uploaded Dec 2025; no intake year | 1 Dec 2026 | Official; **incomplete** (omits Foundation in Arts and Foundation in Science and Arts; medicine and engineering rules only described generically) |
| L26 | *List of Programmes Offered for Year 2026*, as at 28 Aug 2026, `https://www.unikl.edu.my/wp-content/uploads/2026/09/List-Programme-Offered-2026-as-28-Aug-2026-.pdf` | 28 Aug 2026 | 1 Dec 2026 | Official offering list (codes, institutes, titles, intakes); no requirements |
| L27 | *UniKL List of Programmes Offered for Year 2027*, as at 26 Nov 2026 | 26 Nov 2026 | Owner copy | Owner-approved offering list; no requirements; not publicly found |
| P1–P15 | Official programme pages, quoted verbatim: foundation-in-medical-sciences (P1), foundation-in-arts (P2), foundation-in-science-and-arts (P3), foundation-in-creative-art-and-design (P4), foundation-in-science (P5), foundation-in-science-and-technology (P6), foundation-in-computer-technology (P7), foundation-in-business (P8), diploma-in-pharmacy (P9), diploma-in-physiotherapy (P10), diploma-in-medical-imaging (P11), diploma-in-medical-and-health-sciences (P12), diploma-of-medical-laboratory-technology (P13), diploma-of-engineering-technology-in-marine-engineering (P14), diploma-in-information-technology (P15); all under `https://www.unikl.edu.my/programme/` | "Copyright © 2026"; no intake year | 1 Dec 2026 | Official; undated; template artefacts (unrelated "ESTU" course table on every page; P10 overview copied from Medical Imaging) |
| P16 | `…/programme/diploma-in-nursing/` (UniKL RCMP) | © 2026 | 1 Dec 2026 | Official; undated |
| P17, P18 | `…/diploma-of-electrical-and-electronics-engineering-technology/` (B02), `…/diploma-in-networking-technology/` (A07) | — | 1 Dec 2026 | Search-result summaries only (supporting, not decisive) |
| G1 | `https://www.unikl.edu.my/apply/foundation/`, `https://www.unikl.edu.my/apply/diploma/` | — | 1 Dec 2026 | Official; **no entry-requirement text** (programme lists only) |
| G2 | `https://admission.unikl.edu.my/online/docs/Entry_Diploma.pdf`, `…/Entry_Foundation.pdf` | — | 1 Dec 2026 | **HTTP 404**; unavailable (titles seen in search: "ENTRY REQUIREMENT AND EQUIVALENCY FOR … PROGRAMME Notes: i)") |
| PT | UniKL MESTECH Diploma in Nursing poster, January 2027 intake, "(N/0913/4/0085) (09/31) (MQA/PA19087)"; poster identifier DU011(W) (meaning unconfirmed) | 2027 | Owner-supplied; inspected 2 Dec 2026 (attached copy, JPEG 1080 × 1920, 221,523 bytes, SHA-256 `85dea05323d5a72ea903a58924822eac8e7581f0adf1b2ebf0ac27cbd348f34f`; may be re-encoded) | Owner-supplied promotional source; T101 only (T101 remains the application code from L27) |
| DOCX | `scripts/entry_requirements.docx` (origin of the stored requirement text) | Unknown | — | **Not an official source** |

## 3. Current eligibility schema and engine

Unchanged from the M4-3D2 report: the engine evaluates `min_spm_credits`, `min_math_grade`, `min_bm_grade`,
`min_bi_grade` and `requires_science` (science grade derived from the Mathematics minimum; science recognised by a
fixed list plus keywords); `min_requirements_text` is displayed and, through the literal phrase "mathematics or
additional mathematics", decides Additional Mathematics substitution. It cannot express multiple compulsory subjects,
subject groups, OR rules, counts at a grade, alternative pathways, bridging, non-academic conditions or verification
status. The proposed replacement is in [ELIGIBILITY_ENGINE_DESIGN.md](ELIGIBILITY_ENGINE_DESIGN.md).

## 4. Refined classification

**Finding categories** (a programme can have several):

| Code | Category | Meaning |
|---|---|---|
| CI | Confirmed incorrect | An official source explicitly states a different requirement than the stored data |
| EL | Engine limitation | The stored data is consistent with the sources, but the engine cannot evaluate a stated requirement |
| NM | Not mentioned | The stored data contains a requirement that the sources checked do not mention (not disproved) |
| IS | Incomplete source | One official source omits a requirement that another states; the two are compatible |
| GC | Genuine contradiction | Two official sources make explicit, incompatible statements |
| UV | Unverified | The programme-specific source, or the programme's identity, has not been established |
| BL | Blocked | Cannot be audited or created (T101) |

**Primary status** (one per programme, first matching): BLOCKED → UNVERIFIED → GENUINE CONTRADICTION → CONFIRMED
INCORRECT → INCOMPLETE SOURCE → NOT MENTIONED → ENGINE LIMITATION ONLY → MATCH.

### 4.1 Summary matrix

Stored criteria: `credits / Maths / BM / BI / science`. Offered: L26 = code in the 2026 list; L27 = code in the 2027 list.

| Code | Document ID | Programme (institute, level) | Status now → 2027 | Stored | Findings | Primary status | Offered | 2027 applicability |
|---|---|---|---|---|---|---|---|---|
| U50 | unikl_midi_foundation_science_tech | Foundation in Science and Technology (MIDI, F) | active → active | 5/C/E/E/yes | NM | NOT MENTIONED | L26, L27 | Unconfirmed |
| U52 | unikl_midi_foundation_creative_art_design | Foundation in Creative Art and Design (MIDI, F) | active → active | 5/NONE/E/E/no | NM | NOT MENTIONED | L26, L27 | Unconfirmed |
| A52 | unikl_miit_foundation_computer | Foundation in Computer Technology (MIIT, F) | active → active | 5/NONE/E/E/no | NM | NOT MENTIONED | L26, L27 | Unconfirmed |
| H50 | unikl_bis_foundation_business | Foundation in Business (BIS, F) | active → active | 5/NONE/E/E/no | NM | NOT MENTIONED | L26, L27 | Unconfirmed |
| D50 | unikl_rcmp_foundation_medical_mbbs | Foundation in Medical Sciences - (MBBS) (RCMP, F) | active → active | 5/B/E/E/yes | CI, EL | CONFIRMED INCORRECT | L26, L27 | Unconfirmed |
| D51 | unikl_rcmp_foundation_medical_pharmacy | Foundation in Medical Sciences - (Bachelor of Pharmacy) (RCMP, F) | active → active | 5/B/E/E/yes | CI, EL | CONFIRMED INCORRECT | L26, L27 | Unconfirmed |
| C50 | unikl_micet_foundation_science | Foundation in Science (MICET, F) | active → active | 5/NONE/E/E/no | NM | NOT MENTIONED | L26, L27 | Unconfirmed |
| B50 | unikl_bmi_foundation_arts | Foundation in Arts (BMI, F) | active → active | 5/NONE/E/E/no | NM, IS (SF omits it) | NOT MENTIONED | L26, L27 | Unconfirmed |
| A511 | unikl_miit_foundation_korean_engineering | Foundation in Science and Technology for Korean University - Engineering (MIIT, F) | active → active | 5/C/E/E/yes | EL | ENGINE LIMITATION ONLY | L26, L27 | Unconfirmed |
| — | unikl_msi_foundation_science_arts | Foundation in Science and Arts (MSI, F) | active → **archive** | 5/C/E/E/no | NM, EL | NOT MENTIONED | **not in L26 or L27** | Not offered |
| A01 | unikl_miit_diploma_it | Diploma in Information Technology (MIIT, D) | active → active | 3/NONE/E/E/no | NM | NOT MENTIONED | L26, L27 | Unconfirmed |
| A02 | unikl_miit_diploma_multimedia | Diploma in Multimedia (MIIT, D) | active → active | 3/NONE/E/E/no | NM | NOT MENTIONED | L26, L27 | Unconfirmed |
| A04 | unikl_miit_diploma_animation | Diploma in Animation (MIIT, D) | active → active | 3/NONE/E/E/no | NM | NOT MENTIONED | L26, L27 | Unconfirmed |
| A07 | unikl_miit_diploma_networking | Diploma in Networking Technology (MIIT, D) | active → active | 3/NONE/E/E/no | NM | NOT MENTIONED | L26, L27 | Unconfirmed |
| B02 | unikl_bmi_diploma_electrical_electronics | Diploma of Electrical and Electronics Engineering Technology (BMI, D) | active → active | 3/C/E/E/yes | NM, EL | NOT MENTIONED | L26, L27 | Unconfirmed |
| F06 | unikl_mfi_diploma_welding | Diploma of Engineering Technology in Welding (MFI, D) | active → active | 3/C/E/E/yes | NM, EL | NOT MENTIONED | L26, L27 | Unconfirmed |
| F08 | unikl_mfi_diploma_automotive_maintenance | … in Automotive Maintenance (MFI, D) | active → active | 3/C/E/E/yes | NM, EL | NOT MENTIONED | L26, L27 | Unconfirmed |
| M04 | unikl_miat_diploma_avionics_maintenance | … in Avionics Maintenance (MIAT, D) | active → active | 3/C/E/E/yes | NM, EL | NOT MENTIONED | L26, L27 | Unconfirmed |
| M101 | unikl_miat_diploma_aeroplane_maintenance | … in Aircraft Maintenance (MIAT, D); stored "Aeroplane" | active → active (title and code change, D14) | 3/C/E/E/yes | NM, EL (identity: owner-confirmed, D14) | NOT MENTIONED | L26 code M06, L27 code M101 (same programme per owner) | Unconfirmed |
| R03 | unikl_mimet_diploma_marine_engineering | … in Marine Engineering (MIMET, D) | active → active | 3/C/E/E/yes | CI, EL | CONFIRMED INCORRECT | L26, L27 | Unconfirmed |
| R04 | unikl_mimet_diploma_marine_electrical | … in Electrical & Electronics (Marine) (MIMET, D) | active → active | 3/C/E/E/yes | CI, EL | CONFIRMED INCORRECT | L26, L27 | Unconfirmed |
| R06 | unikl_mimet_diploma_naval_architecture | … (Naval Architecture and Shipbuilding) (MIMET, D) | active → active | 3/C/E/E/yes | UV, NM, EL | UNVERIFIED | L26, L27 | Unconfirmed |
| S01 | unikl_msi_diploma_mechanical_design | … in Mechanical Design & Development (MSI, D) | active → active | 3/C/E/E/yes | UV, NM, EL | UNVERIFIED | L26, L27 | Unconfirmed |
| S06 | unikl_msi_diploma_industrial_automation | Diploma of Electronic Engineering Technology (Industrial Automation and Control) (MSI, D) | active → active | 3/C/E/E/yes | UV, NM, EL | UNVERIFIED | L26, L27 | Unconfirmed |
| U03 | unikl_midi_diploma_railway_system | … (Railway System) (MIDI, D) | active → active | 3/C/E/E/yes | UV, NM, EL | UNVERIFIED | L26, L27 | Unconfirmed |
| C04 | unikl_micet_diploma_chemical_food | Diploma in Chemical Engineering Technology (Food) (MICET, D) | active → active | 3/C/E/E/yes | NM, EL | NOT MENTIONED | L26, L27 | Unconfirmed |
| C06 | unikl_micet_diploma_chemical_engineering | Diploma in Chemical Engineering Technology (MICET, D) | active → active | 3/C/E/E/yes | NM, EL | NOT MENTIONED | L26, L27 | Unconfirmed |
| R05 | unikl_mimet_diploma_maritime_management | Diploma in Maritime Management (MIMET, D) | active → active | 3/NONE/E/E/no | NM | NOT MENTIONED | L26, L27 | Unconfirmed |
| Q02 | unikl_mitec_diploma_industrial_logistics | Diploma in Industrial Logistics (MITEC, D) | active → active | 3/NONE/E/E/no | NM | NOT MENTIONED | L26, L27 | Unconfirmed |
| D01 | unikl_rcmp_diploma_pharmacy | Diploma in Pharmacy (RCMP, D) | active → active | 5/C/E/E/yes | IS, EL | INCOMPLETE SOURCE | L26, L27 | Unconfirmed |
| D04 | unikl_rcmp_diploma_physiotherapy | Diploma in Physiotherapy (RCMP, D) | active → active | 5/C/E/E/yes | IS, EL | INCOMPLETE SOURCE | L26, L27 | Unconfirmed |
| D05 | unikl_rcmp_diploma_nursing | Diploma in Nursing (RCMP, D) | active → active | 5/C/E/E/yes | GC, IS, EL | GENUINE CONTRADICTION | L26, L27 | Unconfirmed |
| D06 | unikl_rcmp_diploma_medical_imaging | Diploma in Medical Imaging (RCMP, D) | active → active | 5/C/E/E/yes | EL | ENGINE LIMITATION ONLY | L26, L27 | Unconfirmed |
| T05 | unikl_mestech_diploma_medical_lab_tech | Diploma of Medical Laboratory Technology (MESTECH, D) | active → active | 5/C/E/E/yes | EL | ENGINE LIMITATION ONLY | L26, L27 | Unconfirmed |
| T07 | unikl_mestech_diploma_medical_health_sciences | Diploma in Medical and Health Sciences (MESTECH, D) | active → active | 5/C/E/E/yes | GC, CI, EL | GENUINE CONTRADICTION | L26, L27 | Unconfirmed |
| T101 | unikl_mestech_diploma_nursing (proposed) | Diploma in Nursing (MESTECH, D) | not created → blocked | draft only | BL | BLOCKED | L27 only | Unconfirmed |

**Primary-status counts (mutually exclusive, 36):** MATCH **0**; ENGINE LIMITATION ONLY **3** (A511, D06, T05);
NOT MENTIONED **20**; INCOMPLETE SOURCE **2** (D01, D04); CONFIRMED INCORRECT **4** (D50, D51, R03, R04); GENUINE
CONTRADICTION **2** (D05, T07); UNVERIFIED **4** (R06, S01, S06, U03); BLOCKED **1** (T101). (M101 moved from
UNVERIFIED to NOT MENTIONED after owner decision D14.)

**Change from the first M4-3D2 report:** the English-pass and credit-count findings are reclassified from "data
discrepancy" to *not mentioned* (absence is not disproof); D01/D04 from "source conflict" to *incomplete source* (the
PDF's additional credits are compatible with the page); S01/S06/U03/R06 from "source conflict" to *unverified*
(their stored text is not an official source and their pages were not checked); M101 is newly *unverified* because
of its code change (section 6); after owner decision D14 its identity is settled and its status is *not mentioned*.

### 4.2 Confirmed incorrect stored requirements (CI)

| Programme | Stored | Official (explicit) | Source | Effect |
|---|---|---|---|---|
| D50, D51 | BM pass, English pass | "Credit in Bahasa Melayu and English or other equivalent qualification" | P1 | False eligibility |
| D50, D51 | Five credits at C; one science at B | "at least grade B in subjects inclusive: Mathematics or Additional Mathematics, Physics, Chemistry, Biology, one (1) other subjects" | P1 (SF: medicine requires additional credits) | False eligibility |
| R03, R04 | 3 credits; BM pass | "Additional Entry Requirement for UniKL MIMET … Pass SPM or equivalent with at least pass in English and credit in five (5) subjects: Bahasa Melayu, Mathematics, Science / Pure Science / Technical and two (2) other subjects"; "\* Must not color blind" | SD (both); P14 (R03) | False eligibility; colour vision not represented |
| T07 | BM pass | Both T07 sources require a BM credit: P12 "five (5) credits in the following subjects; Bahasa Melayu …"; SD "minimum of FIVE (5) credits in the following subjects: 1.1 Bahasa Melayu / Bahasa Malaysia" | P12, SD | False eligibility |
| T07 | Mathematics only | Both accept Additional Mathematics: P12 "(Biology / Chemistry / General Science / Mathematics / Additional Mathematics)"; SD "1.3 Mathematics: i. Mathematics, OR ii. Additional Mathematics" | P12, SD | False ineligibility |

### 4.3 Confirmed engine limitations (EL)

| Programme(s) | Requirement the engine cannot evaluate | Source |
|---|---|---|
| D50, D51 | Grade B in each of Physics, Chemistry and Biology; five subjects at grade B | P1 |
| A511 | Two science credits ("two (2) science subject") | SF Pre-Korea |
| D06, T05, D01, D04, D05 | Science from a closed list (Biology, Chemistry, Physics, General Science/Applied Science; D05 SD: Science/Biology/Chemistry/Physics/Applied Science); the engine's keyword list accepts other "SAINS" and engineering subjects | P9–P13, P16, SD |
| R03, R04 | Colour vision; R03's alternative route with a Mathematics pass plus a bridging course | SD, P14 |
| D05 (SD), T07 (SD) | Medical fitness and health-status conditions | SD |
| T07 | Additional Mathematics substitution (no explicit substitution field; only a text phrase) | P12, SD |
| ETAC diplomas (B02, F06, F08, M04, M101, C04, C06, R06, S01, S06, U03) | "natural sciences or technical based subjects" approximated by keywords | SD |
| Foundation in Science and Arts | Four bachelor pathways | P3 |
| All | Overall SPM pass conditions, unknown or invented subjects, assessment/aptitude wording (E3, E4) | Code |

### 4.4 Requirements not mentioned in the sources checked (NM)

- **English pass (BI `E`)** — stored for 24 programmes (U50, U52, A52, H50, C50, B50, Foundation in Science and Arts,
  A01, A02, A04, A07, B02, F06, F08, M04, M101, C04, C06, R05, Q02, S01, S06, U03, R06). Their programme pages
  (where checked) and SD/SF do not mention an English requirement for SPM applicants. **This is not proof that none
  exists** (section 5). Not removed (D3).
- **Total credits = 3 for the ETAC diplomas** — SD's ETAC rule ("credit in mathematics and, natural sciences or
  technical based subjects") gives no total. B02, F06, F08, M04, M101, C04 and C06 store 3 although their own stored
  text gives no count (internally inconsistent stored data); P14 (MIMET) does state "credit in three (3) subjects",
  so a programme-level count may exist. Not changed (D8).
- **U50 Mathematics and science credits** — P6 states only "credits in FIVE (5) subjects"; SF allows "additional
  subject credit … subject to the needs of the field offered" for specialised foundations. Unresolved (D4).
- **Foundation in Science and Arts English pass** — P3 does not mention English.

### 4.5 Incomplete sources (IS)

- **D01, D04:** P9/P10 state the general rule ("pass in Bahasa Melayu and English and five (5) credits …"); SD adds
  "Additional Entry Requirement for UniKL RCMP for Diploma in Pharmacy and Diploma in Physiotherapy: SPM or equivalent
  with 5 credits in the following subjects: Bahasa Malaysia; English; Mathematics; 1 science subject (priority
  Chemistry); and Any other one subject." Satisfying SD also satisfies the pages, so the sources are compatible; the
  pages appear to omit the additional requirement. If SD applies, stored BM and English passes allow **false
  eligibility**. "Priority Chemistry" is a selection preference, not an eligibility rule.
- **B50:** SF does not list Foundation in Arts; P2 is the only programme-specific source (D5).
- **D05:** P16 omits SD's health-status conditions and BM credit (also see GC).

### 4.6 Genuine contradictions between official sources (GC)

- **D05 Diploma in Nursing (RCMP):** P16 requires a Mathematics credit (Mathematics is listed among the five
  credits); SD's Nursing Board criteria accept "Mathematics (Elementary or Additional or Modern)". A student with an
  Additional Mathematics credit and no Mathematics credit is eligible under SD and not under P16. SD also requires a
  BM credit and health status (incomplete in P16).
- **T07 Diploma in Medical and Health Sciences (MESTECH):** P12 requires "two (2) credits in Science and Mathematics
  subjects (Biology / Chemistry / General Science / Mathematics / Additional Mathematics)" (so Biology plus Chemistry
  without Mathematics satisfies it, and Physics and Applied Science are not listed); SD requires a science credit
  ("Biology or Chemistry, OR Physics with a pass in Biology, OR Science/General Science/Applied Science") **and** a
  Mathematics or Additional Mathematics credit. The two are incompatible for several result combinations. SD also adds
  medical fitness.

### 4.7 Unverified (UV)

- **M101:** identity settled by owner confirmation D14 (section 6); no longer unverified.
- **R06, S01, S06, U03:** stored text "credit in three (3) subjects including Mathematics and sciences or technical
  based subjects" is DOCX-derived (not official); SD's ETAC rule states no count; the programme pages were not checked.
  R06 is not named in SD's MIMET additional requirement.

### 4.8 Engine limitation only

- **A511:** stored fields and text match SF's Pre-Korea Computer Science/Engineering rule ("at least 5 credits
  including Mathematics and two (2) science subject with pass in Bahasa Melayu and English"); the engine checks one
  science. (The Pre-Korea Animation rule in SF does not apply to this Engineering programme.)
- **D06, T05:** stored fields and text match P11/P13 and SD's general MQA health rule; the engine cannot restrict the
  science list. The clause "any other three (3) subjects including Bahasa Melayu and/or English" is ambiguous (D10).

## 5. Investigation: general UniKL admission requirements and the English pass (D3)

| Question | Evidence | Finding |
|---|---|---|
| Is there a general UniKL rule requiring an English pass for all SPM applicants? | G1 (apply pages: no requirement text); G2 (admission-system requirement documents: HTTP 404); SD/SF (no general clause) | **Not found.** The documents that might contain general notes are unavailable |
| Do SD/SF require English for SPM applicants generally? | SD/SF column C ("English Language Competency as Entry Requirement (International Students)"); SF column C "No specified requirement" | English competency in SD/SF applies to **international students only**; SPM English requirements appear only where a programme states them |
| Do the sources describe themselves as minimums? | SD/SF headings ("Minimum Entry Requirement … Based on …"); a search-result summary of the (now unavailable, G2) general Foundation requirement document said UniKL reserves the right to select on higher criteria (not verified verbatim) | Yes (SD/SF); UniKL may apply stricter criteria |
| Does passing SPM itself require English? | Not covered by any UniKL source checked | Unknown; outside UniKL's documents (D2) |

**Conclusion:** there is **no evidence that the English pass applies** to the 24 programmes, and **no evidence that it
does not**: the general documents that could settle it are unavailable. The English-pass minimum therefore stays as
stored and is classified *not mentioned*; no removal (D3).

## 6. New finding: M101 identity (code change M06 → M101)

L26 (2026) lists "Diploma of Engineering Technology in Aeroplane Maintenance" at UniKL MIAT under code **M06**. L27
(2027, owner copy) lists "Diploma of Engineering Technology in Aircraft Maintenance" under code **M101**; SD still
names "Aeroplane Maintenance". The approved manifest maps M101 to the existing aeroplane record (title change only).
The different code suggests that M101 may be a new or replacement programme rather than a renamed M06. **Its identity,
and whether the existing record's requirements apply to it, are unverified.** The manifest is not changed by this
audit.

**Owner decision D14 (1 Dec 2026):** M06 and M101 are the **same academic programme** after a title and
application-code change; syllabus and entry requirements unchanged. The existing document ID, preparation resources,
knowledge context, assessment configuration and alternative-pathway references are kept; M101 and the new title are
used for 2027; no new document. D14 is **removed as a migration blocker**. This is a **project-owner confirmation, not
independently verified official evidence**. M101's stored criteria still require review under the structured rules
(English pass and credit count *not mentioned*).

## 7. Provisional owner decisions (recorded 1 Dec 2026)

| ID | Decision | Effect on this audit |
|---|---|---|
| D1 | Existing official sources may be used as a **provisional development baseline**, never represented as verified 2027 requirements | Intake applicability kept UNCONFIRMED and separate from source verification |
| D2 | No general SPM passing conditions without official evidence | Not modelled |
| D3 | No blanket removal of English-pass requirements until general admission requirements are investigated | Investigated (section 5); **blocked by missing evidence** (G2 unavailable) |
| D4 | Ambiguous Foundation credit requirements stay unresolved | U50, C50, H50 unchanged |
| D5 | B50's programme page (P2) may be used as provisional programme-specific evidence | Limitation: SF omits B50 |
| D6 | **Owner decision (1 Dec 2026):** both codes are Foundation in Medical Sciences with identical academic entry requirements, differing in degree progression (MBBS or Pharmacy); keep both codes and records; identical structured academic rules; both may appear in the Top 3; no merging or automatic de-duplication; foundation eligibility never implies admission to the degree | Evidence: L26 lists D50 "(MBBS)" and D51 "(Bachelor of Pharmacy)" as separate codes (RCMP, July); P1 gives one requirement; mapping D50 = `unikl_rcmp_foundation_medical_mbbs`, D51 = `unikl_rcmp_foundation_medical_pharmacy` agrees with L26 and the manifest. Owner confirmation, not independent official evidence for the progression detail |
| D7 | Verify A07 by official code, institute and title | **L26 (and L27): A07, UniKL MIIT, "Diploma in Networking Technology" — verified.** SD's MIIT MBOT entry "Diploma of Engineering Technology (Computer & Networking)" is the only MIIT networking diploma there; the mapping is probable but not stated by SD |
| D8 | Verify engineering diplomas programme by programme; no blanket credit-count correction | R06, S01, S06, U03 unverified; B02, F06, F08, M04, M101, C04, C06 not mentioned |
| D9 | Bridging requirements are conditional pathways, not unconditional eligibility | Design: conditional state |
| D10 | Ambiguous subject grouping unresolved pending authoritative evidence | "Including Bahasa Melayu and/or English" not modelled |
| D11 | No arbitrary choice between conflicting official sources | D05, T07 kept as GENUINE CONTRADICTION; D01, D04 as INCOMPLETE SOURCE |
| D12 | Unknown or invented subjects never count towards credits; the original input is preserved | Design: subject catalogue and invalid-input reporting |
| D13 | Verify Matematik Moden and other aliases against authoritative subject information | **Official SPM subject list (codes and Malay names) from SPM 2021 found** (Lembaga Peperiksaan, *Perubahan Syarat Mata Pelajaran Peperiksaan SPM Mulai Tahun 2021*, Lampiran 1, 29 May 2022). Still unverified: official English names, short forms, Matematik Moden, pre-2021 lists. See [ELIGIBILITY_ENGINE_DESIGN.md](ELIGIBILITY_ENGINE_DESIGN.md) section 7 |
| T101 | NOT FOR IMPORT; no invented information, draft change or creation | Unchanged |
| D14 | **Owner decision (1 Dec 2026):** M06 and M101 are the same programme (title and code change; syllabus and requirements unchanged); keep the existing document and references; not a migration blocker | Owner confirmation, not independently verified (section 6) |

**Blocked by missing evidence:** D1 (2027 requirements), D2 (SPM certificate rules), D3 (general admission notes,
G2), D4 (MIDI/MICET/BIS field requirements), D8 (pages for S01, S06, U03, R06 and the other ETAC diplomas), D10, D11
(which source governs D01/D04/D05/T07), D13 (official English subject names and aliases, Matematik Moden, pre-2021
subject lists; the official SPM subject list from 2021 was found, see ELIGIBILITY_ENGINE_DESIGN.md section 7), T101
(official MESTECH requirements). D6 and D14 are resolved by owner confirmation.

### 7A. Final owner decisions (2 Dec 2026)

The provisional decisions above are **superseded** by the final owner decisions recorded in
[ELIGIBILITY_ENGINE_DESIGN.md section 0](ELIGIBILITY_ENGINE_DESIGN.md#0-final-project-owner-decisions-2-dec-2026--supersede-all-provisional-decisions-below)
(D1–D14, U52, T101). Effects on this audit: the classifications in section 4 describe the stored data against the
sources and are unchanged; the corrections they imply will be made through reviewed structured rules (M4-3D4A), not
by editing the legacy fields. In particular: D2 adds a BM and Sejarah pass to every direct-SPM programme (owner
policy); D3 resolves the English-pass question per programme from the applicable source; D10 and D11 settle the
D01/D04/D05/T07 interpretation; **U52's 2027 title is an owner-confirmed typo** (it remains *Foundation in Creative
Art and Design*; the 2027 list prints "Foundation in Science and Technology" for both U50 and U52); T101's academic
criteria are now specified by the owner (status remains BLOCKED for import until its programme data is complete).
The 2027 list (local file `List-Programme-Offered-2027-26Nov26-.pdf`) was inspected: 35 codes, institutes and titles
match the manifest; T101 and D05 registration dates are 2 Jan 2027 and 3 Jul 2027 (intake columns "Jan/Feb" and
"July"). T101's academic requirements come from the **owner-supplied MESTECH January 2027 poster** (five credits; BM
credit; Mathematics credit; one accepted Science credit from General Science, Biology, Chemistry, Physics, Applied
Science or Additional Science; two other distinct credits; English pass; subject to the Nursing Board Malaysia and
relevant authorities); the poster states "SPM / SVM / equivalent qualifications" (SVM and equivalents are other
routes, not evaluated). The poster was inspected on 2 Dec 2026 from a copy attached by the owner (source register,
PT); the public post's caption was also read. Owner-approved additions, kept separate: Additional
Mathematics substitution, RCMP-equivalent medical screening, and the general Sejarah pass (D2).

**Subject decisions for the science lists above (owner, 2 Dec 2026; design section 0 and 7.4).** "Science" is an
approved alias of Sains (1511). "General Science" (D06, T05, D01, D04, D05, T07, T101) remains a **pending** alias of
Sains: it is accepted only with code 1511, otherwise offered as a suggestion. **Applied Science** (D06, T05, D01, D04,
D05, T07, T101) is the historical SPM subject code 4581 (final examination year unverified): it stays in the published
requirement text, is not an active 2021-onwards subject, is never mapped to Sains or Sains Tambahan, and an entered
Applied Science result requires review rather than producing eligibility or ineligibility. Only direct-SPM eligibility
from SPM 2021 onwards is evaluated; other qualifications are programme information, never a finding of ineligibility.

## 8. Per-programme notes (unchanged evidence; see sections 4.2–4.8)

- **Foundations U52, A52, H50, C50** — official: P4 "Pass Sijil Pelajaran Malaysia (SPM) with minimum 5 credits"; P7
  "Pass in SPM with at least credits in five (5) subjects"; P8 "Pass SPM / SPMV with at least credits in FIVE (5)
  subjects"; P5 "at least 5 credits (minimum grade C and higher)". Stored credits match; English pass NM.
- **B50** — P2 "A Pass in SPM with at least Grade C in five (5) subjects"; stored credits match; English pass NM.
- **U50** — P6 "Pass SPM / SPMV with at least credits in FIVE (5) subjects"; stored Maths C, science and English pass
  NM; the stored text repeats SF's Pre-Korea rule verbatim.
- **Foundation in Science and Arts** — P3's four pathways; stored fields equal the Arts/IT/Business minimum; not in L26
  or L27 (consistent with the proposed archive).
- **A01, A02, A04, A07** — SD MBOT "Pass SPM or equivalent with a minimum of three (3) credits in any subject"; P15 the
  same for A01; stored credits match; English pass NM.
- **R05, Q02** — SD Business Studies "Possesses Sijil Pelajaran Malaysia (SPM) with at least credit in THREE subjects";
  stored credits match; English pass NM.
- **T101** — L27 identity and intakes; PT requirements (owner-supplied poster, inspected 2 Dec 2026); no other official requirement source; not in SD.

## 9. Conclusion

The audit remains **not passed**. Four programmes (D50, D51, R03, R04) have confirmed incorrect stored requirements
that allow false eligibility; T07 has confirmed errors and contradictory sources; D05 has contradictory sources;
D01/D04 may allow false eligibility if SD's additional requirement applies; M101's identity is settled by owner
confirmation (D14) but its stored criteria still need review. The
widespread English-pass and credit-count items are **not** proven wrong and are kept. No requirement is confirmed for
the 2027 intake. Corrections wait for the evidence listed in section 7 and the architecture in
[ELIGIBILITY_ENGINE_DESIGN.md](ELIGIBILITY_ENGINE_DESIGN.md).
