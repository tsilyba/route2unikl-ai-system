# backend/tests/test_subject_catalogue.py
"""
Milestone M4-3D3A: the SPM subject catalogue and result normalisation (services/subject_catalogue.py,
data/subjects/spm_subject_catalogue.json).

Run from the backend directory:
    python -m unittest discover -s tests -t . -v

Safety: pure, file-based tests. No Firebase, network, emulator or AI provider is used; the isolation guards are
active. The live recommendation engine is not touched by this component.
"""
import ast
import copy
import itertools
import json
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from services import subject_catalogue as sc  # noqa: E402

CATALOGUE_FILE = BACKEND_DIR / "data" / "subjects" / "spm_subject_catalogue.json"
MODULE_FILE = BACKEND_DIR / "services" / "subject_catalogue.py"
OWNER_SOURCES = {"OWNER-M4-3D1", "OWNER-D13", "OWNER-T101", "OWNER-EN-ALIASES"}
PENDING_ALIASES = {"General Science": "SAINS", "Arabic Language": "BAHASA_ARAB"}


def document():
    return json.loads(CATALOGUE_FILE.read_text(encoding="utf-8"))


CATALOGUE = sc.SubjectCatalogue(document())


def match(text, **kwargs):
    return CATALOGUE.match_subject(text, **kwargs)


class CatalogueContentTests(unittest.TestCase):
    def test_the_default_catalogue_is_valid_and_complete_for_the_lp_2021_list(self):
        data = document()
        self.assertEqual(sc.validate_catalogue(data), [])
        self.assertIs(sc.load_catalogue().version, 1)
        subjects = data["subjects"]
        self.assertEqual(len(subjects), 95, "Lampiran 1 lists 95 SPM subjects")
        self.assertEqual(len({s["id"] for s in subjects}), 95)
        codes = [c["code"] for s in subjects for c in s["codes"]]
        self.assertEqual(len(codes), 95)
        self.assertEqual(len(set(codes)), 95)
        for subject in subjects:
            with self.subTest(subject=subject["id"]):
                self.assertEqual(subject["status"], "verified")
                self.assertIsNone(subject["name_en"], "no official English names were found; none are invented")
                for code in subject["codes"]:
                    self.assertIn("LP-S21", code["sources"])
                    self.assertEqual((code["from_exam_year"], code["to_exam_year"]), (2021, None))

    def test_core_science_technical_computing_business_and_arts_subjects_are_covered(self):
        expected = {"1103": "BAHASA_MELAYU", "1119": "BAHASA_INGGERIS", "1249": "SEJARAH", "1449": "MATEMATIK",
                    "3472": "MATEMATIK_TAMBAHAN", "1511": "SAINS", "4531": "FIZIK", "4541": "KIMIA", "4551": "BIOLOGI",
                    "4561": "SAINS_TAMBAHAN", "4572": "SAINS_SUKAN", "3770": "SAINS_KOMPUTER",
                    "3769": "SAINS_RUMAH_TANGGA", "3759": "LUKISAN_KEJURUTERAAN", "3763": "REKA_CIPTA",
                    "3771": "GRAFIK_KOMUNIKASI_TEKNIKAL", "3756": "PRINSIP_PERAKAUNAN", "3766": "PERNIAGAAN",
                    "3767": "EKONOMI", "2611": "PENDIDIKAN_SENI_VISUAL", "2216": "KESUSASTERAAN_MELAYU_KOMUNIKATIF",
                    "2206": "KESUSASTERAAN_INGGERIS", "7403": "PRODUKSI_MULTIMEDIA"}
        for code, subject_id in expected.items():
            with self.subTest(code=code):
                self.assertEqual(match(code).subject_id, subject_id)

    def test_owner_approved_aliases_come_only_from_documented_owner_decisions(self):
        for subject in document()["subjects"]:
            for alias in subject["aliases"]:
                if alias["status"] == "owner_approved":
                    self.assertIn(alias["source"], OWNER_SOURCES, alias)
                else:
                    self.assertEqual((alias["status"], alias["source"]), ("proposed", "PROPOSED-EN"), alias)

    def test_final_alias_counts_and_the_two_pending_aliases(self):
        aliases = [(s["id"], a) for s in document()["subjects"] for a in s["aliases"]]
        approved = [a for _sid, a in aliases if a["status"] == "owner_approved"]
        self.assertEqual(len(approved), 56, "20 earlier owner aliases + 36 English aliases approved on 2 Dec 2026")
        self.assertEqual(sum(1 for a in approved if a["source"] == "OWNER-EN-ALIASES"), 36)
        self.assertEqual({a["text"]: sid for sid, a in aliases if a["status"] == "proposed"}, PENDING_ALIASES)
        science = next(a for sid, a in aliases if a["text"] == "Science")
        self.assertEqual((science["status"], science["evidence"]), ("owner_approved", ["LP-REG20"]))
        self.assertIn("2020", document()["sources"]["LP-REG20"]["title"])

    def test_applied_science_is_a_historical_subject_outside_the_active_catalogue(self):
        data = document()
        self.assertEqual(len(data["subjects"]), 95, "the active catalogue stays at 95 subjects")
        [applied] = data["historical_subjects"]
        self.assertEqual((applied["id"], applied["name"], applied["status"]),
                         ("APPLIED_SCIENCE_HISTORICAL", "Applied Science", "historical_unverified"))
        self.assertEqual(applied["codes"], [{"code": "4581", "from_exam_year": None, "to_exam_year": None,
                                             "sources": ["UITM-SG39"]}], "no examination years are invented")
        active_codes = {c["code"] for s in data["subjects"] for c in s["codes"]}
        self.assertNotIn("4581", active_codes)
        self.assertNotIn("APPLIED_SCIENCE_HISTORICAL", CATALOGUE.subjects)

    def test_the_grade_scale_is_the_spm_scale(self):
        self.assertEqual(CATALOGUE.grades, ("A+", "A", "A-", "B+", "B", "C+", "C", "D", "E", "G"))
        self.assertEqual((CATALOGUE.credit_minimum, CATALOGUE.pass_minimum), ("C", "E"))


