"""Spot-check tesseract OCR quality on the telegrafi_telefoni corpus against
docstrange as an independent second opinion.

Not a re-extraction: docstrange cloud calls cost quota/money, so this samples
a handful of pages per completed issue rather than running the whole corpus.
Low-agreement pages are flagged for a manual look at the actual page image —
same discipline as the rest of this archive's transcription work: OCR
agreement is a signal, not proof: a manual check against the page image is
what promotes a reading to data (see
literature/telephone-communications/concessionari-1920-trascrizione.md for
the failure mode this guards against — confident, wrong, self-consistent
misreads).

Requires the optional `qa` extra: `pip install -e ".[qa]"`, plus a
NANONETS_API_KEY env var (see pystractors.nanonets_client).
"""
from __future__ import annotations

import argparse
import csv
import random
from dataclasses import asdict
from pathlib import Path

from pystractors.extractors import telegrafi_telefoni as tt
from pystractors.qa.ocr_quality import parse_pages, score_agreement

LOW_AGREEMENT_JACCARD = 0.5


def completed_issue_txts() -> list[Path]:
    """All issue .txt files already written under the processed tree."""
    out_root = tt.processed_root()
    return sorted(out_root.glob("*/*.txt"))


def sample_pages(
    issue_txts: list[Path], n_per_issue: int = 3, seed: int = 42
) -> list[tuple[Path, int, str]]:
    """Pick a reproducible random sample of (issue_txt, page_num, page_text)
    across the given issue transcriptions.
    """
    rng = random.Random(seed)
    sample: list[tuple[Path, int, str]] = []
    for txt_path in issue_txts:
        pages = parse_pages(txt_path.read_text(encoding="utf-8"))
        page_nums = sorted(pages)
        if not page_nums:
            continue
        chosen = rng.sample(page_nums, k=min(n_per_issue, len(page_nums)))
        for p in sorted(chosen):
            sample.append((txt_path, p, pages[p]))
    return sample


def source_pdf_for(issue_txt: Path) -> Path:
    year = issue_txt.parent.name
    return tt.raw_root() / year / f"{issue_txt.stem}.pdf"


def extract_single_page_pdf(pdf_path: Path, page_num: int, out_pdf: Path) -> Path:
    from pypdf import PdfReader, PdfWriter

    reader = PdfReader(str(pdf_path))
    writer = PdfWriter()
    writer.add_page(reader.pages[page_num - 1])
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with out_pdf.open("wb") as f:
        writer.write(f)
    return out_pdf


def docstrange_markdown(pdf_path: Path) -> str:
    """Second-opinion transcription via the Nanonets extraction API directly
    (see pystractors.nanonets_client for why: the docstrange pip package
    hits a stale endpoint that spuriously errors on a valid key).
    """
    from pystractors.nanonets_client import extract_markdown

    return extract_markdown(pdf_path)


def run(
    n_per_issue: int = 3,
    seed: int = 42,
    scratch_dir: Path | None = None,
    out_csv: Path | None = None,
) -> Path:
    scratch_dir = scratch_dir or Path("/tmp/pystractors_qa_scratch")
    scratch_dir.mkdir(parents=True, exist_ok=True)

    issue_txts = completed_issue_txts()
    if not issue_txts:
        raise RuntimeError(
            "No completed issue .txt files found under the processed tree — "
            "run the telegrafi_telefoni extractor first."
        )

    sample = sample_pages(issue_txts, n_per_issue=n_per_issue, seed=seed)

    out_csv = out_csv or tt.processed_root() / "qa" / "ocr_quality_sample.csv"
    out_csv.parent.mkdir(parents=True, exist_ok=True)

    rows = []
    for issue_txt, page_num, tess_text in sample:
        pdf_path = source_pdf_for(issue_txt)
        single_pdf = scratch_dir / f"{issue_txt.stem}_p{page_num}.pdf"
        row = {
            "year": issue_txt.parent.name,
            "issue": issue_txt.stem,
            "page": page_num,
        }
        try:
            extract_single_page_pdf(pdf_path, page_num, single_pdf)
            ds_text = docstrange_markdown(single_pdf)
            if not ds_text.strip():
                raise RuntimeError("docstrange returned empty text (likely a masked API failure)")
            score = score_agreement(tess_text, ds_text)
            row.update(asdict(score))
            row["flag_low_agreement"] = score.jaccard < LOW_AGREEMENT_JACCARD
            row["error"] = ""
        except Exception as exc:  # noqa: BLE001 - record and keep going
            row.update(
                jaccard=None, seq_ratio=None, tokens_a=None, tokens_b=None,
                flag_low_agreement=None, error=str(exc),
            )
        finally:
            single_pdf.unlink(missing_ok=True)
        rows.append(row)

    fieldnames = [
        "year", "issue", "page", "jaccard", "seq_ratio",
        "tokens_a", "tokens_b", "flag_low_agreement", "error",
    ]
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return out_csv


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-per-issue", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--scratch-dir", type=Path, default=Path("/tmp/pystractors_qa_scratch"))
    parser.add_argument("--out-csv", type=Path, default=None)
    args = parser.parse_args()

    out_csv = run(
        n_per_issue=args.n_per_issue, seed=args.seed,
        scratch_dir=args.scratch_dir, out_csv=args.out_csv,
    )
    print(f"wrote {out_csv}")


if __name__ == "__main__":
    main()
