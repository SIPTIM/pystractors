import os

import pytest

from pystractors import config
from pystractors.extractors import telegrafi_telefoni as tt

pytestmark = pytest.mark.skipif(
    not os.environ.get("TIM_GDRIVE"),
    reason="TIM_GDRIVE not set; requires access to the TIM shared drive",
)


def test_raw_root_has_expected_years():
    root = tt.raw_root()
    assert root.is_dir()
    for year in tt.YEARS:
        assert (root / str(year)).is_dir()


def test_single_page_smoke(tmp_path):
    """Render+OCR one known page into a throwaway dir; do not touch the real
    Processed output tree (a full extraction run may be in progress there).
    """
    pdf_path = tt.raw_root() / "1920" / "Telegrafi_telefoni_1920_1.pdf"
    assert pdf_path.exists()

    out_txt = tmp_path / "smoke.txt"
    scratch = tmp_path / "scratch"
    n_pages = tt.extract_issue(pdf_path, out_txt, scratch, dpi=400, psm=1, pages=[5])

    assert n_pages > 0  # total page count of the issue, not pages processed
    text = out_txt.read_text(encoding="utf-8")
    assert "PDF_PAGE 5" in text
    # page 5 is the "Riforma dell'Amministrazione postelegrafonica" article
    assert "postelegrafonica" in text.lower() or "amministrazione" in text.lower()
    # scratch PNGs must not be left behind
    assert list(scratch.glob("*.png")) == []