class SubjectMatchingTests(unittest.TestCase):
    def test_every_official_name_matches_exactly_with_case_and_spacing_variations(self):
        for subject in document()["subjects"]:
            name = subject["name_ms"]
            for variant in (name, name.upper(), name.lower(), f"  {name}  ", name.replace(" ", "   ")):
                with self.subTest(variant=variant):
                    result = match(variant)
                    self.assertEqual((result.status, result.subject_id, result.matched_by),
                                     (sc.MATCHED, subject["id"], "name"))

    def test_hyphen_dash_and_apostrophe_variants_are_normalised_deterministically(self):
        self.assertEqual(match("Al–Syariah").subject_id, "AL_SYARIAH")
        self.assertEqual(match("Al Syariah").subject_id, "AL_SYARIAH")
        self.assertEqual(match("Pendidikan Syari’ah Islamiah").subject_id, "PENDIDIKAN_SYARIAH_ISLAMIAH")
        self.assertEqual(match("sains rumah-tangga").subject_id, "SAINS_RUMAH_TANGGA")

    def test_owner_approved_aliases(self):
        cases = {"BM": "BAHASA_MELAYU", "Bahasa Malaysia": "BAHASA_MELAYU", "BI": "BAHASA_INGGERIS",
                 "English": "BAHASA_INGGERIS", "English Language": "BAHASA_INGGERIS", "Mathematics": "MATEMATIK",
                 "Maths": "MATEMATIK", "Math": "MATEMATIK", "History": "SEJARAH", "Add Maths": "MATEMATIK_TAMBAHAN",
                 "Additional Mathematics": "MATEMATIK_TAMBAHAN", "add. math": "MATEMATIK_TAMBAHAN",
                 "ADDMATH": "MATEMATIK_TAMBAHAN"}
        for text, subject_id in cases.items():
            with self.subTest(text=text):
                result = match(text)
                self.assertEqual((result.status, result.subject_id, result.matched_by), (sc.MATCHED, subject_id, "alias"))

    def test_matematik_moden_and_modern_mathematics_are_mathematics(self):
        for text in ("Matematik Moden", "MATEMATIK MODEN", "Modern Mathematics"):
            self.assertEqual(match(text).subject_id, "MATEMATIK", text)

    def test_mathematics_and_additional_mathematics_stay_separate(self):
        self.assertEqual(match("Matematik").subject_id, "MATEMATIK")
        self.assertEqual(match("Matematik Tambahan").subject_id, "MATEMATIK_TAMBAHAN")
        self.assertEqual(match("3472").subject_id, "MATEMATIK_TAMBAHAN")
        self.assertNotEqual(match("Add Math").subject_id, match("Math").subject_id)

    def test_bahasa_melayu_is_not_kesusasteraan_melayu(self):
        self.assertEqual(match("Kesusasteraan Melayu").status, sc.UNKNOWN_SUBJECT)
        self.assertEqual(match("Kesusasteraan Melayu Komunikatif").subject_id, "KESUSASTERAAN_MELAYU_KOMUNIKATIF")
        self.assertEqual(match("Pengajian Malaysia").status, sc.UNKNOWN_SUBJECT)
        self.assertEqual(match("Bahasa Melayu Komunikasi").status, sc.UNKNOWN_SUBJECT)

    def test_english_is_not_literature_in_english(self):
        self.assertEqual(match("English").subject_id, "BAHASA_INGGERIS")
        self.assertEqual(match("Bahasa Inggeris").subject_id, "BAHASA_INGGERIS")
        for text in ("Kesusasteraan Inggeris", "Literature in English", "English Literature"):
            self.assertEqual(match(text).subject_id, "KESUSASTERAAN_INGGERIS", text)
        self.assertEqual(match("English for Science and Technology").status, sc.UNKNOWN_SUBJECT)
        self.assertEqual(match("1119 Literature in English").status, sc.CODE_NAME_CONFLICT)

    def test_malay_literature_is_not_bahasa_melayu(self):
        self.assertEqual(match("Malay Language").subject_id, "BAHASA_MELAYU")
        self.assertEqual(match("Communicative Malay Literature").subject_id, "KESUSASTERAAN_MELAYU_KOMUNIKATIF")
        for text in ("Malay Literature", "Kesusasteraan Melayu"):
            result = match(text)
            self.assertEqual((result.status, result.subject_id), (sc.UNKNOWN_SUBJECT, None), text)
            self.assertNotIn("BAHASA_MELAYU", result.suggestions)
        self.assertEqual(match("1103 Communicative Malay Literature").status, sc.CODE_NAME_CONFLICT)

    def test_science_is_sains_and_every_science_named_subject_stays_distinct(self):
        expected = {"Science": "SAINS", "Sains": "SAINS", "1511": "SAINS", "Science (1511)": "SAINS",
                    "Additional Science": "SAINS_TAMBAHAN", "Sports Science": "SAINS_SUKAN",
                    "Computer Science": "SAINS_KOMPUTER", "Home Science": "SAINS_RUMAH_TANGGA",
                    "Physics": "FIZIK", "Chemistry": "KIMIA", "Biology": "BIOLOGI"}
        for text, subject_id in expected.items():
            with self.subTest(text=text):
                self.assertEqual((match(text).status, match(text).subject_id), (sc.MATCHED, subject_id))
        self.assertEqual(len({match(t).subject_id for t in ("Science", "Additional Science", "Sports Science",
                                                            "Computer Science", "Home Science")}), 5)
        applied = match("Applied Science")
        self.assertEqual((applied.status, applied.subject_id), (sc.HISTORICAL_SUBJECT, None))
        for text in ("Sciences", "Science Stream", "Sains Am", "Pure Science"):
            self.assertNotEqual(match(text).subject_id, "SAINS", "exact matching only: " + text)

    def test_physics_chemistry_and_biology_in_every_form(self):
        for subject_id, forms in {"FIZIK": ("Physics", "Fizik", "4531", "4531 Physics", "Physics (4531)"),
                                  "KIMIA": ("Chemistry", "Kimia", "4541", "Chemistry 4541"),
                                  "BIOLOGI": ("Biology", "Biologi", "4551", "4551 Biology")}.items():
            for text in forms:
                with self.subTest(text=text):
                    self.assertEqual((match(text).status, match(text).subject_id), (sc.MATCHED, subject_id))

    def test_additional_science_in_malay_and_english(self):
        self.assertEqual(match("Sains Tambahan").subject_id, "SAINS_TAMBAHAN")
        self.assertEqual(match("Additional Science").subject_id, "SAINS_TAMBAHAN")
        self.assertEqual(match("4561").subject_id, "SAINS_TAMBAHAN")
        self.assertNotEqual(match("Sains Tambahan").subject_id, match("Sains").subject_id)

    def test_sains_sukan_and_sains_komputer_are_distinct_subjects(self):
        ids = {match(text).subject_id for text in ("Sains", "Sains Sukan", "Sains Komputer", "Sains Rumah Tangga")}
        self.assertEqual(ids, {"SAINS", "SAINS_SUKAN", "SAINS_KOMPUTER", "SAINS_RUMAH_TANGGA"})

    def test_pending_aliases_are_suggestions_or_need_an_agreeing_code(self):
        for text, subject_id in PENDING_ALIASES.items():
            with self.subTest(text=text):
                alone = match(text)
                self.assertEqual((alone.status, alone.subject_id, alone.suggestions),
                                 (sc.UNAPPROVED_ALIAS, None, (subject_id,)))
        self.assertEqual(tuple(match("1511 General Science"))[:3], (sc.MATCHED, "SAINS", "code_and_pending_alias"))
        self.assertEqual(tuple(match("Arabic Language (2361)"))[:3],
                         (sc.MATCHED, "BAHASA_ARAB", "code_and_pending_alias"))
        for text in ("1511 Arabic Language", "2361 General Science", "5403 Arabic Language", "5305 Arabic Language",
                     "4561 General Science"):
            with self.subTest(text=text):
                self.assertEqual((match(text).status, match(text).subject_id), (sc.CODE_NAME_CONFLICT, None))

    def test_proposed_aliases_never_recognise_a_subject(self):
        for subject in document()["subjects"]:
            for alias in subject["aliases"]:
                if alias["status"] == "proposed":
                    with self.subTest(alias=alias["text"]):
                        result = match(alias["text"])
                        self.assertEqual((result.status, result.subject_id), (sc.UNAPPROVED_ALIAS, None))
                        self.assertEqual(result.suggestions, (subject["id"],))

    def test_unknown_and_invented_subjects(self):
        for text in ("XYZ", "Underwater Basket Weaving", "Fizzik", "9999", "Matematik Lanjutan"):
            with self.subTest(text=text):
                result = match(text)
                self.assertEqual((result.status, result.subject_id), (sc.UNKNOWN_SUBJECT, None))
        self.assertEqual(match("Fizzik").suggestions, ("FIZIK",), "a suggestion is offered, never applied")
        for value in (None, "", "   ", 5, ["Fizik"]):
            self.assertEqual(match(value).status, sc.MISSING_SUBJECT)

    def test_subject_codes_and_combined_forms(self):
        for subject in document()["subjects"]:
            code = subject["codes"][0]["code"]
            with self.subTest(code=code):
                self.assertEqual((match(code).subject_id, match(code).matched_by), (subject["id"], "code"))
        for text in ("Matematik (1449)", "1449 Matematik", "Matematik 1449", "1449 - Mathematics", "Mathematics (1449)"):
            with self.subTest(text=text):
                result = match(text)
                self.assertEqual((result.status, result.subject_id, result.matched_by),
                                 (sc.MATCHED, "MATEMATIK", "code_and_name"))

    def test_conflicting_codes_and_names(self):
        for text in ("1449 Fizik", "Fizik (1449)", "1103 Bahasa Inggeris", "3472 Matematik", "1449 Unknown Subject",
                     "4561 Science", "Science (4572)", "3770 Science", "1511 Computer Science", "4531 Chemistry",
                     "1511 Additional Science"):
            with self.subTest(text=text):
                result = match(text)
                self.assertEqual((result.status, result.subject_id), (sc.CODE_NAME_CONFLICT, None))
        self.assertEqual(match("Fizik (9999)").status, sc.UNKNOWN_SUBJECT)

    def test_historical_applied_science_requires_review_and_is_never_an_active_subject(self):
        for text in ("Applied Science", "APPLIED SCIENCE", "4581", "4581 Applied Science", "Applied Science (4581)"):
            with self.subTest(text=text):
                result = match(text)
                self.assertEqual((result.status, result.subject_id, result.historical_id),
                                 (sc.HISTORICAL_SUBJECT, None, "APPLIED_SCIENCE_HISTORICAL"))
                self.assertEqual(match(text, exam_year=2021).status, sc.HISTORICAL_SUBJECT)
        for text in ("4581 Sains", "4581 Sains Tambahan", "1511 Applied Science", "4561 Applied Science"):
            with self.subTest(text=text):
                self.assertEqual((match(text).status, match(text).subject_id), (sc.CODE_NAME_CONFLICT, None))
        resolved = CATALOGUE.resolve_results([{"subject": "Applied Science", "grade": "A"},
                                              {"subject": "Bahasa Melayu", "grade": "A"}])
        self.assertEqual(resolved.grades, {"BAHASA_MELAYU": "A"}, "never mapped to Sains or Sains Tambahan")
        [issue] = resolved.issues
        self.assertEqual((issue.issue, issue.subject_id, issue.historical_id, issue.original_grade),
                         (sc.HISTORICAL_SUBJECT, None, "APPLIED_SCIENCE_HISTORICAL", "A"))
        self.assertTrue(resolved.requires_review)
        self.assertFalse(CATALOGUE.resolve_results([{"subject": "Fizik", "grade": "A"}]).requires_review)

    def test_codes_respect_the_exam_year_coverage(self):
        self.assertEqual(match("1449", exam_year=2021).subject_id, "MATEMATIK")
        self.assertEqual(match("1449", exam_year=2026).subject_id, "MATEMATIK")
        old = match("1449", exam_year=2020)
        self.assertEqual((old.status, old.subject_id, old.suggestions),
                         (sc.CODE_NOT_VALID_FOR_EXAM_YEAR, None, ("MATEMATIK",)))
        self.assertEqual(match("Matematik", exam_year=2020).subject_id, "MATEMATIK", "names are not year-bound")


