# pystractors

Modular Python extractors for TIM archive materials (OCR, transcription, indexing).

Each extractor lives under `pystractors/extractors/` and is independently
runnable. The shared `pystractors.ocr` module wraps the poppler + tesseract
CLI toolchain that all OCR-based extractors use; `pystractors.config`
resolves paths against the `TIM_GDRIVE` environment variable so nothing here
hardcodes a local filesystem layout.

## OCR engine: tesseract vs Nanonets/docstrange

Local `tesseract` (via `pystractors.ocr`) is the default and is what every
extractor's automated pipeline runs — deterministic, offline, no external
dependency, no quota. On **ruled/multi-column tables** it is materially worse
than the hosted Nanonets/[docstrange](https://github.com/NanoNets/docstrange)
extraction service (e.g. recovers ~22/50 firm names vs its near-complete
extraction on the `camera_c757` annexes).

That makes Nanonets a **manual, out-of-band step** for the sources that need
it, not a repo-wide replacement for tesseract: fetch once with
`pystractors.docstrange_fetch`, commit the resulting JSON as the frozen
source of record, then let the relevant extractor (e.g. `camera_c757`) derive
tidy CSVs from that committed file. Re-running the cloud call is not
guaranteed to reproduce a prior result (the model can be updated), so don't
call it live inside an extractor's `run()` — the written JSON's
`_docstrange_meta` records provenance and source PDF hash so drift is at
least detectable.

**Use `pystractors.nanonets_client`, not the `docstrange` pip package.** The
pip client (tested at 1.1.5) posts to a stale endpoint
(`extraction-api.nanonets.com/extract`) that returns spurious
`Rate limit exceeded (10k/month)` / `401` errors against a perfectly valid,
unexhausted API key — confirmed by calling the *current* endpoint
(`/api/v1/extract/sync`) directly with the same key and getting a clean 200.
Filed upstream: https://github.com/NanoNets/docstrange/issues/56. Until
that's fixed, `nanonets_client.py` calls the working endpoint directly via
`requests` — no `docstrange` package dependency needed.

```bash
export NANONETS_API_KEY="..."   # https://app.nanonets.com/#/keys
python -m pystractors.docstrange_fetch C_757_estratti.pdf \
  --schema pystractors/extractors/camera_c757_schema.json \
  --out "$TIM_GDRIVE/Research/Data/Processed/Camera-dei-diputati/1904/docstrange.json"
```

## Setup

Locked, reproducible env via `pyenv-virtualenv` (matches this machine's
convention of one named virtualenv per project):

```bash
pyenv virtualenv 3.13.5 pystractors   # once
cd pystractors                        # picks up .python-version automatically
pip install -e ".[dev,qa,docstrange]"
export TIM_GDRIVE="$HOME/Library/CloudStorage/GoogleDrive-<you>/.shortcut-targets-by-id/<id>/TIM"
```

`requirements.lock.txt` (generated with `uv pip compile pyproject.toml --extra dev --extra qa --extra docstrange -o requirements.lock.txt`)
pins every transitive dependency — regenerate it after any `pyproject.toml`
dependency change and commit the diff.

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

#### OCR quality spot-check

`pystractors.qa.telegrafi_telefoni_qa` samples a few pages per completed
issue and scores tesseract's output against a Nanonets second opinion
(token Jaccard overlap + sequence ratio) — a spot-check, not a re-extraction
of the whole corpus (cloud calls cost quota). Low-agreement pages are
flagged for a manual look at the page image; agreement scores are a signal,
not proof.

```bash
export NANONETS_API_KEY="..."
python -m pystractors.qa.telegrafi_telefoni_qa --n-per-issue 3
```

Writes `qa/ocr_quality_sample.csv` alongside the issue transcriptions.

## Tests

```bash
pytest
```

Tests that touch the real archive are skipped unless `TIM_GDRIVE` is set.
The single-page smoke test OCRs one known page into a throwaway temp
directory — it never writes into the real `Processed` tree, so it's safe to
run even while a full extraction job is in progress there.
