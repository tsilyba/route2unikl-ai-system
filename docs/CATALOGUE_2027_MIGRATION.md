# 2027 Programme Catalogue: Manifest and Migration Design (M4-3C)

Status: **design only. Nothing in this document has been applied to Firestore, the JSON catalogue or ChromaDB.**
Each implementation step below needs separate owner approval under the CLAUDE.md milestone workflow.

- Manifest: [backend/data/catalogue/unikl_catalogue_2027_manifest.json](../backend/data/catalogue/unikl_catalogue_2027_manifest.json)
- Source: *UniKL List of Programmes Offered for Year 2027*, as at 26 November 2026, approved by the project owner.
- Identity: `programme_code` (for example `M101`) is the official UniKL identity. `program_id` is the stable
  Firestore document ID and is never changed, even when it no longer matches the title.
- Naming (owner decision, Step 2A): titles are **exactly as in the source document**, including its ASCII
  hyphens (`-`). The only intentional exception is U52, *Foundation in Creative Art and Design*, confirmed from
  the UniKL online application.

## 1. Manifest contents

The manifest lists exactly the 35 approved programmes, plus one proposed archive in a separate list.
Each programme entry has `programme_code`, `program_id`, `title` (the approved title), `institute`, `level`,
`source_document`, `source_as_at`, `migration_action` and `current_title` (the title stored today, used as a
migration precondition; `null` for T101). Some entries have a `note`.

It deliberately contains **no** descriptions, URLs, eligibility criteria, alternative pathways or preparation
resources. Those stay in the existing records and are not changed by the catalogue reconciliation.

| Action | Count | Programmes |
|---|---|---|
| `keep` (title unchanged; add code and source metadata only) | 33 | U50, U52, A52, H50, D50, D51, C50, B50, A511, A01, A02, A04, A07, B02, F06, F08, M04, R03, R04, R06, S01, S06, U03, C04, C06, R05, Q02, D01, D04, D05, D06, T05, T07 |
| `rename_title` (same document ID) | 1 | M101 |
| `create_pending_verification` | 1 | T101 → `unikl_mestech_diploma_nursing` |
| `archive` (in `proposed_archive`) | 1 | `unikl_msi_foundation_science_arts` (Foundation in Science and Arts, MSI) |

The only title change:

| Code | program_id | Current title | Approved title |
|---|---|---|---|
| M101 | unikl_miat_diploma_aeroplane_maintenance | Diploma of Engineering Technology in Aeroplane Maintenance | Diploma of Engineering Technology in Aircraft Maintenance |

The stored titles of D50 (*Foundation in Medical Sciences - (MBBS)*), D51 (*Foundation in Medical Sciences -
(Bachelor of Pharmacy)*) and A511 (*Foundation in Science and Technology for Korean University - Engineering*)
already match the source document exactly, ASCII hyphens included, so they are `keep`. U52's stored title
already equals its approved name.

Expected database state after a future migration: **35 active + 1 archived = 36 documents**. The archived
record is not a 2027 offering.

## 2. Validation report

Checked by a read-only script against the manifest, the approval and the existing JSON catalogue
(`frontend/src/assets/unikl_foundation_testplan.json`, which the local emulator matches field for field).
Result: **27/27 PASS**.

| Check | Result |
|---|---|
| 35 entries, each with all 8 required fields | PASS |
| 35 unique, well-formed programme codes | PASS |
| 35 unique, valid `program_id` slugs | PASS |
| 9 Foundation, 26 Diploma | PASS |
| Source document and as-at date on every entry | PASS |
| All 34 existing IDs present in the current catalogue | PASS |
| Institute matches the existing `campuses` (`UniKL <institute>`) for all 34 | PASS |
| Level matches the existing record for all 34 | PASS |
| `current_title` equals the stored title for all 34; `keep` exactly when the title is unchanged | PASS |
| No existing record assigned two codes | PASS |
| Only T101 is unmatched; its ID `unikl_mestech_diploma_nursing` does not exist yet | PASS |
| D05 (RCMP, `unikl_rcmp_diploma_nursing`) and T101 (MESTECH) are separate Nursing entries | PASS |
| D50 and D51 are separate Medical Sciences entries with the exact source titles (ASCII hyphens) | PASS |
| U52 = Foundation in Creative Art and Design (MIDI) | PASS |
| M101 = Aircraft Maintenance, existing `…aeroplane_maintenance` ID kept | PASS |
| A511 retained with its existing ID and the exact source title (ASCII hyphen) | PASS |
| Science and Arts only in `proposed_archive`, not in the active list | PASS |
| 35 active + 1 archived = 36; every existing record accounted for | PASS |
| No programme lists Science and Arts in `alternative_pathway_ids` | PASS |
| No description, URL, eligibility or resource fields in the manifest | PASS |

## 3. T101 data required before it can be created

The repository rejects a programme document unless every field is present and valid. Nothing may be copied
from D05 or invented.

**Phase B1 status (2026-12-01):** the review is recorded in the working draft
[backend/data/catalogue/drafts/T101_unikl_mestech_diploma_nursing.DRAFT_NOT_FOR_IMPORT.json](../backend/data/catalogue/drafts/T101_unikl_mestech_diploma_nursing.DRAFT_NOT_FOR_IMPORT.json)
(**DRAFT — NOT FOR IMPORT**; deliberately not in programme-record shape, read by no code). In summary:

| Status | Fields |
|---|---|
| Approved (manifest / 2027 list) | `program_id`, `title`, `level`, `programme_code`, `institute`, `source_document`, `source_as_at` |
| Derived | `campuses` = `UniKL MESTECH` |
| Owner-reported (MESTECH January 2027 poster; wording to confirm) | `min_spm_credits` 5, `min_math_grade` C, `min_bm_grade` C, `min_bi_grade` E, `requires_science` true; `application_intakes` February and July 2027 (2027 list) |
| Editorial proposal (owner approval) | `major_category` / `pathway_category` `Health & Medical Sciences`, `specialisation` `Allied & Health` |
| Unresolved (null) | `min_requirements_text` (proposed wording only), `short_description`, `knowledge_context`, `link`, `alternative_pathway_ids`, `preparatory_guideline` |

Public sources checked found no MESTECH Nursing page: the UniKL Diploma in Nursing page states it is taught at
UniKL RCMP in Ipoh, the MESTECH application page lists no nursing programme, and the official Diploma
entry-requirements PDF lists Diploma in Nursing under UniKL RCMP only.

**T101 source decisions (owner, Phase B2):**

| Topic | Decision | Source |
|---|---|---|
| Existence and identity | T101 is confirmed: code `T101`, *Diploma in Nursing*, institute UniKL MESTECH, Diploma level | UniKL List of Programmes Offered for Year 2027, as at 26 November 2026 |
| Application intakes | **February 2027 and July 2027** are the confirmed online application intake sessions | Same list |
| January 2027 | The owner's MESTECH Nursing poster also advertises a January 2027 intake. Kept as a **separate, poster-only** source statement; not an application intake | MESTECH Nursing poster |
| SPM requirements | Five SPM credits including Bahasa Melayu, Mathematics, one accepted science subject and two other distinct subjects; pass in English | MESTECH Nursing poster |
| Accepted science subjects | General Science, Biology, Chemistry, Physics, Applied Science and **Additional Science** (explicitly included) | MESTECH Nursing poster |
| Additional Mathematics | Substitution for Mathematics remains **UNRESOLVED** | Not stated in the poster |
| Medical screening | Requires **separate verification**; nothing is recorded for T101 | None for MESTECH |
| Programme URL | **No campus-specific programme URL has been verified** | None |
| D05 | D05's eligibility rules and programme descriptions must **not** be copied | — |

**Corrections (owner, 2 Dec 2026; M4-3D4A.1/A.2) — these supersede the Phase B1/B2 rows above:**

| Topic | Corrected decision | Source |
|---|---|---|
| Application intakes | **Jan/Feb 2027** (registration 2 Jan 2027) and **July 2027** (registration 3 Jul 2027), tokens `2027-JAN-FEB` and `2027-JUL` (INT-1, INT-3). The earlier "February 2027" (`2027-02`) derived a month from the list and is **superseded**; the January poster states the first advertised intake, not the complete availability | 2027 list (page 1 rendered and visually inspected); poster |
| January 2027 | The poster's January 2027 intake is the Jan/Feb intake column above (no longer a separate poster-only statement) | Poster; 2027 list |
| Requirements | Poster wording (five credits; Bahasa Melayu, Mathematics, one science, two other subjects; English pass; Nursing Board condition) — the poster is now inspected directly (owner original, SHA-256 `85dea053…f34f`) | Poster |
| Additional Mathematics | **Approved** (owner addition, not on the poster) | Owner decision |
| Medical screening | **Approved**: equivalent to RCMP Nursing; a non-academic condition; no medical data collected | Owner decision |
| General Science | Read as Sains (1511) for T101 (GS-1, programme-level); Applied Science stays a historical reference | Owner decision |
| Programme URL | No dedicated T101 page exists; `https://mestech.unikl.edu.my/home/apply/` **approved for preparation (M4-3D4A.3)**, labelled as the UniKL MESTECH **general admissions** page (it does not list T101). The repository contract accepts any `https` link and has no link-type field; interfaces must label it accurately before T101 is shown | MESTECH pages (read 2 Dec 2026); owner |
| Descriptions, categories | Factual description and knowledge context from the poster and list only; health categories reused from existing records; alternatives and resources empty — **approved for preparation (M4-3D4A.3)** | Reviewed artefact; owner |
| DU011(W), duration | DU011(W) = UniKL's MOHE registration certification number (owner), not the programme code; three years from the promotional caption only | Owner; caption |

