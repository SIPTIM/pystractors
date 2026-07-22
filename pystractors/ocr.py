"""Thin wrappers around the poppler + tesseract CLI toolchain.

Shells out to the exact binaries used to validate this pipeline, rather than
going through pytesseract/pdf2image, so behavior matches what was checked by
hand against page images.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

REQUIRED_LANG = "ita"


class ToolchainError(RuntimeError):
    pass


def check_toolchain() -> dict:
    """Verify pdftoppm/tesseract are on PATH and the required language pack is
    installed. Returns version strings; raises ToolchainError otherwise.
    """
    versions = {}
    for tool in ("pdftoppm", "tesseract"):
        if shutil.which(tool) is None:
            raise ToolchainError(f"'{tool}' not found on PATH")

    tess_out = subprocess.run(
        ["tesseract", "--version"], capture_output=True, text=True, check=True
    ).stdout
    versions["tesseract"] = tess_out.splitlines()[0] if tess_out else "unknown"

    langs = subprocess.run(
        ["tesseract", "--list-langs"], capture_output=True, text=True, check=True
    ).stdout
    if REQUIRED_LANG not in langs.splitlines():
        raise ToolchainError(
            f"tesseract language pack '{REQUIRED_LANG}' not installed "
            f"(tesseract --list-langs did not list it)"
        )
    versions["languages"] = REQUIRED_LANG
    return versions


def page_count(pdf_path: Path) -> int:
    out = subprocess.run(
        ["pdfinfo", str(pdf_path)], capture_output=True, text=True, check=True
    ).stdout
    for line in out.splitlines():
        if line.startswith("Pages:"):
            return int(line.split(":")[1].strip())
    raise ToolchainError(f"pdfinfo did not report a page count for {pdf_path}")


def render_page(pdf_path: Path, page: int, out_dir: Path, dpi: int = 400) -> Path:
    """Render a single PDF page to PNG. Returns the produced file path."""
    prefix = out_dir / f"{pdf_path.stem}_p{page}"
    subprocess.run(
        [
            "pdftoppm",
            "-r", str(dpi),
            "-f", str(page),
            "-l", str(page),
            "-png",
            str(pdf_path),
            str(prefix),
        ],
        check=True,
        capture_output=True,
    )
    matches = sorted(out_dir.glob(f"{pdf_path.stem}_p{page}*.png"))
    if not matches:
        raise ToolchainError(f"pdftoppm produced no PNG for {pdf_path} page {page}")
    return matches[0]


def ocr_page(png_path: Path, lang: str = REQUIRED_LANG, psm: int = 1) -> str:
    """OCR a single page image, return extracted text."""
    result = subprocess.run(
        ["tesseract", str(png_path), "-", "-l", lang, "--psm", str(psm)],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def render_and_ocr_page(
    pdf_path: Path, page: int, scratch_dir: Path, dpi: int = 400, psm: int = 1
) -> str:
    """Render one page, OCR it, delete the intermediate PNG. Never leaves
    rendered images behind — scratch_dir should be local disk, not a
    cloud-synced folder (a full run is tens of GB of intermediate PNGs).
    """
    png = render_page(pdf_path, page, scratch_dir, dpi=dpi)
    try:
        return ocr_page(png, psm=psm)
    finally:
        png.unlink(missing_ok=True)
