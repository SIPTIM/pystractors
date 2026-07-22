# pystractors

Modular Python extractors for TIM archive materials (OCR, transcription, indexing).

Each extractor lives under `pystractors/extractors/` and is independently
runnable. The shared `pystractors.ocr` module wraps the poppler + tesseract
CLI toolchain that all OCR-based extractors use; `pystractors.config`
resolves paths against the `TIM_GDRIVE` environment variable so nothing here
hardcodes a local filesystem layout.

## OCR engine: tesseract vs docstrange

Local `tesseract` (via `pystractors.ocr`) is the default and is what every
extractor's automated pipeline runs — deterministic, offline, no external
dependency. On **ruled/multi-column tables** it is materially worse than the
hosted [docstrange](https://github.com/NanoNets/docstrange) service (e.g.
recovers ~22/50 firm names vs docstrange's near-complete extraction on the
`camera_c757` annexes). Local docstrange GPU mode is CUDA-only — not usable
on Apple Silicon, so the only viable docstrange path on this machine is its
cloud API.

That makes docstrange a **manual, out-of-band step**, not part of the
automated extraction pipeline: fetch once with `pystractors.docstrange_fetch`
(`pip install -e ".[docstrange]"`, `docstrange login`), commit the resulting
JSON as the frozen source of record, then let the relevant extractor (e.g.
`camera_c757`) derive tidy CSVs from that committed file. Re-running the
cloud call is not guaranteed to reproduce a prior result (NanoNets can update
the model), so don't call it live inside an extractor's `run()` — the
written JSON's `_docstrange_meta` records the docstrange version and source
PDF hash so drift is at least detectable.

```bash
python -m pystractors.docstrange_fetch C_757_estratti.pdf \
  --schema pystractors/extractors/camera_c757_schema.json \
  --out "$TIM_GDRIVE/Research/Data/Processed/Camera-dei-diputati/1904/docstrange.json"
```

## Setup

```bash
export TIM_GDRIVE="$HOME/Library/CloudStorage/GoogleDrive-<you>/.shortcut-targets-by-id/<id>/TIM"
pip install -e ".[dev]"
```

Toolchain requirements (validated against, record any drift here when
extractors are re-run):

- `poppler` (`pdftoppm`, `pdfinfo`)
- `tesseract` 5.5.2, with the `ita` language pack (`tesseract --list-langs`)

## Extractors

### `telegrafi_telefoni` — *Telegrafi e Telefoni* bulletin, 1920-1924

OCRs all 29 issues of the Ministero delle Poste e Telegrafi's bimonthly
technical bulletin. Recipe: `pdftoppm -r 400`, `tesseract -l ita --psm 1`,
one page rendered → OCR'd → deleted at a time (never materializes a full
issue as PNGs on disk at once — a full run is tens of GB of intermediates
if you don't clean up per page).

```bash
python -m pystractors.extractors.telegrafi_telefoni \
  --scratch-dir /tmp/pystractors_scratch
```

Reads from `$TIM_GDRIVE/Research/Data/Raw/TIM_Archive/Sites_telephone_network/Telegrafi_e_telefoni_1920_1924/`,
writes one `.txt` per issue (page-marked, `===== PDF_PAGE n =====`) plus a
`manifest.csv` to
`$TIM_GDRIVE/Research/Data/Processed/TIM_Archive/Sites_Telephone_Network/Telegrafi_e_telefoni_1920_1924/`.

Note the source directory is `Sites_telephone_network` (lowercase) and the
processed directory is `Sites_Telephone_Network` (capitalized) — intentional,
matches the casing already used by sibling datasets under `Processed/TIM_Archive`.

## Tests

```bash
pytest
```

Tests that touch the real archive are skipped unless `TIM_GDRIVE` is set.
The single-page smoke test OCRs one known page into a throwaway temp
directory — it never writes into the real `Processed` tree, so it's safe to
run even while a full extraction job is in progress there.