The proposed T101 record and its structured eligibility object are in the reviewed preparation artefact
`backend/data/catalogue/reviewed/unikl_programmes_2027_reviewed.PREPARATION_NOT_FOR_IMPORT.json` (read by no
code). **M4-3D4A.3 (2 Dec 2026):** the owner approved every proposed field **for preparation**, and the draft file
was reconciled with the artefact (same values; intakes `2027-JAN-FEB` / `2027-JUL`; the `2027-02` value is gone).
**T101 stays NOT FOR IMPORT** and the planner keeps reporting four independent blockers: the `DRAFT_STATUS` marker;
14 fields and the intakes with status `approved_for_preparation` (outside the confirmed statuses); four open owner
items. Remaining creation requirements: (1) an approved mechanism that keeps T101 out of the live legacy recommender
until structured recommendations are active; (2) accurate interface labelling of the general admissions link; (3) the
owner's acceptance of the draft for import in a later, separately approved step (marker removed, statuses
confirmed; M4-3D4B did **not** grant it); (4) approval of the
migration that creates it (M4-3D4C). T101 stays a **blocked CREATE** in the plan; no unsupported catalogue status is
used to hide it.

**Legacy-field preservation (owner-approved transitional policy, M4-3D4A.3).** The 34 existing documents keep their
document IDs and every existing field: the legacy eligibility fields (`min_spm_credits`, `min_math_grade`,
`min_bm_grade`, `min_bi_grade`, `requires_science`, `min_requirements_text`), resources, progression pathways and
relationships, and the RAG `knowledge_context` (no correction approved). The migration **adds** the structured
`eligibility` object and the approved 2027 metadata and applies only approved corrections (M101 title). Legacy flags
are never derived from, or overwritten by, structured eligibility and are never deleted; they stay temporarily
necessary for the live legacy recommender and must not be treated as the authoritative eligibility representation.
The archive remains an explicitly authorised `status` change, never a deletion. Recorded in the artefact
(`migration_policy`).

Field requirements for import:

