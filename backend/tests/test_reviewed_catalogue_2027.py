# backend/tests/test_reviewed_catalogue_2027.py
"""
Milestones M4-3D4A.2 / M4-3D4A.3: the reviewed 2027 programme catalogue preparation artefact
(data/catalogue/reviewed/unikl_programmes_2027_reviewed.PREPARATION_NOT_FOR_IMPORT.json) and the T101 draft.

Run from the backend directory:
    python -m unittest discover -s tests -t . -v

Safety: pure, file-based tests. No Firebase, network, emulator or AI provider; the isolation guards are active and
Firestore access is patched to fail. The artefact is a preparation file: nothing in the runtime or the importer reads
it, and the migration planner reads only the T101 draft (to report why T101 is blocked). Validation by the schema
does not establish source correctness or migration readiness.

Independence (M4-3D4A.3): the expected outcomes below are written by hand from the reviewed admission requirements
(docs/PROGRAMME_CRITERIA_2027_REVIEW.md section 3 and the owner decisions), never computed from the rule objects
under test. Intake and identity expectations are typed from the 2027 list (L27).
"""
import copy
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from services import eligibility_evaluator as ev  # noqa: E402
from services import eligibility_schema as es  # noqa: E402
from services import program_repository as repo  # noqa: E402
from services import structured_recommendation as sr  # noqa: E402
from services import subject_catalogue as sc  # noqa: E402

ARTEFACT = BACKEND_DIR / "data" / "catalogue" / "reviewed" / "unikl_programmes_2027_reviewed.PREPARATION_NOT_FOR_IMPORT.json"
DRAFT = BACKEND_DIR / "data" / "catalogue" / "drafts" / "T101_unikl_mestech_diploma_nursing.DRAFT_NOT_FOR_IMPORT.json"
MANIFEST = json.loads((BACKEND_DIR / "data" / "catalogue" / "unikl_catalogue_2027_manifest.json").read_text(encoding="utf-8"))
DATA = json.loads(ARTEFACT.read_text(encoding="utf-8"))
BY_CODE = {p["programme_code"]: p for p in DATA["programmes"]}
LEGACY = {r["program_id"]: r for r in json.loads(
    (BACKEND_DIR.parent / "frontend" / "src" / "assets" / "unikl_foundation_testplan.json").read_text(encoding="utf-8"))}
JF, JUL, OCT = "2027-JAN-FEB", "2027-JUL", "2027-OCT"
NATURAL = {"FIZIK", "KIMIA", "BIOLOGI", "SAINS", "SAINS_TAMBAHAN"}
TECHNICAL = {"LUKISAN_KEJURUTERAAN", "PENGAJIAN_KEJURUTERAAN_MEKANIKAL", "PENGAJIAN_KEJURUTERAAN_AWAM",
             "PENGAJIAN_KEJURUTERAAN_ELEKTRIK_DAN_ELEKTRONIK", "REKA_CIPTA", "GRAFIK_KOMUNIKASI_TEKNIKAL"}
ETAC = ("B02", "F06", "F08", "M04", "M101", "R06", "S01", "S06", "U03", "C04", "C06")
INCOMPLETE = ("U50", "C50", "H50")
CONDITIONAL_PROGRAMMES = ("R03", "R04", "T07", "D05", "T101")   # programmes with non-academic conditions
LEGACY_ELIGIBILITY_FIELDS = ("min_spm_credits", "min_math_grade", "min_bm_grade", "min_bi_grade", "requires_science",
                             "min_requirements_text")
METADATA_FIELDS = ("programme_code", "institute", "application_intakes", "source_document", "source_as_at")

# Typed by hand from the 2027 list (L27, rendered and inspected): code -> (level, intakes). Order = L27 order.
L27 = {
    "U50": ("Foundation", (JF, JUL)), "U52": ("Foundation", (JF, JUL)), "A52": ("Foundation", (JUL,)),
    "H50": ("Foundation", (JUL,)), "D50": ("Foundation", (JUL,)), "D51": ("Foundation", (JUL,)),
    "C50": ("Foundation", (JUL,)), "B50": ("Foundation", (JF, JUL)), "A511": ("Foundation", (JUL,)),
    "A01": ("Diploma", (JUL,)), "A02": ("Diploma", (JUL,)), "A04": ("Diploma", (JUL,)), "A07": ("Diploma", (JUL,)),
    "B02": ("Diploma", (JF, JUL)), "F06": ("Diploma", (JF, JUL)), "F08": ("Diploma", (JF, JUL)),
    "M04": ("Diploma", (JF, JUL)), "M101": ("Diploma", (JF, JUL)), "R03": ("Diploma", (JF, JUL)),
    "R04": ("Diploma", (JUL,)), "R06": ("Diploma", (JF, JUL)), "S01": ("Diploma", (JUL,)), "S06": ("Diploma", (JUL,)),
    "U03": ("Diploma", (JUL, OCT)), "C04": ("Diploma", (JUL,)), "C06": ("Diploma", (JUL,)),
    "R05": ("Diploma", (JF, JUL)), "Q02": ("Diploma", (JF, JUL)), "D01": ("Diploma", (JUL,)),
    "D04": ("Diploma", (JUL,)), "D05": ("Diploma", (JF, JUL)), "D06": ("Diploma", (JUL,)), "T05": ("Diploma", (JUL,)),
    "T07": ("Diploma", (JUL,)), "T101": ("Diploma", (JF, JUL)),
}


def rules(code):
    return copy.deepcopy(BY_CODE[code]["eligibility"])


def student(results, complete=True, qualification="SPM", year=2023):
    return {"qualification": qualification, "exam_year": year, "profile_complete": complete,
            "results": [{"subject": s, "grade": g} for s, g in results]}


def evaluate(code, results, **kwargs):
    return ev.evaluate_programme(rules(code), student(results, **kwargs))


def groups(eligibility):
    for pathway in eligibility["pathways"]:
        for item in pathway["requirements"]:
            if "any_of" in item:
                for alternative in item["any_of"]:
                    yield from alternative
            else:
                yield item


def replace(results, **changes):
    """Copy of a profile with grades replaced (value None removes the subject); unknown names are appended."""
    names = {name.replace(" ", "_"): name for name, _ in results}
    out = [(name, changes.get(name.replace(" ", "_"), grade)) for name, grade in results]
    out = [(name, grade) for name, grade in out if grade is not None]
    out += [(key.replace("_", " "), grade) for key, grade in changes.items() if key not in names and grade is not None]
    return out


def record(code):
    """A repository-format programme record: the existing (legacy) fields untouched, plus the reviewed metadata and
    eligibility. T101 uses its approved-for-preparation record proposal."""
    programme = BY_CODE[code]
    if code == "T101":
        base = dict(DATA["t101_programme_record_proposal"]["fields"])
    else:
        base = dict(LEGACY[programme["program_id"]], status="active", **programme["catalogue_metadata"])
    base["eligibility"] = rules(code)
    return repo.normalize_program(programme["program_id"], base, include_eligibility=True)


POLICY = [("Bahasa Melayu", "E"), ("Sejarah", "E")]
MATCH, COND, NOT_MET = ev.PROVISIONAL_ACADEMIC_MATCH, ev.CONDITIONAL_ACADEMIC_MATCH, ev.ACADEMIC_REQUIREMENTS_NOT_MET
REVIEW, INCOMPLETE_RULES = ev.REVIEW_REQUIRED, ev.REQUIREMENTS_INCOMPLETE

