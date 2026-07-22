import json
import os

import pytest

from pystractors.extractors import camera_c757 as c757

needs_drive = pytest.mark.skipif(
    not os.environ.get("TIM_GDRIVE"),
    reason="TIM_GDRIVE not set; requires access to the TIM shared drive",
)


# --- pure functions: no archive access, always run --------------------------


@pytest.mark.parametrize(
    "name,expected",
    [
        ("Società Generale Italiana dei Telefoni", c757.CAT_SGTAE),
        ("Società Generale Italiana", c757.CAT_SGTAE),  # quadro b short form
        ("Società Telefoni Alta Italia", c757.CAT_STAI),
        ("Società « Alta Italia »", c757.CAT_STAI),  # quadro b short form
        ("Esercizio di Stato", c757.CAT_STATO),
        ("Esercizio di Stato (reti da costruirsi)", c757.CAT_STATO),
        ("Società Cooperativa Telefonica Comense", c757.CAT_MINORE),
        ("Vittorio Zangelmi", c757.CAT_MINORE),
        (None, c757.CAT_MINORE),
    ],
)
def test_classify(name, expected):
    assert c757.classify(name) == expected


def test_crosswalk_resolves_short_forms():
    assert c757.canonical_name("Società di Zurigo") == "Società Telefonica di Zurigo"
    assert c757.canonical_name("Unione Lombarda") == "Unione Telefonica Lombarda"
    # unknown names pass through untouched
    assert c757.canonical_name("Zaira Lancetta") == "Zaira Lancetta"
    # the one entry naming two operators stays deliberately unresolved
    assert (
        c757.canonical_name("Ing. Filippo Danioni e C. Società Telefonica Comense")
        is None
    )


def test_excluded_firms_counted_from_a_minimal_document():
    doc = {
        "allegato_1_quadro_a": {
            "data": [
                {"n_ordine": 1, "concessionario": "Società Generale Italiana dei Telefoni",
                 "rete_urbana": "Albano", "numero_abbonati": 4},
                {"n_ordine": 2, "concessionario": "Tizio Caio",
                 "rete_urbana": "Pinerolo", "numero_abbonati": 10},
                {"n_ordine": 3, "concessionario": "Tizio Caio",
                 "rete_urbana": "Chieri", "numero_abbonati": None},
                {"n_ordine": 4, "concessionario": "Esercizio di Stato",
                 "rete_urbana": "Venezia", "numero_abbonati": 1300},
            ]
        }
    }
    out = c757.excluded_concessionaires(doc)
    assert len(out) == 1
    assert out[0]["concessionario"] == "Tizio Caio"
    assert out[0]["n_reti_urbane"] == 2
    # null subscriber cells must not poison the sum
    assert out[0]["tot_abbonati"] == 10
    assert out[0]["reti"] == "Pinerolo; Chieri"


# --- against the real archive ----------------------------------------------


@needs_drive
def test_source_files_present():
    assert c757.pdf_path().exists()
    assert (c757.processed_root() / c757.DOCSTRANGE_JSON).exists()


@needs_drive
def test_totals_reproduce_balbi_tabella_6_and_7():
    """The published cross-check: annex totals must match Balbi (2011).

    If this fails, either the docstrange extraction drifted or a different
    JSON was dropped in place -- do not "fix" the numbers, re-verify the scan.
    """
    doc = c757.load()
    s = c757.summarise(doc)

    # Tabella 6
    assert s["urban_networks_total"] == 151
    assert s["urban_by_category"][c757.CAT_SGTAE] == 17
    assert s["urban_by_category"][c757.CAT_STAI] == 10
    assert s["urban_by_category"][c757.CAT_STATO] == 22
    assert s["urban_by_category"][c757.CAT_MINORE] == 102

    # The four largest operators left in private hands
    assert s["largest_excluded"] == {
        "Società Cooperativa Telefonica Comense": 18,
        "Società Telefonica di Zurigo": 12,
        "Società Telefoni Italia Centrale": 7,
        "Unione Telefonica Lombarda": 6,
    }

    # Tabella 7 (private interurban lines)
    assert s["interurban_social_lines"] == 67
    assert s["interurban_by_category"][c757.CAT_SGTAE] == 9
    assert s["interurban_by_category"][c757.CAT_STAI] == 7
    assert s["interurban_by_category"][c757.CAT_MINORE] == 51

    # Not Balbi's 70 -- the tables enumerate 51 distinct minor urban operators.
    assert s["excluded_firms"] == 51


@needs_drive
def test_known_source_gaps_are_preserved_not_patched():
    """The source genuinely lacks these values; extraction must not invent them."""
    doc = c757.load()
    s = c757.summarise(doc)
    assert s["urban_rows_missing_subscribers"] == 31

    state_rows = [
        r for r in c757.urban_networks(doc) if r["categoria"] == c757.CAT_STATO
    ]
    populated = [r for r in state_rows if isinstance(r["numero_abbonati"], int)]
    assert len(state_rows) == 22
    # only Venezia carries a figure; "Stato = 1300" is Venice alone
    assert len(populated) == 1
    assert populated[0]["rete_urbana"] == "Venezia"
    assert populated[0]["numero_abbonati"] == 1300


@needs_drive
def test_run_writes_all_tables(tmp_path):
    """Full derivation into a throwaway dir -- never the real Processed tree."""
    summary = c757.run(out_dir=tmp_path)

    for filename in c757.TABLES:
        assert (tmp_path / filename).exists(), filename
    assert (tmp_path / "manifest.csv").exists()

    import csv as _csv

    with (tmp_path / "C757_quadro_a_reti_urbane.csv").open(encoding="utf-8") as f:
        rows = list(_csv.DictReader(f))
    assert len(rows) == 151
    assert rows[0]["concessionario"] == "Società Generale Italiana dei Telefoni"
    assert rows[0]["categoria"] == c757.CAT_SGTAE

    with (tmp_path / "C757_concessionari_esclusi.csv").open(encoding="utf-8") as f:
        excluded = list(_csv.DictReader(f))
    assert len(excluded) == 51
    assert excluded[0]["concessionario"] == "Società Cooperativa Telefonica Comense"
    assert excluded[0]["n_reti_urbane"] == "18"

    assert summary["excluded_networks"] == 102


@needs_drive
def test_ocr_spotcheck_page_leaves_no_images(tmp_path):
    """The validation helper works and cleans up after itself.

    Page 6 of the scan is printed p. 77: rows 132-151, all "Esercizio di Stato".
    """
    scratch = tmp_path / "scratch"
    text = c757.ocr_page_text(6, scratch, dpi=400, psm=6)
    assert "Stato" in text
    assert list(scratch.glob("*.png")) == []
