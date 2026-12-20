from unittest.mock import MagicMock

import pytest
from packaging.version import Version

from solcx.exceptions import UnknownValue
from solcx.wrapper import solc_wrapper


def _mock_popen(captured, returncode=0, stdout="", stderr=""):
    def fake_popen(command, **kwargs):
        captured["command"] = list(command)
        proc = MagicMock()
        proc.returncode = returncode
        proc.communicate.return_value = (stdout, stderr)
        return proc

    return fake_popen


def test_standard_json_false_still_appends_stdin_dash(monkeypatch):
    captured = {}
    monkeypatch.setattr("solcx.wrapper.get_solc_version", lambda _: Version("0.8.20"))
    monkeypatch.setattr("solcx.wrapper.subprocess.Popen", _mock_popen(captured))

    solc_wrapper(solc_binary="solc", stdin="pragma solidity ^0.8.0;", standard_json=False)
    assert captured["command"][-1] == "-"


def test_help_false_does_not_expect_returncode_1(monkeypatch):
    captured = {}
    monkeypatch.setattr("solcx.wrapper.get_solc_version", lambda _: Version("0.8.9"))
    monkeypatch.setattr("solcx.wrapper.subprocess.Popen", _mock_popen(captured, returncode=0))

    solc_wrapper(solc_binary="solc", stdin="pragma solidity ^0.8.0;", help=False)
    assert "--help" not in captured["command"]


def test_invalid_option_with_colon_raises_unknown_value(monkeypatch):
    captured = {}
    monkeypatch.setattr("solcx.wrapper.get_solc_version", lambda _: Version("0.8.20"))
    monkeypatch.setattr(
        "solcx.wrapper.subprocess.Popen",
        _mock_popen(
            captured,
            returncode=1,
            stderr="Invalid option to --evm-version: foo: bar",
        ),
    )

    with pytest.raises(UnknownValue, match="foo: bar"):
        solc_wrapper(solc_binary="solc", stdin="", evm_version="foo: bar")
