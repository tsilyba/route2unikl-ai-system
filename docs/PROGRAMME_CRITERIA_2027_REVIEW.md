# Programme Criteria 2027 Review and Decision Matrix (M4-3D4A.1)

| | |
|---|---|
| Milestone | M4-3D4A.1 — final programme-criteria source review (documentation only), 2 Dec 2026; **owner decisions applied and reviewed rules prepared in M4-3D4A.2 (section 9); final validation in M4-3D4A.3 (section 10)** |
| Code baseline | `5622a29` (M4-3D3D). No application code, programme data, manifest, T101 draft, Firestore or configuration changed |
| Purpose | One programme-by-programme matrix from which M4-3D4A.2 prepares the real structured `eligibility` objects (schema version 1, [ELIGIBILITY_ENGINE_DESIGN.md](ELIGIBILITY_ENGINE_DESIGN.md) section 3) |
| Precedence | 2027 list → availability, codes, titles, intakes (with the U52 typo correction). Diploma/Foundation PDFs → academic baseline (owner-accepted **provisional** baseline, D1; never presented as verified 2027 requirements), programme pages → supplementary, MESTECH poster → T101. Final owner decisions (design section 0) supersede older documents |

General rules applied to **every** direct-SPM programme and therefore not repeated per row: the shared policy
`DIRECT_SPM_GENERAL` v1 (pass in Bahasa Melayu **and** Sejarah, D2); direct-SPM scope from SPM 2021; other
qualifications (SPMV/SVM, SKM, STPM, STAM, O-/A-Level, matriculation, certificates, APEL, international) are recorded
only as `other_routes`; no English requirement is added where the applicable source is silent (D3, D8).

## 1. Source inventory

| ID | Source (exact file or URL) | Title / date | Sections used | Inspection | 2027 applicability |
|---|---|---|---|---|---|
| L27 | `Desktop/SEM 6 (FYP2)/FYP2/List-Programme-Offered-2027-26Nov26-.pdf` (169,397 bytes, SHA-256 `8fe0d8d0…6354`) | *List of Programmes Offered for Year 2027*, Universiti Kuala Lumpur, as at 26 Nov 2026 | p. 1 (Pre-University, Pre-Foreign, Diploma tables; intake columns "Intake Jan/Feb", "Intake July", "Intake Oct", each with a registration date); p. 3 legend ("programme closed", "Required Interview", "Not Offered") | Directly inspected (text layer, table mode) | Applies to 2027 by title. Owner copy |
| SD | `…/FYP2/Entry-Requirements-for-Diploma-Programmes.pdf` (918,295 bytes, SHA-256 `be2d33da…219d`); public: `https://www.unikl.edu.my/wp-content/uploads/2025/12/Entry-Requirements-for-Diploma-Programmes.pdf` | *ENTRY REQUIREMENT - DIPLOMA*, UniKL (uploaded Dec 2025; no intake year) | pp. 1–4 BEM ETAC 2020 + MIMET additional; pp. 7–9 MQA Medical and Health Science; pp. 10–12 MBOT; pp. 13–15 Medical Assistant; pp. 15–17 Business Studies; pp. 20–23 Nursing Board (RCMP Nursing) | Directly inspected | **Not confirmed** for 2027 (D1 provisional baseline) |
| SF | `…/FYP2/Entry-Requirements-for-Foundation-Programmes.pdf` (590,842 bytes, SHA-256 `13fa58b3…bf9f`); public URL as SD with `Foundation` | *ENTRY REQUIREMENT - FOUNDATION*, UniKL (Dec 2025; no intake year) | p. 1 programme list; p. 2 general rule, specialised-foundation clause, Pre-Spain; p. 3 Pre-Korea | Directly inspected | Not confirmed (D1) |
| PT | `…/FYP2/DIPLOMA IN NURSING MESTECH ENTRY_REQ.jpg` (1080 × 1920, 221,523 bytes, SHA-256 `85dea053…f34f`) | UniKL MESTECH *Diploma in Nursing* poster, "(N/0913/4/0085) (09/31) (MQA/PA19087)", "JANUARY 2027 INTAKE IS NOW OPEN AT UNIKL MESTECH, KAJANG, SELANGOR!", identifier "DU011(W)" | Entire poster | Directly inspected. **The owner's local original is byte-identical to the copy inspected on 2 Dec** (the "may have been re-encoded" caveat is withdrawn) | Advertises the January 2027 intake |
| P1–P15 | `https://www.unikl.edu.my/programme/<slug>/` pages for D50/D51 (P1), B50 (P2), Foundation in Science and Arts (P3), U52 (P4), C50 (P5), U50 (P6), A52 (P7), H50 (P8), D01 (P9), D04 (P10), D06 (P11), T07 (P12), T05 (P13), R03 (P14), A01 (P15) | Official pages, © 2026, undated | Entry requirements, intake, duration, accreditation code | Read 1 Dec 2026 (M4-3D2); verbatim record kept with the audit | Not confirmed |
| P16 | `https://www.unikl.edu.my/programme/diploma-in-nursing/` (RCMP, D05) | Official page | Requirement summary only (audit 4.6: requires a Mathematics credit) | Read 1 Dec 2026; **HTTP 404 on 2 Dec 2026** | Not confirmed |
| P19–P32 | Pages read **2 Dec 2026** (HTTP 200): P19 B02 `…/diploma-of-electrical-and-electronics-engineering-technology/`; P20 F06 `…/diploma-of-engineering-technology-in-welding/`; P21 F08 `…-in-automotive-maintenance/`; P22 M04 `…-in-avionics-maintenance/`; P23 M101 `…/diploma-of-engineering-technology-in-aeroplane-maintenance/` (the "aircraft" slug returns 404); P24 R04 `…/diploma-of-engineering-technology-in-electrical-and-electronics-marine/`; P25 R06 `…/diploma-of-engineering-technology-naval-architecture-and-shipbuilding/`; P26 S06 `…/diploma-of-electronic-engineering-technology-industrial-automation-and-control/`; P27 U03 `…/diploma-of-engineering-technology-railway-system/`; P28 C06 `…/diploma-in-chemical-engineering-technology/`; P29 R05 `…/diploma-in-maritime-management/`; P30 Q02 `…/diploma-in-industrial-logistics/`; P31 A02 `…/diploma-in-multimedia/`; P32 A04 `…/diploma-in-animation/` | Official pages | Entry requirements (verbatim, below), intake, duration, accreditation code | Directly read 2 Dec 2026 (14 pages) | Not confirmed |
| P17–P18 | Search-result summaries for B02 and A07 (audit IDs) | — | — | Not used (superseded by P19 and by SD for A07) | — |
| OWN | [ELIGIBILITY_ENGINE_DESIGN.md](ELIGIBILITY_ENGINE_DESIGN.md) section 0 (D1–D14, U52, T101), alias decisions (section 7.4) | Owner decisions, 2 Dec 2026 | — | — | Owner policy |