# ------------------------------------------------------------------ hand-written profiles (reviewed requirements)
ANY5 = [("Sejarah", "E"), ("Bahasa Melayu", "C"), ("Ekonomi", "C"), ("Geografi", "C"), ("Perniagaan", "C"),
        ("Prinsip Perakaunan", "C")]                                     # exactly five credits, no science
ANY4 = replace(ANY5, Prinsip_Perakaunan="D")                              # four credits (fifth at D)
ANY3 = [("Sejarah", "E"), ("Bahasa Melayu", "E"), ("Ekonomi", "C"), ("Geografi", "C"), ("Perniagaan", "C")]
ANY2 = replace(ANY3, Perniagaan="D")
ETAC_NAT = POLICY + [("Matematik", "C"), ("Fizik", "C")]                  # known minimum: two credits only
ETAC_TECH = POLICY + [("Matematik", "C"), ("Reka Cipta", "C")]
ETAC_MATH_D = POLICY + [("Matematik", "D"), ("Fizik", "A"), ("Kimia", "A")]
ETAC_EXCLUDED = POLICY + [("Matematik", "A"), ("Sains Komputer", "A"), ("Sains Sukan", "A"), ("Pertanian", "A")]
ETAC_MATH_ONLY = POLICY + [("Matematik", "C"), ("Matematik Tambahan", "A")]   # Mathematics cannot fill two slots
A511_OK = [("Sejarah", "E"), ("Bahasa Melayu", "E"), ("English", "E"), ("Matematik", "C"), ("Fizik", "C"),
           ("Kimia", "C"), ("Ekonomi", "C"), ("Geografi", "C")]
MED_OK = [("Sejarah", "E"), ("Bahasa Melayu", "C"), ("English", "C"), ("Matematik", "B"), ("Fizik", "B"),
          ("Kimia", "B"), ("Biologi", "B"), ("Ekonomi", "B")]
MIMET_OK = [("Sejarah", "E"), ("Bahasa Melayu", "C"), ("English", "E"), ("Matematik", "C"), ("Fizik", "C"),
            ("Ekonomi", "C"), ("Geografi", "C")]
MIMET_BRIDGING = replace(MIMET_OK, Bahasa_Melayu="E", Matematik="D")      # published bridging route only
PHARM_OK = [("Sejarah", "E"), ("Bahasa Melayu", "C"), ("English", "C"), ("Matematik", "C"), ("Kimia", "C"),
            ("Ekonomi", "C")]
MI_OK = [("Sejarah", "E"), ("Bahasa Melayu", "C"), ("English", "E"), ("Matematik", "C"), ("Biologi", "C"),
         ("Ekonomi", "C"), ("Geografi", "C")]
HEALTH_OK = MI_OK                                                         # T07 / D05 / T101 baseline (BM credit)

FIVE_CREDIT_FOUNDATION = [("five credits", ANY5, MATCH), ("four credits", ANY4, NOT_MET)]
INCOMPLETE_FOUNDATION = [("five credits: no positive claim (D4)", ANY5, INCOMPLETE_RULES),
                         ("four credits: still no claim", ANY4, INCOMPLETE_RULES)]
THREE_CREDIT = [("three credits, any subject", ANY3, MATCH), ("two credits", ANY2, NOT_MET)]
ETAC_CASES = [("Mathematics + natural-science credit", ETAC_NAT, MATCH),
              ("Mathematics + technical credit (ETAC-3)", ETAC_TECH, MATCH),
              ("Mathematics D", ETAC_MATH_D, NOT_MET),
              ("only recognised-but-excluded sciences", ETAC_EXCLUDED, NOT_MET),
              ("Mathematics cannot fill the science slot", ETAC_MATH_ONLY, NOT_MET),
              ("natural-science credit at D", replace(ETAC_NAT, Fizik="D"), NOT_MET)]
S06_CASES = [("two credits only (S06 needs three)", ETAC_NAT, NOT_MET),
             ("technical, two credits only", ETAC_TECH, NOT_MET),
             ("three credits", ETAC_NAT + [("Ekonomi", "C")], MATCH),
             ("third credit at D", ETAC_NAT + [("Ekonomi", "D")], NOT_MET),
             ("three credits, technical", ETAC_TECH + [("Ekonomi", "C")], MATCH),
             ("three credits but Mathematics D", replace(ETAC_NAT, Matematik="D") + [("Ekonomi", "C"), ("Geografi", "C")], NOT_MET),
             ("three credits, excluded sciences only", ETAC_EXCLUDED, NOT_MET)]
MED_CASES = [("five B including Mathematics and the three sciences", MED_OK, MATCH),
             ("Additional Mathematics B for Mathematics D", replace(MED_OK, Matematik="D", Matematik_Tambahan="B"), MATCH),
             ("Mathematics and Additional Mathematics fill two distinct slots",
              replace(MED_OK, Ekonomi=None, Matematik_Tambahan="B"), MATCH),
             ("Biologi C+ (grade boundary B)", replace(MED_OK, Biologi="C+"), NOT_MET),
             ("English D (credit required)", replace(MED_OK, English="D"), NOT_MET),
             ("Bahasa Melayu D (credit required)", replace(MED_OK, Bahasa_Melayu="D"), NOT_MET),
             ("only four at B", replace(MED_OK, Ekonomi=None), NOT_MET)]
MIMET_CASES = [("ordinary five-credit pathway (colour vision applies)", MIMET_OK, COND),
               ("technical subject for Science/Technical", replace(MIMET_OK, Fizik=None, Lukisan_Kejuruteraan="C"), COND),
               ("English fail", replace(MIMET_OK, English="G"), NOT_MET),
               ("four credits", replace(MIMET_OK, Geografi="D"), NOT_MET),
               ("Bahasa Melayu pass only (five credits otherwise)", replace(MIMET_OK, Bahasa_Melayu="E", Perniagaan="C"), NOT_MET),
               ("published bridging route only: limitation, see MimetBridgingTests", MIMET_BRIDGING, NOT_MET)]
PHARM_CASES = [("BM, English, Mathematics, Kimia, one other", PHARM_OK, MATCH),
               ("Sains for the science (GS-1)", replace(PHARM_OK, Kimia=None, Sains="C"), MATCH),
               ("English pass only (credit required; five credits otherwise)", replace(PHARM_OK, English="E", Geografi="C"), NOT_MET),
               ("four credits", replace(PHARM_OK, Ekonomi=None), NOT_MET),
               ("historical Applied Science as the science", replace(PHARM_OK, Kimia=None, Applied_Science="A"), REVIEW),
               ("Sains Tambahan is not in the published list", replace(PHARM_OK, Kimia=None, Sains_Tambahan="A"), NOT_MET)]
MI_CASES = [("BM credit as the language", MI_OK, MATCH),
            ("English credit as the language", replace(MI_OK, Bahasa_Melayu="E", English="C"), MATCH),
            ("neither language at credit", replace(MI_OK, Bahasa_Melayu="D", English="D", Perniagaan="C"), NOT_MET),
            ("English fail", replace(MI_OK, English="G"), NOT_MET),
            ("Sains for the science (GS-1)", replace(MI_OK, Biologi=None, Sains="C"), MATCH),
            ("four credits", replace(MI_OK, Geografi=None), NOT_MET)]
