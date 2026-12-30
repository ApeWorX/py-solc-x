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
    _nexus3_browse_url,
    _parse_mirror_index_versions,
)

FIXTURES = Path(__file__).parent.joinpath("fixtures")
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


NEXUS_INDEX = """
<html>
<head><title>solc-mirror - /</title></head>
<body>
<h1>solc-mirror - /</h1>
<pre>
<a href="../">../</a>
<a href="v0.8.27/">v0.8.27/</a>
<a href="v0.8.28/">v0.8.28/</a>
<a href="index.html">index.html</a>
</pre>
</body>
</html>
"""

ARTIFACTORY_INDEX = """
<!DOCTYPE html>
<html>
<head><title>Index of solc-mirror</title></head>
<body>
<h1>Index of solc-mirror</h1>
<pre>
<a href="../">../</a>
<a href="https://artifacts.example/solc-mirror/v0.8.26/">v0.8.26/</a>
<a href="/solc-mirror/v0.8.28">v0.8.28</a>
<a href="README.txt">README.txt</a>
</pre>
</body>
</html>
"""

NGINX_AUTOINDEX = """
<html>
<head><title>Index of /solc-mirror/</title></head>
<body>
<h1>Index of /solc-mirror/</h1><hr><pre><a href="../">../</a>
<a href="v0.4.10/">v0.4.10/</a>
<a href="v0.8.27/">v0.8.27/</a>
<a href="v0.8.28/">v0.8.28/</a>
<a href="notes.txt">notes.txt</a>
</pre><hr></body>
</html>
"""

APACHE_AUTOINDEX = """
<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 3.2 Final//EN">
<html>
 <head><title>Index of /solc-mirror</title></head>
 <body>
<h1>Index of /solc-mirror</h1>
  <table>
   <tr><td><a href="/">Parent Directory</a></td></tr>
   <tr><td><a href="v0.8.25/">v0.8.25/</a></td></tr>
   <tr><td><a href="v0.8.28/">v0.8.28/</a></td></tr>
   <tr><td><a href="latest.txt">latest.txt</a></td></tr>
  </table>
 </body>
</html>
"""


def _mock_index_response(html, status_code=200):
    return SimpleNamespace(status_code=status_code, text=html)


@pytest.mark.parametrize(
    "html,expected",
    [
        (NEXUS_INDEX, [Version("0.8.28"), Version("0.8.27")]),
        (ARTIFACTORY_INDEX, [Version("0.8.28"), Version("0.8.26")]),
        (NGINX_AUTOINDEX, [Version("0.8.28"), Version("0.8.27")]),
        (APACHE_AUTOINDEX, [Version("0.8.28"), Version("0.8.25")]),
    ],
)
def test_mirror_version_listing_parses_html_indexes(monkeypatch, html, expected):
    requested = []

    def fake_get(url, *args, **kwargs):
        requested.append(url)
        return _mock_index_response(html)

    monkeypatch.setattr("solcx.install.requests.get", fake_get)

    assert solcx.get_installable_solc_versions(artifact_base_url=f"{MIRROR}/") == expected
    assert requested == [f"{MIRROR}/"]


@pytest.mark.parametrize(
    "fixture_name,expected",
    [
        (
            "artifactory-index.html",
            [Version("0.8.28"), Version("0.8.27"), Version("0.8.26")],
        ),
        (
            "nexus2-index.html",
            [Version("0.8.28"), Version("0.8.27"), Version("0.8.26")],
        ),
        (
            "nexus3-browse-root.html",
            [Version("0.8.28"), Version("0.8.27")],
        ),
        ("nexus3-browse-version.html", []),
    ],
)
def test_mirror_version_listing_parses_real_html_snapshots(fixture_name, expected):
    html = FIXTURES.joinpath(fixture_name).read_text()
    assert _parse_mirror_index_versions(html) == expected


@pytest.mark.parametrize(
    "base_url,expected",
    [
        (
            "https://nexus.example/repository/solc-mirror",
            "https://nexus.example/service/rest/repository/browse/solc-mirror/",
        ),
        (
            "https://nexus.example/repository/solc-mirror/",
            "https://nexus.example/service/rest/repository/browse/solc-mirror/",
        ),
        (
            "https://nexus.example/nexus/repository/solc-mirror/compilers",
            "https://nexus.example/nexus/service/rest/repository/browse/solc-mirror/compilers/",
        ),
        ("https://artifacts.example/solc-mirror", None),
    ],
)
def test_nexus3_browse_url(base_url, expected):
    assert _nexus3_browse_url(base_url) == expected


def test_nexus3_listing_retries_browse_endpoint(monkeypatch):
    requested = []
    base_url = "https://nexus.example/repository/solc-mirror"

    def fake_get(url, *args, **kwargs):
        requested.append(url)
        if url == f"{base_url}/":
            return _mock_index_response("not found", status_code=404)
        if url == "https://nexus.example/service/rest/repository/browse/solc-mirror/":
            return _mock_index_response(NEXUS_INDEX)
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr("solcx.install.requests.get", fake_get)

    assert solcx.get_installable_solc_versions(artifact_base_url=base_url) == [
        Version("0.8.28"),
        Version("0.8.27"),
    ]
    assert requested == [
        f"{base_url}/",
        "https://nexus.example/service/rest/repository/browse/solc-mirror/",
    ]


def test_nexus3_listing_fails_when_browse_endpoint_also_fails(monkeypatch):
    base_url = "https://nexus.example/repository/solc-mirror"
    monkeypatch.setattr(
        "solcx.install.requests.get",
        lambda *args, **kwargs: _mock_index_response("not found", status_code=404),
    )
    with pytest.raises(SolcInstallationError, match="browsable HTML directory index"):
        solcx.get_installable_solc_versions(artifact_base_url=base_url)


