import io
import tarfile
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from packaging.version import Version

import solcx
from solcx.exceptions import SolcInstallationError
from solcx.install import (
    BINARY_DOWNLOAD_BASE,
    SOURCE_DOWNLOAD_BASE,
    _github_binary_filename,
    _github_release_tag,
    _github_source_filename,
    _mirror_download_url,
)

MIRROR = "https://artifacts.example/solc-mirror"
VERSION = Version("0.8.28")


def test_get_artifact_base_url_strips_trailing_slashes(monkeypatch):
    monkeypatch.delenv("SOLCX_ARTIFACT_BASE_URL", raising=False)
    assert solcx.get_artifact_base_url(f"{MIRROR}/") == MIRROR
    assert solcx.get_artifact_base_url(f"{MIRROR}///") == MIRROR


def test_get_artifact_base_url_from_environment(monkeypatch):
    monkeypatch.setenv("SOLCX_ARTIFACT_BASE_URL", f"{MIRROR}/")
    assert solcx.get_artifact_base_url() == MIRROR


def test_keyword_argument_overrides_environment(monkeypatch):
    monkeypatch.setenv("SOLCX_ARTIFACT_BASE_URL", "https://env.example/solc")
    assert solcx.get_artifact_base_url(MIRROR) == MIRROR


def test_empty_artifact_base_url_is_unset(monkeypatch):
    monkeypatch.setenv("SOLCX_ARTIFACT_BASE_URL", "")
    assert solcx.get_artifact_base_url() is None
    assert solcx.get_artifact_base_url("") is None


def test_release_tag_includes_leading_v():
    assert _github_release_tag(VERSION) == "v0.8.28"
    assert _github_release_tag(Version("0.4.11")) == "v0.4.11"


@pytest.mark.parametrize(
    "os_name,version,expected",
    [
        ("linux", "0.8.28", "solc-static-linux"),
        ("linux", "0.4.11", "solc-static-linux"),
        ("macosx", "0.8.28", "solc-macos"),
        ("macosx", "0.6.9", "solc-macos"),
        ("windows", "0.8.28", "solc-windows.exe"),
        ("windows", "0.7.2", "solc-windows.exe"),
        ("windows", "0.7.1", "solidity-windows.zip"),
        ("windows", "0.4.11", "solidity-windows.zip"),
    ],
)
def test_github_binary_filename(os_name, version, expected):
    assert _github_binary_filename(Version(version), os_name) == expected


def test_github_binary_filename_macos_too_old():
    with pytest.raises(SolcInstallationError, match="no macOS binary"):
        _github_binary_filename(Version("0.6.8"), "macosx")


def test_mirror_download_url_uses_tag_folder_and_asset_name():
    assert (
        _mirror_download_url(f"{MIRROR}/", VERSION, "solc-static-linux")
        == f"{MIRROR}/v0.8.28/solc-static-linux"
    )
    assert (
        _mirror_download_url(MIRROR, VERSION, _github_source_filename(VERSION))
        == f"{MIRROR}/v0.8.28/solidity_0.8.28.tar.gz"
    )


def test_listing_versions_requires_explicit_version_when_mirror_configured(monkeypatch):
    monkeypatch.delenv("SOLCX_ARTIFACT_BASE_URL", raising=False)
    with pytest.raises(SolcInstallationError, match="explicit solc version"):
        solcx.get_installable_solc_versions(artifact_base_url=MIRROR)


@pytest.mark.skipif("sys.platform == 'win32'")
def test_listing_compilable_versions_requires_explicit_version_when_mirror_configured():
    with pytest.raises(SolcInstallationError, match="explicit solc version"):
        solcx.get_compilable_solc_versions(artifact_base_url=MIRROR)


def test_install_solc_pragma_requires_default_sources_when_mirror_configured():
    with pytest.raises(SolcInstallationError, match="explicit solc version"):
        solcx.install_solc_pragma("pragma solidity ^0.8.0;", artifact_base_url=MIRROR)


def test_install_latest_requires_explicit_version_when_mirror_configured(nosolc):
    with pytest.raises(SolcInstallationError, match="explicit solc version"):
        solcx.install_solc("latest", artifact_base_url=MIRROR)


def test_install_solc_downloads_from_mirror(monkeypatch, nosolc):
    downloaded = {}

    def fake_download(url, show_progress):
        downloaded["url"] = url
        return b"fake-solc-binary"

    monkeypatch.setattr("solcx.install._get_os_name", lambda: "linux")
    monkeypatch.setattr("solcx.install._download_solc", fake_download)
    monkeypatch.setattr("solcx.install._validate_installation", lambda *args, **kwargs: None)

    installed = solcx.install_solc(
        "0.8.28",
        artifact_base_url=f"{MIRROR}/",
        solcx_binary_path=nosolc,
    )

    assert installed == VERSION
    assert downloaded["url"] == f"{MIRROR}/v0.8.28/solc-static-linux"
    assert nosolc.joinpath("solc-v0.8.28").read_bytes() == b"fake-solc-binary"


