import sys
import types

import pytest

pypdf = pytest.importorskip("pypdf")

from pystractors.extractors import telegrafi_telefoni as tt
from pystractors.qa import telegrafi_telefoni_qa as qa


def _make_blank_pdf(path, n_pages=2):
    writer = pypdf.PdfWriter()
    for _ in range(n_pages):
        writer.add_blank_page(width=200, height=200)
    with path.open("wb") as f:
        writer.write(f)


@pytest.fixture
def fake_archive(tmp_path, monkeypatch):
    raw_root = tmp_path / "raw" / "1920"
    raw_root.mkdir(parents=True)
    processed_root = tmp_path / "processed"
    (processed_root / "1920").mkdir(parents=True)

    pdf_path = raw_root / "Telegrafi_telefoni_1920_1.pdf"
    _make_blank_pdf(pdf_path, n_pages=2)

    txt_path = processed_root / "1920" / "Telegrafi_telefoni_1920_1.txt"
    txt_path.write_text(
        "===== PDF_PAGE 1 =====\n"
        "reclami numerosi a Bari per interruzioni frequenti\n"
        "===== PDF_PAGE 2 =====\n"
        "tariffe interurbane invariate nel semestre\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(tt, "raw_root", lambda: tmp_path / "raw")
    monkeypatch.setattr(tt, "processed_root", lambda: processed_root)
    return processed_root


@pytest.fixture
def fake_docstrange(monkeypatch):
    class _FakeResult:
        def extract_markdown(self):
            return "reclami numerosi a Bari per interruzioni frequenti"

    class _FakeExtractor:
        def extract(self, path):
            return _FakeResult()

    module = types.ModuleType("docstrange")
    module.DocumentExtractor = _FakeExtractor
    monkeypatch.setitem(sys.modules, "docstrange", module)
    return module


def test_sample_pages_is_reproducible(fake_archive):
    issue_txts = qa.completed_issue_txts()
    a = qa.sample_pages(issue_txts, n_per_issue=1, seed=1)
    b = qa.sample_pages(issue_txts, n_per_issue=1, seed=1)
    assert a == b
    assert len(a) == 1


def test_run_writes_scored_csv(tmp_path, fake_archive, fake_docstrange):
    out_csv = tmp_path / "report.csv"
    scratch = tmp_path / "scratch"

    result_path = qa.run(n_per_issue=2, seed=1, scratch_dir=scratch, out_csv=out_csv)

    assert result_path == out_csv
    content = out_csv.read_text(encoding="utf-8")
    assert "jaccard" in content
    assert "1920" in content
    # scratch single-page PDFs must not be left behind
    assert list(scratch.glob("*.pdf")) == []


def test_run_records_error_without_crashing(tmp_path, fake_archive, monkeypatch):
    def _boom(pdf_path):
        raise RuntimeError("docstrange unavailable")

    monkeypatch.setattr(qa, "docstrange_markdown", _boom)

    out_csv = tmp_path / "report.csv"
    qa.run(n_per_issue=1, seed=1, scratch_dir=tmp_path / "scratch", out_csv=out_csv)

    content = out_csv.read_text(encoding="utf-8")
    assert "docstrange unavailable" in content


def test_run_treats_empty_docstrange_output_as_error(tmp_path, fake_archive, monkeypatch):
    """A masked API failure (docstrange returns "" instead of raising) must
    not be recorded as a valid zero-agreement comparison.
    """
    monkeypatch.setattr(qa, "docstrange_markdown", lambda pdf_path: "")

    out_csv = tmp_path / "report.csv"
    qa.run(n_per_issue=1, seed=1, scratch_dir=tmp_path / "scratch", out_csv=out_csv)

    rows = out_csv.read_text(encoding="utf-8").splitlines()[1:]
    assert rows, "expected at least one sampled row"
    for row in rows:
        assert ",True," not in row  # never flagged as a real low-agreement result
        assert "masked API failure" in row or "empty text" in row
