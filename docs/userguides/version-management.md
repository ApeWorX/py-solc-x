# Solidity Version Management

## Installation Folder

By default, `solc` versions are installed at `~/.solcx/`.
Each installed version is named using the following pattern: `solc-v[MAJOR].[MINOR].[PATH]`.

If you wish to install to a different directory you can specify it with the `SOLCX_BINARY_PATH` environment variable.
You can also give a custom directory to most installation functions using the optional `solcx_binary_path` keyword argument.

```python
import solcx

solcx.get_solcx_install_folder()
```

## Getting and Setting the Active Version

When py-solc-x is imported, it attempts to locate an installed version of `solc` using `which` on Linux or OSX systems, or `where.exe` on Windows.
If found, this version is set as the active version.
If not found, it uses the latest version that has been installed by py-solc-x.

## Getting the Active Version

Use the following methods to check the active `solc` version:

```python
import solcx

solcx.get_solc_version()
solcx.get_solc_version(with_commit_hash=True)

# Also, get the path to the executable:
solcx.install.get_executable()
```

## Setting the Active Version

Set the currently active `solc` version:

```python
import solcx

solcx.set_solc_version("0.5.0")
```

Set the currently active `solc` binary based on a pragma statement.
The newest installed version that matches the pragma is chosen.

```python
import solcx

solcx.set_solc_version_pragma("pragma solidity ^0.5.0;")
```

## Importing Already-Installed Versions

Search for and copy installed `solc` versions into the local installation folder.
This function is especially useful on OSX, to access Solidity versions that you have installed from homebrew and where a precompiled binary is not available.

```python
import solcx

solcx.import_installed_solc()
```

## Installing Solidity

py-solc-x downloads and installs precompiled binaries from [binaries.soliditylang.org](https://binaries.soliditylang.org).
Different binaries are available depending on your operating system.

## Using an Alternative Artifact Registry

Enterprises can mirror compiler artifacts into a corporate registry such as JFrog Artifactory or Sonatype Nexus.
Configure a single base URL, and py-solc-x will download from that registry instead of the default sources.

The mirror layout matches official Solidity GitHub releases:

- One subfolder per version tag, using the official tag name (`v0.8.28`, including the leading `v`)
- The same asset file names as the GitHub release for that tag

A binary normally fetched from the GitHub release for tag `vX.Y.Z` is fetched from:

```text
<base_url>/vX.Y.Z/<same asset file name>
```

Examples of those asset names:

- Linux: `solc-static-linux`
- macOS: `solc-macos` (available on GitHub releases from `v0.6.9`)
- Windows: `solc-windows.exe` from `v0.7.2`, or `solidity-windows.zip` for earlier versions
- Source archives used by `compile_solc`: `solidity_X.Y.Z.tar.gz`

Trailing slashes on the base URL are ignored.

Set the registry with the `artifact_base_url` keyword argument, or with the `SOLCX_ARTIFACT_BASE_URL` environment variable.
The keyword argument takes precedence over the environment variable.

```python
import solcx

solcx.install_solc("0.8.28", artifact_base_url="https://artifacts.example/solc-mirror")
solcx.compile_solc("0.8.28", artifact_base_url="https://artifacts.example/solc-mirror")
```

```bash
export SOLCX_ARTIFACT_BASE_URL="https://artifacts.example/solc-mirror"
python -c "import solcx; solcx.install_solc('0.8.28')"
```

When a base URL is configured, py-solc-x discovers versions by requesting `<base_url>/` and parsing the HTML directory index for version-tag folders such as `v0.8.28/`.
This works with common artifact stores that expose a browsable index, including Nexus raw repositories, Artifactory generic repositories, and nginx or Apache autoindex pages.
Relative and absolute links are accepted, and parent-directory or non-version entries are ignored.

Nexus 3 serves downloads from `<host>/repository/<repo>/...`, but that path usually does not return a directory listing.
If the first listing request fails and the base URL matches `/repository/<repo>/...`, py-solc-x retries listing at the corresponding `<host>/service/rest/repository/browse/<repo>/...` URL.
A context path before `/repository/` is preserved. Downloads still use the configured base URL.

If the listing request fails or the index contains no version folders, py-solc-x raises `SolcInstallationError` and asks for an exact version.
Installing or compiling an exact version never depends on listing.

When no base URL is configured, py-solc-x uses the default download sources and version listing.

## Getting Installable Versions

```python
import solcx

solcx.get_installable_solc_versions()
solcx.get_installable_solc_versions(artifact_base_url="https://artifacts.example/solc-mirror")
```

## Installing Precompiled Binaries

Download and install a precompiled `solc` binary:

```python
import solcx

solcx.install_solc(
    version="latest",
    show_progress=False,
    solcx_binary_path=None,
    artifact_base_url=None,
)
```

## Building from Source

When a precompiled version of Solidity isn't available for your operating system, you may still install it by building from the source code.
Source code is downloaded from [GitHub](https://github.com/argotorg/solidity/releases).

**NOTE**: If you wish to compile from source you must first install the required [solc dependencies](https://solidity.readthedocs.io/en/latest/installing-solidity.html#building-from-source).

## Getting Compilable Versions

Return a list of all `solc` versions that can be installed by py-solc-x.

```python
import solcx

solcx.get_compilable_solc_versions()
```

## Compiling Solidity from Source

Install a version of `solc` by downloading and compiling source code.

```python
import solcx

solcx.compile_solc(
    "0.8.17",
    show_progress=False,
    solcx_binary_path=None,
    artifact_base_url=None,
)
```
