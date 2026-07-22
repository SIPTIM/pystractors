"""Extractor for the statistical annexes of Camera dei Deputati bill C.757 (1907).

Atti Parlamentari, Camera dei Deputati, Legislatura XXII, Sessione 1904-1909,
Documenti - Disegni di legge e relazioni, n. 757:
"Riscatto di linee e reti telefoniche esercitate dall'industria privata e
ordinamento dell'azienda dei telefoni dello Stato" (presented 22 May 1907).

The annexes enumerate every telephone network and interurban line in operation
in Italy on the eve of the 1907 nationalisation, naming the operator of each.
That makes them the authoritative cross-section of who was, and was not, bought
out by the State.

Recipe
------
1. Scan obtained by reproduction request from the Biblioteca della Camera dei
   deputati (July 2026): 14 pages covering annex quadri a-e, i.e. the tables
   only -- NOT the relazione prose. Deposited read-only at:

       $TIM_GDRIVE/Research/Data/Raw/Camera-dei-diputati/1904/C_757_estratti.pdf

   The PDF carries an Adobe Acrobat "Paper Capture" text layer, but it is thin
   (~17.7k chars for 14 pages) and mangles the ruled tables. Do not use it.

2. Tables extracted with **docstrange** (nanonets, hosted service), which
   handles the ruled multi-column layout and the ditto marks. Its output is
   committed to the archive as the machine-readable source of record:

       $TIM_GDRIVE/Research/Data/Raw/Camera-dei-diputati/1904/../
           Processed/Camera-dei-diputati/1904/docstrange.json

   Local tesseract at 400 dpi --psm 6 was tried and is materially worse on
   these ruled tables (recovers ~22 of ~50 firm names across the quadro-a
   pages). It is retained here only for spot-validation, see `ocr_page_text`.

3. This module derives tidy CSVs + a manifest from that JSON. It performs no
   OCR of its own for the table data.

Source (read-only)
------------------
    $TIM_GDRIVE/Research/Data/Raw/Camera-dei-diputati/1904/C_757_estratti.pdf

Output (written)
----------------
    $TIM_GDRIVE/Research/Data/Processed/Camera-dei-diputati/1904/
        docstrange.json                       (input, produced out-of-band)
        C757_quadro_a_reti_urbane.csv         151 urban networks
        C757_quadro_b_linee_sociali.csv        67 private interurban lines
        C757_linee_anticipazione.csv           41 lines built with public advances
        C757_quadro_c_linee_governative.csv    83 state interurban lines
        C757_concessionari_esclusi.csv         the operators NOT bought out
        manifest.csv

Note this extractor lives outside the `TIM_Archive/` subtree used by the OCR
extractors -- the Camera dei Deputati material is a different provenance, so it
gets its own top-level folder under Raw/ and Processed/. Paths still resolve
through TIM_GDRIVE via `config.tim_root()`; see RAW_PARTS/PROCESSED_PARTS.

Validated findings (see also README_C757.md next to the output)
--------------------------------------------------------------
Quadro a totals reproduce Balbi (2011) Tabella 6 exactly:
    SGTAE 17 | STAI 10 | Esercizio di Stato 22 | minori 102 | total 151
and his four largest survivors to the network:
    Comense 18 | Zurigo 12 | Italia Centrale 7 | Unione Lombarda 6
Quadro b reproduces his Tabella 7: SGTAE 9 | STAI 7 | minori 51 (= 67 rows).
These are asserted in tests/test_camera_c757.py.

Known quirks of the source and of the docstrange extraction
-----------------------------------------------------------
* **Subscriber column is incomplete in the source.** 31 of 151 quadro-a rows
  carry no figure, including 21 of the 22 state networks -- only Venezia
  (1300) is populated. Category subscriber sums are therefore lower bounds,
  and the "Stato 1300" figure is Venice alone, not a state total.
* **Footnote misattribution.** On printed p. 76 the footnote "(1) Situazione al
  1 ottobre 1906" attaches to the marker on row 103 (Cuneo, 82). docstrange
  attaches it to row 1 (Albano). Unresolved: it may be that each page carries
  its own footnote. Do NOT treat 1 Oct 1906 as the date of the whole quadro
  without checking p. 74. Quadri d/e are dated 31 Dec 1906.
* **`Abbategrasso` (row 121) should be `Abbiategrasso`.** Implies other
  toponyms may carry single-character errors.
* **Quadro b uses short-form operator names** for firms that appear under
  their full name in quadro a ("Societa di Zurigo", "Unione Lombarda",
  "Societa Generale Italiana" = SGTAE, ...). A naive union across the two
  tables double-counts and spuriously yields 69 firms. Use SHORT_FORM_CROSSWALK.
* **Row 43 of quadro b**, "Ing. Filippo Danioni e C. Societa Telefonica
  Comense", names two operators that are separate rows in quadro a. Left
  unresolved deliberately -- resolve against the page before using.
* Quadro c has 83 rows; Balbi's Tabella 7 says 84. The anticipazione table has
  41 rows against his 20. Both discrepancies are unresolved; recount on the
  page before relying on either figure.

Manual validation coverage
--------------------------
Rows 98-131 (printed p. 76) and 132-151 (printed p. 77) were compared line by
line against the page images: 54 of 151 rows (36%), exact, concentrated on the
pages carrying the single-network firms -- the part of the extraction most at
risk. `ocr_page_text` reproduces the spot-check mechanism.
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
from collections import Counter, defaultdict
from pathlib import Path

from pystractors import config
from pystractors.ocr import check_toolchain, render_and_ocr_page

# This dataset sits outside TIM_Archive/ (different provenance), so it defines
# its own path convention rather than going through config.raw_dir/processed_dir.
RAW_PARTS = ("Research", "Data", "Raw", "Camera-dei-diputati", "1904")
PROCESSED_PARTS = ("Research", "Data", "Processed", "Camera-dei-diputati", "1904")

PDF_NAME = "C_757_estratti.pdf"
DOCSTRANGE_JSON = "docstrange.json"

# Operator categories. The two companies actually nationalised in 1907 plus the
# pre-existing state networks; everything else is a concession left in private
# hands -- the population this extractor exists to enumerate.
CAT_SGTAE = "SGTAE"
CAT_STAI = "STAI"
CAT_STATO = "Stato"
CAT_MINORE = "minore"

# Quadro b names several firms in short form. Maps short -> quadro-a canonical.
# Built by hand against the page images; string matching does not recover it.
SHORT_FORM_CROSSWALK = {
    "Società Generale Italiana": "Società Generale Italiana dei Telefoni",
    "Società « Alta Italia »": "Società Telefoni Alta Italia",
    "Società di Zurigo": "Società Telefonica di Zurigo",
    "Unione Lombarda": "Unione Telefonica Lombarda",
    "Società Italia Centrale": "Società Telefoni Italia Centrale",
    "Società Telefonica di Padova": "Società Telefonica Padovana",
    "Società della Carnia": "Società Telefoni Carnici",
    "Intermandamentale di Pordenone": "Soc. An. Coop. Telef. Intermand. di Pordenone",
    "Società di Conegliano": "Società Anon. Coop. Conegliano-Vittorio",
    "Società di Oderzo": "Società Anon. Telefoni Circondario di Oderzo",
    "Società Trevigliese": "Società Telefonica Trevigliese",
    "Società Vigevanese": "Società Telefonica Vigevanese",
    "Società Cooperativa Adriese": "Società Anonima Coop. Telefonica Adriese",
    "Ditta Virgilio Alterocca": "Virgilio Alterocca",
    "Carlo Conca": "Impresa Telefonica Carlo Conca",
    # Names two quadro-a operators at once; deliberately not resolved.
    "Ing. Filippo Danioni e C. Società Telefonica Comense": None,
}

# Operators appearing ONLY in the interurban table, verified absent from quadro a.
INTERURBAN_ONLY = (
    "Ditta Bornancin e Daldan",
    "Società Ascolana",
    "Zaira Lancetta",
)

log = logging.getLogger(__name__)


def raw_root() -> Path:
    return config.tim_root().joinpath(*RAW_PARTS)


def processed_root() -> Path:
    return config.tim_root().joinpath(*PROCESSED_PARTS)


def pdf_path() -> Path:
    return raw_root() / PDF_NAME


def classify(concessionario: str | None) -> str:
    """Bucket an operator string into SGTAE / STAI / Stato / minore.

    Handles both the full names used in quadro a and the short forms used in
    quadro b (e.g. "Società Generale Italiana" without "dei Telefoni").
    """
    s = (concessionario or "").lower()
    if "generale" in s and ("telefoni" in s or "italiana" in s):
        return CAT_SGTAE
    if "alta italia" in s:
        return CAT_STAI
    if "esercizio di stato" in s:
        return CAT_STATO
    return CAT_MINORE


def canonical_name(concessionario: str | None) -> str | None:
    """Resolve a quadro-b short form to its quadro-a canonical name.

    Returns None for the one ambiguous entry that names two operators, and the
    input unchanged when no crosswalk entry applies.
    """
    if concessionario is None:
        return None
    if concessionario in SHORT_FORM_CROSSWALK:
        return SHORT_FORM_CROSSWALK[concessionario]
    return concessionario


def load(json_path: Path | None = None) -> dict:
    """Load the docstrange extraction."""
    json_path = json_path or (processed_root() / DOCSTRANGE_JSON)
    with json_path.open(encoding="utf-8") as f:
        return json.load(f)


def urban_networks(doc: dict) -> list[dict]:
    """Quadro a as tidy records, with the operator category attached."""
    rows = []
    for r in doc["allegato_1_quadro_a"]["data"]:
        rows.append(
            {
                "n_ordine": r.get("n_ordine"),
                "concessionario": r.get("concessionario"),
                "categoria": classify(r.get("concessionario")),
                "rete_urbana": r.get("rete_urbana"),
                "numero_abbonati": r.get("numero_abbonati"),
                "note": r.get("note"),
            }
        )
    return rows


def interurban_social_lines(doc: dict) -> list[dict]:
    """Quadro b as tidy records, with category and canonical operator name."""
    rows = []
    for r in doc["allegato_1_quadro_b"]["data"]:
        name = r.get("concessionario")
        rows.append(
            {
                "numero": r.get("numero"),
                "linea_interurbana": r.get("linea_interurbana"),
                "concessionario": name,
                "concessionario_canonico": canonical_name(name),
                "categoria": classify(name),
                "lunghezza_km": r.get("lunghezza_km"),
            }
        )
    return rows


def advance_funded_lines(doc: dict) -> list[dict]:
    return [
        {
            "numero": r.get("numero"),
            "linea_interurbana": r.get("linea_interurbana"),
            "ente": r.get("concessionario"),
            "lunghezza_km": r.get("lunghezza_km"),
        }
        for r in doc["linee_costruite_con_anticipazione_di_fondi"]["data"]
    ]


def government_lines(doc: dict) -> list[dict]:
    return [
        {
            "numero": r.get("numero"),
            "linea": r.get("linea"),
            "lunghezza_km": r.get("lunghezza_km"),
        }
        for r in doc["allegato_1_quadro_c"]["data"]
    ]


def excluded_concessionaires(doc: dict) -> list[dict]:
    """The operators NOT bought out in 1907, with their urban networks.

    One row per firm: network count, summed subscribers (a lower bound, since
    the source leaves 31 of 151 cells blank), and the network list.
    """
    agg: dict[str, dict] = defaultdict(
        lambda: {"n_reti_urbane": 0, "tot_abbonati": 0, "reti": []}
    )
    for r in urban_networks(doc):
        if r["categoria"] != CAT_MINORE:
            continue
        e = agg[r["concessionario"]]
        e["n_reti_urbane"] += 1
        if isinstance(r["numero_abbonati"], int):
            e["tot_abbonati"] += r["numero_abbonati"]
        if r["rete_urbana"]:
            e["reti"].append(r["rete_urbana"])
    out = [
        {
            "concessionario": k,
            "n_reti_urbane": v["n_reti_urbane"],
            "tot_abbonati": v["tot_abbonati"],
            "reti": "; ".join(v["reti"]),
        }
        for k, v in agg.items()
    ]
    out.sort(key=lambda d: (-d["n_reti_urbane"], d["concessionario"]))
    return out


def summarise(doc: dict) -> dict:
    """Headline counts, for the manifest and for tests to assert against."""
    rows = urban_networks(doc)
    by_cat = Counter(r["categoria"] for r in rows)
    subs_by_cat: dict[str, int] = defaultdict(int)
    for r in rows:
        if isinstance(r["numero_abbonati"], int):
            subs_by_cat[r["categoria"]] += r["numero_abbonati"]

    b_rows = interurban_social_lines(doc)
    firm_networks = Counter(
        r["concessionario"] for r in rows if r["categoria"] == CAT_MINORE
    )
    return {
        "urban_networks_total": len(rows),
        "urban_by_category": dict(by_cat),
        "urban_subscribers_by_category": dict(subs_by_cat),
        "urban_rows_missing_subscribers": sum(
            1 for r in rows if not isinstance(r["numero_abbonati"], int)
        ),
        "excluded_firms": len(firm_networks),
        "excluded_networks": by_cat[CAT_MINORE],
        "largest_excluded": dict(firm_networks.most_common(4)),
        "interurban_social_lines": len(b_rows),
        "interurban_by_category": dict(Counter(r["categoria"] for r in b_rows)),
        "advance_funded_lines": len(advance_funded_lines(doc)),
        "government_lines": len(government_lines(doc)),
    }


def _write_csv(path: Path, rows: list[dict]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return 0
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return len(rows)


TABLES = {
    "C757_quadro_a_reti_urbane.csv": urban_networks,
    "C757_quadro_b_linee_sociali.csv": interurban_social_lines,
    "C757_linee_anticipazione.csv": advance_funded_lines,
    "C757_quadro_c_linee_governative.csv": government_lines,
    "C757_concessionari_esclusi.csv": excluded_concessionaires,
}


def run(out_dir: Path | None = None, json_path: Path | None = None) -> dict:
    """Derive every CSV plus a manifest. Returns the summary dict."""
    out_dir = out_dir or processed_root()
    doc = load(json_path)
    out_dir.mkdir(parents=True, exist_ok=True)

    counts = {}
    for filename, fn in TABLES.items():
        counts[filename] = _write_csv(out_dir / filename, fn(doc))
        log.info("wrote %s (%d rows)", filename, counts[filename])

    with (out_dir / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["output_file", "rows", "source"])
        for filename, n in counts.items():
            w.writerow([filename, n, DOCSTRANGE_JSON])

    return summarise(doc)


def ocr_page_text(page: int, scratch_dir: Path, dpi: int = 400, psm: int = 6) -> str:
    """Render+OCR one page of the scan, for spot-validating the JSON by eye.

    NOT part of the extraction path -- the table data comes from docstrange.
    Local tesseract is materially worse on these ruled tables (psm 6 beats the
    psm 1 default used elsewhere in this package, but still drops many of the
    single-network firm names). Use this to eyeball a page against the derived
    CSV, not to replace the extraction.
    """
    check_toolchain()
    scratch_dir.mkdir(parents=True, exist_ok=True)
    return render_and_ocr_page(pdf_path(), page, scratch_dir, dpi=dpi, psm=psm)


def main() -> None:
    parser = argparse.ArgumentParser(description="Derive C.757 annex tables.")
    parser.add_argument(
        "--out-dir", type=Path, default=None,
        help="output directory (default: Processed/Camera-dei-diputati/1904)",
    )
    parser.add_argument(
        "--json", type=Path, default=None, dest="json_path",
        help="docstrange.json path (default: alongside the output dir)",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    summary = run(out_dir=args.out_dir, json_path=args.json_path)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