| Field | Requirement |
|---|---|
| `campuses` | Expected `UniKL MESTECH` (from the approved institute) |
| `major_category`, `pathway_category`, `specialisation` | Non-empty text, consistent with the existing health programmes; owner decision |
| `min_spm_credits` | Integer 0–20, from the official entry requirements |
| `min_math_grade`, `min_bm_grade`, `min_bi_grade` | SPM grade or `NONE`, from the official entry requirements |
| `requires_science` | Boolean, from the official entry requirements |
| `min_requirements_text` | Official requirement text |
| `short_description`, `knowledge_context` | Non-empty text; owner-approved |
| `link` | Verified `https` programme page for the MESTECH programme (D05's link, `/program/diploma-in-nursing`, may be the generic page and must not be reused unverified) |
| `alternative_pathway_ids` | Existing active programme IDs (owner decision; may be empty) |
| `preparatory_guideline` | List of resources (`title`, `platform`, `subject`, `https` link); may be empty |
| `status` | `active` |

## 4. Migration design

### 4.1 Official codes and source metadata

New programme fields, **confirmed by the Phase A implementation** (all optional until Phase B):

| Field | Type and validation (when present) | Notes |
|---|---|---|
| `programme_code` | string, `^[A-Z][0-9]{2,3}$` | Official identity; uniqueness across documents is checked by the migration post-check and Phase B |
| `institute` | one of BIS, BMI, MESTECH, MFI, MIAT, MICET, MIDI, MIIT, MIMET, MITEC, MSI, RCMP | Must agree with `campuses` (`UniKL <institute>`); checked by the migration, not the repository |
| `application_intakes` | list of at most 24 unique opaque identifiers (letters and digits, `-` or `_` between them) | **Replaces the earlier proposed `offered_intake_years`.** Values come only from verified data |
| `source_document` | non-empty string, at most 500 characters | From the manifest |
| `source_as_at` | ISO date `YYYY-MM-DD` | From the manifest |

`source_note` is **not** part of the schema: the special naming decisions (U52's online name, the exact PDF
titles) are already recorded in the approved manifest's `naming` line and per-programme `note` fields.

Management metadata (`catalogue_manifest_version`, `migrated_at`) stays non-public, as the repository
already ignores unknown fields and never returns them.

### 4.2 Repository and API support (two phases)

The repository currently validates the 18 fields plus `status` and **ignores** unknown extra fields. A document
that fails validation is hidden from listings (reported in `invalid_ids`). Making the new fields mandatory before
the documents have them would therefore hide all 35 programmes. To prevent this:

1. **Phase A (before migration): optional fields. Implemented.** `normalize_program` validates the
   `CATALOGUE_FIELDS` when present (a malformed value makes the document invalid) and returns them after
   `status`; when absent or null they are omitted, so `PUBLIC_FIELDS` and a legacy document's output are
   unchanged. `ProgramResponse` declares them optional and both routes use `response_model_exclude_unset`, so a
   legacy programme's API response is byte-for-byte unchanged. Tests cover legacy, partial and extended
   documents (483 backend tests passing).
2. **Phase B (after a verified migration): required fields.** Only after a read-only check confirms that every
   document has valid values, a separate change makes them required. A code-uniqueness check is added to the
   listing (duplicates reported, never silently chosen).

### 4.3 Title updates without changing document IDs

Titles are updated in place on the existing document ID. IDs are never renamed, copied or recreated, so
`alternative_pathway_ids`, URLs (`?programId=`), saved localStorage selections, ChromaDB IDs and test
fixtures keep working. The `…aeroplane_maintenance` slug stays as an opaque ID.

### 4.4 Adding T101

T101 is created only after every field in section 3 is verified and approved. Until then the migration runs
without it and the database holds 34 active + 1 archived documents; the 2027 catalogue is incomplete by one
and must be reported as such, never filled with placeholder data.

The Phase B2 planner enforces this: it reads the draft and reports T101 as blocked while the draft carries the
`DRAFT_STATUS` marker, any of the 18 fields is null, any field or catalogue metadata is not `approved`,
`derived` or `verified`, any open question remains, its identity differs from the manifest, or the completed
record would fail the Phase A repository validation. A blocked T101 is never part of the planned writes.
Since M4-3D4A.3 the draft has no null field; it is blocked by the marker, the `approved_for_preparation` statuses
and four open owner items (section 3).

### 4.5 Archiving Science and Arts

Set `status` to `archived` on `unikl_msi_foundation_science_arts`; never delete it. The repository already hides
archived programmes from listings and recommendations unless requested. The JSON record and ChromaDB entry
stay until separately approved milestones change them.

### 4.6 Alternative pathway references

- No programme references Science and Arts, so archiving it breaks no link. Its own two alternatives point to
  active programmes.
- Because IDs never change, all 65 existing references keep resolving.
- The migration's post-check verifies that every active programme's alternatives resolve to **active**
  programmes. T101's alternatives (if any) must be existing active IDs.

### 4.7 A separate emulator-only migration mechanism

**Phase B2 status: the read-only PLANNER is implemented; write execution is NOT implemented.**
[backend/scripts/migrate_catalogue_2027_emulator.py](../backend/scripts/migrate_catalogue_2027_emulator.py)
(`python -m scripts.migrate_catalogue_2027_emulator`, from `backend/`, emulator terminal only):

- **Emulator only, checked before Firebase is initialised:** `ROUTE2UNIKL_FIREBASE_MODE` exactly `emulator`,
  project exactly `demo-route2unikl`, `FIRESTORE_EMULATOR_HOST` exactly `127.0.0.1:8080`,
  `FIREBASE_AUTH_EMULATOR_HOST` exactly `127.0.0.1:9099`, plus every emulator check in `core/firebase.py`
  (no `GOOGLE_APPLICATION_CREDENTIALS`, no conflicting project, no staging settings). The recorded
  configuration is verified again after initialisation (anonymous emulator credential).
- **`--apply` is refused** before the environment, manifest, draft or Firebase is touched. There is no
  `--confirm-project` option yet. `apply_plan()` always raises `WritesDisabled`, and the module contains no
  Firestore write call (checked by a source test).
- **Reads only:** the manifest, the T101 draft and one `stream()` of `programs` (with each document's
  `update_time`).
- **Fail-closed checks:** manifest validity (35 unique codes and IDs, 9 Foundation / 26 Diploma, 33 keep / 1
  rename / 1 new, 1 archive, approved source); each existing document present and valid under the Phase A
  schema, title equal to `current_title` (or already migrated), campuses `UniKL <institute>`, level, status
  active; programme codes held by two documents or by the wrong document; existing metadata that disagrees
  with the manifest; missing and unexpected documents; an existing T101 document; future documents valid under
  the Phase A schema; alternative pathways resolving to active programmes in the planned state; a missing
  `update_time` (no precondition possible).
- **Deterministic plan** in manifest order: UPDATE (metadata, plus M101's title), NO CHANGE (already migrated),
  CREATE T101 (BLOCKED while incomplete) and ARCHIVE Science and Arts (`status` only). Document IDs changed: 0;
  deletions: 0. `application_intakes` is never set for existing programmes.
- **Exit codes:** 0 = no conflicts and T101 complete (nothing is written even then); 1 = blocked (conflicts or
  T101 incomplete) or the programmes could not be read; 2 = refused (arguments, environment, manifest or
  connection).
- Against today's 35 documents the plan is: 34 UPDATE (one title change), 1 CREATE blocked, 1 ARCHIVE,
  0 conflicts; planned state 34 active + 1 archived; **FULL MIGRATION: BLOCKED** by T101.

**M4-3D4B (2 Dec 2026): the same planner, extended to the reviewed catalogue — still read-only.** Planner version
`M4-3D4B.1`; one planner, no second implementation; `--apply` and every unknown argument refused before anything is
read; no executor.

- **Inputs** (all read-only):
  - the manifest;
  - the reviewed preparation artefact, read explicitly for planning only, and accepted only if its canonical
    fingerprint equals the manifest's `reviewed_catalogue.fingerprint_sha256`;
  - the T101 draft;
  - the runtime programme JSON as the **approved planning baseline** (what M4-2 imported);
  - the `programs` collection, read **twice** (before and after planning).
  - Neither preparation file can be imported: the importer's input path is fixed to the runtime JSON, it takes no
    path argument, and its preflight rejects both files.
- **Manifest reconciliation (minimal; identities, titles, actions and the archive unchanged):**
  - `intake_convention` (tokens `2027-JAN-FEB`, `2027-JUL`, `2027-OCT`; registration dates never derive tokens);
  - `expected_counts.application_intakes` (14 / 35 / 1) and `expected_counts.rule_states` (32 / 3 / 0 verified);
  - `reviewed_catalogue` (path, status `PREPARATION - NOT FOR IMPORT`, schema version 1, fingerprint method and
    SHA-256);
  - updated `approval` and `migration_actions` texts, and the T101 note.
  - Per-programme intakes are **not** duplicated in the manifest. The fingerprint binding and the identity
    cross-check stop the manifest and the artefact from disagreeing silently.
- **Reviewed-artefact validation (refusal before connecting):**
  - status and schema version;
  - exact coverage of the 35 manifest programmes, with unique codes and IDs;
  - identity (code, title, institute, level, action) and metadata equal to the manifest;
  - approved intake tokens in canonical order, with counts 14 / 35 / 1;
  - registration dates mapped exactly to each programme's intakes;
  - every eligibility object valid under the schema, provisional or incomplete only (never verified), with
    applicability unconfirmed for exactly its intakes and a consistent validation record;
  - 32 / 3 / 0 rule states;
  - the archive, the expected operations, the legacy-field policy, and the T101 proposal (NOT FOR IMPORT, same
    identity and intakes).
- **Approved field allowlist (existing documents):** `title` (approved rename, M101 only), `programme_code`,
  `institute`, `application_intakes`, `source_document`, `source_as_at`, `eligibility`. Everything else is
  preserved:
  - the six legacy eligibility fields, resources, descriptions, knowledge context, link, pathways and relationships;
  - unknown unrelated fields.
  - Each operation records the changed fields, the previous values (or "absent"), the preserved fields and the
    reviewed rule (revision, verification, applicability). Nothing is derived from the structured rules, and nothing
    is deleted.
  - The archive allowlist is `status` only.
  - **Registration dates are not migrated**, because the programme record contract has no field for them. If an
    interface ever needs them, the smallest compatible approach is an optional Phase A field mapping each of the
    document's intake tokens to an ISO date, validated against `application_intakes`, in a separate milestone.
- **Conflicts (blocking; never overwritten):**
  - missing or unexpected documents, or an existing T101;
  - missing legacy fields; invalid documents;
  - title, campuses, level or status mismatches;
  - a code held twice or by the wrong document;
  - existing metadata, intakes or **eligibility** that differ from the approved values (stored and reviewed
    revisions named);
  - structured eligibility on the programme to be archived;
  - a missing `update_time`; alternative pathways to archived or missing programmes;
  - **a collection that changed while the plan was produced** (stale plan).
  - An identical existing value is simply not rewritten.
- **Drift (blocking, reported separately):** any programme field, other than the title and status, that differs from
  the approved baseline record. Identity and status are checked against the manifest instead.
- **Plan output:**
  - The human-readable summary is the default.
  - `--json` prints the complete machine-readable plan to standard output; the planner writes no file. It contains:
    - the planner version and environment;
    - the manifest and reviewed fingerprints;
    - the before and after snapshot fingerprints (content, and update times) with counts;
    - the operation summary;
    - full field-level changes with previous values and preserved-field checks;
    - conflicts, drift, T101 blockers;
    - the projected intermediate and final states;
    - readiness;
    - `execution_preconditions`: project and emulator, reviewed and manifest fingerprints, expected document IDs,
      baseline content and update-time fingerprints, and the operation-set fingerprint.
  - It also carries a `plan_fingerprint` with no generation timestamp, so identical inputs give an identical plan.
- **Read-only dry run against the local emulator (2 Dec 2026):**
  - Command: from `backend/`, in a new PowerShell window with the four emulator variables of CLAUDE.md, run
    `.venv\Scripts\python.exe -m scripts.migrate_catalogue_2027_emulator`, then the same command with `--json`.
  - **Read:** 35 documents (35 active).
  - **Operations:** 34 UPDATE (1 title change), 1 ARCHIVE, 1 CREATE T101 **blocked** (four blockers), 0 deletions,
    0 document-ID changes.
  - **Findings:** 0 conflicts, 0 drift.
  - **Projected states:** intermediate 34 active + 1 archived = 35 documents; final target after a separately approved
    T101 creation 35 + 1 = 36.
  - **Snapshot unchanged:** content `47ed9e18…6983d7` and update times `25f7c86d…eaeb17`, identical before and after
    in both runs. The content fingerprint equals the one computed offline from the runtime JSON with status active,
    so the emulator holds exactly the approved baseline.
  - **Fingerprints:** plan `bbddbf73…67863e` (identical in both runs); reviewed artefact `f594a3dd…42a2b6`;
    manifest `a4f0ea30…873716`.
  - Exit code 1 (blocked by T101, as designed). **No write occurred.**
- **Readiness:** planning is complete for the 34 updates and the archive. **Execution is not ready:** no executor
  exists. M4-3D4C must implement and verify the preconditions above (refusing a stale or changed plan), perform only
  field-level updates of the listed fields, and receive explicit approval for the emulator run and the archive.
  T101 stays a blocked create. A successful planning run does not prove that execution would be safe.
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

The design below remains the target for the later, separately approved **execution** step. The M4-2 importer
stays create-only and is not changed. The execution step would:

- **Refuse anything but the emulator**: reuse the importer's environment checks (`ROUTE2UNIKL_FIREBASE_MODE`
  exactly `emulator`, project exactly `demo-route2unikl`, `FIRESTORE_EMULATOR_HOST` exactly `127.0.0.1:8080`,
  anonymous emulator credential verified after initialisation, no service-account key). Production and staging
  are refused before anything is contacted. No `--project` or host override exists.
- **Dry run by default**: read every `programs` document, compare it with the manifest and print the planned
  changes per programme ID, with no write.
- **Explicit confirmation to apply**: `--apply --confirm-project demo-route2unikl`, plus
  `--manifest-version 1` matching the file.
- **Preconditions**: before writing, every existing document must have the manifest's `current_title`,
  `level` and `campuses`, and no other document may already carry a manifest `programme_code`. Any mismatch
  refuses the whole run.
- **Concurrency protection**: apply all changes in one Firestore **transaction** that re-reads each document and
  writes with `update()` (never `set()`), so a document changed since the dry run aborts the transaction.
  Creating T101 uses `create()`, which fails if the ID exists.
- **Idempotent**: a second run finds nothing to do and writes nothing.
- **Never deletes**, never changes a document ID, and changes only the M4-3D4B allowlist (`title` for M101, the
  2027 metadata, `application_intakes`, `eligibility`) and `status` for the archive; refuses a plan whose
  `execution_preconditions` no longer hold.
- **Post-check (read-only)**: 35 active (34 until T101 is verified) + 1 archived, 35 unique codes, every
  document valid, every active alternative pathway resolving to an active programme.

### 4.9 M4-3D4C.1 executor (implemented and tested offline; NOT run)

**Status (3 Dec 2026): implemented and offline-tested; committed as `5052568`. Its first and only authorised run
(M4-3D4C.2, section 4.10) was rejected by the emulator, and nothing was applied.** A
separate module, [backend/scripts/execute_catalogue_2027_emulator.py](../backend/scripts/execute_catalogue_2027_emulator.py)
(version `M4-3D4C.1`). The planner gained no execution mode.

**Binding to the approval (independent of the plan file's own checksums).**

- The module carries the approved values as constants (`APPROVED`): the plan, reviewed-artefact, manifest,
  baseline-content, baseline-update-time and operation-set fingerprints, the saved plan file's SHA-256, the planner
  version, the source checkpoint `1774de4`, and the 35 approved document IDs with their baseline update time
  `2026-12-01T01:27:42.837264+00:00`.
- The saved plan file must have the approved raw SHA-256. Its **complete content** must also equal the plan
  **rebuilt** from the committed manifest, reviewed artefact, runtime baseline and T101 draft, using the planner's
  own functions with the approved update times.
- On top of that, the operations are checked explicitly:
  - exactly 34 UPDATE and 1 ARCHIVE, across 35 unique approved IDs;
  - every change within the allowlist; the title changes for M101 only; the archive changes `status` only;
  - eligibility and intakes equal to the reviewed artefact; rules provisional or incomplete only; preconditions equal
    to the approved times;
  - T101 a blocked create with no changes; no other kind; no conflicts or drift.
- A modified plan is rejected even if its counts are unchanged and its own fingerprints are recomputed. If the T101
  draft were ever unblocked, the executor refuses: it never creates documents.
- Offline evidence (3 Dec 2026): the saved plan validates (`check_passed`; 34 updates, 1 archive, 0 creates,
  0 deletions). The expected post-migration content fingerprint is
  `37c8d15065949dd5c6dcc11fb848c496fbba6baefc81be66c710511123c0ce70`.

**Command interface** (from `backend/`; no `--force`, bypass, ignore-conflict, retry or accept-stale option exists):

- `--plan PLAN --offline`: validates the plan file only. Local files; no environment, Firebase or database.
- `--plan PLAN` (default, non-mutating): also verifies the environment, connects and reads `programs` to report
  whether the approved baseline is exactly present. No backup, no write.
- `--plan PLAN --execute --approve-plan-fingerprint <fingerprint> --confirm-project demo-route2unikl --backup-dir
  <absolute directory outside the repository>`: the only write path.

**Command that would execute the migration retry — NOT AUTHORISED TO RUN YET** (the corrected plan, section 4.11;
only after the owner separately authorises one retry and the preconditions below are met; the M4-3D4B plan is
rejected permanently):

```powershell
# NOT AUTHORISED TO RUN YET. From backend/, in a new PowerShell window, with competing programme writers stopped.
$env:ROUTE2UNIKL_FIREBASE_MODE = 'emulator'
$env:ROUTE2UNIKL_EMULATOR_PROJECT_ID = 'demo-route2unikl'
$env:FIREBASE_AUTH_EMULATOR_HOST = '127.0.0.1:9099'
$env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8080'
.venv\Scripts\python.exe -m scripts.execute_catalogue_2027_emulator `
    --plan <evidence folder>\M4-3D4C-R1\m4-3d4c-r1_emulator_plan.json --execute `
    --approve-plan-fingerprint 589add11f94b18e036a747f10560b3c52498dd9497003067eb76abb60600af01 `
    --confirm-project demo-route2unikl --backup-dir <evidence folder>\M4-3D4C-R2
```

**Execution sequence** (each step fail-closed; nothing is written before step 5):

1. **Arguments, approval and environment.** These are checked before any file, Firebase or database access. The
   planner's guard applies: mode exactly `emulator`, project exactly `demo-route2unikl`, Firestore `127.0.0.1:8080`,
   Auth `127.0.0.1:9099`, no credentials or conflicting project or staging variables.
2. **Plan validation**, offline.
3. **Connection and target check.** The connection goes through `core/firebase.py`. The **client itself** must report
   project `demo-route2unikl` and emulator host `127.0.0.1:8080`.
4. **Fresh baseline verification.** The whole `programs` collection is read.
   - Required: exactly the 35 approved IDs, all active, no T101, content and update-time fingerprints equal to the
     approved ones, and no extra nanoseconds beyond the recorded microseconds.
   - The planner, run on this fresh read, must produce exactly the approved operations.
   - A document changed and then restored still has a different update time, so it is stale.
   - A database already in the exact expected post-state is classified as already migrated, and the plan is not
     applied again.
   - A stale plan is never regenerated or accepted automatically.
5. **Backup** in `--backup-dir`, which must be an absolute path outside the Git working tree, written before any
   write.
   - Format `route2unikl-programs-backup/1`, containing:
     - project, emulator host, collection;
     - content and update-time fingerprints;
     - the approved plan, manifest and reviewed fingerprints, and the source checkpoint;
     - the creation time;
     - every document ID with its update time (RFC 3339 with nanoseconds, and the planner's ISO form);
     - the complete contents, in a **type-tagged lossless encoding**: null, bool, int, float (including NaN and
       infinity), string, bytes, array, map, timestamp with nanoseconds, geopoint, reference.
   - Written atomically and never overwritten: a fully written and synced temporary file is hard-linked to a new
     name. The file is then **read back** and must reproduce the IDs, every document, the update times and both
     fingerprints.
   - Any backup failure stops the run.
   - Only `programs` is read; never student, user or credential data.
6. **One WriteBatch** with 35 field-level `update()` calls, each with `write_option(last_update_time=...)`.
   - The precondition is the exact SDK timestamp just read (full precision); there is no existence-only
     precondition, no `set`, `create` or `delete`, no BulkWriter, and no second batch.
   - Before the commit, the executor checks:
     - exactly 35 queued updates, on the authorised IDs in plan order;
     - the fields exactly equal to the approved changes;
     - every precondition attached;
     - each encoded write is a field-level update whose mask lists only the approved fields (a whole-map replacement
       of `eligibility`) and that carries an update-time precondition;
     - the request is under 9 MiB and 500 writes.
   - A final re-read must still match the verified snapshot.
7. **One commit**, `commit(retry=None, timeout=60)` (google-cloud-firestore 2.34.1: `retry=None` disables the SDK
   retry policy).
   - These errors are **definitive rejections**: `FailedPrecondition`, `InvalidArgument`, `PermissionDenied`,
     `NotFound`, `AlreadyExists`, `Unauthenticated`, `OutOfRange`. The batch is atomic, so nothing was applied.
   - A timeout, lost acknowledgement or any other error is an **unknown outcome**. It is never retried.
   - Update-time preconditions protect the 35 documents but cannot stop another client from *creating* a document,
     so the run requires competing programme writers to be stopped. Verification is collection-wide.
8. **Read-only verification.**
   - The expected post-state is built offline: the baseline plus the 34 approved field changes plus the
     `status`-only archive.
   - The whole collection is compared with it: exactly 35 documents (34 active, 1 archived), the same IDs, no T101,
     every changed and preserved field exact, all 34 eligibility objects valid, and the post-state content
     fingerprint.
   - The update times and write results are recorded. An acknowledged commit alone is never treated as success.

**Outcomes** (JSON on standard output, and an execution record next to the backup that is never overwritten):

| Outcome | Meaning |
|---|---|
| `validation_rejected` | A check failed before any write |
| `stale_plan` | The database is not the approved baseline (including already migrated) |
| `backup_failed` | The backup could not be written or verified |
| `commit_rejected` | The server rejected the batch |
| `committed_verified` | Committed, and the post-state verified |
| `committed_verification_failed` | Committed, but the post-state did not verify |
| `commit_outcome_unknown` | The commit's result is not known |
| `check_passed` | The offline or default check passed |

Database states: `original_baseline`, `expected_post_state`, `divergent`, `unavailable`, `not_read`.

Exit codes: 0 = check passed, or committed and verified; 1 = refused, stale or rejected; 2 = manual reconciliation
needed (unknown outcome, failed verification, or a divergent state after a write attempt).

**Manual recovery** (never automatic; any rollback needs separate owner authorisation):

1. Keep the backup and the execution record. Stop and do not re-run the executor.
2. Use the read-only default mode (or the planner) to classify the state:
   - **`expected_post_state`**: the migration is complete; record it and verify the pages.
   - **`original_baseline`**: nothing was applied; investigate the cause, then a fresh approval is needed.
   - **`divergent`**: compare the live documents with the backup and the expected post-state, and report to the owner.
3. A rollback, if authorised, restores only the 35 documents, field by field, from the verified backup, with
   update-time preconditions taken from the current read, in one batch. It needs its own reviewed plan and approval.
   The executor contains no restore operation.

**Offline test evidence.**

- New `tests/test_catalogue_executor.py`: 46 tests.
  - **Fakes:** in-memory fakes with no set, create or delete.
  - **Real SDK:** a REAL `WriteBatch` is built on an offline client, the commit RPC is intercepted, and the test
    checks the update masks, the nanosecond preconditions, `retry=None` and a single call.
- Executor source mutations: 24 of 25 detected. The 25th, removing the upfront existence check, is equivalent: the
  hard link already refuses to overwrite, and the non-equivalent overwrite variant is detected.
- Isolation module count 25 → 26.
- These tests do not prove the emulator's atomicity, which only the approved M4-3D4C.2 run can show.

**Prerequisites for M4-3D4C.2 (actual emulator execution, separately approved):**

- explicit owner approval of the run and the archive;
- competing programme writers stopped (backend, seeders, importer, admin pages);
- the emulator running for `demo-route2unikl` with the approved baseline still present (confirmed first with the
  read-only default mode);
- an evidence folder outside the repository for the backup;
- the owner's verification of the result.

T101 stays blocked. Structured recommendations stay inactive.

### 4.10 M4-3D4C.2 authorised emulator run (3 Dec 2026): COMMIT REJECTED, NOTHING APPLIED

The owner authorised one execution of the approved plan against the local emulator (34 updates, the status-only
archive, one atomic commit attempt). The committed executor (`5052568`) was used unchanged.

| Step | Result |
|---|---|
| Prerequisites | HEAD `5052568`; executor, planner, manifest, reviewed artefact, T101 draft and runtime JSON identical to the committed blobs; saved M4-3D4B evidence byte-identical; only the emulator processes running (no backend, Vite, Emulator UI, importer, seeder or other writer); new backup folder outside the repository; no earlier attempt |
| Offline check | `check_passed` (34 updates, 1 archive, 0 creates, 0 deletions); expected post-state content fingerprint `37c8d15065949dd5c6dcc11fb848c496fbba6baefc81be66c710511123c0ce70` |
| Read-only baseline check | `check_passed`, `original_baseline` (35 approved active documents, no T101, approved content and update-time fingerprints) |
| Backup | Written outside the repository and verified by read-back before the commit; offline re-verification: 35 documents, content `47ed9e18…6983d7` and update times `25f7c86d…eaeb17` equal the approved baseline; file SHA-256 `4e1dcfb12bcd5703c67057f30aa2a88b79cc51471c2b8b958f6ca4c2ad6c70cd` |
| Commit | **Exactly one** batch commit of 35 field-level updates with update-time preconditions: **rejected, `InvalidArgument`** |
| Reconciliation | Read-only, immediately after: `original_baseline`; update times unchanged (`2026-12-01T01:27:42.837264+00:00`); a later read-only check gave `check_passed`, `original_baseline`, with output byte-identical to the pre-execution check |
| Outcome | `commit_rejected`; **database unchanged**; no retry, no rollback, no other write |

**Cause (genuine data defect).** The emulator log for the commit (03:22:29Z) says *"Property eligibility contains an
invalid nested entity"*, caused by *"Nested arrays are not allowed"*.

- **Where:** T07's reviewed eligibility (`pathways[0].requirements[1].any_of`) stores its three science alternatives
  as an **array of arrays**. This is the schema version 1 `any_of` shape, and it is the only such value among the 35
  objects.
- **Why the whole batch failed:** Firestore cannot store an array directly inside an array, and the batch is atomic.
- **Why it wasn't caught earlier:** the Firestore client library does not check this, and the offline tests and fakes
  could not detect a server-side storage rule.
- **The approved plan as it stands:** it can never succeed. It must not be retried.

**Remediation options (not implemented; each needs separate review and approval):**

1. **Data-only fix for T07 (smallest).** Express T07's three science alternatives as three separate SPM pathways (each
   carrying the complete five-credit rule) instead of one `any_of` requirement, as eligibility revision 2.
   - This is semantically equivalent: the evaluator already selects the best of several pathways.
   - The academic requirements do not change, and the T07 expected-outcome tests would be re-run.
   - It changes the reviewed artefact's fingerprint, so it needs:
     - a re-bound manifest;
     - a new read-only plan and dry run;
     - updated executor approval constants;
     - a new owner approval and a new run.
2. **Prevention, recommended with either fix.** A Firestore storability check (no array directly inside an array;
   valid map keys) in the reviewed-artefact validation and in the executor's pre-commit checks, so the problem is found
   offline. The executor's record should also keep the server's error message, not only its type.
3. **Durable schema fix (larger).** Change the stored shape of `any_of` (each alternative as an object holding its
   groups) in a schema version change with evaluator and test updates. As it stands, the schema version 1 `any_of`
   shape cannot be stored in Firestore at all.

**State after M4-3D4C.2:**

- **Catalogue unchanged:** `programs` still holds the approved baseline (35 active, 0 archived, no T101, no structured
  eligibility, no 2027 metadata), and the 2027 catalogue is **not** migrated.
- **Evidence:** the backup, execution record, check outputs, log excerpt and an evidence summary are kept outside the
  repository, next to the M4-3D4B evidence.
- **Unchanged blockers:** T101 stays blocked, structured recommendations stay inactive, and E3/E4 stay open in the live
  application.

### 4.11 M4-3D4C-R1 Firestore storage remediation (3 Dec 2026): corrected plan AWAITING OWNER APPROVAL

**Status:** remediation committed as `61676fda1c9fbf37398b485cd316d28f447446d7`. A strictly read-only dry run has been done. The corrected
plan was **approved by the owner for executor binding** and is bound in the executor (next commit). **Nothing has
been written, the migration has not been retried, and the retry is NOT authorised.**

**The rejected plan stays rejected.**

- The M4-3D4B plan (`bbddbf73340f03cc209d7c0990f4962dece3b5a2bea23de6bc193145a467863e`) failed in M4-3D4C.2 (section
  4.10). It must never be executed again, and its evidence is kept unchanged.
- The executor now carries it only as `REJECTED_PLAN`. Any plan file, plan fingerprint, operation set or approval that
  names it is refused.
- Until the binding commit, no plan was approved (`APPROVED = None`) and every mode refused. Since then `APPROVED`
  holds only the corrected plan below; without an approval every mode still refuses.
- The database was already at the original baseline, so the backup was **not** restored.

**Root cause:** T07's eligibility had an array of arrays (`any_of`) at
`eligibility.pathways[0].requirements[1].any_of[0..2]`. Firestore refuses it: *"Nested arrays are not allowed"*.

**Correction (T07 only, revision 1 → 2).**

- **What changed:** the single pathway `T07-SPM` with a "Science subjects" any-of became three complete pathways:
  - `T07-SPM-BIO-CHEM`: Biology or Chemistry credit;
  - `T07-SPM-PHYSICS-BIOLOGY`: Physics credit, and Biology pass as a non-exclusive group, exactly as before;
  - `T07-SPM-SCIENCE`: Sains credit, with the General Science and Applied Science references.
- **What each pathway keeps unchanged:** the Bahasa Melayu credit, the Mathematics or Additional Mathematics credit
  (with its substitution), the two other distinct credits, the English pass, five credits minimum, the medical
  condition, sources, interpretations, the provisional verification and the unconfirmed applicability.
- **Scope:** this is a storage representation correction, not a new academic requirement. The other 34 rule objects
  are byte-identical: undoing the three documented changes reproduces the original artefact fingerprint
  `f594a3dd…42a2b6`.

**Logical equivalence**, checked with the existing evaluator in `tests/test_t07_storage_equivalence.py`:

- **25 hand-written boundary cases:** identical decisions and explanation codes. They cover:
  - Biology, Chemistry, and Physics with Biology D, E, G or missing;
  - Sains, and the Additional Mathematics substitution;
  - four versus five credits, and a Biology pass that never counts as a credit slot;
  - the BM, English and Sejarah boundaries;
  - the historical Applied Science, the pending General Science alias, and invalid grades;
  - an incomplete profile, and unsupported qualifications.
- **Duplicates, intake applicability and recommendation buckets:** identical.
- **4,000 clean, complete generated profiles:** fully identical.
- **6,000 noisy generated profiles:** no eligibility decision differs; matches, definitive *not met*, positive claims,
  conditions and bridging are always equal.
- **Documented difference:** a rare case (133 of 20,000 noisy profiles in the analysis) where a profile with **both**
  an invalid grade **and** missing data switches from *insufficient information* to *invalid information*. Both are
  "cannot decide yet" outcomes in the same recommendation bucket.
  - Cause: the evaluator reports, within one pathway, the data problem that alone could unlock it, but across pathways
    it ranks *invalid* above *insufficient*.
  - Pathway IDs and the explanatory detail of the selected pathway differ by design.
  - Changing this would need an evaluator change (not in scope).

**Owner decision (3 Dec 2026):** the diagnostic difference is **accepted as a documented limitation**. It cannot produce an inappropriate positive recommendation: the recommendation layer recommends only the three match outcomes, and both *invalid information* and *insufficient information* are excluded and require student correction. Diagnostic consistency is a future **M4-4 student-validation** consideration, not a migration blocker. The evaluator and schema stay unchanged. The replacement plan was approved for executor binding (a separate commit); the migration itself is still not authorised.

**Firestore storage validation** (`backend/services/firestore_storage.py`, separate from the academic schema).

- **What it checks:**
  - arrays directly inside arrays, at any depth, with exact field paths (arrays inside maps inside arrays are allowed);
  - supported value types for programme data, and the 64-bit integer range;
  - field names: not empty, not `__…__`, at most 1,500 bytes;
  - string and bytes sizes, a nesting depth of at most 20, and the documented document-size formula.
- **Not covered:** index-entry limits, rate limits and document-ID rules.
- **Where it is applied:**
  - every reviewed rule and the T101 proposed document (planner refusal before connecting);
  - every update payload and projected document (a blocking planner conflict, never "safe");
  - every executor payload and the whole expected post-state, both before connecting and again before the batch is
    built;
  - each queued update;
  - the importer's preflight.

**Server error evidence.** A rejected commit now records the exception type, the server status code (for example
`INVALID_ARGUMENT`) and the server message. The message has credential-like values redacted and control characters
removed, and is limited to 500 characters. The classification, the single attempt, the absence of retry and rollback,
and read-only reconciliation are unchanged.

**Read-only dry run** (corrected planner `M4-3D4B.2`, 3 Dec 2026; only the emulator processes running):

- 35 documents read (35 active). Content `47ed9e18…6983d7` and update times `25f7c86d…eaeb17` were unchanged before and
  after, and equal to the original baseline.
- Operations: 34 UPDATE (M101 title; T07 revision 2), 1 ARCHIVE, 1 CREATE T101 blocked (four blockers), 0 deletions,
  0 conflicts, 0 drift, 0 storage problems.
- The saved plan equals the plan rebuilt from the committed sources.
- Expected post-state:
  - 35 documents (34 active, 1 archived);
  - 34 valid eligibility objects: 31 provisional, 3 incomplete, 0 verified;
  - active intakes Jan/Feb 13, July 34, October 1 (U03 only);
  - T101 absent.
- Evidence: a `migration-evidence/M4-3D4C-R1/` folder next to the working tree, holding the plan, the summary,
  `EVIDENCE.txt` and the proposed binding. The M4-3D4B and M4-3D4C evidence is unchanged.

**Replacement approval binding: APPROVED by the owner for executor binding (3 Dec 2026) and BOUND in the executor.**
The executor's `APPROVED` holds exactly these values, planner version `M4-3D4B.2`, the 35 baseline update times
(`BASELINE_UPDATE_TIMES`), the expected post-state fingerprint (now also enforced), and the remediation commit
`61676fda1c9fbf37398b485cd316d28f447446d7` as the source checkpoint. Executor version `M4-3D4C-R1.1`. **Binding is not authorisation to
run:** the retry needs the owner's separate authorisation and the explicit `--execute` arguments.

<!-- M4-3D4C-R1 PROPOSED REPLACEMENT BINDING -->
- `plan_fingerprint`: `589add11f94b18e036a747f10560b3c52498dd9497003067eb76abb60600af01`
- `plan_file_sha256`: `a7da96266a886797bc7ec0b42a761d141032d378a7c9ceb25e6eadaf2f85dc64`
- `reviewed_fingerprint`: `ed9ede0f160db2272d5792ecfbf9147eaebcaaba76e2627d3ada0e81fac9cef3`
- `manifest_fingerprint`: `a87f5cc94875a94171d6595d4090ec9cf20be6942528b97ff576eaa02064e229`
- `baseline_content_fingerprint`: `47ed9e182d2417438335e45e532e95f4dc9d52184a8a97bea3d51c12516983d7`
- `baseline_version_fingerprint`: `25f7c86d96cf1c3cf3d264eb32267102b85f8a44a0273e8af3750ae036eaeb17`
- `operation_set_fingerprint`: `24cf1d1c71358439d7f751d86482fc323389d5edf6c28203ed97b28355c1b5b6`
- `expected_post_fingerprint`: `b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8`
<!-- END PROPOSED BINDING -->

Tests prove that the committed sources reproduce exactly these values and that the executor holds exactly these
values. The saved corrected plan passes `--offline` with the real binding (`check_passed`, expected post-state
`b2c34399…9fd8`). A modified plan, a wrong approval fingerprint, a wrong expected post-state and the rejected
M4-3D4B plan are refused. There is no bypass and no accept-any-plan option.

### 4.12 M4-3D4C-R2 authorised corrected emulator migration (3 Dec 2026): COMMITTED AND VERIFIED

The owner authorised one execution of the corrected, approved plan (section 4.11) against the local emulator, including
the status-only archive. The committed executor (`M4-3D4C-R1.1`, HEAD `943ca07`) was used unchanged.

- **Commits:** remediation `61676fda1c9fbf37398b485cd316d28f447446d7`; approval binding
  `943ca07282578820c788c3fae2214a420bf73783`.
- **Before the run (all passed):**
  - sources byte-identical to the committed blobs;
  - the saved corrected plan matching every approved fingerprint;
  - earlier evidence unchanged;
  - only the emulator processes running;
  - a new backup folder outside the repository; no earlier R2 attempt.
- **Offline check:** `check_passed`. No storage problem in T07 revision 2, any of the 35 reviewed rules, the 35
  payloads or the expected post-state. The rejected M4-3D4B plan is still refused.
- **Read-only baseline check:** `check_passed` / `original_baseline` (35 active, 0 archived, no T101, approved content
  and update-time fingerprints, operations equal to the approved set).
- **Backup:** written outside the repository and verified by read-back **before** the commit (35 documents; decoded
  fingerprints equal the approved baseline).
- **Commit:** **exactly one** atomic `WriteBatch` of 35 field-level updates with update-time preconditions, giving
  **`committed_verified`** with database state **`expected_post_state`**. All 35 write results share the commit time
  `2026-12-03T04:31:08.342582Z`. No retry and no rollback.

**Fingerprints**

| | Content | Update times |
|---|---|---|
| Before | `47ed9e182d2417438335e45e532e95f4dc9d52184a8a97bea3d51c12516983d7` | `25f7c86d96cf1c3cf3d264eb32267102b85f8a44a0273e8af3750ae036eaeb17` |
| After | `b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8` (exactly the approved expected post-state) | `d78bb5458b5b80d4d5059c8132605b5099837c2a65e27553583b8f7c580ea82b` |

**Independent read-only verification**, a complete field-level comparison of every live document with the verified
backup and the approved changes (problems: none):

- **Documents:** 35 (34 active, 1 archived: Foundation in Science and Arts, `status` only); the document IDs are
  unchanged; no deletion; T101 absent.
- **Eligibility:** 34 objects, all valid under the schema and the storage validator: 31 provisional, 3 incomplete
  (U50, C50, H50), 0 verified.
- **T07:** revision 2, with pathways `T07-SPM-BIO-CHEM`, `T07-SPM-PHYSICS-BIOLOGY` and `T07-SPM-SCIENCE`, and no nested
  arrays.
- **Identities:** M101 is titled *Diploma of Engineering Technology in Aircraft Maintenance* with code `M101`; U52 keeps
  its identity (Foundation in Creative Art and Design, MIDI); D50 and D51 are still separate documents.
- **Active intakes:** `2027-JAN-FEB` 13, `2027-JUL` 34, `2027-OCT` 1 (U03 only).
- **Preservation:** 206 changed-field checks and 663 preserved-field checks pass. The legacy eligibility fields,
  resources, relationships, pathways and knowledge context are unchanged, and no unrelated field changed.
- **Re-execution:** a later read-only executor check reports `stale_plan` / `expected_post_state`, so the plan is not
  applied again.

**Evidence:** a `migration-evidence/M4-3D4C-R2/` folder next to the working tree, outside the repository. It holds the
check outputs, the backup (SHA-256 `643b7b322655db893055175e7889e6f5d8d59da2339c9873c9599541794c04ea`), the execution
record (`6bbe610e7b90102801532049ac2bb2c9a1a45c1ae95e879961944f499102957d`), the field verification and `EVIDENCE.txt`.

**State now:** the local emulator holds the migrated 2027 catalogue.

- **T101:** still blocked: its creation needs the legacy-recommender exclusion, accurate link labelling, the owner's
  acceptance of the record, and a separately approved migration.
- **Structured recommendations:** still inactive. The **live activation blockers** remain:
  - review-only MIMET-2 pathways, and non-exhaustive subject-list uncertainty;
  - `other_routes` in responses, and unranked admissions-review candidates;
  - collection of qualification, exam year, profile completeness and intended intake (M4-4 and a rules change);
  - the T101 gate and labelling;
  - the E3/E4 cut-over, and `rag_orchestrator.py` programme IDs;
  - owner verification.
- **Not done:** no production or staging change; no ChromaDB re-index; the runtime JSON is unchanged.

### 4.13 M4-3D5 read-only validation of the migrated emulator catalogue (3 Dec 2026): PASSED, COMMITTED as `5727af6`

The R2 documentation is committed as `ddbe2d593cced038b993c8bdd0ca17065fbc9363`. M4-3D5 checked the migrated catalogue in the
running local emulator, reading the actual Firestore documents (never the reviewed JSON artefact) with synthetic SPM
profiles only. It wrote nothing, activated no endpoint and called no AI provider.

**Module:** `backend/integration_tests/test_migrated_catalogue_emulator.py` (emulator integration package; refuses to
run unless the emulator variables and a `demo-` project are set). Result: **15 tests, `OK`**. Run it with:

```powershell
# From backend/, against the already running local emulator (demo-route2unikl). Read-only.
$env:ROUTE2UNIKL_FIREBASE_MODE = 'emulator'
$env:ROUTE2UNIKL_EMULATOR_PROJECT_ID = 'demo-route2unikl'
$env:GCLOUD_PROJECT = 'demo-route2unikl'
$env:FIREBASE_AUTH_EMULATOR_HOST = '127.0.0.1:9099'
$env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8080'
.venv\Scripts\python.exe -u -m unittest integration_tests.test_migrated_catalogue_emulator -v
```

**Database integrity**

| | Content | Update times | Documents |
|---|---|---|---|
| Before | `b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8` | `d78bb5458b5b80d4d5059c8132605b5099837c2a65e27553583b8f7c580ea82b` | 35 (34 active, 1 archived) |
| After | identical | identical | identical |

The module uses only `stream()` reads, and a source test proves it contains no write call. **Zero database writes.**

**What was checked (all passed):**

- **Stored state:** 34 schema- and storage-valid eligibility objects (31 provisional, 3 incomplete: U50, C50, H50);
  the stored rules equal the reviewed artefact; T07 is revision 2; intakes Jan/Feb 13, July 34, October 1 (U03 only).
- **Repository retrieval** (`services/program_repository.py` against the emulator):
  - the default listing gives 34 active programmes, without `eligibility`;
  - the legacy public fields equal the stored ones;
  - `include_eligibility=True` exposes the rules;
  - `include_archived=True` gives 35;
  - `get_program` returns M101 (new title and code) and U52 (MIDI identity);
  - T101 and the archived programme raise `ProgramNotFound`;
  - D50 and D51 are separate documents;
  - no unknown field reaches the public output.
- **Programme rules:** all 161 hand-written scenarios of the reviewed catalogue give the expected outcome on the
  **stored** rules. The targeted checks:
  - D50/D51 grade B;
  - T07's three pathways, plus the Biology grade-G failure;
  - D01/D04, D05 (conditional), D06/T05, R03/R04 (conditional), A511, U03 (the only October programme), M101 and U52;
  - U50/C50/H50 never recommended (incomplete).
- **Recommendation matrix (18 synthetic profiles):** in every case the actual eligible set and the
  `recommendation_status` equal the hand-written expectation. In every case:
  - Top 3 at most three; conditional alternatives listed separately; nothing incomplete or archived;
  - the claim stays provisional; IDs, titles and institutes match Firestore;
  - every recommended programme offers the selected intake; ranking is deterministic.

| Profile | Eligible | Top 3 | Conditional | Status |
|---|---|---|---|---|
| Strong science, July | 31 | A04, C06, C04 | T07, D05, R04 | final |
| Strong science, Jan/Feb | 12 | Q02, R05, B02 | D05, R03 | final |
| Strong science, October | 1 | U03 | — | final |
| Business/arts, July | 9 | A04, Q02, A01 | — | final |
| Computing interest, July | 9 | A52, A01, R05 | — | final |
| Engineering, July | 17 | C06, C04, A01 | — | final |
| Maths + Physics only, July / October | 10 / 1 | C06, C04, B02 / U03 | — | final |
| No credits; failed BM; failed Sejarah | 0 | — | — | final |
| Incomplete profile; invalid BM grade; conflicting duplicate Mathematics | 0 | — | — | preliminary |
| SVM; SPM 2019; invalid intake | 0 | — | — | not_available |
| No intake selected | 31 | as strong science, July | as strong science, July | preliminary |

- **Untrusted assessments:** none, demo, self-reported, malformed and unavailable assessments never add an
  assessment score.
- **Legacy recommender:** still works on the migrated documents and exposes no `eligibility`.

**Recommendation-quality findings (existing design, not migration defects; for M4-4):**

1. **Alphabetical Top 3 when nothing distinguishes programmes.** The academic component is student-wide, so with no
   interests and no trusted assessment every eligible programme gets the same score, and the tie-break (title) decides
   the Top 3 (for example, "Diploma in Animation" first for a strong science student).
2. **Coarse interest matching** (`evaluate_interest_match`): the real interest cards
   (`frontend/src/pages/user/ProfileIngestion.jsx`) send exact category names, which score 98 for that category. A STEM
   keyword crossover then gives 75 to nearly every other technical category, including Health & Medical Sciences
   ("science"). For example, a Computing interest ranks R05 Maritime Management third. Free text that is not a category
   name (for example, "Business") matches nothing and leaves a tie.
3. **Recommendation for M4-4:** require at least one interest card, or show an unranked eligible list when there is no
   distinguishing signal; review the interest matcher; use only server-validated assessments.

**Known limitations (unchanged, already documented):**

- R03 MIMET bridging: reported as `ACADEMIC_REQUIREMENTS_NOT_MET`, with the disputed bridging route kept in
  `other_routes`. It is an unresolved alternative pathway, not a definitive ineligibility.
- Non-exhaustive subject groups; `other_routes` is not in the `recommend()` response.
- T101 is blocked.
- Qualification, exam year, profile completeness and intake are not collected yet.
- E3/E4 remain in the live path; the runtime JSON and `rag_orchestrator.py` programme IDs are still used.

**No new defect was found.**

**Emulator persistence:**

- `firebase.json` has no import or export settings.
- The running emulator was started with the documented `--only auth,firestore --project demo-route2unikl`, without
  `--import` or `--export-on-exit`.
- **The migrated catalogue therefore exists only in memory** and is lost when the emulator stops.
- Options, each needing separate approval:
  - `firebase emulators:export`. It also exports Auth users and the other collections, so it needs approval as a data
    export.
  - A later restart with `--import`/`--export-on-exit`.
  - Reconstruction from a programmes-only snapshot of the migrated state. Repeating the M4-2 import and the R2
    executor does **not** work as-is: the executor is bound to the original import's update times and refuses a
    re-imported baseline as divergent (stale).

**Evidence:** `migration-evidence/M4-3D5/` outside the repository (validation run and recommendation matrix with
before/after fingerprints). Earlier evidence is unchanged.

### 4.14 Post-migration programmes snapshot and emulator persistence (3 Dec 2026): SNAPSHOT SAVED AND ACCEPTED; RESTORED (Admin Batch 3)

> **Update (3 Dec 2026, owner-authorised):** restored to the local emulator with `backend/scripts/restore_programs_snapshot_emulator.py`;
> content fingerprint `b2c34399…9fd8` reproduced exactly; new update-time fingerprint `eaef945d…ff13` recorded as
> restoration evidence; native persistence configured (PROJECT_STATUS.md section 8 AN). The original evidence is unchanged.

M4-3D5 is committed as `5727af6864c041f47fc531833bb7db8fb867ca6b`. The owner authorised a read-only, programmes-only snapshot of the
migrated `programs` collection, because the running emulator has no import or export persistence.

**Snapshot (taken once, read-only):**

- **Location:** a new `migration-evidence/M4-3D5-SNAPSHOT/` folder next to the working tree, outside the repository.
  It holds `programs-migrated-snapshot-20261203T051449982195Z.json` (666,184 bytes, SHA-256 `d11a7ff015db4ebc…b6904726`),
  `SHA256SUMS.txt` and a copy of the read-only script that took it. No earlier evidence was touched.
- **Method:**
  - the planner's emulator checks, reads and fingerprints;
  - the executor's lossless type-tagged `encode_value`;
  - its never-overwriting atomic file write.
  It read only `programs`, and confirmed that no programme document has a subcollection (the 118 resources are the
  `preparatory_guideline` field).
- **Contents:** all 35 documents with their exact IDs and value types (map, array, string, int and bool; no float,
  timestamp or reference values). Each document keeps its original update time (RFC 3339) as evidence.
- **Verification:**
  - read back and decoded; every document reproduces exactly;
  - content fingerprint `b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8`, also when computed without
    update times;
  - recorded update-time fingerprint `d78bb5458b5b80d4d5059c8132605b5099837c2a65e27553583b8f7c580ea82b`;
  - 35 documents (34 active, 1 archived); T101 absent; 34 eligibility objects (31 provisional, 3 incomplete); no
    schema or storage error.
- **Database:** content and update-time fingerprints were identical before and after, so nothing was written.

**Two fingerprints, two meanings:**

- The **content fingerprint** covers document IDs and data. A faithful restore must reproduce it exactly.
- The **update-time fingerprint** covers the server-generated update times of the original commit
  (`2026-12-03T04:31:08.342582Z`). It is evidence only. **A restored collection gets new update times**, so its
  update-time fingerprint will differ.

**Smallest supported recovery (not performed; needs separate approval, and the restore tool does not exist yet):**

1. Start the emulator for `demo-route2unikl` and confirm that `programs` is empty.
2. Verify the snapshot against `SHA256SUMS.txt` and recompute its content fingerprint.
3. Use a small, reviewed restore script that:
   - reuses the planner's emulator checks and the executor's `decode_value`;
   - refuses a non-empty collection;
   - creates the 35 documents with their original IDs in one create-only atomic batch (the M4-2 importer's pattern);
   - reads them back and requires content fingerprint `b2c34399…9fd8`.
4. Record the new update-time fingerprint. The M4-3D5 module's update-time constant then needs an approved update;
   its content checks are unaffected.

The executor will classify a restored collection as `expected_post_state`, so the migration is never applied again.
Repeating the M4-2 import followed by the R2 executor is **not** a recovery route: the executor is bound to the
original import's update times and refuses a re-imported baseline as divergent.

**Native emulator persistence (firebase-tools 15.37.0; not performed):**

- `firebase emulators:export <dir>` exports every running emulator. `--only firestore` leaves out the Auth users, but
  the Firestore export still contains the **whole database**: `users`, `results`, `ai_assessments` and any other
  collection, not only `programs`. It therefore needs separate approval as a data export.
- `--export-on-exit` writes only on a clean shutdown (Ctrl+C), not when the process is killed or the machine stops.
- Commands are in [PROJECT_STATUS.md](PROJECT_STATUS.md) section 8 AK.

### 4.15 Production catalogue state (M6-1 read-only inspection, 16 Dec 2026)

Production `programs` (`route2unikl`) holds the 35 pre-2027 records, identical to the retired JSON on all 18 legacy
fields, with none of the 2027 fields (`status`, `programme_code`, `institute`, `source_document`, `source_as_at`,
`application_intakes`, `eligibility`); no T101, no duplicates, every alternative resolves. Its differences from the
accepted M4-3D5 snapshot are exactly the approved migration (section 1), so migrating production reproduces the accepted
catalogue. The existing executor is emulator-only and bound to the emulator import; production needs a separately
approved cloud-capable executor (RELEASE_READINESS_RUNBOOK.md section 9; PROJECT_STATUS.md section 8 AW).

### 4.16 M6-2 cloud-capable release tool (16 Dec 2026; implemented and rehearsed on a disposable emulator; NOT run in any cloud project)

[backend/scripts/catalogue_2027_release.py](../backend/scripts/catalogue_2027_release.py) extends this architecture to
the production-shaped source (the retired JSON, no `status`; PROJECT_STATUS.md section 8 AW):

- **Transformation:** the executor's approved operation set, rebuilt from the committed, fingerprint-bound manifest and
  reviewed artefact (`rebuild_approved_plan`; T101 blocked), plus `status: active` on the 34 updates and
  `status: archived` on Science and Arts. Applied to the legacy source (content `9ba7d591…0f2d`) it reproduces EXACTLY
  the accepted catalogue (`b2c34399…9fd8`, the M4-3D5 snapshot content): 35 IDs, legacy fields preserved except M101's
  approved title, 34 active + 1 archived, unique codes, reviewed rules only (31 provisional, 3 incomplete; no MIMET-2
  or other unverified criteria). Any deviation refuses.
- **Modes:** `emulator` (loopback host, demo- project, no credentials), `staging` (separate project, explicit
  credentials of that project, outside the repository), `production` (exactly `route2unikl`). No implicit credentials
  (`GOOGLE_APPLICATION_CREDENTIALS` refused), no emulator variables outside emulator mode, the client checked against
  the target. **Production apply and rollback are locked** (`PRODUCTION_RELEASE_AUTHORISATION = None`).
- **plan** (read-only): binds the source content and the 35 update times; **apply**: re-read, exact source and update
  times, verified lossless backup, one atomic batch of field-level updates with update-time preconditions, one commit,
  post-verification, never-overwritten record; idempotent (`already_migrated`); **rollback**: only from an exactly
  migrated catalogue, field-level restore verified against the backup.
- Tests: `tests/test_catalogue_release.py` (23, fakes) and the disposable rehearsal
  `integration_tests/test_production_rehearsal_disposable_emulator.py` (16 steps, real emulator): dry run, injected
  concurrent write rejected atomically, stale plan, apply, idempotent rerun, rollback and re-migration, refused rollback
  after an edit. Procedure: RELEASE_READINESS_RUNBOOK.md section 10.8.

### 4.17 M6-4 P0B production authorisation hardening (22 Dec 2026 MYT; implemented and tested offline; uncommitted)

Tool version `M6-4.1`. **Production apply and rollback stay LOCKED:** `PRODUCTION_RELEASE_AUTHORISATION` is still
`None`, and P0B adds no bypass, override, environment variable or wildcard. Only a separately approved, committed change
can set it (P1b), and a separate re-lock commit sets it back to `None` immediately after the release (P1e). The
transformation, plan binding, backup, batch checks and the emulator and staging procedures are unchanged.

- **Strict authorisation** (`validate_authorisation`; anything else keeps the lock closed): exactly the four strings
  `id` (release ID), `plan_fingerprint` (64 lowercase hex), `writer_service_account`
  (`<account>@route2unikl.iam.gserviceaccount.com` only) and `expires_at` (`YYYY-MM-DDTHH:MM:SSZ`, UTC). It is valid
  only while the current time is before `expires_at` and at most 48 hours before it. Missing, extra, malformed and
  wrong-domain values are refused.
- **Writer identity:** `--expect-service-account` must equal `writer_service_account`. The existing check that the
  loaded credentials are exactly that account is unchanged, so the committed authorisation, the option and the
  credential file must all name the same route2unikl service account.
- **Apply:** `--release-authorisation` must repeat `id`, and the reviewed plan's fingerprint must equal
  `plan_fingerprint`; the check runs before any read, backup or write.
- **Plan-bound production rollback:** the valid, unexpired authorisation must name the plan recorded in the backup
  (no backup SHA-256 in the commit any more). The approved `--approve-backup-sha256`, the backup's target and its exact
  legacy-source content are still required. New: the backup's recorded content fingerprint and update times must
  match its content, and its apply record (written next to it) must show `committed_verified` for that plan, backup
  name and SHA-256. The catalogue must still be exactly the migrated one, and the update-time preconditions are
  unchanged. There is no retry, and only the 35 `programs` documents are touched.
- **Other modes:** `--release-authorisation` is refused in emulator and staging mode; nothing else changes there.
- Tests: `tests/test_catalogue_release.py` 33 (24 existing + 9 new: default refusals, strict shape, writer, release,
  plan, expiry and 48-hour cap, wrong project, plan-bound rollback and its refusals, divergent rollback,
  staging/emulator refusal, CLI writer binding). All seven in-memory mutations of the lock were detected.
- Later gates (each separately approved by the owner; none has started): **P1-ID** writer identity (owner IAM) →
  **P1a** read-only production dry run → **P1b** authorisation commit → **P1c** apply → **P1d** independent read-only
  verification → **P1e** re-lock commit and removal of the writer grant (RELEASE_READINESS_RUNBOOK.md sections 10.8
  and 19).

### 4.8 Keeping the old and new views consistent

The JSON catalogue is still read by the student frontend (`PreparationPlan.jsx`, `Recommendation.jsx` fallback),
`seed_chroma.py`, `rag_orchestrator.py` and `scripts/seedPrograms.js`. Until M4-4 removes those dependencies:

- The JSON stays unchanged (35 records, including Science and Arts, without T101), so the create-only importer's
  35/118 checks keep passing.
- `PreparationPlan.jsx` silently falls back to the first programme when an ID is not in the JSON; T101 would
  trigger that fallback. This must be fixed in M4-4 before T101 is shown to students.
- `scripts/seedPrograms.js` (a production seeder) must not be run: it would rewrite programmes from the old JSON.

## 5. Proposed emulator migration sequence

Each step is a separate milestone with its own approval, tests and verification.

1. **M4-3C Steps 2 and 2A (done)**: manifest, validation and design. No database change.
2. **Phase A schema (done)**: optional `programme_code`, `institute`, `application_intakes`,
   `source_document`, `source_as_at` in `program_repository.py` and `routes/programs.py`, with tests.
   Existing documents stay valid.
   **Phase B1 (done)**: T101 source review and draft record (section 3). No database change.
3. **Emulator migration script.**
   **Phase B2 (done): read-only planner** with mocked tests in the existing `tests/test_program_importer.py`
   (75/75; isolation module count unchanged at 20; mutation testing 18 of 18; full backend suite 523/523).
   **Read-only emulator verification (done, 1 Dec 2026, run once, owner-approved):** 35 documents read; 34 UPDATE
   (M101 title change identified), 1 ARCHIVE, 1 CREATE T101 blocked, 0 conflicts; output identical to the in-memory
   plan; `programs` fingerprints (IDs, times, content hashes) identical before and after, so **no data changed**.
   Details: [PROJECT_STATUS.md section 8 T](PROJECT_STATUS.md#t-m4-3--firestore-recommendations-strict-eligibility-and-2027-catalogue-preparation-committed-locally-as-4d35bd1-not-pushed).
   **Later, separately approved: execution** (atomic transaction with `update_time` preconditions,
   `create()` for T101, read-only post-check), with its own tests.
4. **Owner-approved emulator run**: dry run reviewed, then `--apply` on `demo-route2unikl` only; read-only
   post-check; owner verifies the programme pages.
5. **T101**: after the section 3 data is verified, add it to the manifest's data and create it with the same
   script. **M4-3D4A.3:** fields approved for preparation and the draft reconciled; creation stays blocked (section 3).
   **M4-3D4B (done, read-only, 2 Dec 2026; section 4.7):** extend the read-only planner to add the reviewed `eligibility` objects and
   `application_intakes` from the reviewed artefact to the 34 updates, legacy fields preserved, and to keep T101 as a
   blocked create; **M4-3D4C.1 (done offline, 3 Dec 2026; section 4.9):** separate executor implemented and tested,
   not run; **M4-3D4C.2 (3 Dec 2026; section 4.10):** the authorised run was rejected because of nested arrays in
   T07's eligibility, and nothing was applied; a corrected, re-approved plan is needed. **M4-3D4C-R1 (3 Dec 2026;
   section 4.11):** T07 corrected, storage validation added, corrected plan approved and bound; the rejected plan can
   never execute. **M4-3D4C-R2 (3 Dec 2026; section 4.12):** the corrected migration was committed once and verified
   in the emulator (`committed_verified`, `expected_post_state`). **M4-3D5 (3 Dec 2026; section 4.13):** read-only
   validation of the migrated emulator catalogue passed with the database unchanged (committed as `5727af6`); a
   read-only programmes-only snapshot of the migrated state is saved outside the repository (section 4.14).
6. **Phase B schema**: make the new fields required once every document has them.
7. **Later, separately approved**: M4-4 frontend (remove JSON fallbacks), ChromaDB re-index, and any
   production change (owner-authorised only).

## 6. Source and schema conflicts to resolve

| # | Conflict | Proposed handling |
|---|---|---|
| 1 | ~~A511 en dash versus hyphen~~ | Resolved in Step 2A: titles follow the source document exactly (ASCII hyphen). D50, D51 and A511 need no change. |
| 2 | U52's approved name intentionally differs from the source PDF. | The only naming exception. Keep the approved name; the reason is recorded in the manifest (no `source_note` field). |
| 3 | M101's ID and `link` (`…/diploma-aeroplane-maintenance`) still say "aeroplane". | Keep the ID. Verify the official URL before any link change. |
| 4 | D05 and T101 share the title "Diploma in Nursing". | Show the institute wherever titles appear. `scripts/build_master_json.py` keys records by title and would collide; it must not be reused as is. |
| 5 | D05's `link` may be the generic Nursing page. The official UniKL Diploma in Nursing page states it is taught at UniKL RCMP. D05's stored requirements (pass in Bahasa Melayu) differ from the official Nursing Board criteria for RCMP (credit in Bahasa Melayu, Elementary/Additional/Modern Mathematics, health status). | Separate, approved D05 data review. Never reuse D05's link or text for T101. |
| 6 | New `institute` duplicates information in `campuses`. | Validate that they agree; `campuses` stays unchanged. |
| 7 | ~~The schema has no field for intake availability or source.~~ | Resolved in Phase A: `application_intakes`, `source_document`, `source_as_at` (optional). |
| 8 | The JSON, the emulator and ChromaDB will diverge after migration (Science and Arts archived, T101 only in Firestore). | Accepted until M4-4 and a separately approved ChromaDB re-index. |
| 9 | T101 is not yet documented publicly as a MESTECH programme; the poster advertises January 2027 while the 2027 list gives February and July 2027. | Intakes decided in Phase B2: February and July 2027 are the application intakes; January stays a separate poster-only statement. The other open questions (section 3) must be resolved before T101 is created. |
| 10 | The legacy eligibility schema cannot express T101's closed science-subject list, "distinct" other credits, Mathematics/Additional Mathematics rules or medical conditions. | Record in text only; structured eligibility is a later, separately approved milestone. |
