"""Direct HTTP client for the Nanonets/docstrange extraction API.

The `docstrange` pip package (1.1.5) posts to a stale endpoint
(`https://extraction-api.nanonets.com/extract`) that returns spurious
"Rate limit exceeded (10k/month)" / 401 errors even against a fresh,
otherwise-valid API key -- confirmed by hitting the current endpoint
directly with the same key and getting a clean 200. Until the pip package
is fixed upstream, extractors that need a docstrange-quality second
transcription should go through this module instead of
`docstrange.DocumentExtractor`.

API key: read from the NANONETS_API_KEY env var (or passed explicitly for
scripting) -- never hardcode a key in code or pass it as a literal on a
command line where it could land in shell history.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import requests

API_URL = "https://extraction-api.nanonets.com/api/v1/extract/sync"

# Valid output_format values per the current API (confirmed by a 422 listing
# them): html, alter-bank, json, csv, markdown, bank-statement. Note this is
# NOT the same set the old pip client's docstrings imply ("flat-json",
# "specified-json", "specified-fields" do not exist on this endpoint).


class NanonetsError(RuntimeError):
    pass


def _resolve_api_key(api_key: str | None) -> str:
    key = api_key or os.environ.get("NANONETS_API_KEY")
    if not key:
        raise NanonetsError(
            "No API key: set NANONETS_API_KEY or pass api_key= explicitly "
            "(get one at https://app.nanonets.com/#/keys)"
        )
    return key


def _call(pdf_path: Path, output_format: str, extra_data: dict, api_key: str | None, timeout: int) -> dict:
    key = _resolve_api_key(api_key)
    with open(pdf_path, "rb") as f:
        resp = requests.post(
            API_URL,
            headers={"Authorization": f"Bearer {key}"},
            files={"file": (Path(pdf_path).name, f, "application/pdf")},
            data={"output_format": output_format, **extra_data},
            timeout=timeout,
        )

    if resp.status_code != 200:
        raise NanonetsError(f"HTTP {resp.status_code} from Nanonets API: {resp.text[:500]}")

    payload = resp.json()
    if not payload.get("success"):
        raise NanonetsError(f"Nanonets extraction did not succeed: {payload}")
    return payload


def extract_markdown(pdf_path: Path, api_key: str | None = None, timeout: int = 120) -> str:
    """Extract a PDF as markdown via the Nanonets sync extraction endpoint.
    Returns the markdown content; raises NanonetsError on any non-success
    response so callers never mistake a failure for a valid empty result.
    """
    payload = _call(pdf_path, "markdown", {}, api_key, timeout)
    try:
        return payload["result"]["markdown"]["content"]
    except (KeyError, TypeError) as exc:
        raise NanonetsError(f"Unexpected response shape from Nanonets API: {payload}") from exc


def extract_json(
    pdf_path: Path, schema: dict, api_key: str | None = None, timeout: int = 120
) -> dict[str, Any]:
    """Structured extraction against a JSON schema via the sync endpoint.
    Returns the extracted content dict; raises NanonetsError on failure.
    """
    payload = _call(
        pdf_path, "json", {"json_schema": json.dumps(schema)}, api_key, timeout
    )
    try:
        return payload["result"]["json"]["content"]
    except (KeyError, TypeError) as exc:
        raise NanonetsError(f"Unexpected response shape from Nanonets API: {payload}") from exc
