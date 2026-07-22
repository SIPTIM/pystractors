"""Extractor for the "Telegrafi e Telefoni" bimonthly technical bulletin
(Ministero delle Poste e Telegrafi), 1920-1924, 29 issues.

Reproduces the OCR recipe validated by hand against page images:
pdftoppm at 400 dpi, tesseract -l ita --psm 1, one page rendered/OCR'd/deleted
at a time (never materializing the whole PDF as PNGs at once).

Source layout (read-only):
    $TIM_GDRIVE/Research/Data/Raw/TIM_Archive/Sites_telephone_network/
        Telegrafi_e_telefoni_1920_1924/<year>/Telegrafi_telefoni_<year>_<n>.pdf

Output layout (written):
    $TIM_GDRIVE/Research/Data/Processed/TIM_Archive/Sites_Telephone_Network/
        Telegrafi_e_telefoni_1920_1924/<year>/<issue>.txt
        Telegrafi_e_telefoni_1920_1924/manifest.csv

Note the source/processed casing mismatch on "Sites_telephone_network" vs.
"Sites_Telephone_Network" is intentional — it matches the casing already
established by sibling datasets under Processed/TIM_Archive.
"""
from __future__ import annotations

import argparse
import csv
import logging
from pathlib import Path

from pystractors import config
from pystractors.ocr import check_toolchain, page_count, render_and_ocr_page

RAW_SUBDIR = ("Sites_telephone_network", "Telegrafi_e_telefoni_1920_1924")
PROCESSED_SUBDIR = ("Sites_Telephone_Network", "Telegrafi_e_telefoni_1920_1924")
YEARS = (1920, 1921, 1922, 1923, 1924)

PAGE_MARKER = "===== PDF_PAGE {page} ====="

log = logging.getLogger(__name__)


def raw_root() -> Path:
    return config.raw_dir(*RAW_SUBDIR)


def processed_root() -> Path:
    return config.processed_dir(*PROCESSED_SUBDIR)


def iter_issues(years: tuple[int, ...] = YEARS):
    """Yield (year, pdf_path) for every issue PDF, in a stable order."""
    for year in years:
        year_dir = raw_root() / str(year)
        for pdf_path in sorted(year_dir.glob("*.pdf")):
            yield year, pdf_path


def extract_issue(
    pdf_path: Path,
    out_txt: Path,
    scratch_dir: Path,
    dpi: int = 400,
    psm: int = 1,
    pages: list[int] | None = None,
) -> int:
    """OCR pages of one issue PDF into a single text file with page markers.

    By default OCRs every page. Pass `pages` (1-indexed) to process only a
    subset, e.g. for smoke-testing a single page without paying for the
    whole issue.
    """
    scratch_dir.mkdir(parents=True, exist_ok=True)
    out_txt.parent.mkdir(parents=True, exist_ok=True)
    n_pages = page_count(pdf_path)
    target_pages = pages if pages is not None else range(1, n_pages + 1)

    with out_txt.open("w", encoding="utf-8") as f:
        for p in target_pages:
            text = render_and_ocr_page(pdf_path, p, scratch_dir, dpi=dpi, psm=psm)
            f.write(PAGE_MARKER.format(page=p) + "\n")
            f.write(text)
            f.write("\n")
    return n_pages


def run(years: tuple[int, ...] = YEARS, dpi: int = 400, psm: int = 1, scratch_dir: Path | None = None) -> None:
    check_toolchain()

    scratch_dir = scratch_dir or Path("/tmp/pystractors_scratch")
    out_root = processed_root()
    out_root.mkdir(parents=True, exist_ok=True)
    manifest_path = out_root / "manifest.csv"

    write_header = not manifest_path.exists()
    with manifest_path.open("a", newline="", encoding="utf-8") as mf:
        writer = csv.writer(mf)
        if write_header:
            writer.writerow(["year", "issue_file", "pdf_pages", "out_txt", "status"])

        for year, pdf_path in iter_issues(years):
            out_txt = out_root / str(year) / f"{pdf_path.stem}.txt"
            log.info("OCR %s/%s", year, pdf_path.name)
            try:
                n_pages = extract_issue(pdf_path, out_txt, scratch_dir, dpi=dpi, psm=psm)
                writer.writerow([year, pdf_path.stem, n_pages, out_txt.name, "done"])
            except Exception:
                log.exception("failed on %s", pdf_path)
                writer.writerow([year, pdf_path.stem, "", out_txt.name, "error"])
            mf.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--years", type=int, nargs="*", default=list(YEARS))
    parser.add_argument("--dpi", type=int, default=400)
    parser.add_argument("--psm", type=int, default=1)
    parser.add_argument("--scratch-dir", type=Path, default=Path("/tmp/pystractors_scratch"))
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run(years=tuple(args.years), dpi=args.dpi, psm=args.psm, scratch_dir=args.scratch_dir)


if __name__ == "__main__":
    main()
