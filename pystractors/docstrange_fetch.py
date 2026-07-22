"""Fetch structured extractions from the Nanonets/docstrange cloud API.

Replaces the manual workflow of uploading a PDF to the docstrange web UI and
downloading the resulting JSON by hand. This module only performs the fetch
and write; it is deliberately NOT wired into any extractor's `run()`. Each
extractor (e.g. `camera_c757`) still treats its `docstrange.json` as a
frozen, committed source of record and loads it from disk -- see the
provenance discussion in that module's docstring. Re-running this fetch
against the hosted API is not guaranteed to reproduce a prior result (the
cloud model can be updated by NanoNets), so the written file carries
provenance metadata under the `_docstrange_meta` key precisely so drift is
detectable, not so it can be blindly re-run as part of extraction.

Calls the Nanonets API directly via `pystractors.nanonets_client` rather than
the `docstrange` pip package -- that package's cloud path posts to a stale
endpoint that returns spurious rate-limit/401 errors against a perfectly
valid, unexhausted API key (see
https://github.com/NanoNets/docstrange/issues/56#issuecomment-5047890243).
Requires a NANONETS_API_KEY env var (or pass api_key= explicitly).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from pystractors.nanonets_client import extract_json

METADATA_KEY = "_docstrange_meta"


def fetch(
    pdf_path: Path,
    schema_path: Path,
    out_path: Path,
    api_key: str | None = None,
) -> dict:
    """Extract `pdf_path` per the JSON schema at `schema_path`, write the
    result plus provenance metadata to `out_path`, and return it.
    """
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    data = extract_json(pdf_path, schema, api_key=api_key)

    data[METADATA_KEY] = {
        "source": "nanonets_client (direct API)",
        "source_pdf": str(pdf_path),
        "source_pdf_sha256": hashlib.sha256(pdf_path.read_bytes()).hexdigest(),
        "schema_file": str(schema_path),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return data


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch a structured Nanonets/docstrange extraction and write it to disk."
    )
    parser.add_argument("pdf", type=Path, help="source PDF to extract")
    parser.add_argument(
        "--schema", type=Path, required=True,
        help="JSON schema file describing the fields/tables to extract",
    )
    parser.add_argument(
        "--out", type=Path, required=True,
        help="path to write the resulting JSON (e.g. .../docstrange.json)",
    )
    parser.add_argument(
        "--api-key", default=None,
        help="Nanonets API key (default: NANONETS_API_KEY env var)",
    )
    args = parser.parse_args()

    fetch(args.pdf, args.schema, args.out, api_key=args.api_key)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