class GradeTests(unittest.TestCase):
    def test_grade_ordering_and_thresholds(self):
        grades = CATALOGUE.grades
        for better, worse in zip(grades, grades[1:]):
            self.assertLess(CATALOGUE.grade_rank(better), CATALOGUE.grade_rank(worse))
        self.assertTrue(CATALOGUE.meets("A+", "A"))
        self.assertFalse(CATALOGUE.meets("A", "A+"), "A+ and A are distinct grades")
        self.assertEqual([g for g in grades if CATALOGUE.is_credit(g)], ["A+", "A", "A-", "B+", "B", "C+", "C"])
        self.assertEqual([g for g in grades if CATALOGUE.is_pass(g)], ["A+", "A", "A-", "B+", "B", "C+", "C", "D", "E"])
        self.assertEqual(CATALOGUE.lowest(["A", "G", "C"]), "G")

    def test_grade_status_distinguishes_every_kind_of_value(self):
        expected = {"A+": sc.GRADE_CREDIT, "c": sc.GRADE_CREDIT, " C+ ": sc.GRADE_CREDIT, "D": sc.GRADE_PASS,
                    "E": sc.GRADE_PASS, "G": sc.GRADE_FAIL, "TH": sc.GRADE_ABSENT, "th": sc.GRADE_ABSENT,
                    "Tidak Hadir": sc.GRADE_ABSENT, None: sc.GRADE_MISSING, "": sc.GRADE_MISSING,
                    "   ": sc.GRADE_MISSING, "B2": sc.GRADE_CEFR, "pre-a1": sc.GRADE_CEFR, "C1": sc.GRADE_CEFR,
                    "F": sc.GRADE_INVALID, "A++": sc.GRADE_INVALID, "Lulus": sc.GRADE_INVALID, 5: sc.GRADE_INVALID}
        for value, status in list(expected.items()) + [(["A"], sc.GRADE_INVALID), ({"grade": "A"}, sc.GRADE_INVALID)]:
            with self.subTest(value=repr(value)):
                self.assertEqual(CATALOGUE.grade_status(value), status)
        self.assertEqual(set(CATALOGUE.absent_markers) & set(CATALOGUE.grades), set())
        self.assertEqual(set(CATALOGUE.cefr_levels) & set(CATALOGUE.grades), set())

    def test_grade_normalisation(self):
        self.assertEqual(CATALOGUE.normalize_grade(" a+ "), "A+")
        for value in ("TH", "F", "A++", "", " ", None, 5, "Lulus", "CEFR B2", ["A"]):
            with self.subTest(value=repr(value)):
                self.assertIsNone(CATALOGUE.normalize_grade(value))


