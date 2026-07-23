import hashlib
import json

import pytest

from pystractors import docstrange_fetch


@pytest.fixture
def fake_extract_json(monkeypatch):
    calls = {}

    def _fake(pdf_path, schema, api_key=None, timeout=120):
        calls["pdf_path"] = pdf_path
        calls["schema"] = schema
        calls["api_key"] = api_key
        return {"allegato_1_quadro_a": {"data": [{"n_ordine": 1}]}}

    monkeypatch.setattr(docstrange_fetch, "extract_json", _fake)
    return calls


def test_fetch_writes_data_and_provenance(tmp_path, fake_extract_json):
    pdf_path = tmp_path / "source.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake content")
    schema_path = tmp_path / "schema.json"
    schema_path.write_text(json.dumps({"allegato_1_quadro_a": {"data": [{}]}}))
    out_path = tmp_path / "out" / "docstrange.json"

    data = docstrange_fetch.fetch(pdf_path, schema_path, out_path, api_key="k")

    assert data["allegato_1_quadro_a"]["data"] == [{"n_ordine": 1}]
    assert fake_extract_json["api_key"] == "k"
    assert fake_extract_json["schema"] == {"allegato_1_quadro_a": {"data": [{}]}}

    meta = data[docstrange_fetch.METADATA_KEY]
    assert meta["source"] == "nanonets_client (direct API)"
    assert meta["source_pdf"] == str(pdf_path)
    assert meta["source_pdf_sha256"] == hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    assert meta["schema_file"] == str(schema_path)
    assert "fetched_at" in meta

    on_disk = json.loads(out_path.read_text(encoding="utf-8"))
    assert on_disk == data
