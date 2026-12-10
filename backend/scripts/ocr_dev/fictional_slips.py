# backend/scripts/ocr_dev/fictional_slips.py
"""
FICTIONAL TEST DATA for the developer-only OCR harness (Student Batch 1B). Every name, number and result here is
invented. Nothing is copied from a real result slip. The images built from it carry a "FICTIONAL TEST DATA" banner.

Each row: (printed code, printed subject text, printed grade, the correct canonical subject ID, the correct grade or
None). The harness reports whether the correct subject was matched exactly by the catalogue or only reached through a
suggestion (abbreviations the student must choose). An expected grade of None means the printed grade is deliberately
missing or ambiguous, so no grade should be accepted without the student's correction.
"""

FICTIONAL_NAME = "CALON CONTOH FIKSYEN"              # fictional identifiers: must never survive output filtering
FICTIONAL_IC = "000000-00-0000"
FICTIONAL_INDEX = "ZZ999 F99"
FICTIONAL_SCHOOL = "SEKOLAH MENENGAH FIKSYEN"
BANNER = "FICTIONAL TEST DATA - NOT A REAL RESULT SLIP"

STANDARD_ROWS = (
    ("1103", "BAHASA MELAYU", "A", "BAHASA_MELAYU", "A"),
    ("1119", "BAHASA INGGERIS", "B+", "BAHASA_INGGERIS", "B+"),
    ("1223", "PENDIDIKAN ISLAM", "A-", "PENDIDIKAN_ISLAM", "A-"),
    ("1249", "SEJARAH", "B", "SEJARAH", "B"),
    ("1449", "MATEMATIK", "A", "MATEMATIK", "A"),
    ("3472", "MATEMATIK TAMBAHAN", "C+", "MATEMATIK_TAMBAHAN", "C+"),
    ("4531", "FIZIK", "B", "FIZIK", "B"),
    ("4541", "KIMIA", "C", "KIMIA", "C"),
    ("4551", "BIOLOGI", "A+", "BIOLOGI", "A+"),
)

ABBREVIATED_ROWS = (
    ("1103", "B. MELAYU", "A", "BAHASA_MELAYU", "A"),
    ("1119", "B. INGGERIS", "B", "BAHASA_INGGERIS", "B"),
    ("1223", "PEND. ISLAM", "A-", "PENDIDIKAN_ISLAM", "A-"),
    ("1249", "SEJ.", "B+", "SEJARAH", "B+"),
    ("1449", "MATE.", "A", "MATEMATIK", "A"),
    ("3472", "MATE. TAMB.", "C", "MATEMATIK_TAMBAHAN", "C"),
    ("3756", "PRINSIP PERAKAUNAN", "B", "PRINSIP_PERAKAUNAN", "B"),
)

AMBIGUOUS_ROWS = (
    ("1103", "BAHASA MELAYU", "A", "BAHASA_MELAYU", "A"),
    ("1119", "BAHASA INGGERIS", "", "BAHASA_INGGERIS", None),          # grade missing
    ("1225", "PENDIDIKAN MORAL", "B?", "PENDIDIKAN_MORAL", None),      # ambiguous grade
    ("1249", "SEJARAH", "TH", "SEJARAH", "TH"),                        # did not sit
    ("1449", "MATEMATIK", "A/B", "MATEMATIK", None),                   # two grades printed
    ("1511", "SAINS", "C", "SAINS", "C"),
)

# (fixture id, image file name, rows, variant). Variants are applied by make_fictional_fixtures.py.
FIXTURES = (
    ("clear", "fictional_slip_clear.png", STANDARD_ROWS, "clear"),
    ("rotated", "fictional_slip_rotated.png", STANDARD_ROWS, "rotated"),
    ("blurry", "fictional_slip_blurry.jpg", STANDARD_ROWS, "blurry"),
    ("abbreviated", "fictional_slip_abbreviated.png", ABBREVIATED_ROWS, "clear"),
    ("ambiguous", "fictional_slip_ambiguous_grades.png", AMBIGUOUS_ROWS, "clear"),
)

MANIFEST_NAME = "fictional_manifest.json"