def test_install_solc_uses_environment_mirror(monkeypatch, nosolc):
    downloaded = {}

    def fake_download(url, show_progress):
        downloaded["url"] = url
        return b"fake-solc-binary"

    monkeypatch.setenv("SOLCX_ARTIFACT_BASE_URL", MIRROR)
    monkeypatch.setattr("solcx.install._get_os_name", lambda: "macosx")
    monkeypatch.setattr("solcx.install._download_solc", fake_download)
    monkeypatch.setattr("solcx.install._validate_installation", lambda *args, **kwargs: None)

    solcx.install_solc("0.8.28", solcx_binary_path=nosolc)

    assert downloaded["url"] == f"{MIRROR}/v0.8.28/solc-macos"


def test_install_solc_windows_zip_from_mirror(monkeypatch, nosolc):
    downloaded = {}

    def fake_download(url, show_progress):
        downloaded["url"] = url
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("solc.exe", b"fake-windows-solc")
        return buffer.getvalue()

    monkeypatch.setattr("solcx.install._get_os_name", lambda: "windows")
    monkeypatch.setattr("solcx.install._download_solc", fake_download)
    monkeypatch.setattr("solcx.install._validate_installation", lambda *args, **kwargs: None)

    solcx.install_solc("0.7.1", artifact_base_url=MIRROR, solcx_binary_path=nosolc)

    assert downloaded["url"] == f"{MIRROR}/v0.7.1/solidity-windows.zip"
    assert nosolc.joinpath("solc-v0.7.1", "solc.exe").read_bytes() == b"fake-windows-solc"


def test_default_install_still_uses_binaries_soliditylang(monkeypatch, nosolc):
    requested = []

    def fake_get(url, *args, **kwargs):
        requested.append(url)
        if url.endswith("list.json"):
            return SimpleNamespace(
                status_code=200,
                json=lambda: {"releases": {"0.8.28": "solc-linux-amd64-v0.8.28+commit.7893614a"}},
            )
        raise AssertionError(f"Unexpected requests.get URL: {url}")

    def fake_download(url, show_progress):
        requested.append(url)
        return b"fake-solc-binary"

    monkeypatch.delenv("SOLCX_ARTIFACT_BASE_URL", raising=False)
    monkeypatch.setattr("solcx.install._get_os_name", lambda: "linux")
    monkeypatch.setattr("solcx.install.requests.get", fake_get)
    monkeypatch.setattr("solcx.install._download_solc", fake_download)
    monkeypatch.setattr("solcx.install._validate_installation", lambda *args, **kwargs: None)

    solcx.install_solc("0.8.28", solcx_binary_path=nosolc)

    assert requested[0] == BINARY_DOWNLOAD_BASE.format("linux", "list.json")
    assert requested[1] == BINARY_DOWNLOAD_BASE.format(
        "linux", "solc-linux-amd64-v0.8.28+commit.7893614a"
    )


@pytest.mark.skipif("sys.platform == 'win32'")
def test_compile_solc_downloads_source_from_mirror(monkeypatch, nosolc, cwd):
    downloaded = {}

    def fake_download(url, show_progress):
        downloaded["url"] = url
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            info = tarfile.TarInfo(name="solidity_0.8.28/README")
            payload = b"source"
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))
        return buffer.getvalue()

    def fake_check_call(cmd, **kwargs):
        if cmd == ["make"]:
            install_folder = Path.cwd().joinpath("solc")
            install_folder.mkdir()
            install_folder.joinpath("solc").write_bytes(b"compiled-solc")

    monkeypatch.setattr("solcx.install._download_solc", fake_download)
    monkeypatch.setattr("solcx.install.subprocess.check_call", fake_check_call)
    monkeypatch.setattr("solcx.install._validate_installation", lambda *args, **kwargs: None)

    solcx.compile_solc("0.8.28", artifact_base_url=f"{MIRROR}/", solcx_binary_path=nosolc)

    assert downloaded["url"] == f"{MIRROR}/v0.8.28/solidity_0.8.28.tar.gz"
    assert nosolc.joinpath("solc-v0.8.28").read_bytes() == b"compiled-solc"


@pytest.mark.skipif("sys.platform == 'win32'")
def test_default_compile_solc_still_uses_github_releases(monkeypatch, nosolc, cwd):
    downloaded = {}

    def fake_download(url, show_progress):
        downloaded["url"] = url
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            info = tarfile.TarInfo(name="solidity_0.8.28/README")
            payload = b"source"
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))
        return buffer.getvalue()

    def fake_check_call(cmd, **kwargs):
        if cmd == ["make"]:
            install_folder = Path.cwd().joinpath("solc")
            install_folder.mkdir()
            install_folder.joinpath("solc").write_bytes(b"compiled-solc")

    monkeypatch.delenv("SOLCX_ARTIFACT_BASE_URL", raising=False)
    monkeypatch.setattr("solcx.install._download_solc", fake_download)
    monkeypatch.setattr("solcx.install.subprocess.check_call", fake_check_call)
    monkeypatch.setattr("solcx.install._validate_installation", lambda *args, **kwargs: None)

    solcx.compile_solc("0.8.28", solcx_binary_path=nosolc)

    assert downloaded["url"] == SOURCE_DOWNLOAD_BASE.format("0.8.28", "solidity_0.8.28.tar.gz")