@pytest.mark.skipif("sys.platform == 'win32'")
def test_mirror_compilable_versions_use_html_index(monkeypatch):
    monkeypatch.setattr(
        "solcx.install.requests.get",
        lambda *args, **kwargs: _mock_index_response(NEXUS_INDEX),
    )
    assert solcx.get_compilable_solc_versions(artifact_base_url=MIRROR) == [
        Version("0.8.28"),
        Version("0.8.27"),
    ]


def test_mirror_listing_fails_when_index_request_fails(monkeypatch):
    monkeypatch.setattr(
        "solcx.install.requests.get",
        lambda *args, **kwargs: _mock_index_response("not found", status_code=404),
    )
    with pytest.raises(SolcInstallationError, match="browsable HTML directory index"):
        solcx.get_installable_solc_versions(artifact_base_url=MIRROR)


def test_mirror_listing_fails_when_index_has_no_versions(monkeypatch):
    monkeypatch.setattr(
        "solcx.install.requests.get",
        lambda *args, **kwargs: _mock_index_response("<html><a href='../'>../</a></html>"),
    )
    with pytest.raises(SolcInstallationError, match="Pass an explicit solc version"):
        solcx.get_installable_solc_versions(artifact_base_url=MIRROR)


def test_mirror_listing_fails_when_request_raises(monkeypatch):
    def fail_get(*args, **kwargs):
        raise solcx.install.requests.RequestException("connection refused")

    monkeypatch.setattr("solcx.install.requests.get", fail_get)
    with pytest.raises(SolcInstallationError, match="browsable HTML directory index"):
        solcx.get_installable_solc_versions(artifact_base_url=MIRROR)


def test_install_latest_from_mirror_uses_html_index(monkeypatch, nosolc):
    downloaded = {}

    def fake_get(url, *args, **kwargs):
        assert url == f"{MIRROR}/"
        return _mock_index_response(NEXUS_INDEX)

    def fake_download(url, show_progress):
        downloaded["url"] = url
        return b"fake-solc-binary"

    monkeypatch.setattr("solcx.install.requests.get", fake_get)
    monkeypatch.setattr("solcx.install._get_os_name", lambda: "linux")
    monkeypatch.setattr("solcx.install._download_solc", fake_download)
    monkeypatch.setattr("solcx.install._validate_installation", lambda *args, **kwargs: None)

    installed = solcx.install_solc("latest", artifact_base_url=MIRROR, solcx_binary_path=nosolc)

    assert installed == VERSION
    assert downloaded["url"] == f"{MIRROR}/v0.8.28/solc-static-linux"


def test_install_solc_pragma_from_mirror_uses_html_index(monkeypatch, nosolc):
    downloaded = {}

    def fake_download(url, show_progress):
        downloaded["url"] = url
        return b"fake-solc-binary"

    monkeypatch.setattr(
        "solcx.install.requests.get",
        lambda *args, **kwargs: _mock_index_response(NEXUS_INDEX),
    )
    monkeypatch.setattr("solcx.install._get_os_name", lambda: "linux")
    monkeypatch.setattr("solcx.install._download_solc", fake_download)
    monkeypatch.setattr("solcx.install._validate_installation", lambda *args, **kwargs: None)

    installed = solcx.install_solc_pragma(
        "pragma solidity ^0.8.0;",
        artifact_base_url=MIRROR,
        solcx_binary_path=nosolc,
    )

    assert installed == VERSION
    assert downloaded["url"] == f"{MIRROR}/v0.8.28/solc-static-linux"


def test_install_solc_downloads_from_mirror(monkeypatch, nosolc):
    downloaded = {}

    def fake_download(url, show_progress):
        downloaded["url"] = url
        return b"fake-solc-binary"

    def fail_listing(*args, **kwargs):
        raise AssertionError("Installing an exact version must not list mirror versions")

    monkeypatch.setattr("solcx.install._get_os_name", lambda: "linux")
    monkeypatch.setattr("solcx.install.requests.get", fail_listing)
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

    def fail_listing(*args, **kwargs):
        raise AssertionError("Compiling an exact version must not list mirror versions")

    monkeypatch.setattr("solcx.install.requests.get", fail_listing)
    monkeypatch.setattr("solcx.install._download_solc", fake_download)
    monkeypatch.setattr("solcx.install.subprocess.check_call", fake_check_call)
    monkeypatch.setattr("solcx.install._validate_installation", lambda *args, **kwargs: None)

    solcx.compile_solc("0.8.28", artifact_base_url=f"{MIRROR}/", solcx_binary_path=nosolc)

    assert downloaded["url"] == f"{MIRROR}/v0.8.28/solidity_0.8.28.tar.gz"
    assert nosolc.joinpath("solc-v0.8.28").read_bytes() == b"compiled-solc"


@pytest.mark.skipif("sys.platform == 'win32'")
def test_compile_solc_latest_from_mirror_uses_html_index(monkeypatch, nosolc, cwd):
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

    monkeypatch.setattr(
        "solcx.install.requests.get",
        lambda *args, **kwargs: _mock_index_response(NEXUS_INDEX),
    )
    monkeypatch.setattr("solcx.install._download_solc", fake_download)
    monkeypatch.setattr("solcx.install.subprocess.check_call", fake_check_call)
    monkeypatch.setattr("solcx.install._validate_installation", lambda *args, **kwargs: None)

    compiled = solcx.compile_solc(artifact_base_url=MIRROR, solcx_binary_path=nosolc)

    assert compiled == VERSION
    assert downloaded["url"] == f"{MIRROR}/v0.8.28/solidity_0.8.28.tar.gz"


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
