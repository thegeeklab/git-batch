"""Pytest conftest fixtures."""

import os
import sys

import pytest

from gitbatch.utils import Singleton


@pytest.fixture(autouse=True)
def reset_singletons() -> None:
    Singleton._instances = {}


@pytest.fixture(autouse=True)
def reset_os_environment() -> None:
    os.environ.clear()


@pytest.fixture(autouse=True)
def reset_sys_argv() -> None:
    sys.argv = ["git-batch"]
