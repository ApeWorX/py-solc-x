import os

import pytest
from packaging.version import Version

import solcx

NEXUS_URL = os.getenv("SOLCX_NEXUS3_URL")
NEXUS_REPO = os.getenv("SOLCX_NEXUS3_REPO", "solc-mirror")

pytestmark = [
    pytest.mark.nexus3,
    pytest.mark.skipif(not NEXUS_URL, reason="SOLCX_NEXUS3_URL is not set"),
]


def _mirror_base_url():
    assert NEXUS_URL is not None
    return f"{NEXUS_URL.rstrip('/')}/repository/{NEXUS_REPO}"


def test_nexus3_lists_versions_from_repository_base_url():
    versions = solcx.get_installable_solc_versions(artifact_base_url=_mirror_base_url())
    assert Version("0.8.28") in versions
    assert Version("0.8.27") in versions
    assert versions[0] >= Version("0.8.28")


def test_nexus3_installs_exact_version_from_repository_base_url(monkeypatch, tmp_path):
    downloaded = {}
    original_download = solcx.install._download_solc

    def tracking_download(url, show_progress):
        downloaded["url"] = url
        return original_download(url, show_progress)

    monkeypatch.setattr("solcx.install._get_os_name", lambda: "linux")
    monkeypatch.setattr("solcx.install._download_solc", tracking_download)
    monkeypatch.setattr("solcx.install._validate_installation", lambda *args, **kwargs: None)

    installed = solcx.install_solc(
        "0.8.28",
        artifact_base_url=_mirror_base_url(),
        solcx_binary_path=tmp_path,
    )

    assert installed == Version("0.8.28")
    assert downloaded["url"] == f"{_mirror_base_url()}/v0.8.28/solc-static-linux"
    assert tmp_path.joinpath("solc-v0.8.28").read_bytes() == b"nexus3-stub-solc-0.8.28"
