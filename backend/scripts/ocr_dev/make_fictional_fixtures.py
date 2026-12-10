# backend/scripts/ocr_dev/make_fictional_fixtures.py
"""
Developer-only: draws FICTIONAL SPM-style result slips for the OCR harness (Student Batch 1B). Every slip carries a
"FICTIONAL TEST DATA - NOT A REAL RESULT SLIP" banner and invented identifiers (fictional_slips.py). The layout is a
simple table, not a copy of an official design.

Requires Pillow (not a backend dependency). Writes ONLY to a directory outside the repository, plus a manifest with
the SHA-256 of each image; run_ocr_dev_harness.py sends only images whose hashes match that manifest.

    python backend\\scripts\\ocr_dev\\make_fictional_fixtures.py --out <directory outside the repository>
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ImportError:                                   # pragma: no cover - developer tool
    sys.exit("Pillow is required: python -m pip install pillow (in a developer environment, not the backend venv)")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fictional_slips as slips  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]


def font(size):
    for name in ("arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def draw_slip(rows):
    image = Image.new("RGB", (1400, 1100), "white")
    pen = ImageDraw.Draw(image)
    big, normal, small = font(40), font(30), font(24)
    pen.rectangle((0, 0, 1400, 70), fill=(200, 0, 0))
    pen.text((30, 15), slips.BANNER, fill="white", font=big)
    pen.text((30, 100), "KEPUTUSAN PEPERIKSAAN (CONTOH FIKSYEN)", fill="black", font=big)
    pen.text((30, 170), f"NAMA: {slips.FICTIONAL_NAME}", fill="black", font=normal)
    pen.text((30, 215), f"NO. K/P: {slips.FICTIONAL_IC}    ANGKA GILIRAN: {slips.FICTIONAL_INDEX}", fill="black", font=normal)
    pen.text((30, 260), slips.FICTIONAL_SCHOOL, fill="black", font=normal)
    top = 330
    pen.line((30, top - 10, 1370, top - 10), fill="black", width=2)
    for i, (code, subject, grade, _sid, _grade) in enumerate(rows):
        y = top + i * 62
        pen.text((40, y), code, fill="black", font=normal)
        pen.text((180, y), subject, fill="black", font=normal)
        pen.text((1150, y), grade, fill="black", font=normal)
    pen.text((30, 1050), slips.BANNER, fill=(200, 0, 0), font=small)
    return image


def apply_variant(image, variant):
    if variant == "rotated":
        return image.rotate(6, expand=True, fillcolor="white")
    if variant == "blurry":
        return image.filter(ImageFilter.GaussianBlur(radius=2.2))
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True, help="output directory OUTSIDE the repository")
    out = Path(parser.parse_args().out).resolve()
    if out == REPO_ROOT or REPO_ROOT in out.parents:
        sys.exit("Refusing to write inside the repository: choose a directory outside it.")
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"notice": slips.BANNER, "images": {}}
    for fixture_id, file_name, rows, variant in slips.FIXTURES:
        image = apply_variant(draw_slip(rows), variant)
        path = out / file_name
        if file_name.endswith(".jpg"):
            image.save(path, "JPEG", quality=70)
        else:
            image.save(path, "PNG")
        manifest["images"][file_name] = {"fixture": fixture_id,
                                          "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        print(f"wrote {path.name} ({fixture_id})")
    (out / slips.MANIFEST_NAME).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"manifest: {out / slips.MANIFEST_NAME}")


if __name__ == "__main__":
    main()