class ResultResolutionTests(unittest.TestCase):
    def issues(self, resolved):
        return [(i.index, i.issue, i.subject_id) for i in resolved.issues]

    def test_duplicate_aliases_for_one_subject_count_once(self):
        resolved = CATALOGUE.resolve_results([{"subject": "BM", "grade": "A"}, {"subject": "Bahasa Melayu", "grade": "A"},
                                              {"subject": "1103", "grade": "a"}])
        self.assertEqual(resolved.grades, {"BAHASA_MELAYU": "A"})
        self.assertEqual(self.issues(resolved), [(1, sc.DUPLICATE_SUBJECT, "BAHASA_MELAYU"),
                                                 (2, sc.DUPLICATE_SUBJECT, "BAHASA_MELAYU")])
        self.assertFalse(resolved.has_blocking_issues)
        self.assertEqual(CATALOGUE.count_credits(resolved.grades), 1)

    def test_conflicting_duplicate_grades_resolve_to_the_lowest(self):
        resolved = CATALOGUE.resolve_results([{"subject": "Matematik", "grade": "A"}, {"subject": "Mathematics", "grade": "G"},
                                              {"subject": "Math", "grade": "C"}])
        self.assertEqual(resolved.grades, {"MATEMATIK": "G"})
        self.assertIn((0, sc.CONFLICTING_GRADES, "MATEMATIK"), self.issues(resolved))

    def test_missing_and_malformed_grades_exclude_the_subject(self):
        cases = {"missing": [{"subject": "Matematik"}], "empty": [{"subject": "Matematik", "grade": " "}],
                 "invalid": [{"subject": "Matematik", "grade": "X"}], "number": [{"subject": "Matematik", "grade": 1}],
                 "absent": [{"subject": "Matematik", "grade": "TH"}],
                 "with a valid duplicate": [{"subject": "Matematik", "grade": "A"}, {"subject": "Matematik", "grade": "X"}]}
        for name, entries in cases.items():
            with self.subTest(case=name):
                resolved = CATALOGUE.resolve_results(entries)
                self.assertNotIn("MATEMATIK", resolved.grades)
                self.assertEqual(resolved.excluded_subjects, ("MATEMATIK",))
                self.assertTrue(resolved.has_blocking_issues)
        self.assertEqual(self.issues(CATALOGUE.resolve_results(cases["missing"])), [(0, sc.MISSING_GRADE, "MATEMATIK")])
        self.assertEqual(self.issues(CATALOGUE.resolve_results(cases["invalid"])), [(0, sc.INVALID_GRADE, "MATEMATIK")])
        self.assertEqual(self.issues(CATALOGUE.resolve_results(cases["absent"])), [(0, sc.ABSENT_RESULT, "MATEMATIK")])

    def test_absent_cefr_missing_and_invalid_grades_never_produce_a_result(self):
        entries = [{"subject": "Bahasa Melayu", "grade": "TH"}, {"subject": "Sejarah", "grade": " tidak  hadir "},
                   {"subject": "English", "grade": "B2"}, {"subject": "Matematik", "grade": "Lulus"},
                   {"subject": "Fizik"}, {"subject": "Kimia", "grade": "G"}, {"subject": "Biologi", "grade": "E"},
                   {"subject": "Sains", "grade": "C"}]
        resolved = CATALOGUE.resolve_results(entries)
        self.assertEqual(resolved.grades, {"KIMIA": "G", "BIOLOGI": "E", "SAINS": "C"})
        self.assertEqual(set(resolved.excluded_subjects), {"BAHASA_MELAYU", "SEJARAH", "BAHASA_INGGERIS", "MATEMATIK", "FIZIK"})
        self.assertEqual(set(resolved.absent_subjects), {"BAHASA_MELAYU", "SEJARAH"})
        self.assertEqual(self.issues(resolved), [(0, sc.ABSENT_RESULT, "BAHASA_MELAYU"), (1, sc.ABSENT_RESULT, "SEJARAH"),
                                                 (2, sc.CEFR_LEVEL_NOT_SPM_GRADE, "BAHASA_INGGERIS"),
                                                 (3, sc.INVALID_GRADE, "MATEMATIK"), (4, sc.MISSING_GRADE, "FIZIK")])
        self.assertEqual((CATALOGUE.count_credits(resolved.grades), CATALOGUE.count_passes(resolved.grades)), (1, 2))
        mixed = CATALOGUE.resolve_results([{"subject": "Sejarah", "grade": "A"}, {"subject": "History", "grade": "TH"}])
        self.assertEqual((mixed.grades, mixed.absent_subjects), ({}, ("SEJARAH",)), "an absent duplicate excludes")
        for grade in ("TH", "B1", "", None, "X"):
            with self.subTest(grade=repr(grade)):
                aliased = CATALOGUE.resolve_results([{"subject": "Physics", "grade": "A"}, {"subject": "Fizik", "grade": grade}])
                self.assertEqual(aliased.grades, {}, "an approved alias cannot rescue an excluded subject")

    def test_approved_aliases_cannot_introduce_duplicate_credits(self):
        entries = [{"subject": "Physics", "grade": "A"}, {"subject": "Fizik", "grade": "A"}, {"subject": "4531", "grade": "B"},
                   {"subject": "Science", "grade": "A"}, {"subject": "Sains", "grade": "A+"},
                   {"subject": "Literature in English", "grade": "A"}, {"subject": "English Literature", "grade": "A"},
                   {"subject": "Accounting", "grade": "C"}, {"subject": "Principles of Accounting", "grade": "B"}]
        resolved = CATALOGUE.resolve_results(entries)
        self.assertEqual(resolved.grades, {"FIZIK": "B", "SAINS": "A", "KESUSASTERAAN_INGGERIS": "A",
                                           "PRINSIP_PERAKAUNAN": "C"})
        self.assertEqual(CATALOGUE.count_credits(resolved.grades), 4)
        self.assertEqual(sum(1 for i in resolved.issues if i.issue == sc.DUPLICATE_SUBJECT), 5)

    def test_unknown_subjects_never_count_and_keep_the_original_input(self):
        entries = [{"subject": "Bahasa Melayu", "grade": "A"}, {"subject": "XYZ", "grade": "A"},
                   {"subject": "Kesusasteraan Melayu", "grade": "A+"}, {"subject": "General Science", "grade": "A"},
                   {"subject": "1449 Fizik", "grade": "A"}, "not an entry", {"grade": "A"}]
        resolved = CATALOGUE.resolve_results(entries)
        self.assertEqual(resolved.grades, {"BAHASA_MELAYU": "A"})
        self.assertEqual(CATALOGUE.count_credits(resolved.grades), 1)
        by_index = {i.index: i for i in resolved.issues}
        self.assertEqual((by_index[1].issue, by_index[1].original_subject, by_index[1].original_grade),
                         (sc.UNKNOWN_SUBJECT, "XYZ", "A"))
        self.assertEqual(by_index[2].issue, sc.UNKNOWN_SUBJECT)
        self.assertEqual((by_index[3].issue, by_index[3].suggestions), (sc.UNAPPROVED_ALIAS, ("SAINS",)))
        self.assertEqual(by_index[4].issue, sc.CODE_NAME_CONFLICT)
        self.assertEqual(by_index[5].issue, sc.MALFORMED_ENTRY)
        self.assertEqual(by_index[6].issue, sc.MISSING_SUBJECT)
        for value in (None, "results", {"subject": "BM"}):
            resolved = CATALOGUE.resolve_results(value)
            self.assertEqual((resolved.grades, resolved.issues[0].issue), ({}, sc.MALFORMED_ENTRY))

    def test_resolution_is_order_independent(self):
        entries = [{"subject": "BM", "grade": "C"}, {"subject": "Bahasa Melayu", "grade": "A"},
                   {"subject": "Mathematics", "grade": "B"}, {"subject": "1449", "grade": "B+"},
                   {"subject": "Sejarah", "grade": "TH"}, {"subject": "Sejarah", "grade": "A"},
                   {"subject": "Fizik", "grade": "A"}]
        expected = CATALOGUE.resolve_results(entries)
        self.assertEqual(expected.grades, {"BAHASA_MELAYU": "C", "MATEMATIK": "B", "FIZIK": "A"})
        for permutation in itertools.permutations(entries):
            resolved = CATALOGUE.resolve_results(list(permutation))
            self.assertEqual(resolved.grades, expected.grades)
            self.assertEqual(set(resolved.excluded_subjects), {"SEJARAH"})
            self.assertEqual(sorted(i.issue for i in resolved.issues), sorted(i.issue for i in expected.issues))

    def test_alias_duplicate_resolution_is_order_independent(self):
        entries = [{"subject": "Physics", "grade": "A"}, {"subject": "4531 Fizik", "grade": "C"},
                   {"subject": "Science", "grade": "B"}, {"subject": "Sains", "grade": "TH"},
                   {"subject": "Chemistry", "grade": "A"}, {"subject": "Applied Science", "grade": "A"},
                   {"subject": "General Science", "grade": "A"}]
        expected = CATALOGUE.resolve_results(entries)
        self.assertEqual(expected.grades, {"FIZIK": "C", "KIMIA": "A"})
        for permutation in itertools.permutations(entries):
            resolved = CATALOGUE.resolve_results(list(permutation))
            self.assertEqual(resolved.grades, expected.grades)
            self.assertEqual((resolved.excluded_subjects, resolved.absent_subjects), (("SAINS",), ("SAINS",)))
            self.assertTrue(resolved.requires_review)
            self.assertEqual(sorted(i.issue for i in resolved.issues), sorted(i.issue for i in expected.issues))