**Added in M4-3D4A.2 (read 2 Dec 2026):** P33 A511 `https://www.unikl.edu.my/programme/foundation-in-science-and-technology-for-korean-university/`
(Computer Science / Engineering field: "Pass in SPM/SPMV with at least five (5) credits including Mathematics and two (2)
science subjects, with a pass in Bahasa Melayu and English"; no science list); `https://mestech.unikl.edu.my/` and
`https://mestech.unikl.edu.my/home/apply/` (official, HTTP 200; **neither lists a Diploma in Nursing**). The 2027 list was
**rendered locally** (PDFium) and visually inspected (INT-2, section 6).

**Unavailable (not inspected; no claim made):** S01 page (connection refused), C04 page (connection refused), the
A511 page under its longer "-engineering" slug (the page above was read instead), D05 page (now 404), A07 page (404 for both slugs tried), M101 page under its 2027 "Aircraft"
title (404; the old "Aeroplane" page was read), an official MESTECH T101 programme page (none found), any UniKL source
stating 2027 intake applicability of the entry requirements (none exists, D1), the Lembaga Peperiksaan document cited
for "Science" = 1511 (LP-REG20: TLS certificate expired), a source defining "General Science", and the final
examination year of Applied Science (4581).

## 2. Catalogue reconciliation

**Confirmed counts** (manifest `expected_counts` and L27): **35 active** = **9 Foundation + 26 Diploma**; operations:
**34 updates** (33 `keep` + 1 `rename_title`, M101), **1 create** (T101, `create_pending_verification`), **1 archive**
(Foundation in Science and Arts), **0 deletions** → final **35 active + 1 archived = 36 documents**. Existing
documents carry no `programme_code` yet; "existing code" below is the 2026 list's code (L26, audit). Document IDs are
never changed; relationships, resources and pathways are preserved. Intake tokens: proposal INT-1 (section 6).

| Code 2027 (L26) | Document ID | Existing title → 2027 title | Inst. | Level | 2027 intakes (proposed tokens) | Registration dates (L27) | Operation |
|---|---|---|---|---|---|---|---|
| U50 (U50) | unikl_midi_foundation_science_tech | Foundation in Science and Technology (unchanged) | MIDI | F | `2027-JAN-FEB`, `2027-JUL` | 23-Jan-27; 17-Jul-27 | update |
| U52 (U52) | unikl_midi_foundation_creative_art_design | Foundation in Creative Art and Design (unchanged; L27 prints "Foundation in Science and Technology" — owner-confirmed typo) | MIDI | F | `2027-JAN-FEB`, `2027-JUL` | 23-Jan-27; 17-Jul-27 | update |
| A52 (A52) | unikl_miit_foundation_computer | Foundation in Computer Technology | MIIT | F | `2027-JUL` | 17-Jul-27 | update |
| H50 (H50) | unikl_bis_foundation_business | Foundation in Business | BIS | F | `2027-JUL` | 17-Jul-27 | update |
| D50 (D50) | unikl_rcmp_foundation_medical_mbbs | Foundation in Medical Sciences - (MBBS) | RCMP | F | `2027-JUL` (Oct cell blacked out — not offered) | 17-Jul-27 | update |
| D51 (D51) | unikl_rcmp_foundation_medical_pharmacy | Foundation in Medical Sciences - (Bachelor of Pharmacy) | RCMP | F | `2027-JUL` | 17-Jul-27 | update |
| C50 (C50) | unikl_micet_foundation_science | Foundation in Science | MICET | F | `2027-JUL` | 17-Jul-27 | update |
| B50 (B50) | unikl_bmi_foundation_arts | Foundation in Arts | BMI | F | `2027-JAN-FEB`, `2027-JUL` | 23-Jan-27; 17-Jul-27 | update |
| A511 (A511) | unikl_miit_foundation_korean_engineering | Foundation in Science and Technology for Korean University - Engineering | MIIT | F | `2027-JUL` | 17-Jul-27 | update |
| A01 (A01) | unikl_miit_diploma_it | Diploma in Information Technology | MIIT | D | `2027-JUL` | 17-Jul-27 | update |
| A02 (A02) | unikl_miit_diploma_multimedia | Diploma in Multimedia | MIIT | D | `2027-JUL` | 17-Jul-27 | update |
| A04 (A04) | unikl_miit_diploma_animation | Diploma in Animation | MIIT | D | `2027-JUL` | 17-Jul-27 | update |
| A07 (A07) | unikl_miit_diploma_networking | Diploma in Networking Technology | MIIT | D | `2027-JUL` | 17-Jul-27 | update |
| B02 (B02) | unikl_bmi_diploma_electrical_electronics | Diploma of Electrical and Electronics Engineering Technology | BMI | D | `2027-JAN-FEB`, `2027-JUL` | 27-Feb-27; 17-Jul-27 | update |
| F06 (F06) | unikl_mfi_diploma_welding | Diploma of Engineering Technology in Welding | MFI | D | `2027-JAN-FEB`, `2027-JUL` | 27-Feb-27; 17-Jul-27 | update |
| F08 (F08) | unikl_mfi_diploma_automotive_maintenance | Diploma of Engineering Technology in Automotive Maintenance | MFI | D | `2027-JAN-FEB`, `2027-JUL` | 27-Feb-27; 17-Jul-27 | update |
| M04 (M04) | unikl_miat_diploma_avionics_maintenance | Diploma of Engineering Technology in Avionics Maintenance | MIAT | D | `2027-JAN-FEB`, `2027-JUL` | 23-Jan-27; 17-Jul-27 | update |
| M101 (M06) | unikl_miat_diploma_aeroplane_maintenance | … in Aeroplane Maintenance → **… in Aircraft Maintenance** (D14; ID unchanged) | MIAT | D | `2027-JAN-FEB`, `2027-JUL` | 23-Jan-27; 17-Jul-27 | update (rename) |
| R03 (R03) | unikl_mimet_diploma_marine_engineering | Diploma of Engineering Technology in Marine Engineering | MIMET | D | `2027-JAN-FEB`, `2027-JUL` | 23-Jan-27; 17-Jul-27 | update |
| R04 (R04) | unikl_mimet_diploma_marine_electrical | … in Electrical & Electronics (Marine) | MIMET | D | `2027-JUL` | 17-Jul-27 | update |
| R06 (R06) | unikl_mimet_diploma_naval_architecture | … (Naval Architecture and Shipbuilding) | MIMET | D | `2027-JAN-FEB`, `2027-JUL` | 27-Feb-27; 17-Jul-27 | update |
| S01 (S01) | unikl_msi_diploma_mechanical_design | … in Mechanical Design & Development | MSI | D | `2027-JUL` | 17-Jul-27 | update |
| S06 (S06) | unikl_msi_diploma_industrial_automation | Diploma of Electronic Engineering Technology (Industrial Automation and Control) | MSI | D | `2027-JUL` | 17-Jul-27 | update |
| U03 (U03) | unikl_midi_diploma_railway_system | … (Railway System) | MIDI | D | `2027-JUL`, `2027-OCT` | 17-Jul-27; **25-Sep-27** (Oct column) | update |
| C04 (C04) | unikl_micet_diploma_chemical_food | Diploma in Chemical Engineering Technology (Food) | MICET | D | `2027-JUL` | 17-Jul-27 | update |
| C06 (C06) | unikl_micet_diploma_chemical_engineering | Diploma in Chemical Engineering Technology | MICET | D | `2027-JUL` | 17-Jul-27 | update |
| R05 (R05) | unikl_mimet_diploma_maritime_management | Diploma in Maritime Management | MIMET | D | `2027-JAN-FEB`, `2027-JUL` (Oct cell blacked out — not offered) | 27-Feb-27; 17-Jul-27 | update |
| Q02 (Q02) | unikl_mitec_diploma_industrial_logistics | Diploma in Industrial Logistics | MITEC | D | `2027-JAN-FEB`, `2027-JUL` | 27-Feb-27; 17-Jul-27 | update |
| D01 (D01) | unikl_rcmp_diploma_pharmacy | Diploma in Pharmacy | RCMP | D | `2027-JUL` | 17-Jul-27 | update |
| D04 (D04) | unikl_rcmp_diploma_physiotherapy | Diploma in Physiotherapy | RCMP | D | `2027-JUL` | 17-Jul-27 | update |
| D05 (D05) | unikl_rcmp_diploma_nursing | Diploma in Nursing (RCMP) | RCMP | D | `2027-JAN-FEB`, `2027-JUL` (Oct cell blacked out — not offered) | **2-Jan-27**; **3-Jul-27** | update |
| D06 (D06) | unikl_rcmp_diploma_medical_imaging | Diploma in Medical Imaging | RCMP | D | `2027-JUL` | 17-Jul-27 | update |
| T05 (T05) | unikl_mestech_diploma_medical_lab_tech | Diploma of Medical Laboratory Technology | MESTECH | D | `2027-JUL` (Oct cell blacked out — not offered) | 17-Jul-27 | update |
| T07 (T07) | unikl_mestech_diploma_medical_health_sciences | Diploma in Medical and Health Sciences | MESTECH | D | `2027-JUL` | 17-Jul-27 | update |
| T101 (—) | unikl_mestech_diploma_nursing | — → **Diploma in Nursing** (MESTECH; separate from D05) | MESTECH | D | `2027-JAN-FEB`, `2027-JUL` | **2-Jan-27**; **3-Jul-27** | **create** (blocked, section 5) |
| — (not in L26/L27) | unikl_msi_foundation_science_arts | Foundation in Science and Arts | MSI | F | — | — | **archive** (never delete) |

Registration dates are recorded separately and are **never** used to derive intake tokens (e.g. Q02's page says
"March & July" and U03 registers on 25-Sep-27 for the **October** intake). Programme pages' intake lines that differ
from L27 (e.g. C50 page "January /July", L27 July only) are superseded by L27.

## 3. Programme-by-programme academic requirement matrix

Legend — **Status:** proposed `verification.status` (`provisional` = published baseline under D1; `incomplete` =
something unresolved). **Applicability:** proposed `{status: unconfirmed, intakes: <the programme's L27 tokens>}` as a
documented provisional baseline (decision APP-1). **Readiness:** R = ready now; R-GS = ready, science group refined by
GS-1; D = needs the listed decision; I = incomplete by design (D4); B = programme record blocked. Groups marked "excl."
are exclusive (distinct-subject) slots. "Sejarah/BM pass" = the shared policy (all rows).

### 3.1 Foundations

| Code | Credits / at grade | Compulsory & groups (min grade) | English | Prog. BM | Non-academic / bridging | Source (wording) | Status | Unresolved | Ready |
|---|---|---|---|---|---|---|---|---|---|
| U50 | 5 credits | none published beyond the total | not stated | — | — | P6 "Pass SPM / SPMV with at least credits in FIVE (5) subjects"; SF p. 2 specialised clause | incomplete | Field-specific additional credits "subject to the needs of the field offered" (SF p. 2) undefined (D4, FDN-1) | I |
| U52 | 5 credits | none | not stated | — | — | P4 "Pass Sijil Pelajaran Malaysia (SPM) with minimum 5 credits"; SF p. 2 | provisional | — | R |
| A52 | 5 credits | none | not stated | — | — | P7 "Pass in SPM with at least credits in five (5) subjects"; SF p. 2 | provisional | — | R |
| H50 | 5 credits | none published beyond the total | not stated | — | — | P8 "Pass SPM / SPMV with at least credits in FIVE (5) subjects"; SF p. 2 ("student accounting requires additional subject credit") | incomplete | Accounting-field additional credits undefined (D4, FDN-1) | I |
| D50 | 5 at **B** | excl.: Mathematics **or** Additional Mathematics (B; substitution by source); Fizik (B); Kimia (B); Biologi (B); one other (B, `*`); non-excl.: BM **credit**, English **credit** | **credit** | **credit** | — | P1 "at least grade B in subjects inclusive: Mathematics or Additional Mathematics, Physics, Chemistry, Biology, one (1) other subjects" / "Credit in Bahasa Melayu and English or other equivalent qualification"; SF p. 2 (medicine) | provisional | — ("other equivalent qualification" → `other_routes`) | R |
| D51 | identical to D50 (D6; separate record and progression pathway) | | | | | P1 | provisional | — | R |
| C50 | 5 credits | none published beyond the total | not stated | — | — | P5 "at least 5 credits (minimum grade C and higher)"; SF p. 2 | incomplete | Science-field additional credits undefined (D4, FDN-1) | I |
| B50 | 5 at C | none | not stated | — | — | P2 "A Pass in SPM with at least Grade C in five (5) subjects" (D5; SF omits B50) | provisional | — | R |
| A511 | 5 credits | excl.: Matematik (C); **two** science credits (C, count 2; list A511-1); non-excl.: English pass | **pass** | pass (= policy) | — | SF p. 3 "Pass in SPM/SPMV with at least 5 credits including Mathematics and two (2) science subject with pass in Bahasa Melayu and English" | provisional after A511-1 | Accepted "science subject" list (A511-1); page unavailable | D |

### 3.2 Diplomas — MBOT, Business Studies

| Code | Credits | Compulsory & groups | English | Source | Status | Ready |
|---|---|---|---|---|---|---|
| A01, A02, A04 | 3 credits, any subject | none | not stated | SD p. 11 MBOT "Pass SPM or equivalent with a minimum of three (3) credits in any subject"; P15 (A01), P31 (A02), P32 (A04) "Pass SPM or its equivalent with a minimum of three (3) credits in any subject" | provisional | R |
| A07 | 3 credits, any subject | none | not stated | SD p. 11 MBOT (A07 = SD's "Diploma of Engineering Technology (Computer & Networking)", D7); page unavailable | provisional | R |
| R05, Q02 | 3 credits, any subject | none | not stated | SD p. 15 "Possesses Sijil Pelajaran Malaysia (SPM) with at least credit in THREE subjects"; P29 (R05), P30 (Q02) same wording | provisional | R |

### 3.3 Diplomas — engineering technology (BEM ETAC 2020)

SD p. 3: "SPM or equivalent with at least credit in mathematics and, natural sciences or technical based subjects."
No total credit count is stated by SD; no programme page adds English.

| Code | Programme-page wording (2 Dec 2026) | Proposed structure | Status | Unresolved | Ready |
|---|---|---|---|---|---|
| B02, F06, F08, M04, M101 | "Pass in SPM or its equivalent with at least credits (minimum Grade C and higher) in Mathematics and Natural Sciences" (M101 read on the old "Aeroplane" page) | excl.: Matematik (C); one natural-science **or** technical credit (C) per SD (ETAC-3) — or natural science only per the pages | provisional after ETAC-1/2/3 | Subject lists; SD vs page breadth (ETAC-3) | D |
| R06, U03, C06 | "… at least credits (minimum Grade C and higher) in Mathematics and Natural Sciences or Technical Based Subjects" | excl.: Matematik (C); one natural-science or technical credit (C) | provisional after ETAC-1/2 | Subject lists | D |
| S06 | "Pass in SPM or its equivalent with at least credit in three (3) subjects (minimum Grade C) including Mathematics" | `min_credits` 3; excl.: Matematik (C); one natural-science or technical credit (C) (SD) (ETAC-4) | provisional after ETAC-1/2/4 | Subject lists; page omits the science credit (ETAC-4) | D |
| S01, C04 | page unavailable | excl.: Matematik (C); one natural-science or technical credit (C) (SD only) | provisional after ETAC-1/2 | Subject lists; page not verified (ETAC-5) | D |

### 3.4 Diplomas — MIMET marine (R03, R04)

| Code | Wording | Proposed structure | Non-academic | Status | Unresolved | Ready |
|---|---|---|---|---|---|---|
| R03, R04 | SD p. 4 "Additional Entry Requirement for UniKL MIMET based on Minimum Entry Requirement for Diploma Under Marine Department of Malaysia … Pass SPM or equivalent with at least pass in English and credit in five (5) subjects: Bahasa Melayu, Mathematics, Science / Pure Science / Technical and two (2) other subjects"; P14 (R03) and P24 (R04) item 1 "… at least credit in three (3) subjects including Mathematics and sciences or technical based subjects", item 2 (bridging, section 4.2), and the same MIMET additional requirement | Pathway A (MIMET): `min_credits` 5; excl.: BM (C), Matematik (C), Science/Pure Science/Technical (C; list MIMET-1), two other (`*`, count 2, C); English pass. Pathway B (bridging): see MIMET-2 | `colour_vision`: "Must not color blind" (SD p. 4; P14; P24) | provisional after MIMET-1/2 | Subject list; whether the Mathematics-pass bridging route survives the MIMET additional requirement | D |

### 3.5 Diplomas — health (MQA Medical and Health Science; Medical Assistant; Nursing Board)

| Code | Credits | Compulsory & groups (min grade) | English | Prog. BM | Non-academic | Source (wording) | Status | Unresolved | Ready |
|---|---|---|---|---|---|---|---|---|---|
| D06, T05 | 5 | excl.: Matematik (C); one science (C) {Biologi, Fizik, Kimia} + refs General Science (GS-1), Applied Science (historical); `{BM, English}` credit (count 1, D10); two other (`*`, count 2); non-excl.: English pass | pass | pass + "and/or" credit (D10) | none in SD | SD p. 8 "SPM or equivalent with PASS in Bahasa Malaysia and English and 5 credits in the following subjects: Mathematics; ONE science subject (Biology/Physics/Chemistry/General science/Applied Science); and Any other THREE subjects (including Bahasa Malaysia and/or English)"; P11, P13 same | provisional | GS-1 | R-GS |
| D01, D04 | 5 | excl.: BM (C), English (C), Matematik (C), one science (C) {Biologi, Fizik, Kimia} + refs, one other (`*`); "priority Chemistry" = note, not a rule | **credit** | **credit** | none in SD | SD p. 8 general rule **and** SD p. 9 "Additional Entry Requirement for UniKL RCMP for Diploma in Pharmacy and Diploma in Physiotherapy: SPM or equivalent with 5 credits in the following subjects: Bahasa Malaysia; English; Mathematics; 1 science subject (priority Chemistry); and Any other one subject" (D11 keeps the RCMP additions) | provisional | GS-1 | R-GS |
| T07 | 5 | excl.: BM (C); any-of science: {Biologi, Kimia} (C) │ Fizik (C) + Biologi **pass** (non-excl.) │ Sains (C) + refs General Science, Applied Science; Matematik **or** Additional Mathematics (C; source substitution); two other (`*`, count 2); non-excl.: English pass | pass | **credit** | `medical` (SD p. 14–15: certified medically fit; listed conditions) | SD p. 13–14 Medical Assistant 1.1–1.5 (D11: SD over P12) | provisional | — (P12's different wording superseded by D11) | R |
| D05 | 5 | excl.: BM (C); Matematik **or** Additional Mathematics (C; "Elementary or Additional or Modern", source; Modern = Matematik alias, D13); one science (C) {Sains, Biologi, Kimia, Fizik} + ref Applied Science; two other (`*`, count 2); non-excl.: English pass | pass | **credit** | `medical` (SD p. 22: medically fit within one month; disqualifying conditions) | SD p. 21 "Mandatory credit in: Bahasa Melayu; Mathematics (Elementary or Additional or Modern); Either one (1) of the credits below: Science/Biology/Chemistry/Physics/Applied Science AND Credit in two (2) other subjects AND Pass English" (D11: SD over P16) | provisional | — | R |
| T101 | 5 | excl.: BM (C); Matematik **or** Additional Mathematics (C; **owner** substitution); one science (C) {Biologi, Kimia, Fizik, Sains Tambahan} + refs General Science (GS-1), Applied Science; two other (`*`, count 2); non-excl.: English pass | pass | **credit** | `medical` (owner: RCMP-equivalent screening); `regulatory` (PT: "Subject to the latest requirements set by the Nursing Board Malaysia and relevant authorities") | PT: "SPM / SVM / equivalent qualifications* with a minimum of five (5) credits, including: 1. Bahasa Melayu 2. Mathematics 3. Science (General Science, Biology, Chemistry, Physics, Applied Science, or Additional Science) 4. Any two (2) other subjects 5. A minimum pass in English"; SVM/equivalent → `other_routes` | provisional | GS-1; programme record (section 5) | R-GS / B |

**Changes from the legacy fields** (expected, owner-decided): the English pass stored for 24 programmes is not carried
where the source is silent (D3); the universal 3-credit ETAC total is not carried (D8); D50/D51, R03/R04 and T07 gain the
stricter published rules (audit 4.2); D05 and T07 accept Additional Mathematics; health science lists become closed.

## 4. Subject-group proposals and special questions

### 4.1 Canonical subject groups (catalogue IDs; no substring inference)

| Group | Subjects (ID — code — Malay name) | Used by | Basis | Owner approval |
|---|---|---|---|---|
| Natural sciences (ETAC) | FIZIK 4531 Fizik; KIMIA 4541 Kimia; BIOLOGI 4551 Biologi; SAINS 1511 Sains; SAINS_TAMBAHAN 4561 Sains Tambahan | B02, F06, F08, M04, M101, R06, S01, S06, U03, C04, C06 | Interpretation of "natural sciences" (SD p. 3; pages) | **Yes (ETAC-1)** |
| Technical based (ETAC) | LUKISAN_KEJURUTERAAN 3759; PENGAJIAN_KEJURUTERAAN_MEKANIKAL 3760; PENGAJIAN_KEJURUTERAAN_AWAM 3761; PENGAJIAN_KEJURUTERAAN_ELEKTRIK_DAN_ELEKTRONIK 3762; REKA_CIPTA 3763; GRAFIK_KOMUNIKASI_TEKNIKAL 3771 | same (subject to ETAC-3) | Interpretation of "technical based subjects" (SD p. 3) | **Yes (ETAC-2)** |
| Not proposed as natural/technical | SAINS_KOMPUTER 3770; SAINS_SUKAN 4572; SAINS_RUMAH_TANGGA 3769; PERTANIAN 3729; ASAS_KELESTARIAN 3768; MPV vocational subjects 7101–7110 (e.g. PENDAWAIAN_DOMESTIK 7104, MENSERVIS_AUTOMOBIL 7106) | — | Not named by any source; vocational subjects belong to the MQA "science / technical / vocational" wording of programmes not offered in 2027 | Yes (ETAC-2 alternative) |
| Science / Pure Science / Technical (MIMET) | Science: SAINS 1511; Pure Science: FIZIK, KIMIA, BIOLOGI; Technical: the ETAC technical list | R03, R04 | Interpretation of SD p. 4 | **Yes (MIMET-1)** |
| Two science subjects (A511) | FIZIK, KIMIA, BIOLOGI (proposed); SAINS, SAINS_TAMBAHAN (alternative) | A511 | Interpretation of SF p. 3 "two (2) science subject" | **Yes (A511-1)** |
| Health "ONE science subject" | BIOLOGI, FIZIK, KIMIA + unmapped "General Science" (candidate SAINS) + historical Applied Science | D01, D04, D06, T05 | Published list (SD p. 8) | GS-1 only |
| T07 science alternatives | {BIOLOGI, KIMIA}; FIZIK + BIOLOGI pass; SAINS + refs | T07 | Published (SD p. 13) | No |
| D05 science | SAINS, BIOLOGI, KIMIA, FIZIK + historical Applied Science | D05 | Published (SD p. 21; "Science" = SAINS, approved alias) | No |
| T101 science | BIOLOGI, KIMIA, FIZIK, SAINS_TAMBAHAN + unmapped General Science + historical Applied Science | T101 | Published (PT; "Additional Science" = SAINS_TAMBAHAN, approved alias) | GS-1 only |
| Mathematics substitution | MATEMATIK 1449 ↔ MATEMATIK_TAMBAHAN 3472 | D50, D51, T07, D05 (by source); T101 (by owner) | P1; SD pp. 13, 21; owner T101 | No (settled) |

### 4.2 R03 / R04 bridging route (exact wording)

The Diploma PDF has **no** SPM Mathematics-pass route; its only bridging text is the non-SPM alternative
"Recognised related Technical/Vocational/Skills qualifications AND an adequate and relevant bridging programme"
(SD p. 3). The programme pages P14 (R03) and P24 (R04) state:

> 1. "Sijil Pelajaran Malaysia (SPM) or equivalent with at least credit in three (3) subjects including Mathematics and
>    sciences or technical based subjects." **OR**
> 2. "Sijil Pelajaran Malaysia (SPM) or equivalent with at least credit in three (3) subjects including science or
>    technical based subject and a pass in Mathematics. An adequate and relevant bridging programme/course in
>    Mathematics is required."

followed by the MIMET additional requirement ("credit in five (5) subjects: Bahasa Melayu, Mathematics, Science /
Pure Science / Technical and two (2) other subjects", "at least pass in English") and "* Must not color blind".
Ordinary route = item 1; Mathematics-pass alternative = item 2 with a **required Mathematics bridging course** (never
treated as completed). The additional requirement demands a Mathematics **credit**, which item 2 lacks: MIMET-2.

### 4.3 General Science (GS-1) and Applied Science

- **Established identity:** none. No Lembaga Peperiksaan document names "General Science"; SPM 1511 is "Sains"
  ("Science" is an owner-approved alias; LP-REG20 cited, not independently inspected). The global alias "General
  Science" stays **pending** (no catalogue change here).
- **Published wording:** D01/D04/D06/T05 list "General science" and **not** "Science"; T101 lists "General Science"
  and not "Science"; T07 lists "Science/General Science"; D05 lists "Science" only.
- **Proposed handling (GS-1):** a **programme-level owner interpretation** that "General Science" in these published
  lists means SAINS (1511), recorded per programme as an interpretation (D01, D04, D06, T05, T101), so SAINS becomes a
  listed subject of those science groups. Until approved, the rules keep "General Science" as an unmapped reference
  (candidate SAINS), and students relying on Sains get **review required**, never a match or a failure.
- **Applied Science:** kept in every published list as the historical subject `APPLIED_SCIENCE_HISTORICAL` (code 4581,
  final examination year unverified); never active, never mapped.

## 5. T101 programme record — missing-field inventory

The eligibility object can be prepared from PT + owner decisions (section 3.5). The **programme document** cannot be
created until the repository's mandatory fields (`program_repository.PROGRAM_FIELDS`) are complete.

| Field | Draft value / status | Proposed value | Support | Owner approval | Blocks creation |
|---|---|---|---|---|---|
| program_id, title, level, programme_code, institute | approved | `unikl_mestech_diploma_nursing`, "Diploma in Nursing", Diploma, T101, MESTECH | L27, manifest | No | No |
| campuses | derived | "UniKL MESTECH" | existing convention | No | No |
| major_category / pathway_category / specialisation | editorial proposal | "Health & Medical Sciences" / "Health & Medical Sciences" / "Allied & Health" | existing health records | Yes | No (once approved) |
| application_intakes | `["2027-02","2027-07"]` | **`["2027-JAN-FEB", "2027-JUL"]`** (INT-1/INT-3) | L27 columns; PT (January 2027) | Yes | No (once approved) |
| source_document / source_as_at | approved | L27 / 2026-11-26 | L27 | No | No |
| min_spm_credits, min_math_grade, min_bm_grade, min_bi_grade, requires_science | owner_reported | 5, C, C, E, true (legacy fields required by the repository; display/compatibility only, never the eligibility basis) | PT | Yes (confirm) | **Yes** until confirmed |
| min_requirements_text | unresolved (proposal in draft) | PT wording verbatim plus "Additional Mathematics may substitute for Mathematics (UniKL decision)" clearly separated | PT; owner | Yes | **Yes** |
| short_description | unresolved | none supported (poster has no description; RCMP page must not be copied) | — | Owner must supply from an official MESTECH source | **Yes** |
| knowledge_context | unresolved | none supported | — | Owner must supply | **Yes** |
| link (mandatory https) | unresolved | none: no official MESTECH T101 page exists; the RCMP page (`…/diploma-in-nursing/`, now 404) must not be used; `https://mestech.unikl.edu.my/home/apply/` is a generic apply page (owner option) | — | Yes | **Yes** |
| alternative_pathway_ids | unresolved (suggestion T07, T05, D05) | owner choice; may be empty | existing IDs | Yes | No (empty allowed) |
| preparatory_guideline | unresolved | empty list unless the owner supplies resources | — | Yes | No (empty allowed) |
| eligibility (structured) | — | section 3.5 (GS-1) | PT, owner | GS-1 | No (structured path only) |
| Poster facts (not repository fields) | — | MQA/PA19087; N/0913/4/0085; January 2027 intake; UniKL MESTECH, Kajang; DU011(W) (meaning unconfirmed); three years (Threads caption only — **not on the poster**) | PT | — | — |

## 6. 2027 intake-token proposal (INT-1)

- **Convention:** one token per L27 **intake column**, never per registration month: **`2027-JAN-FEB`** (column
  "Intake Jan/Feb"), **`2027-JUL`** ("Intake July"), **`2027-OCT`** ("Intake Oct"). The tokens satisfy the repository
  pattern and match exactly in the structured path. Registration dates are kept only as display information.
- **T101:** the draft's `2027-02` derives a month from S1 and is wrong under this convention: L27 places T101 in the
  Jan/Feb column with registration on **2-Jan-27**, and PT advertises the **January 2027** intake → `2027-JAN-FEB`
  (plus `2027-JUL`, registration 3-Jul-27). U03's October intake registers on 25-Sep-27 → `2027-OCT` (never "SEP").
- **Availability vs applicability:** `application_intakes` = the L27 columns ticked for the programme (availability);
  `eligibility.applicability.intakes` = the intakes for which the rules are documented. Proposal **APP-1:** under D1
  each programme's rules are the documented **provisional baseline** for exactly its L27 intakes
  (`{status: "unconfirmed", intakes: [...]}`), so the structured path yields `provisional_baseline` for those intakes and
  review for any other; no programme is `confirmed` until UniKL confirms 2027 requirements.
- **INT-2 (resolved, M4-3D4A.2):** the text layer contains ticks in the **Oct** column for D50, R05, D05 and T05, but the
  page rendered locally shows those cells **blacked out** (a pixel check of each tick confirms dark surroundings). Only
  U03 is offered in October. Counts: Jan/Feb **14**, July **35**, October **1**.

## 7. Consolidated owner decision table

Settled decisions (D1–D14, U52, M101, D50/D51, T101 criteria, aliases, direct-SPM scope, BM + Sejarah policy, scoring)
are **not** reopened.

| ID | Affected | Published requirement | Source | Existing decision | Proposed interpretation | Alternative | Risk of proposal | Recommended decision | Blocks rule preparation | Blocks migration / activation |
|---|---|---|---|---|---|---|---|---|---|---|
| INT-1 | all 35 | Intake columns Jan/Feb, July, Oct | L27 p. 1 | Tokens opaque (Phase A); exact matching (M4-3D3D) | `2027-JAN-FEB`, `2027-JUL`, `2027-OCT` | Month tokens (`2027-02` …) | Low; must be used identically in catalogue metadata and rules | Approve | Yes (applicability intakes) | Yes |
| INT-2 | D50, R05, D05, T05 | Oct tick without registration date | L27 p. 1 | — | Do **not** list `2027-OCT` until confirmed (no registration date) | List `2027-OCT` | Low (under-lists an intake) | Approve proposal; confirm with UniKL | No | Yes (availability) |
| INT-3 | T101 | Jan/Feb column, reg. 2-Jan-27; poster January 2027 | L27; PT | Draft `2027-02` flagged | `2027-JAN-FEB` | `2027-02` | None found | Approve | No | Yes (T101) |
| APP-1 | all 35 | No source states 2027 applicability | SD, SF, PT | D1 provisional baseline | `applicability: {unconfirmed, intakes: L27 tokens}` | Leave intakes empty (→ review for every intake) | Provisional claims for listed intakes (labelled) | Approve | Yes | Yes |
| ETAC-1 | 11 ETAC programmes | "natural sciences" | SD p. 3; pages | — | FIZIK, KIMIA, BIOLOGI, SAINS, SAINS_TAMBAHAN | Pure sciences only (FIZIK, KIMIA, BIOLOGI) | SAINS/SAINS_TAMBAHAN may be broader than UniKL intends | Approve proposal | Yes | Yes |
| ETAC-2 | 11 ETAC programmes | "technical based subjects" | SD p. 3 | — | The six engineering/technical subjects (4.1); exclude Sains Komputer, MPV vocational, Pertanian, Asas Kelestarian | Also accept Sains Komputer and/or MPV vocational subjects | Possible false negatives for vocational-stream students | Approve proposal | Yes | Yes |
| ETAC-3 | B02, F06, F08, M04, M101 | Pages: "credits … in Mathematics and Natural Sciences" (no technical) | P19–P23 vs SD p. 3 | D11 (PDF precedence) | Apply SD: natural science **or** technical | Pages: natural science only | Accepts technical-only students the pages exclude | Apply D11 (SD); flag for UniKL confirmation | Yes | No |
| ETAC-4 | S06 | Page: "credit in three (3) subjects … including Mathematics" (no science) | P26 vs SD p. 3 | D11 | Both: `min_credits` 3 + Mathematics credit + one natural/technical credit | Page only (no science credit) | May exclude students the page alone admits | Approve proposal | Yes | No |
| ETAC-5 | S01, C04 | SD only (pages unavailable) | SD p. 3 | D8 (no universal 3 credits) | SD rule (Mathematics + one natural/technical credit; no total) | Re-check pages later | Page may add a total | Approve; re-check pages before activation | No | Activation |
| MIMET-1 | R03, R04 | "Science / Pure Science / Technical" | SD p. 4; P14; P24 | — | SAINS; FIZIK, KIMIA, BIOLOGI; ETAC technical list | Also SAINS_TAMBAHAN | As ETAC-2 | Approve proposal | Yes | Yes |
| MIMET-2 | R03, R04 | Item 2: Mathematics pass + "bridging programme/course in Mathematics is required"; MIMET additional requires a Mathematics credit | P14; P24; SD p. 4 | — | The MIMET additional requirement applies to every SPM applicant, so the bridging route is **not** offered as an SPM pathway (recorded as an unresolved note) | Keep a bridging pathway: 5 credits with Mathematics pass + bridging (conditional) | May hide a real route; alternative may promise an inadmissible one | Approve proposal; ask MIMET | No (pathway A ready after MIMET-1) | No |
| A511-1 | A511 | "two (2) science subject" | SF p. 3 | — | FIZIK, KIMIA, BIOLOGI | + SAINS, SAINS_TAMBAHAN | Narrower than UniKL may intend | Approve proposal | Yes | Yes |
| FDN-1 | U50, C50, H50 | "additional subject credit … subject to the needs of the field offered" | SF p. 2 | D4 | Evaluate the published 5-credit minimum; status `incomplete` (no claim) with the unresolved item | Treat as complete (5 credits only) | Programmes never recommended until UniKL defines the rule | Keep D4 as proposed | No | No (they stay unrecommended) |
| GS-1 | D01, D04, D06, T05, T101 | "General science" / "General Science" | SD p. 8; PT | Alias pending | Programme-level interpretation: General Science = SAINS (1511) in these lists | Keep unmapped (review required) | If UniKL meant a different subject, Sains holders are over-accepted | Approve proposal | No (unmapped reference meanwhile) | No |
| T101-1 | T101 | — | Draft; PT | T101 NOT FOR IMPORT | Supply short_description, knowledge_context, link and min_requirements_text from an official MESTECH source; confirm categories, intakes, alternatives, resources | Keep T101 blocked | Creation stays blocked | Owner to supply sources | No | **Yes (T101 creation)** |

## 8. Readiness summary

| Readiness | Programmes | Count |
|---|---|---|
| Ready for structured rule preparation now | U52, A52, B50, D50, D51, A01, A02, A04, A07, R05, Q02, T07, D05 | 13 |
| Ready; science group refined by GS-1 | D01, D04, D06, T05, T101 (rules) | 5 |
| Needs subject-list / interpretation decisions | B02, F06, F08, M04, M101, R06, S01, S06, U03, C04, C06 (ETAC-1/2, plus 3/4/5); R03, R04 (MIMET-1/2); A511 (A511-1) | 14 |
| Incomplete by design (published minimum evaluated, no claim) | U50, C50, H50 (FDN-1/D4) | 3 |
| **Total active** | | **35** |
| Programme record blocked | T101 (T101-1) | (1, also counted above) |

All rules are proposed as `provisional` (D1); none is `verified` for 2027. Every programme also needs INT-1 and APP-1
before M4-3D4A.2 writes rule files, and the migration needs INT-2/INT-3 and T101-1.

## 9. Owner decisions applied and reviewed rules prepared (M4-3D4A.2, 2 Dec 2026)

**Artefact:** `backend/data/catalogue/reviewed/unikl_programmes_2027_reviewed.PREPARATION_NOT_FOR_IMPORT.json` — 35
reviewed version-1 eligibility objects, corrected catalogue metadata (codes, institutes, intake tokens), separate
registration dates, the archive entry and the T101 record proposal. **Read by no importer, planner or runtime code**;
the legacy runtime catalogue (including its legacy eligibility fields, IDs, relationships, resources and RAG text),
the manifest, the planner and the T101 draft are unchanged.

| Decision | Applied as |
|---|---|
| INT-1, INT-3 | Tokens `2027-JAN-FEB`, `2027-JUL`, `2027-OCT`; T101 = Jan/Feb (registration 2 Jan 2027) + July (3 Jul 2027); U03 = July + October (registration 25 Sep 2027) |
| INT-2 | Resolved by rendering: October offered only by U03 |
| APP-1 | Every object: `applicability: {unconfirmed, intakes: <its L27 tokens>}`, cited as owner interpretation OWNER-APP-1; T101's July coverage is a separate owner interpretation (OWNER-T101-JUL); nothing is `verified` |
| ETAC-1, ETAC-2 | Natural sciences {FIZIK, KIMIA, BIOLOGI, SAINS, SAINS_TAMBAHAN} + technical {LUKISAN_KEJURUTERAAN, PENGAJIAN_KEJURUTERAAN_MEKANIKAL / _AWAM / _ELEKTRIK_DAN_ELEKTRONIK, REKA_CIPTA, GRAFIK_KOMUNIKASI_TEKNIKAL}, labelled project interpretations (not exhaustive official lists; other subjects: admissions-review note) |
| ETAC-3 / ETAC-4 / ETAC-5 | B02, F06, F08, M04, M101 follow the PDF (natural or technical); S06 `min_credits` 3 + Mathematics + one natural/technical credit; S01, C04 PDF rule with the unavailable-page limitation; no other ETAC programme has a credit total |
| MIMET-1 | R03, R04 Science/Pure Science/Technical = the five natural sciences (Sains Tambahan provisional) + the six technical subjects; five distinct credits (BM, Mathematics, science/technical, two others), English pass, colour-vision condition |
| MIMET-2 | Ordinary pathway evaluated automatically. The page's Mathematics-pass bridging route is recorded verbatim as `other_routes` entry `DISPUTED-BRIDGING` ("requiring admissions review … not a finding of ineligibility") and is **never** an evaluated pathway |
| A511-1 | Mathematics credit + two of the five natural sciences (exclusive) + English pass; five credits; Animation field not imported |
| FDN-1 | U50, C50, H50: five-credit minimum + `unresolved` D4 entry, status `incomplete` (no positive claim) |
| GS-1 | D01, D04, D06, T05, T101 science groups list SAINS; "General Science" kept as published text with the GS-1 note; global alias still pending |
| Applied Science | Historical reference (4581) kept wherever published (D01, D04, D06, T05, T07, D05, T101) |
| T101 | Poster rules + owner additions (Additional Mathematics, RCMP-equivalent medical screening) + Nursing Board condition; science {SAINS, BIOLOGI, KIMIA, FIZIK, SAINS_TAMBAHAN}; record proposal below |

**Per-programme rule status:** `provisional` (32): U52, A52, D50, D51, B50, A511, A01, A02, A04, A07, R05, Q02, B02,
F06, F08, M04, M101, R06, S01, S06, U03, C04, C06, R03, R04, D01, D04, D06, T05, T07, D05, T101; `incomplete` (3):
U50, C50, H50. Non-academic conditions: R03, R04 (colour vision); T07, D05 (medical); T101 (medical, Nursing Board).
English requirements appear only where a source states them (A511, D50, D51, D01, D04, D06, T05, T07, D05, T101, R03,
R04).

**Schema limitation (MIMET-2):** version 1 cannot express "an SPM pathway whose satisfaction means *review required*".
The disputed bridging route is therefore not an evaluated pathway, and a student who meets only that route receives
*academic requirements not met* for the ordinary pathway, with the disputed route listed in `other_routes`. A future,
separately approved schema/evaluator change (for example a review-only pathway flag) would let such students receive
*review required* instead; until then the recommendation layer must present `other_routes` and must not describe this
outcome as definitive ineligibility for UniKL.

**T101 record proposal** (`t101_programme_record_proposal`; passes the repository data contract, **not** approved for
import): title "Diploma in Nursing", level Diploma, campuses "UniKL MESTECH", categories reused from existing health
records ("Health & Medical Sciences" / "Health & Medical Sciences" / "Allied & Health"), legacy compatibility fields 5 /
C / C / E / true (required by the repository; display and legacy compatibility only), requirement text (poster wording
with the owner additions labelled separately), a factual short description and knowledge context (identity, intakes,
accreditation references, published requirements; no syllabus, placements, learning outcomes or progression), link
`https://mestech.unikl.edu.my/home/apply/` (an official **general admissions** page that does not list T101),
alternative pathways and resources empty, intakes `2027-JAN-FEB` + `2027-JUL`. **Creation blockers:** owner approval
of the proposed fields (especially the link); a gate keeping T101 away from the live legacy recommender (which would
evaluate it with broad legacy science matching) until the structured path is activated; an approved planner step to
reconcile the draft file (still `2027-02`); migration approval.

**Validation:** all 35 objects pass `eligibility_schema.validate_eligibility`; `tests/test_reviewed_catalogue_2027.py`
(20 tests) checks reconciliation with the manifest, intake counts and tokens, applicability, subject groups, English
placement, conditions, the disputed route, the T101 proposal and representative evaluator outcomes (credit boundaries,
the S06 total, a technical-only ETAC student, D50 grade B, the D06 language rule and GS-1, Applied Science review, T07
alternatives, D05 versus T101 science lists, R03 colour vision, the R04 bridging limitation, SVM unsupported,
intake-specific recommendations). Schema validity does **not** establish migration readiness (M4-3D4A.3).

## 10. Final validation (M4-3D4A.3, 2 Dec 2026)

**Owner approvals given for this step.** (1) T101 record fields approved **for preparation**: Diploma in Nursing, UniKL
MESTECH, the existing health categories, the factual description and knowledge context, five-credit requirements with
the owner's Additional Mathematics substitution, medical screening and Nursing Board conditions, the general BM and
Sejarah policy, empty alternative pathways and resources, Jan/Feb and July 2027 intakes, and the link
`https://mestech.unikl.edu.my/home/apply/`, labelled as the **UniKL MESTECH general admissions page** (not a T101
programme page). (2) **Legacy-field preservation:** the 34 existing documents keep their IDs and every existing field;
the migration only adds structured `eligibility` and the approved 2027 metadata and applies approved corrections (M101
title). These approvals supersede the T101 field-approval blocker and the "draft still `2027-02`" note of section 9.

**T101 draft reconciled.** `backend/data/catalogue/drafts/T101_unikl_mestech_diploma_nursing.DRAFT_NOT_FOR_IMPORT.json`
now carries the approved values (copied from the artefact; a test asserts equality) and intakes `2027-JAN-FEB` /
`2027-JUL`. Protections kept: the `DRAFT_STATUS` marker; 14 fields and the intakes with status
`approved_for_preparation`, deliberately outside the planner's confirmed statuses; four open owner items. The planner
therefore reports four independent blockers. The repository contract accepts the link (it requires only `https`; it has
no link-type field), so the label is recorded in the draft and the artefact, and accurate interface labelling is a
creation blocker (the current pages label programme links "View Details", "Learn More" or "Campus Info").

**Source-to-data reconciliation (all 35).**

- **L27 re-read independently** from the owner's local copy (row text plus rendered tick visibility): codes, titles
  (U52 = owner-approved typo correction), intake columns and registration dates — 0 intake and 0 date mismatches.
- **Each rule set compared with section 3 and the owner decisions:** totals, higher grades, mandatory subjects, groups,
  distinct slots, substitutions, alternatives, conditions, shared policy, sources, verification, applicability and
  unresolved entries. No correction to any rule object was needed; the 35 objects are unchanged since M4-3D4A.2.
- **Recorded in the artefact** (`validation`), together with the `migration_policy`.
- **Not a verification of 2027 requirements:** the 32 provisional rule sets are **not** officially verified 2027
  admission requirements; applicability is unconfirmed for every intake; schema validity alone establishes nothing
  about source correctness.

> **M4-3D4C-R1 (3 Dec 2026):** T07's rule is now **revision 2**. Its three science alternatives are three complete
> SPM pathways instead of a nested-array any-of, which Firestore cannot store. This is a storage representation
> only: the published requirements, the interpretations and the provisional status are unchanged. Logical
> equivalence and the one documented explanatory difference are covered in
> [CATALOGUE_2027_MIGRATION.md](CATALOGUE_2027_MIGRATION.md) section 4.11.

| Code | Institute | Level | Intakes | Rule status | Validation caveats |
|---|---|---|---|---|---|
| U50 | MIDI | Foundation | JAN-FEB, JUL | incomplete | incomplete: field-specific additional credits undefined (D4, FDN-1) |
| U52 | MIDI | Foundation | JAN-FEB, JUL | provisional | L27 row text repeats 'Foundation in Science and Technology'; owner-approved identity Foundation in Creative Art and Design (U52 typo correction) |
| A52 | MIIT | Foundation | JUL | provisional | — |
| H50 | BIS | Foundation | JUL | incomplete | incomplete: accounting-field additional credits undefined (D4, FDN-1) |
| D50 | RCMP | Foundation | JUL | provisional | 'other equivalent qualification' kept as a non-SPM route; identical academic rules to D51 (D6) |
| D51 | RCMP | Foundation | JUL | provisional | identical academic rules to D50; separate record and progression pathway (D6) |
| C50 | MICET | Foundation | JUL | incomplete | incomplete: science-field additional credits undefined (D4, FDN-1) |
| B50 | BMI | Foundation | JAN-FEB, JUL | provisional | SF omits B50; P2 is the source (D5) |
| A511 | MIIT | Foundation | JUL | provisional | two-science list is an owner interpretation (A511-1), not an official exhaustive list |
| A01 | MIIT | Diploma | JUL | provisional | — |
| A02 | MIIT | Diploma | JUL | provisional | — |
| A04 | MIIT | Diploma | JUL | provisional | — |
| A07 | MIIT | Diploma | JUL | provisional | programme page unavailable; SD only (D7 identity) |
| B02 | BMI | Diploma | JAN-FEB, JUL | provisional | ETAC-1/2 subject lists are owner interpretations, not exhaustive; page says 'Natural Sciences'; SD precedence (ETAC-3) |
| F06 | MFI | Diploma | JAN-FEB, JUL | provisional | ETAC-1/2 subject lists are owner interpretations, not exhaustive; page says 'Natural Sciences'; SD precedence (ETAC-3) |
| F08 | MFI | Diploma | JAN-FEB, JUL | provisional | ETAC-1/2 subject lists are owner interpretations, not exhaustive; page says 'Natural Sciences'; SD precedence (ETAC-3) |
| M04 | MIAT | Diploma | JAN-FEB, JUL | provisional | ETAC-1/2 subject lists are owner interpretations, not exhaustive; page says 'Natural Sciences'; SD precedence (ETAC-3) |
| M101 | MIAT | Diploma | JAN-FEB, JUL | provisional | ETAC-1/2 subject lists are owner interpretations, not exhaustive; page read under the former 'Aeroplane' title; SD precedence (ETAC-3); renamed M06 (D14) |
| R03 | MIMET | Diploma | JAN-FEB, JUL | provisional | MIMET-1 subject list is an owner interpretation; disputed Mathematics-pass bridging route is admissions-review-only but not machine-readable (activation blocker); colour-vision condition |
| R04 | MIMET | Diploma | JUL | provisional | MIMET-1 subject list is an owner interpretation; disputed Mathematics-pass bridging route is admissions-review-only but not machine-readable (activation blocker); colour-vision condition |
| R06 | MIMET | Diploma | JAN-FEB, JUL | provisional | ETAC-1/2 subject lists are owner interpretations, not exhaustive |
| S01 | MSI | Diploma | JUL | provisional | ETAC-1/2 subject lists are owner interpretations, not exhaustive; programme page unavailable (ETAC-5) |
| S06 | MSI | Diploma | JUL | provisional | ETAC-1/2 subject lists are owner interpretations, not exhaustive; three-credit minimum from the page (ETAC-4) |
| U03 | MIDI | Diploma | JUL, OCT | provisional | ETAC-1/2 subject lists are owner interpretations, not exhaustive |
| C04 | MICET | Diploma | JUL | provisional | ETAC-1/2 subject lists are owner interpretations, not exhaustive; programme page unavailable (ETAC-5) |
| C06 | MICET | Diploma | JUL | provisional | ETAC-1/2 subject lists are owner interpretations, not exhaustive |
| R05 | MIMET | Diploma | JAN-FEB, JUL | provisional | — |
| Q02 | MITEC | Diploma | JAN-FEB, JUL | provisional | — |
| D01 | RCMP | Diploma | JUL | provisional | GS-1 programme-level mapping; 'priority Chemistry' kept as a note, not a rule; Applied Science historical (review) |
| D04 | RCMP | Diploma | JUL | provisional | GS-1 programme-level mapping; 'priority Chemistry' kept as a note, not a rule; Applied Science historical (review) |
| D05 | RCMP | Diploma | JAN-FEB, JUL | provisional | SD Nursing Board rule over P16 (D11); own science list; Applied Science historical (review); medical condition |
| D06 | RCMP | Diploma | JUL | provisional | GS-1 programme-level mapping; BM and/or English credit (D10); Applied Science historical (review) |
| T05 | MESTECH | Diploma | JUL | provisional | GS-1 programme-level mapping; BM and/or English credit (D10); Applied Science historical (review) |
| T07 | MESTECH | Diploma | JUL | provisional | SD Medical Assistant rule over P12 (D11); Applied Science historical (review); medical condition |
| T101 | MESTECH | Diploma | JAN-FEB, JUL | provisional | poster + owner additions; GS-1 programme-level mapping; Applied Science historical (review); medical and Nursing Board conditions; programme record creation blocked |

All 35: **reconciled**; 32 provisional, 3 incomplete (U50, C50, H50 preserved as incomplete).

**Independent expected outcomes.** `backend/tests/test_reviewed_catalogue_2027.py` (42 tests) uses outcomes written
by hand from section 3, never computed from the objects:

- **Per-programme cases:** 169, covering every programme individually, D50 and D51 separately. Each programme has a
  positive or known-minimum case and a failing case, except the incomplete U50, C50 and H50, which return
  *requirements incomplete* only.
- **Shared-rule subtests:** 105 for the BM and Sejarah policy, and 105 for unsupported qualifications (SVM, STPM,
  SPM 2019).
- **Offline full-catalogue recommendation:** all 35 records injected, covering the Top 3, separate conditional
  alternatives, incomplete rules, provisional claims, availability for all three intakes and untrusted assessment
  evidence.
- **In-memory mutation check:** 27 of 27 targeted rule corruptions detected. One further mutation (C04 Mathematics
  slot made non-exclusive) is equivalent, because the two groups share no subjects.
- **Weak cases corrected:** two cases first failed for the wrong reason (the profile also dropped below five
  credits). They now keep five credits.

**Admissions-review limitations (live activation blockers; not implemented).**

1. **MIMET-2.** A Mathematics D/E applicant who meets the published bridging route (identified in the tests by a
   hand-coded reading of P14/P24) receives *academic requirements not met* for the ordinary pathway. Three gaps:
   - **Evaluator:** the disputed route is only an `other_routes` entry (free text, qualification `OTHER`).
   - **Recommendation response:** `recommend()` places the programme in `excluded` (category `student_data`,
     reason `ACADEMIC_NOT_MET`) **without** `other_routes`, so the student would see a definitive-looking result.
   - **No data-only workaround:** an unmapped published reference could force *review required*, but it would
     attach a false explanation. It was rejected, and free text is never parsed.

2. **Non-exhaustive subject groups.** A student relying on a recognised but excluded subject (for example Sains
   Komputer) receives `ACADEMIC_NOT_MET`. The only signal that other subjects may be considered is free text (pathway
   notes, interpretations), so there is no machine-readable marker.

**Proposed smallest safe correction (for separate approval).** Schema version 1, additive and optional:

- **(a) Review-only pathway:** an optional `admissions_review_only` object on a pathway (reason, text, sources and
  the owner decision). If such a pathway's requirements are met, it yields academic outcome *review required* with a
  new reason `ADMISSIONS_REVIEW_ROUTE`, never a match. It is evaluated independently of the ordinary pathway; the
  existing precedence already ranks *review* above *not met*.
- **(b) Non-exhaustive groups:** an optional `non_exhaustive: true` group flag that adds the explanatory reason
  `SUBJECT_LIST_NOT_EXHAUSTIVE` when that group is unmet. The outcome is unchanged.
- **(c) Recommendation response:** a new unranked `admissions_review` list in `recommend()`, and `other_routes` plus
  the review reasons on excluded items. *Not met* is worded as "not met for the evaluated pathway", never as
  ineligibility for UniKL.
- **(d) Data:** R03/R04's disputed route moves from `other_routes` to a review-only pathway (three credits including
  a science/technical credit, Mathematics pass, bridging text). The ETAC, MIMET and A511 groups are flagged
  non-exhaustive.
- **Affected files:** `services/eligibility_schema.py`, `services/eligibility_evaluator.py`,
  `services/structured_recommendation.py`, the reviewed artefact; tests `test_eligibility_schema.py`,
  `test_eligibility_evaluator.py`, `test_structured_recommendation.py`, `test_reviewed_catalogue_2027.py` (the pinned
  limitation tests flip).

**Other confirmations.**

- Recognised but excluded subjects never satisfy a group.
- Historical Applied Science gives *review required* in D01, D04, D06, T05, T07, D05 and T101 (and only there).
- GS-1 programmes accept Sains (1511). The global "General Science" alias stays **pending**: a student who types it
  is asked to correct it (suggestion Sains), never rejected.
- The subject catalogue is unchanged.

**Readiness (separate classifications; none is equivalent to another).**

| Operation | Read-only migration planning | Actual emulator migration | Live activation |
|---|---|---|---|
| 34 existing-programme updates | **Ready** (M4-3D4B: extend the planner to add `eligibility` and `application_intakes` from this artefact, legacy fields preserved) | **Not yet** — needs the M4-3D4B planner extension, its tests, an owner-reviewed dry run and approval (M4-3D4C) | Not applicable until structured recommendations are activated; the fields are inert for the live path (`include_eligibility` is opt-in; the live recommender ignores `application_intakes`) |
| Archive (Foundation in Science and Arts) | **Ready** (already planned: `status` only) | Needs explicit authorisation in M4-3D4C; never a deletion | — |
| T101 creation | **Ready only as a BLOCKED create** (the planner lists it with four blockers) | **Blocked**: no approved legacy-recommender exclusion gate; link labelling; draft acceptance; migration approval | Blocked |
| Structured recommendation activation | — | — | **Blocked**: MIMET-2 review outcome and non-exhaustive marker (above); `other_routes` absent from the response; migrated data verified; collection of qualification, exam year, profile completeness and intended intake (M4-4, rules change); frontend states (M4-4); T101 gate; E3/E4 cut-over and `rag_orchestrator.py` IDs; owner verification |