T07_CASES = [("Biologi credit", HEALTH_OK, COND),
             ("Fizik credit + Biologi pass", replace(HEALTH_OK, Biologi="E", Fizik="C"), COND),
             ("Fizik credit + Biologi fail", replace(HEALTH_OK, Biologi="G", Fizik="C"), NOT_MET),
             ("Sains credit", replace(HEALTH_OK, Biologi=None, Sains="C"), COND),
             ("Additional Mathematics for Mathematics", replace(HEALTH_OK, Matematik=None, Matematik_Tambahan="C"), COND),
             ("Bahasa Melayu pass only (five credits otherwise)", replace(HEALTH_OK, Bahasa_Melayu="E", Perniagaan="C"), NOT_MET),
             ("Sains Tambahan is not in T07's list", replace(HEALTH_OK, Biologi=None, Sains_Tambahan="A"), NOT_MET)]
D05_CASES = [("Biologi credit", HEALTH_OK, COND),
             ("Sains credit", replace(HEALTH_OK, Biologi=None, Sains="C"), COND),
             ("Sains Tambahan is not in D05's list", replace(HEALTH_OK, Biologi=None, Sains_Tambahan="C"), NOT_MET),
             ("Additional Mathematics for Mathematics", replace(HEALTH_OK, Matematik=None, Matematik_Tambahan="C"), COND),
             ("Bahasa Melayu pass only (five credits otherwise)", replace(HEALTH_OK, Bahasa_Melayu="E", Perniagaan="C"), NOT_MET),
             ("English fail", replace(HEALTH_OK, English="G"), NOT_MET),
             ("four credits", replace(HEALTH_OK, Geografi=None), NOT_MET)]
T101_CASES = [("Biologi credit", HEALTH_OK, COND),
              ("Sains credit (GS-1)", replace(HEALTH_OK, Biologi=None, Sains="C"), COND),
              ("Sains Tambahan credit (poster: Additional Science)", replace(HEALTH_OK, Biologi=None, Sains_Tambahan="C"), COND),
              ("Additional Mathematics for Mathematics (owner)", replace(HEALTH_OK, Matematik=None, Matematik_Tambahan="C"), COND),
              ("Bahasa Melayu pass only (five credits otherwise)", replace(HEALTH_OK, Bahasa_Melayu="E", Perniagaan="C"), NOT_MET),
              ("English fail", replace(HEALTH_OK, English="G"), NOT_MET),
              ("four credits", replace(HEALTH_OK, Geografi=None), NOT_MET),
              ("historical Applied Science as the science", replace(HEALTH_OK, Biologi=None, Applied_Science="A"), REVIEW)]
A511_CASES = [("Mathematics + two natural sciences, five credits", A511_OK, MATCH),
              ("Sains + Sains Tambahan as the two sciences", replace(A511_OK, Fizik=None, Kimia=None, Sains="C", Sains_Tambahan="C"), MATCH),
              ("only one natural science", replace(A511_OK, Kimia=None, Sains_Komputer="C"), NOT_MET),
              ("four credits", replace(A511_OK, Geografi="D"), NOT_MET),
              ("English fail", replace(A511_OK, English="G"), NOT_MET),
              ("Additional Mathematics is not a science", replace(A511_OK, Kimia=None, Matematik_Tambahan="A"), NOT_MET)]

# Every programme individually (identical criteria are still listed per programme).
EXPECTED = {
    "U50": INCOMPLETE_FOUNDATION, "U52": FIVE_CREDIT_FOUNDATION, "A52": FIVE_CREDIT_FOUNDATION,
    "H50": INCOMPLETE_FOUNDATION, "D50": MED_CASES, "D51": MED_CASES, "C50": INCOMPLETE_FOUNDATION,
    "B50": FIVE_CREDIT_FOUNDATION, "A511": A511_CASES,
    "A01": THREE_CREDIT, "A02": THREE_CREDIT, "A04": THREE_CREDIT, "A07": THREE_CREDIT,
    "B02": ETAC_CASES, "F06": ETAC_CASES, "F08": ETAC_CASES, "M04": ETAC_CASES, "M101": ETAC_CASES,
    "R03": MIMET_CASES, "R04": MIMET_CASES, "R06": ETAC_CASES, "S01": ETAC_CASES, "S06": S06_CASES,
    "U03": ETAC_CASES, "C04": ETAC_CASES, "C06": ETAC_CASES, "R05": THREE_CREDIT, "Q02": THREE_CREDIT,
    "D01": PHARM_CASES, "D04": PHARM_CASES, "D05": D05_CASES, "D06": MI_CASES, "T05": MI_CASES,
    "T07": T07_CASES, "T101": T101_CASES,
}


