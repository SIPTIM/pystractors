import os
import shutil

import pytest

from pystractors.ocr import check_toolchain, ToolchainError

pytestmark = pytest.mark.skipif(
    not shutil.which("tesseract") or not shutil.which("pdftoppm"),
    reason="tesseract/pdftoppm not on PATH",
)


def test_check_toolchain_has_ita():
    versions = check_toolchain()
    assert versions["languages"] == "ita"
    assert "tesseract" in versions["tesseract"].lower()