class CatalogueValidationTests(unittest.TestCase):
    def assert_invalid(self, change, expected):
        data = copy.deepcopy(document())
        change(data)
        errors = sc.validate_catalogue(data)
        self.assertTrue(any(expected in e for e in errors), errors)
        with self.assertRaises(sc.CatalogueError):
            sc.SubjectCatalogue(data)

    def subject(self, data, subject_id):
        return next(s for s in data["subjects"] if s["id"] == subject_id)

    def test_duplicate_identifiers_codes_and_names_are_rejected(self):
        self.assert_invalid(lambda d: d["subjects"].append(copy.deepcopy(d["subjects"][0])), "duplicate subject id")
        self.assert_invalid(lambda d: self.subject(d, "FIZIK")["codes"][0].update(code="4541"),
                            "code 4541 is used by")
        self.assert_invalid(lambda d: self.subject(d, "FIZIK").update(name_ms="Kimia"), "is also used by")
        self.assert_invalid(lambda d: self.subject(d, "FIZIK")["aliases"].append(
            {"text": "BM", "status": "owner_approved", "source": "OWNER-M4-3D1"}), "is also used by")
        self.assert_invalid(lambda d: self.subject(d, "FIZIK")["aliases"].append(
            {"text": "Fizik", "status": "proposed", "source": "PROPOSED-EN"}), "listed twice")

    def test_malformed_entries_are_rejected(self):
        cases = [
            (lambda d: self.subject(d, "FIZIK").update(id="fizik"), "upper-case identifier"),
            (lambda d: self.subject(d, "FIZIK")["codes"][0].update(code="453"), "four-digit"),
            (lambda d: self.subject(d, "FIZIK")["codes"][0].update(sources=["UNKNOWN"]), "known sources"),
            (lambda d: self.subject(d, "FIZIK")["codes"][0].update(to_exam_year=2019), "exam-year range"),
            (lambda d: self.subject(d, "FIZIK")["aliases"].append({"text": "Physics 2", "status": "verified",
                                                                   "source": "PROPOSED-EN"}), "each alias"),
            (lambda d: self.subject(d, "FIZIK")["aliases"].append({"text": "4531", "status": "proposed",
                                                                   "source": "PROPOSED-EN"}), "subject code"),
            (lambda d: self.subject(d, "FIZIK").update(status="draft"), "status must be"),
            (lambda d: self.subject(d, "FIZIK").update(name_ms=""), "name_ms"),
            (lambda d: d["grade_scale"].update(grades=["A", "A", "B"]), "distinct"),
            (lambda d: d["grade_scale"].update(credit_minimum="E", pass_minimum="C"), "credit_minimum"),
            (lambda d: d.update(qualification="STPM"), "qualification"),
            (lambda d: d["grade_scale"].update(absent_markers=["TH", "G"]), "must not overlap the grades"),
            (lambda d: d["grade_scale"].update(cefr_levels=["TH"]), "must not overlap"),
            (lambda d: d["grade_scale"].update(absent_markers=["th"]), "normalised upper-case"),
            (lambda d: d["grade_scale"].update(cefr_source="UNKNOWN"), "cefr_source"),
            (lambda d: d.update(subjects=[]), "subjects"),
            (lambda d: d["historical_subjects"][0]["codes"][0].update(code="1511"), "code 1511 is used by"),
            (lambda d: d["historical_subjects"][0].update(name="Sains"), "is also used by"),
            (lambda d: d["historical_subjects"][0].update(id="SAINS"), "duplicate subject id"),
            (lambda d: d["historical_subjects"][0].update(status="verified"), "historical status"),
            (lambda d: d["historical_subjects"][0]["codes"][0].update(sources=["UNKNOWN"]), "known sources"),
            (lambda d: d["historical_subjects"][0]["codes"][0].update(to_exam_year="2002"), "exam years"),
            (lambda d: d.update(historical_subjects={}), "historical_subjects must be a list"),
            (lambda d: self.subject(d, "SAINS")["aliases"][0].update(evidence=["UNKNOWN"]), "alias evidence"),
            (lambda d: self.subject(d, "SAINS")["aliases"][0].update(evidence=[]), "alias evidence"),
        ]
        for change, expected in cases:
            with self.subTest(expected=expected):
                self.assert_invalid(change, expected)
        self.assertEqual(sc.validate_catalogue([]), ["the catalogue must be an object"])

    def test_an_unreadable_catalogue_file_fails_closed(self):
        with self.assertRaises(sc.CatalogueError):
            sc.load_catalogue_document(BACKEND_DIR / "data" / "subjects" / "does_not_exist.json")


class IsolationOfLiveBehaviourTests(unittest.TestCase):
    def code(self, path):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            body = getattr(node, "body", None)
            if isinstance(body, list) and body and isinstance(body[0], ast.Expr) \
                    and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
                node.body = body[1:] or [ast.Pass()]
        return ast.unparse(tree)

    def test_the_component_reads_only_its_catalogue_file(self):
        code = self.code(MODULE_FILE)
        for forbidden in ("firebase", "firestore", "google", "requests", "urllib", "http", "os.environ", "getenv",
                          "socket", "chroma", "open(path, 'w'", "write_text"):
            self.assertNotIn(forbidden, code)

    def test_the_live_recommendation_engine_does_not_use_the_catalogue_yet(self):
        for path in (BACKEND_DIR / "services" / "recommendation_service.py", BACKEND_DIR / "routes" / "assessment.py"):
            self.assertNotIn("subject_catalogue", path.read_text(encoding="utf-8"), path.name)


if __name__ == "__main__":
    unittest.main()
