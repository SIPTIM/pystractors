"""Generic OCR-quality comparison: score agreement between two independent
transcriptions of the same page.

Extractor-agnostic on purpose — any extractor that OCRs page images can reuse
this to spot-check its tesseract output against a second opinion (docstrange,
a human transcription, another OCR engine) without re-implementing scoring.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

PAGE_MARKER_RE = re.compile(r"^===== PDF_PAGE (\d+) =====$", re.MULTILINE)
_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


def parse_pages(issue_text: str) -> dict[int, str]:
    """Split a page-marked issue transcription (as written by
    `pystractors.extractors.telegrafi_telefoni`) into {page_number: text}.
    """
    markers = list(PAGE_MARKER_RE.finditer(issue_text))
    pages: dict[int, str] = {}
    for i, m in enumerate(markers):
        start = m.end()
        end = markers[i + 1].start() if i + 1 < len(markers) else len(issue_text)
        pages[int(m.group(1))] = issue_text[start:end].strip()
    return pages


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text)]


@dataclass
class AgreementScore:
    jaccard: float          # token-set overlap, order-insensitive
    seq_ratio: float        # difflib character-level similarity, order-sensitive
    tokens_a: int
    tokens_b: int


def score_agreement(text_a: str, text_b: str) -> AgreementScore:
    tokens_a = tokenize(text_a)
    tokens_b = tokenize(text_b)
    set_a, set_b = set(tokens_a), set(tokens_b)

    if not set_a and not set_b:
        jaccard = 1.0
    elif not set_a or not set_b:
        jaccard = 0.0
    else:
        jaccard = len(set_a & set_b) / len(set_a | set_b)

    seq_ratio = difflib.SequenceMatcher(None, text_a, text_b).ratio()

    return AgreementScore(
        jaccard=jaccard, seq_ratio=seq_ratio,
        tokens_a=len(tokens_a), tokens_b=len(tokens_b),
    )
