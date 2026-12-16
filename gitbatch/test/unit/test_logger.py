"""Test Log class and formatters."""

import json
import logging
import uuid

import pytest
from _pytest.capture import CaptureFixture
from colorama import Fore, Style

from gitbatch.logger import ConsoleFormatter, Log, MultilineJsonFormatter

RESET = Style.RESET_ALL


def _make_log(level: int = logging.DEBUG, json_mode: bool = False) -> Log:
    return Log(level=level, name=f"test-{uuid.uuid4().hex}", json=json_mode)


@pytest.mark.parametrize(
    "level,color,stream",
    [
        (logging.DEBUG, Fore.BLUE, "stderr"),
        (logging.INFO, Fore.CYAN, "stdout"),
        (logging.WARNING, Fore.YELLOW, "stdout"),
        (logging.ERROR, Fore.RED, "stderr"),
        (logging.CRITICAL, Fore.RED, "stderr"),
    ],
    ids=["debug", "info", "warning", "error", "critical"],
)
def test_console_format_and_colors(
    capsys: CaptureFixture[str], level: int, color: str, stream: str
) -> None:
    log = _make_log()
    log.logger.log(level, "hello")

    out, err = capsys.readouterr()
    expected = f"{color}{Style.BRIGHT}[{logging.getLevelName(level)}]{RESET} hello\n"

    if stream == "stdout":
        assert (out, err) == (expected, "")
    else:
        assert (out, err) == ("", expected)


def test_console_multiline_resets_color(capsys: CaptureFixture[str]) -> None:
    log = _make_log()
    log.logger.error("line1\nline2")

    _, err = capsys.readouterr()

    assert err == f"{Fore.RED}{Style.BRIGHT}[ERROR]{RESET} line1\n{RESET}... line2\n"


def test_json_format(capsys: CaptureFixture[str]) -> None:
    log = _make_log(json_mode=True)
    log.logger.warning("json msg")

    out, _ = capsys.readouterr()

    record = json.loads(out)
    assert record["levelname"] == "WARNING"
    assert record["message"] == "json msg"
    assert "asctime" in record


def test_json_multiline_replaces_newlines(capsys: CaptureFixture[str]) -> None:
    log = _make_log(json_mode=True)
    log.logger.warning("line1\nline2")

    out, _ = capsys.readouterr()

    assert json.loads(out)["message"] == "line1 line2"


def test_log_level_is_respected(capsys: CaptureFixture[str]) -> None:
    log = _make_log(level=logging.ERROR)
    log.logger.warning("w")
    log.logger.error("e")

    out, err = capsys.readouterr()

    assert "w" not in out
    assert "e" in err


def test_set_level(capsys: CaptureFixture[str]) -> None:
    log = _make_log(level=logging.WARNING)
    log.logger.debug("hidden")
    out, err = capsys.readouterr()
    assert "hidden" not in out and "hidden" not in err

    log.set_level(logging.DEBUG)
    log.logger.debug("shown")

    out, err = capsys.readouterr()
    assert err == f"{Fore.BLUE}{Style.BRIGHT}[DEBUG]{RESET} shown\n"


def test_sysexit_with_message(capsys: CaptureFixture[str]) -> None:
    log = _make_log()

    with pytest.raises(SystemExit) as e:
        log.sysexit_with_message("fatal error")

    _, err = capsys.readouterr()
    assert "fatal error" in err
    assert e.value.code == 1


def test_sysexit_with_custom_code() -> None:
    log = _make_log()

    with pytest.raises(SystemExit) as e:
        log.sysexit(code=42)

    assert e.value.code == 42


def test_console_formatter_with_exception() -> None:
    formatter = ConsoleFormatter()
    record = logging.LogRecord("test", logging.ERROR, "", 0, "msg", None, None)

    try:
        raise ValueError("test error")
    except ValueError:
        import sys

        record.exc_info = sys.exc_info()

    output = formatter.format(record)

    assert "msg" in output
    assert "ValueError" in output
    assert "test error" in output


def test_configure_removes_old_handlers() -> None:
    log = _make_log()
    initial_count = len(log.logger.handlers)
    log._configure(json=True)
    assert len(log.logger.handlers) == initial_count


@pytest.mark.parametrize(
    "py_colors,expected",
    [
        ("1", True),
        ("true", True),
        ("yes", True),
        ("on", True),
        ("y", True),
        ("t", True),
        ("0", False),
        ("false", False),
        ("no", False),
    ],
)
def test_should_do_markup_py_colors(
    monkeypatch: pytest.MonkeyPatch, py_colors: str, expected: bool
) -> None:
    from gitbatch import logger

    monkeypatch.setenv("PY_COLORS", py_colors)
    result = logger._should_do_markup()
    assert result == expected


@pytest.mark.parametrize(
    "formatter",
    [ConsoleFormatter(), MultilineJsonFormatter("%(asctime)s %(levelname)s %(message)s")],
    ids=["console", "json"],
)
def test_formatter_does_not_mutate_record(formatter: logging.Formatter) -> None:
    record = logging.LogRecord("test", logging.ERROR, "", 0, "a\nb", None, None)

    formatter.format(record)

    assert record.msg == "a\nb"
