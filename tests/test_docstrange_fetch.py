import hashlib
import json
import sys
import types

import pytest

from pystractors import docstrange_fetch


class _FakeResult:
    def __init__(self, payload):
        self._payload = payload

    def extract_data(self, json_schema=None):
        assert json_schema is not None
        return dict(self._payload)


class _FakeExtractor:
    def __init__(self, api_key=None):
        self.api_key = api_key

    def extract(self, path):
        return _FakeResult({"allegato_1_quadro_a": {"data": [{"n_ordine": 1}]}})


@pytest.fixture
def fake_docstrange(monkeypatch):
    module = types.ModuleType("docstrange")
    module.DocumentExtractor = _FakeExtractor
    monkeypatch.setitem(sys.modules, "docstrange", module)
    # importlib.metadata.version is imported inside fetch(); patch the real one.
    import importlib.metadata

    monkeypatch.setattr(importlib.metadata, "version", lambda name: "9.9.9")
    return module


def test_fetch_writes_data_and_provenance(tmp_path, fake_docstrange):
    pdf_path = tmp_path / "source.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake content")
    schema_path = tmp_path / "schema.json"
    schema_path.write_text(json.dumps({"allegato_1_quadro_a": {"data": [{}]}}))
    out_path = tmp_path / "out" / "docstrange.json"

    data = docstrange_fetch.fetch(pdf_path, schema_path, out_path, api_key="k")

    assert data["allegato_1_quadro_a"]["data"] == [{"n_ordine": 1}]
    meta = data[docstrange_fetch.METADATA_KEY]
    assert meta["docstrange_version"] == "9.9.9"
    assert meta["source_pdf"] == str(pdf_path)
    assert meta["source_pdf_sha256"] == hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    assert meta["schema_file"] == str(schema_path)
    assert "fetched_at" in meta

    on_disk = json.loads(out_path.read_text(encoding="utf-8"))
    assert on_disk == data