class NoFirestore(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(repo, "_get_db", side_effect=AssertionError("Firestore must not be contacted"))
        patcher.start()
        self.addCleanup(patcher.stop)


# ======================================================================================== artefact and identity
class ArtefactShapeTests(unittest.TestCase):
    def test_preparation_status_and_isolation_from_loaders(self):
        self.assertEqual(DATA["artefact_status"], "PREPARATION - NOT FOR IMPORT")
        self.assertIn("NOT_FOR_IMPORT", ARTEFACT.name)
        # M4-3D4B: the read-only migration planner is the ONLY reader (explicitly, for planning); see below.
        for path in (BACKEND_DIR / "scripts" / "import_programs_emulator.py",
                     BACKEND_DIR / "services" / "program_repository.py", BACKEND_DIR / "services" / "recommendation_service.py",
                     BACKEND_DIR / "services" / "assessment_service.py", *sorted((BACKEND_DIR / "routes").glob("*.py"))):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("reviewed", text.lower().replace("reviewed_by", ""), path.name)
            self.assertNotIn("PREPARATION_NOT_FOR_IMPORT", text, path.name)

    def test_no_importer_or_seeder_reads_the_artefact_or_the_draft(self):
        loaders = [BACKEND_DIR / "scripts" / "import_programs_emulator.py", BACKEND_DIR / "seed_chroma.py",
                   BACKEND_DIR.parent / "scripts" / "seedPrograms.js", BACKEND_DIR.parent / "scripts" / "uploadPrograms.js",
                   BACKEND_DIR.parent / "scripts" / "build_master_json.py", *sorted((BACKEND_DIR / "services").glob("*.py"))]
        for path in loaders:
            text = path.read_text(encoding="utf-8")
            for marker in ("NOT_FOR_IMPORT", "catalogue/drafts", "catalogue/reviewed", '"drafts"', '"reviewed"'):
                self.assertNotIn(marker, text, f"{path.name} must not read {marker}")
        planner = (BACKEND_DIR / "scripts" / "migrate_catalogue_2027_emulator.py").read_text(encoding="utf-8")
        self.assertIn('T101_DRAFT_PATH = CATALOGUE_DIR / "drafts" / "T101_unikl_mestech_diploma_nursing.DRAFT_NOT_FOR_IMPORT.json"', planner)
        # M4-3D4B: the planner reads the artefact explicitly, for planning only, bound to the manifest's fingerprint
        self.assertIn('REVIEWED_RELATIVE_PATH = "backend/data/catalogue/reviewed/'
                      'unikl_programmes_2027_reviewed.PREPARATION_NOT_FOR_IMPORT.json"', planner)
        self.assertEqual(MANIFEST["reviewed_catalogue"]["path"],
                         "backend/data/catalogue/reviewed/unikl_programmes_2027_reviewed.PREPARATION_NOT_FOR_IMPORT.json")
        self.assertEqual(DATA["artefact_status"], MANIFEST["reviewed_catalogue"]["artefact_status"])

    def test_catalogue_reconciles_with_the_manifest(self):
        self.assertEqual(len(DATA["programmes"]), 35)
        manifest = {p["program_id"]: p for p in MANIFEST["programmes"]}
        for programme in DATA["programmes"]:
            entry = manifest[programme["program_id"]]
            for field in ("programme_code", "title", "institute", "level", "migration_action"):
                self.assertEqual(programme[field], entry[field], (programme["program_id"], field))
        levels = [p["level"] for p in DATA["programmes"]]
        self.assertEqual((levels.count("Foundation"), levels.count("Diploma")), (9, 26))
        actions = [p["migration_action"] for p in DATA["programmes"]]
        self.assertEqual((actions.count("keep") + actions.count("rename_title"), actions.count("create_pending_verification")), (34, 1))
        self.assertEqual([a["program_id"] for a in DATA["archive"]], ["unikl_msi_foundation_science_arts"])
        self.assertEqual(DATA["archive"][0]["migration_action"], "archive")
        self.assertEqual(DATA["expected_operations"], {"update": 34, "create": 1, "archive": 1, "delete": 0,
                                                       "active_after": 35, "archived_after": 1, "total_after": 36})

    def test_every_programme_appears_exactly_once_and_matches_l27(self):
        codes = [p["programme_code"] for p in DATA["programmes"]]
        ids = [p["program_id"] for p in DATA["programmes"]]
        self.assertEqual(codes, list(L27), "35 programmes, once each, in L27 order")
        self.assertEqual(len(set(ids)), 35)
        self.assertEqual(sorted(EXPECTED), sorted(L27), "every programme has hand-written expected outcomes")
        for code, (level, intakes) in L27.items():
            programme = BY_CODE[code]
            self.assertEqual(programme["level"], level, code)
            self.assertEqual(programme["catalogue_metadata"]["application_intakes"], list(intakes), code)
            self.assertEqual(programme["catalogue_metadata"]["programme_code"], code)
            self.assertEqual(programme["catalogue_metadata"]["institute"], programme["institute"])

    def test_settled_identities_are_preserved(self):
        self.assertEqual((BY_CODE["U52"]["title"], BY_CODE["U52"]["institute"]), ("Foundation in Creative Art and Design", "MIDI"))
        self.assertEqual(BY_CODE["M101"]["program_id"], "unikl_miat_diploma_aeroplane_maintenance")
        self.assertEqual(BY_CODE["M101"]["title"], "Diploma of Engineering Technology in Aircraft Maintenance")
        self.assertEqual(BY_CODE["M101"]["migration_action"], "rename_title")
        self.assertNotEqual(BY_CODE["D50"]["program_id"], BY_CODE["D51"]["program_id"])
        self.assertEqual(BY_CODE["D50"]["eligibility"], BY_CODE["D51"]["eligibility"], "identical academic rules (D6)")
        self.assertEqual((BY_CODE["T101"]["program_id"], BY_CODE["T101"]["institute"]), ("unikl_mestech_diploma_nursing", "MESTECH"))
        self.assertNotEqual(BY_CODE["T101"]["program_id"], BY_CODE["D05"]["program_id"])

    def test_existing_ids_exist_in_the_legacy_catalogue_and_t101_does_not(self):
        for programme in DATA["programmes"]:
            self.assertEqual(programme["program_id"] in LEGACY, programme["programme_code"] != "T101", programme["program_id"])
        self.assertIn("unikl_msi_foundation_science_arts", LEGACY, "the archived programme exists (archived, never deleted)")

    def test_validation_record_covers_every_programme(self):
        validation = DATA["validation"]
        self.assertEqual(validation["milestone"], "M4-3D4A.3")
        self.assertEqual(list(validation["programmes"]), list(L27))
        statuses = {code: v["status"] for code, v in validation["programmes"].items()}
        self.assertEqual(sorted(c for c, s in statuses.items() if s == "reconciled_incomplete"), sorted(INCOMPLETE))
        self.assertEqual(sum(1 for s in statuses.values() if s == "reconciled_provisional"), 32)
        self.assertIn("NOT officially verified", validation["statement"])
        for code in ETAC + ("A511", "R03", "R04"):
            self.assertTrue(any("interpretation" in c for c in validation["programmes"][code]["caveats"]), code)


class LegacyFieldPolicyTests(unittest.TestCase):
    def test_the_transitional_policy_is_recorded(self):
        policy = DATA["migration_policy"]
        self.assertEqual(tuple(policy["legacy_eligibility_fields"]), LEGACY_ELIGIBILITY_FIELDS)
        self.assertIn("never derived", policy["legacy_eligibility_rule"])
        self.assertIn("NOT the authoritative", policy["legacy_eligibility_rule"])
        self.assertEqual(policy["deletions"], 0)
        self.assertIn("never deleted", policy["archive"])
        for preserved in ("document IDs", "preparatory_guideline (resources)", "knowledge_context (RAG knowledge)"):
            self.assertIn(preserved, policy["preserved_unchanged"])

    def test_existing_programme_entries_carry_no_replacement_for_legacy_or_rag_fields(self):
        allowed = {"program_id", "programme_code", "title", "institute", "level", "migration_action",
                   "catalogue_metadata", "registration_dates", "eligibility"}
        for programme in DATA["programmes"]:
            self.assertEqual(set(programme), allowed, programme["programme_code"])
            self.assertEqual(tuple(programme["catalogue_metadata"]), METADATA_FIELDS)
            self.assertFalse(set(programme["catalogue_metadata"]) & set(repo.PROGRAM_FIELDS),
                             "metadata never overlaps a legacy programme field")

    def test_titles_change_only_where_approved(self):
        changed = sorted(p["programme_code"] for p in DATA["programmes"]
                         if p["program_id"] in LEGACY and LEGACY[p["program_id"]]["title"] != p["title"])
        self.assertEqual(changed, ["M101"])

    def test_merged_records_keep_every_legacy_field_unchanged(self):
        for programme in DATA["programmes"]:
            if programme["programme_code"] == "T101":
                continue
            merged = record(programme["programme_code"])
            legacy = repo.normalize_program(programme["program_id"], dict(LEGACY[programme["program_id"]], status="active"))
            for field in repo.PROGRAM_FIELDS:
                self.assertEqual(merged[field], legacy[field], (programme["programme_code"], field))


# ============================================================================================== intakes
class IntakeTests(unittest.TestCase):
    def test_tokens_and_counts(self):
        counts = {JF: 0, JUL: 0, OCT: 0}
        for programme in DATA["programmes"]:
            intakes = programme["catalogue_metadata"]["application_intakes"]
            for token in intakes:
                self.assertRegex(token, repo.APPLICATION_INTAKE_PATTERN)
                counts[token] += 1
            self.assertEqual(intakes, [t for t in (JF, JUL, OCT) if t in intakes], "canonical order")
            self.assertEqual(list(programme["registration_dates"]), intakes, "registration dates kept separately per intake")
        self.assertEqual(counts, {JF: 14, JUL: 35, OCT: 1})
        self.assertEqual([p["programme_code"] for p in DATA["programmes"] if OCT in p["catalogue_metadata"]["application_intakes"]], ["U03"])
        self.assertEqual(sorted(p["programme_code"] for p in DATA["programmes"] if JF in p["catalogue_metadata"]["application_intakes"]),
                         sorted(["U50", "U52", "B50", "B02", "F06", "F08", "M04", "M101", "R03", "R06", "R05", "Q02", "D05", "T101"]))

    def test_registration_months_never_become_tokens(self):
        self.assertEqual(BY_CODE["U03"]["registration_dates"], {JUL: "2027-07-17", OCT: "2027-09-25"})
        self.assertEqual(BY_CODE["T101"]["registration_dates"], {JF: "2027-01-02", JUL: "2027-07-03"})
        self.assertEqual(BY_CODE["D05"]["registration_dates"], {JF: "2027-01-02", JUL: "2027-07-03"})
        self.assertEqual(BY_CODE["B02"]["registration_dates"], {JF: "2027-02-27", JUL: "2027-07-17"},
                         "a February registration is still the Jan/Feb intake")
        for code in ("D50", "R05", "D05", "T05"):
            self.assertNotIn(OCT, BY_CODE[code]["catalogue_metadata"]["application_intakes"], "blacked-out October cells")
        for programme in DATA["programmes"]:
            for token in programme["catalogue_metadata"]["application_intakes"]:
                self.assertNotRegex(token, r"^\d{4}-\d{2}$")

    def test_applicability_documents_exactly_the_listed_intakes(self):
        for programme in DATA["programmes"]:
            applicability = programme["eligibility"]["applicability"]
            self.assertEqual(applicability["status"], "unconfirmed")
            self.assertEqual(applicability["intakes"], programme["catalogue_metadata"]["application_intakes"])
            self.assertNotEqual(programme["eligibility"]["verification"]["status"], "verified")
            self.assertIn("OWNER-APP-1", programme["eligibility"]["verification"]["interpretation_ids"])
        self.assertIn("July 2027 is an owner-approved provisional interpretation", BY_CODE["T101"]["eligibility"]["applicability"]["notes"])


# ============================================================================================ rule content
class RuleContentTests(unittest.TestCase):
    def test_every_object_validates_with_the_expected_rule_state(self):
        for programme in DATA["programmes"]:
            with self.subTest(code=programme["programme_code"]):
                self.assertEqual(es.validate_eligibility(programme["eligibility"]), [])
                expected = es.RULES_INCOMPLETE if programme["programme_code"] in INCOMPLETE else es.RULES_PROVISIONAL
                self.assertEqual(es.rule_state(programme["eligibility"]).state, expected)
                self.assertEqual(programme["eligibility"]["general_policy"], {"id": "DIRECT_SPM_GENERAL", "version": 1})
                self.assertEqual(programme["eligibility"]["scope"], {"qualification": "SPM", "from_exam_year": 2021})
                source_ids = {s["id"] for s in programme["eligibility"]["sources"]}
                self.assertIn("L27", source_ids)
                for pathway in programme["eligibility"]["pathways"]:
                    self.assertTrue(set(pathway["source_ids"]) <= source_ids)
        for code in INCOMPLETE:
            self.assertEqual([u["id"] for u in rules(code)["unresolved"]], [f"{code}-FIELD-CREDITS"])

    def test_totals_and_higher_grades_follow_the_matrix(self):
        expected_totals = {**{c: 5 for c in ("U50", "U52", "A52", "H50", "C50", "B50", "A511", "R03", "R04", "D01", "D04",
                                             "D05", "D06", "T05", "T07", "T101")},
                           **{c: 3 for c in ("A01", "A02", "A04", "A07", "R05", "Q02", "S06")}}
        for code in L27:
            self.assertEqual(rules(code)["pathways"][0].get("min_credits"), expected_totals.get(code), code)
        for code in ("D50", "D51"):
            self.assertEqual(rules(code)["pathways"][0]["min_at_grade"], [{"min_grade": "B", "count": 5}])
        self.assertEqual(sorted(c for c in L27 if "min_at_grade" in rules(c)["pathways"][0]), ["D50", "D51"])
        substitutions = sorted(c for c in L27 if any({"MATEMATIK", "MATEMATIK_TAMBAHAN"} <= set(g["subjects"])
                                                     for g in groups(rules(c))))
        self.assertEqual(substitutions, sorted(["D50", "D51", "T07", "D05", "T101"]), "Additional Mathematics substitutes only here")

    def test_subject_groups_follow_the_owner_interpretations(self):
        excluded = {"SAINS_KOMPUTER", "SAINS_SUKAN", "SAINS_RUMAH_TANGGA", "PERTANIAN", "ASAS_KELESTARIAN"}
        for code in ETAC + ("R03", "R04"):
            sci_tech = next(g for g in groups(rules(code)) if g["id"].endswith("SCI-TECH"))
            self.assertEqual(set(sci_tech["subjects"]), NATURAL | TECHNICAL, code)
            self.assertTrue(sci_tech["exclusive"], code)
        self.assertEqual(set(next(g for g in groups(rules("A511")) if g["id"] == "A511-SCIENCE")["subjects"]), NATURAL)
        for programme in DATA["programmes"]:
            subjects = {s for g in groups(programme["eligibility"]) for s in g["subjects"]}
            self.assertFalse(subjects & excluded, programme["programme_code"])
            self.assertFalse({s for s in subjects if s.startswith(("MENSERVIS", "PEMBINAAN", "PENDAWAIAN", "KIMPALAN", "KERJA_PAIP"))})
        for code in ("D01", "D04", "D06", "T05", "T101"):
            science = next(g for g in groups(rules(code)) if g["id"].endswith("SCIENCE"))
            self.assertIn("SAINS", science["subjects"], f"GS-1 {code}")
            self.assertIn("General Science", [r["text"] for r in science["published_references"]])
        self.assertEqual(set(next(g for g in groups(rules("D05")) if g["id"] == "D05-SCIENCE")["subjects"]),
                         {"SAINS", "BIOLOGI", "KIMIA", "FIZIK"}, "D05 keeps its own list")
        self.assertEqual(set(next(g for g in groups(rules("T101")) if g["id"] == "T101-SCIENCE")["subjects"]), NATURAL)

    def test_non_exhaustive_lists_are_labelled_as_interpretations(self):
        for code in ETAC:
            texts = " ".join(i["text"] for i in rules(code)["interpretations"])
            self.assertIn("not an officially verified exhaustive list", texts, code)
            self.assertIn("admissions review", rules(code)["pathways"][0]["notes"], code)
        for code in ("R03", "R04"):
            self.assertIn("provisional interpretation", next(i["text"] for i in rules(code)["interpretations"] if i["id"] == "OWNER-MIMET-1"))

    def test_applied_science_stays_a_historical_reference(self):
        for code in ("D01", "D04", "D06", "T05", "T07", "D05", "T101"):
            references = [r for g in groups(rules(code)) for r in g.get("published_references", [])]
            self.assertIn(("Applied Science", "historical", "APPLIED_SCIENCE_HISTORICAL"),
                          [(r["text"], r["status"], r.get("historical_subject_id")) for r in references], code)

    def test_english_only_where_a_source_states_it(self):
        with_english = {p["programme_code"] for p in DATA["programmes"]
                        if any("BAHASA_INGGERIS" in g["subjects"] for g in groups(p["eligibility"]))}
        self.assertEqual(with_english, {"A511", "D50", "D51", "D01", "D04", "D06", "T05", "T07", "D05", "T101", "R03", "R04"})

    def test_conditions_and_the_disputed_bridging_route(self):
        # every pathway of a programme carries the same conditions (T07: three pathways since revision 2, M4-3D4C-R1)
        kinds = {p["programme_code"]: sorted({c["kind"] for pw in p["eligibility"]["pathways"] for c in pw["conditions"]})
                 for p in DATA["programmes"]}
        self.assertEqual({c: k for c, k in kinds.items() if k}, {"R03": ["colour_vision"], "R04": ["colour_vision"],
                                                                  "T07": ["medical"], "D05": ["medical"],
                                                                  "T101": ["medical", "regulatory"]})
        for code in ("R03", "R04"):
            data = rules(code)
            self.assertEqual(len(data["pathways"]), 1, "the disputed route is never an evaluated pathway")
            disputed = next(r for r in data["other_routes"] if r["id"] == "DISPUTED-BRIDGING")
            # the exact published wording (P14 / P24) and the source conflict are preserved
            self.assertIn("'Sijil Pelajaran Malaysia (SPM) or equivalent with at least credit in three (3) subjects "
                          "including science or technical based subject and a pass in Mathematics. An adequate and "
                          "relevant bridging programme/course in Mathematics is required.'", disputed["text"])
            self.assertIn("requiring admissions review", disputed["text"])
            self.assertIn("not a finding of ineligibility", disputed["text"])
            self.assertIn("MIMET-2", next(i["id"] for i in data["interpretations"] if i["decision"] == "MIMET-2"))
        self.assertEqual(rules("S06")["pathways"][0]["min_credits"], 3)
        for code in set(ETAC) - {"S06"}:
            self.assertNotIn("min_credits", rules(code)["pathways"][0], f"no universal three credits ({code})")


# ================================================================== independent expected outcomes (per programme)
class ProgrammeExpectedOutcomeTests(NoFirestore):
    def test_every_programme_against_hand_written_expectations(self):
        for code in L27:
            for label, profile, expected in EXPECTED[code]:
                with self.subTest(code=code, case=label):
                    result = evaluate(code, profile)
                    self.assertEqual(result["outcome"], expected)
                    if expected in (MATCH, COND):
                        self.assertEqual(result["positive_claim"], "provisional", "never a verified claim")
                        self.assertIn("RULES_PROVISIONAL", [r["code"] for r in result["reasons"]])
                        self.assertEqual(result["conditional"], code in CONDITIONAL_PROGRAMMES)
                    else:
                        self.assertIsNone(result["positive_claim"])
                    self.assertIn("INTAKE_UNCONFIRMED", [r["code"] for r in result["reasons"]])

    def test_each_programme_has_a_positive_or_known_minimum_and_a_failing_case(self):
        for code in L27:
            outcomes = {expected for _, _, expected in EXPECTED[code]}
            if code in INCOMPLETE:
                self.assertEqual(outcomes, {INCOMPLETE_RULES}, code)
            else:
                self.assertTrue(outcomes & {MATCH, COND}, code)
                self.assertIn(NOT_MET, outcomes, code)

    def test_general_bm_and_sejarah_policy_applies_to_every_programme(self):
        for code in L27:
            positive = EXPECTED[code][0][1]
            for subject in ("Sejarah", "Bahasa Melayu"):
                with self.subTest(code=code, failing=subject):
                    names = [name for name, _ in positive]
                    failing = [(n, "G" if n == subject else g) for n, g in positive]
                    if subject not in names:
                        failing.append((subject, "G"))
                    result = evaluate(code, failing)
                    if code in INCOMPLETE:
                        self.assertEqual(result["outcome"], INCOMPLETE_RULES)
                    else:
                        self.assertEqual(result["outcome"], NOT_MET)
                        self.assertIn("GENERAL_POLICY_NOT_MET", [r["code"] for r in result["reasons"]])
            with self.subTest(code=code, missing="Sejarah"):
                result = evaluate(code, [(n, g) for n, g in positive if n != "Sejarah"])
                self.assertEqual(result["outcome"], INCOMPLETE_RULES if code in INCOMPLETE else NOT_MET)

    def test_unsupported_qualifications_are_never_failures(self):
        for code in L27:
            positive = EXPECTED[code][0][1]
            for qualification, year in (("SVM", 2023), ("STPM", 2023), ("SPM", 2019)):
                with self.subTest(code=code, qualification=qualification, year=year):
                    result = evaluate(code, positive, qualification=qualification, year=year)
                    self.assertEqual(result["outcome"], ev.QUALIFICATION_UNSUPPORTED)
                    self.assertIsNone(result["positive_claim"])

    def test_incomplete_profiles_are_not_failures(self):
        for code in ("B02", "D06", "T101", "A01", "R03"):
            result = evaluate(code, [("Sejarah", "E")], complete=False)
            self.assertEqual(result["outcome"], ev.INSUFFICIENT_STUDENT_INFORMATION, code)
        # an entered grade that can never satisfy a mandatory credit is definitive even in an incomplete profile
        self.assertEqual(evaluate("T101", [("Sejarah", "E"), ("Bahasa Melayu", "E")], complete=False)["outcome"], NOT_MET)


# =========================================================================== MIMET bridging (MIMET-2 limitation)
def meets_published_bridging_route(results):
    """Hand-coded reading of P14/P24 item 2: credits in at least three subjects including a science or technical
    subject, and a Mathematics pass (the bridging course itself is never treated as completed)."""
    grades = ev.prepare_student(student(results)).grades
    credit = ("A+", "A", "A-", "B+", "B", "C+", "C")
    credits = {s for s, g in grades.items() if g in credit}
    science_or_technical = {"FIZIK", "KIMIA", "BIOLOGI", "SAINS", "SAINS_TAMBAHAN", "LUKISAN_KEJURUTERAAN",
                            "PENGAJIAN_KEJURUTERAAN_MEKANIKAL", "PENGAJIAN_KEJURUTERAAN_AWAM",
                            "PENGAJIAN_KEJURUTERAAN_ELEKTRIK_DAN_ELEKTRONIK", "REKA_CIPTA", "GRAFIK_KOMUNIKASI_TEKNIKAL"}
    return len(credits) >= 3 and bool(credits & science_or_technical) and grades.get("MATEMATIK") in credit + ("D", "E")


class MimetBridgingTests(NoFirestore):
    """Pins the current, documented limitation: no machine-readable admissions-review outcome exists for the disputed
    route without a schema / evaluator / recommendation change (live activation blocker; not implemented)."""

    def test_the_applicant_is_identified_independently_of_the_ordinary_route(self):
        for maths in ("D", "E"):
            applicant = replace(MIMET_BRIDGING, Matematik=maths)
            self.assertTrue(meets_published_bridging_route(applicant))
            # the applicant does NOT meet the ordinary five-credit route (no Mathematics or BM credit) ...
            self.assertFalse(meets_published_bridging_route(replace(applicant, Matematik="G")))
            for code in ("R03", "R04"):
                with self.subTest(code=code, maths=maths):
                    result = evaluate(code, applicant)
                    # ... and the evaluator can only say "not met" for the ordinary pathway:
                    self.assertEqual(result["outcome"], NOT_MET)
                    self.assertEqual(result["selected_pathway"], f"{code}-SPM")
                    self.assertNotIn(ev.REVIEW_REQUIRED, (result["outcome"], result["academic_outcome"]))
                    # the disputed route is carried only as an other_routes entry (free text, qualification OTHER)
                    disputed = [r for r in result["other_routes"] if r["id"] == "DISPUTED-BRIDGING"]
                    self.assertEqual([r["qualification"] for r in disputed], ["OTHER"])

    def test_the_recommendation_response_cannot_yet_express_admissions_review(self):
        programmes = [record("R03"), record("R04")]
        response = sr.recommend(uid="u", student_input=student(MIMET_BRIDGING), intended_intake=JUL, programs=programmes)
        self.assertEqual(response["recommendations"] + response["conditional_alternatives"], [])
        self.assertEqual(response["admissions_review"], [])
        for item in response["excluded"]:
            # LIMITATION (MIMET-2, activation blocker): the student would be shown "not met" with no machine-readable
            # admissions-review marker and without the disputed route; the route's text is not in the entry.
            self.assertEqual(item["category"], sr.EXCLUDED_NOT_MET)
            self.assertIn("ACADEMIC_NOT_MET", [r["code"] for r in item["reasons"]])
            self.assertNotIn("other_routes", item)
            self.assertNotIn("DISPUTED-BRIDGING", json.dumps(item))

    def test_ordinary_applicants_are_unaffected(self):
        self.assertFalse(meets_published_bridging_route(ANY2))
        for code in ("R03", "R04"):
            self.assertEqual(evaluate(code, MIMET_OK)["outcome"], COND)


# ================================================================ non-exhaustive subject groups (limitations)
class SubjectGroupLimitTests(NoFirestore):
    def test_recognised_but_excluded_subjects_never_satisfy_a_group(self):
        for code in ETAC:
            self.assertEqual(evaluate(code, ETAC_EXCLUDED)["outcome"], NOT_MET, code)
        for code in ("R03", "R04"):
            self.assertEqual(evaluate(code, replace(MIMET_OK, Fizik=None, Sains_Komputer="A"))["outcome"], NOT_MET)
        self.assertEqual(evaluate("A511", replace(A511_OK, Kimia=None, Sains_Sukan="A"))["outcome"], NOT_MET)

    def test_limitation_excluded_subjects_have_no_machine_readable_review_marker(self):
        result = evaluate("B02", ETAC_EXCLUDED)
        codes = [r["code"] for r in result["reasons"]]
        # LIMITATION: the only signal that other subjects may be considered is free text (pathway notes and
        # interpretations); there is no reason code such as "list not exhaustive". Never parsed for eligibility.
        self.assertEqual(codes, ["ACADEMIC_NOT_MET", "INTAKE_UNCONFIRMED"])
        self.assertIn("admissions review", rules("B02")["pathways"][0]["notes"])

    def test_historical_applied_science_needs_review_wherever_published(self):
        for code in ("D01", "D04", "D06", "T05", "T101"):
            base = {"D01": PHARM_OK, "D04": PHARM_OK, "D06": MI_OK, "T05": MI_OK, "T101": HEALTH_OK}[code]
            science = {"D01": "Kimia", "D04": "Kimia"}.get(code, "Biologi")
            changes = {science: None, "Applied_Science": "A"}
            self.assertEqual(evaluate(code, replace(base, **changes))["outcome"], REVIEW, code)
        self.assertEqual(evaluate("T07", replace(HEALTH_OK, Biologi=None, Applied_Science="A"))["outcome"], REVIEW)
        self.assertEqual(evaluate("D05", replace(HEALTH_OK, Biologi=None, Applied_Science="A"))["outcome"], REVIEW)
        self.assertEqual(evaluate("B02", POLICY + [("Matematik", "C"), ("Applied Science", "A")])["outcome"], NOT_MET,
                         "only where a source names it")

    def test_general_science_maps_per_programme_and_the_global_alias_stays_pending(self):
        catalogue = sc.load_catalogue()
        self.assertIn(("General Science", "proposed"),
                      [(a["text"], a["status"]) for a in catalogue.subjects["SAINS"]["aliases"]], "still pending")
        prepared = ev.prepare_student(student([("General Science", "C")]))
        self.assertEqual([(i["code"], i["suggestions"]) for i in prepared.issues], [(sc.UNAPPROVED_ALIAS, ["SAINS"])])
        typed = replace(PHARM_OK, Kimia=None, General_Science="C")
        for code in ("D01", "D04"):
            result = evaluate(code, typed)
            self.assertEqual(result["outcome"], ev.INVALID_STUDENT_INFORMATION, "correction requested, never a failure")
            self.assertEqual(evaluate(code, replace(typed, General_Science=None, Sains="C"))["outcome"], MATCH)


# ============================================================ full catalogue, offline (injected prepared records)
STRONG = [("Bahasa Melayu", "A"), ("English", "A"), ("Sejarah", "A"), ("Matematik", "A"), ("Matematik Tambahan", "A"),
          ("Fizik", "A"), ("Kimia", "A"), ("Biologi", "A"), ("Ekonomi", "A"), ("Geografi", "A")]


LISTS = ("recommendations", "unranked_eligible", "explore_other_programmes", "conditional_alternatives", "availability_unconfirmed",
         "applicability_review", "admissions_review", "more_information_needed", "requirements_not_established",
         "other_routes", "excluded")


class FullCatalogueRecommendationTests(NoFirestore):
    @classmethod
    def setUpClass(cls):
        cls.programmes = [record(code) for code in L27]

    def recommend(self, results=STRONG, intake=JUL, **kwargs):
        return sr.recommend(uid="u", student_input=student(results), intended_intake=intake, programs=self.programmes, **kwargs)

    @staticmethod
    def listed(response):
        return {name: [i["programme_code"] for i in response[name]]
                for name in ("recommendations", "unranked_eligible", "explore_other_programmes", "conditional_alternatives",
                             "availability_unconfirmed", "applicability_review")}

    def test_all_35_records_are_valid_and_evaluated_once(self):
        self.assertEqual(len(self.programmes), 35)
        response = self.recommend()
        seen = [i["programme_code"] for name in LISTS for i in response[name]]
        self.assertEqual(len(seen), len(set(seen)), "no programme listed twice")
        self.assertEqual(len(seen), 35, "every programme is accounted for")
        self.assertEqual(response["recommendation_status"], sr.FINAL)

    def test_no_distinguishing_evidence_gives_an_explicitly_unranked_group(self):
        # All-A results, no interests, no assessment: every eligible programme has the same academic suitability.
        response = self.recommend()
        self.assertEqual((response["ranking"]["status"], response["recommendations"]), (sr.UNRANKED, []))
        self.assertGreater(len(response["unranked_eligible"]), 3)
        self.assertEqual(response["ranking"]["distinguishing_components"], [])
        self.assertTrue(all(i["rank"] is None for i in response["unranked_eligible"]))

    def test_a_programme_outside_the_selected_interest_is_explored_not_recommended(self):
        # Batch 2 UAT, synthetic Student B: a moderate commerce leaver interested in Business only.
        results = [("Bahasa Melayu", "C"), ("English", "C+"), ("Sejarah", "D"), ("Matematik", "C"), ("Ekonomi", "B"),
                   ("Perniagaan", "B+"), ("Prinsip Perakaunan", "C"), ("Geografi", "E")]
        business = "Business Management & Logistics"
        response = self.recommend(results, intake=JF, interests=[business])
        listed = self.listed(response)
        self.assertTrue(listed["recommendations"])
        self.assertLessEqual(len(listed["recommendations"]), 3)
        self.assertTrue(all(i["interest_category"] == business for i in response["recommendations"]))
        self.assertNotIn("R05", listed["recommendations"])
        self.assertIn("R05", listed["explore_other_programmes"])
        self.assertTrue(all(i["rank"] is None for i in response["explore_other_programmes"]))

    def test_at_most_three_and_conditional_alternatives_kept_separate(self):
        response = self.recommend(interests=["Health & Medical Sciences"])
        listed = self.listed(response)
        self.assertLessEqual(len(listed["recommendations"]), 3)
        self.assertTrue(listed["conditional_alternatives"])
        self.assertFalse(set(listed["recommendations"]) & set(CONDITIONAL_PROGRAMMES))
        self.assertTrue(set(listed["conditional_alternatives"]) <= set(CONDITIONAL_PROGRAMMES))
        for item in response["recommendations"]:
            self.assertFalse(item["conditional"])
        for item in response["conditional_alternatives"]:
            self.assertTrue(item["conditional"] and item["conditions"])

    def test_no_incomplete_rule_supports_a_positive_recommendation(self):
        for intake in (JF, JUL, OCT, None):
            response = self.recommend(intake=intake)
            positive = {c for codes in self.listed(response).values() for c in codes}
            self.assertFalse(positive & set(INCOMPLETE), intake)
        response = self.recommend()
        not_established = {i["programme_code"] for i in response["requirements_not_established"]}
        for code in INCOMPLETE:
            self.assertIn(code, not_established)
            self.assertIn(BY_CODE[code]["program_id"], [d["program_id"] for d in response["programme_data_issues"]])

    def test_every_claim_is_provisional(self):
        for intake in (JF, JUL, OCT):
            response = self.recommend(intake=intake)
            for item in response["recommendations"] + response["conditional_alternatives"]:
                self.assertEqual(item["claim"], "provisional")
                self.assertEqual(item["rules"]["verification_status"], "provisional")
                self.assertEqual(item["intake"]["applicability"], sr.APPLICABILITY_PROVISIONAL_BASELINE)

    def test_no_unavailable_programme_appears_for_the_selected_intake(self):
        for intake in (JF, JUL, OCT):
            response = self.recommend(intake=intake)
            for name, codes in self.listed(response).items():
                for code in codes:
                    self.assertIn(intake, L27[code][1], (intake, name, code))
            excluded = {i["programme_code"]: i for i in response["excluded"]}
            for code, (_, intakes) in L27.items():
                if intake not in intakes and code not in INCOMPLETE:
                    self.assertIn(code, excluded, (intake, code))
                    self.assertEqual(excluded[code]["category"], sr.EXCLUDED_AVAILABILITY, (intake, code))
        october = self.recommend(intake=OCT)
        self.assertEqual(self.listed(october)["recommendations"], ["U03"])
        self.assertEqual(self.listed(october)["conditional_alternatives"], [])

    def test_unknown_or_untrusted_assessment_evidence_creates_no_score(self):
        demo = {"userId": "u", "answers": [{"isCorrect": True}], "completedAt": "2026-12-01", "isDemoMode": True}
        for record_value in ({"unexpected": 1}, "garbage", demo, None, sr.ASSESSMENT_RECORD_UNAVAILABLE):
            response = self.recommend(assessment_record=record_value)
            self.assertFalse(response["assessment"]["trusted"])
            self.assertIsNone(response["assessment"]["score"])
            self.assertEqual(response["ranking"]["assessment_basis"], "not_used")
            for item in response["recommendations"] + response["conditional_alternatives"]:
                self.assertIsNone(item["score"]["components"]["assessment"])
                self.assertIsNone(item["score"]["components"]["interest"])
                self.assertFalse(item["score"]["complete"])

    def test_t101_is_listed_only_through_the_structured_path(self):
        response = self.recommend(results=HEALTH_OK, intake=JF)
        self.assertIn("T101", self.listed(response)["conditional_alternatives"])
        self.assertNotIn("unikl_mestech_diploma_nursing", LEGACY, "absent from the legacy runtime catalogue")


# ======================================================================================= T101 record and draft
class T101RecordProposalTests(unittest.TestCase):
    def test_the_proposed_record_meets_the_data_contract_but_stays_blocked(self):
        proposal = DATA["t101_programme_record_proposal"]
        fields = proposal["fields"]
        normalised = repo.normalize_program(fields["program_id"], fields)
        self.assertEqual(normalised["application_intakes"], [JF, JUL])
        self.assertIn("NOT FOR IMPORT", proposal["status_note"])
        self.assertEqual(proposal["approval"]["scope"], "preparation only")
        self.assertGreaterEqual(len(proposal["creation_blockers"]), 4)
        self.assertTrue(any("live legacy recommender" in b for b in proposal["creation_blockers"]))
        self.assertTrue(any("labelled accurately" in b for b in proposal["creation_blockers"]))
        self.assertIn("GENERAL ADMISSIONS page", proposal["provenance"]["link"])
        self.assertEqual(fields["link"], "https://mestech.unikl.edu.my/home/apply/")
        for forbidden in ("module", "placement", "semester", "learning outcome", "anatomy", "Ipoh"):
            self.assertNotIn(forbidden, fields["short_description"] + fields["knowledge_context"])
        self.assertNotEqual(fields["link"], LEGACY["unikl_rcmp_diploma_nursing"]["link"])
        self.assertEqual((fields["alternative_pathway_ids"], fields["preparatory_guideline"]), ([], []))
        self.assertEqual((fields["title"], fields["campuses"], fields["major_category"]),
                         ("Diploma in Nursing", "UniKL MESTECH", "Health & Medical Sciences"))
        self.assertNotIn("Mathematics or Additional Mathematics", fields["min_requirements_text"],
                         "the legacy engine's literal substitution trigger is absent")

    def test_the_draft_matches_the_artefact_and_keeps_every_protection(self):
        draft = json.loads(DRAFT.read_text(encoding="utf-8"))
        proposal = DATA["t101_programme_record_proposal"]["fields"]
        self.assertEqual(draft["DRAFT_STATUS"], "DRAFT — NOT FOR IMPORT")
        self.assertEqual(tuple(draft["programme_fields"]), repo.PROGRAM_FIELDS)
        for name, field in draft["programme_fields"].items():
            self.assertEqual(field["value"], proposal[name], name)
        for name, field in draft["catalogue_metadata"].items():
            self.assertEqual(field["value"], proposal[name], name)
        self.assertEqual(draft["catalogue_metadata"]["application_intakes"]["value"], [JF, JUL])
        confirmed = ("approved", "derived", "verified")
        unconfirmed = [n for n, f in draft["programme_fields"].items() if f["status"] not in confirmed]
        self.assertEqual(len(unconfirmed), 14, "fields approved for preparation only")
        self.assertNotIn(draft["catalogue_metadata"]["application_intakes"]["status"], confirmed)
        self.assertEqual(len(draft["open_questions_for_owner"]), 4)
        self.assertEqual(len(draft["creation_blockers"]), 4)
        self.assertIn("GENERAL ADMISSIONS page", draft["programme_fields"]["link"]["note"])
        self.assertIn("LEGACY COMPATIBILITY FIELD", draft["programme_fields"]["requires_science"]["note"])


if __name__ == "__main__":
    unittest.main()
