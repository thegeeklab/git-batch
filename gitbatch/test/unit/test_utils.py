"""Test utility functions."""

import pytest

from gitbatch.utils import normalize_path, strtobool, to_bool


def test_normalize_path_none() -> None:
    assert normalize_path(None) is None


def test_normalize_path_empty_string() -> None:
    assert normalize_path("") is None


def test_strtobool_valid_values() -> None:
    for val in ("y", "yes", "t", "true", "on", "1"):
        assert strtobool(val) is True
    for val in ("n", "no", "f", "false", "off", "0"):
        assert strtobool(val) is False


def test_strtobool_invalid_value() -> None:
    with pytest.raises(ValueError, match="is not a valid bool value"):
        strtobool("maybe")


def test_to_bool_from_string() -> None:
    assert to_bool("true") is True
    assert to_bool("false") is False


def test_to_bool_from_bool() -> None:
    assert to_bool(True) is True
    assert to_bool(False) is False
