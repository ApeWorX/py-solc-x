# py-solc-x

[![Pypi Status](https://img.shields.io/pypi/v/py-solc-x.svg)](https://pypi.org/project/py-solc-x/) [![Build Status](https://img.shields.io/github/workflow/status/iamdefinitelyahuman/py-solc-x/py-solc-x%20workflow)](https://github.com/iamdefinitelyahuman/py-solc-x/actions) [![Coverage Status](https://img.shields.io/codecov/c/github/iamdefinitelyahuman/py-solc-x)](https://codecov.io/gh/iamdefinitelyahuman/py-solc-x)

Python wrapper and version management tool for the `solc` Solidity compiler.

Forked from [`py-solc`](https://github.com/ethereum/py-solc).

## Features

- Full support for Solidity `>=0.4.11`
- Install Solidity on Linux, OSX and Windows
- Compile Solidity from source on Linux and OSX

## Dependencies

Py-solc-x allows the use of multiple versions of solc, and can install or compile them as needed. If you wish to compile from source you must first insall the required [solc dependencies](https://solidity.readthedocs.io/en/latest/installing-solidity.html#building-from-source).

## Installation

### via `pip`

```bash
pip install py-solc-x
```

### from source

```bash
git clone https://github.com/ApeWorX/py-solc-x.git
cd py-solc-x
uv sync
```

## Alternative Artifact Registry

To install compiler binaries from a corporate mirror instead of the default download sources, set a base URL.
The mirror must store official GitHub release assets under `<base_url>/<version tag>/<asset file name>`, for example `https://artifacts.example/solc-mirror/v0.8.28/solc-static-linux`.

```python
import solcx

solcx.install_solc("0.8.28", artifact_base_url="https://artifacts.example/solc-mirror")
```

You can also set the `SOLCX_ARTIFACT_BASE_URL` environment variable.
When a mirror is configured, py-solc-x lists versions from the HTML directory index at `<base_url>/`.
On Nexus 3, if that request fails, listing is retried at the matching `/service/rest/repository/browse/` URL.
If no browsable index is available, pass an explicit compiler version.

## Documentation

Documentation is hosted at [Read the Docs](https://solcx.readthedocs.io/en/latest/).

## Testing

Py-solc-x is tested on Linux, OSX and Windows with solc versions `>=0.4.11`.

To run the test suite:

```bash
pytest tests/
```

By default, the test suite installs all available `solc` versions for your OS. If you only wish to test against already installed versions, include the `--no-install` flag.

## Contributing

Help is always appreciated! Feel free to open an issue if you find a problem, or a pull request if you've solved an issue.

Please check out our [Contribution Guide](CONTRIBUTING.md) prior to opening a pull request, and join the Brownie [Gitter channel](https://gitter.im/eth-brownie/community) if you have any questions.

## License

This project is licensed under the [MIT license](LICENSE).
