"""The vendored Path of Building checkout is the version the Lua API was verified against."""

from __future__ import annotations

import re

import pytest

from pob_mcp import paths

pytestmark = pytest.mark.skipif(paths.find_pob_root() is None, reason="Path of Building source not found")


def test_vendor_version_matches_tested_ref():
    manifest = (paths.find_pob_root() / "manifest.xml").read_text(encoding="utf-8")
    version = re.search(r'<Version number="([^"]+)"', manifest).group(1)
    assert f"v{version}" == paths.POB_TESTED_REF


def test_vendor_is_not_a_desktop_install():
    assert not paths.is_installed_copy(paths.find_pob_root())
