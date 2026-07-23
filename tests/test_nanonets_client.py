import pytest

from pystractors import nanonets_client as nc


class _FakeResponse:
    def __init__(self, status_code, json_data=None, text=""):
        self.status_code = status_code
        self._json_data = json_data or {}
        self.text = text

    def json(self):
        return self._json_data


def test_resolve_api_key_from_env(monkeypatch):
    monkeypatch.setenv("NANONETS_API_KEY", "env-key")
    assert nc._resolve_api_key(None) == "env-key"


def test_resolve_api_key_missing_raises(monkeypatch):
    monkeypatch.delenv("NANONETS_API_KEY", raising=False)
    with pytest.raises(nc.NanonetsError):
        nc._resolve_api_key(None)


def test_extract_markdown_success(tmp_path, monkeypatch):
    pdf_path = tmp_path / "x.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake")

    def fake_post(url, headers, files, data, timeout):
        assert url == nc.API_URL
        assert headers["Authorization"] == "Bearer test-key"
        assert data["output_format"] == "markdown"
        return _FakeResponse(200, {"success": True, "result": {"markdown": {"content": "ciao mondo"}}})

    monkeypatch.setattr(nc.requests, "post", fake_post)
    assert nc.extract_markdown(pdf_path, api_key="test-key") == "ciao mondo"


def test_extract_markdown_http_error_raises(tmp_path, monkeypatch):
    pdf_path = tmp_path / "x.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake")

    monkeypatch.setattr(
        nc.requests, "post",
        lambda *a, **k: _FakeResponse(401, text="Unauthorized"),
    )
    with pytest.raises(nc.NanonetsError, match="HTTP 401"):
        nc.extract_markdown(pdf_path, api_key="bad-key")


def test_extract_markdown_unsuccessful_payload_raises(tmp_path, monkeypatch):
    pdf_path = tmp_path / "x.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake")

    monkeypatch.setattr(
        nc.requests, "post",
        lambda *a, **k: _FakeResponse(200, {"success": False, "message": "nope"}),
    )
    with pytest.raises(nc.NanonetsError, match="did not succeed"):
        nc.extract_markdown(pdf_path, api_key="test-key")


def test_extract_markdown_unexpected_shape_raises(tmp_path, monkeypatch):
    pdf_path = tmp_path / "x.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake")

    monkeypatch.setattr(
        nc.requests, "post",
        lambda *a, **k: _FakeResponse(200, {"success": True, "result": {}}),
    )
    with pytest.raises(nc.NanonetsError, match="Unexpected response shape"):
        nc.extract_markdown(pdf_path, api_key="test-key")
