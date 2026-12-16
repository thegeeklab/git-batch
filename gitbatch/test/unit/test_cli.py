"""Test CLI class."""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import git
import pytest

from gitbatch.cli import GitBatch


@pytest.fixture
def gitbatch_instance() -> GitBatch:
    """Create a GitBatch instance with run() method mocked to prevent execution."""
    with (
        patch("argparse.ArgumentParser.parse_args") as mock_parse_args,
        patch.object(GitBatch, "run") as mock_run,
    ):
        mock_parse_args.return_value = MagicMock()
        mock_run.return_value = None
        return GitBatch()


def test_initialization(gitbatch_instance: GitBatch) -> None:
    """Test that GitBatch initializes correctly."""
    assert gitbatch_instance.log is not None
    assert gitbatch_instance.logger is not None
    assert gitbatch_instance.args is not None
    assert gitbatch_instance.config is not None


def test_cli_args(gitbatch_instance: GitBatch) -> None:
    """Test that CLI arguments are parsed correctly."""
    # Test that args is a dict
    assert isinstance(gitbatch_instance.args, dict)


def test_config(gitbatch_instance: GitBatch) -> None:
    """Test that configuration is set up correctly."""
    with patch("os.environ.get") as mock_get:
        mock_get.side_effect = lambda key, default=None: {
            "GIT_BATCH_INPUT_FILE": ".test_batchfile",
            "GIT_BATCH_IGNORE_EXISTING": "true",
            "GIT_BATCH_IGNORE_MISSING_REMOTE": "false",
        }.get(key, default)

        # Recreate the config
        config = gitbatch_instance._config()

        # Check the values without comparing the full path
        assert config["input_file"].endswith(".test_batchfile")
        assert config["ignore_existing"] is True
        assert config["ignore_missing"] is False


def test_config_with_log_level_adjustment() -> None:
    """Test that log level adjustment works correctly."""
    sys.argv = ["git-batch", "-v", "-v", "-v"]
    with patch.object(GitBatch, "run"):
        instance = GitBatch()

    assert instance.config["logging"]["level"] == "DEBUG"


def test_config_with_quiet_level() -> None:
    """Test that quiet flag decreases log level."""
    sys.argv = ["git-batch", "-q", "-q", "-q"]
    with patch.object(GitBatch, "run"):
        instance = GitBatch()

    assert instance.config["logging"]["level"] == "CRITICAL"


def test_repos_from_file(tmp_path: Path, gitbatch_instance: GitBatch) -> None:
    """Test that repositories are correctly parsed from a file."""
    # Create a test file
    test_file = tmp_path / "test_repos.txt"
    test_file.write_text("https://github.com/example/repo.git;main:subdir;./dest\n")

    # Test with valid file
    repos = gitbatch_instance._repos_from_file(str(test_file))
    assert len(repos) == 1
    assert repos[0]["url"] == "https://github.com/example/repo.git"
    assert repos[0]["branch"] == "main"
    assert repos[0]["path"] == Path("subdir")
    assert repos[0]["rel_dest"] == "./dest"
    # Just check that dest ends with the expected path
    assert repos[0]["dest"].endswith("dest")
    assert repos[0]["name"] == "repo.git"


def test_repos_from_file_empty(tmp_path: Path, gitbatch_instance: GitBatch) -> None:
    """Test that empty lines are skipped."""
    # Create an empty file
    test_file = tmp_path / "empty.txt"
    test_file.write_text("\n")

    repos = gitbatch_instance._repos_from_file(str(test_file))
    assert len(repos) == 0


def test_repos_from_file_comment(tmp_path: Path, gitbatch_instance: GitBatch) -> None:
    """Test that comment lines are skipped."""
    # Create a file with a comment
    test_file = tmp_path / "comment.txt"
    test_file.write_text("# This is a comment\n")

    repos = gitbatch_instance._repos_from_file(str(test_file))
    assert len(repos) == 0


def test_repos_from_file_invalid_format(tmp_path: Path, gitbatch_instance: GitBatch) -> None:
    """Test that invalid format raises an error."""
    # Create a file with invalid format
    test_file = tmp_path / "invalid.txt"
    test_file.write_text("invalid;format\n")

    with pytest.raises(SystemExit):
        gitbatch_instance._repos_from_file(str(test_file))


def test_repos_from_file_empty_url(tmp_path: Path, gitbatch_instance: GitBatch) -> None:
    """Test that empty URL raises an error."""
    test_file = tmp_path / "empty_url.txt"
    test_file.write_text(";main:subdir;./dest\n")

    with pytest.raises(SystemExit):
        gitbatch_instance._repos_from_file(str(test_file))


def test_repos_clone_success(tmp_path: Path, gitbatch_instance: GitBatch) -> None:
    """Test successful repository cloning."""
    repo = {
        "url": "https://github.com/example/repo.git",
        "branch": "main",
        "path": None,
        "name": "repo",
        "rel_dest": "./dest",
        "dest": str(tmp_path / "dest"),
    }

    with (
        patch("git.Repo.clone_from") as mock_clone,
        patch("os.makedirs"),
        patch("gitbatch.cli.copy.simple_copy_tree") as mock_copy,
    ):
        gitbatch_instance._repos_clone([repo])

        mock_clone.assert_called_once()
        mock_copy.assert_called_once()


def test_repos_clone_git_error_no_skip(tmp_path: Path, gitbatch_instance: GitBatch) -> None:
    """Test that git clone error exits when not ignorable."""
    gitbatch_instance.config["ignore_missing"] = False

    repo = {
        "url": "https://github.com/example/repo.git",
        "branch": "main",
        "path": None,
        "name": "repo",
        "rel_dest": "./dest",
        "dest": str(tmp_path / "dest"),
    }

    error = git.exc.GitCommandError("git clone", 1)
    error.stderr = "fatal: some error\n"

    with (
        patch("git.Repo.clone_from", side_effect=error),
        patch("os.makedirs"),
        pytest.raises(SystemExit),
    ):
        gitbatch_instance._repos_clone([repo])


def test_repos_clone_git_error_with_skip(tmp_path: Path, gitbatch_instance: GitBatch) -> None:
    """Test that git clone error is skipped when branch not found and ignore_missing."""
    gitbatch_instance.config["ignore_missing"] = True

    repo = {
        "url": "https://github.com/example/repo.git",
        "branch": "nonexistent",
        "path": None,
        "name": "repo",
        "rel_dest": "./dest",
        "dest": str(tmp_path / "dest"),
    }

    error = git.exc.GitCommandError("git clone", 1)
    error.stderr = "fatal: could not find remote branch\nerror: last line stripped\n"

    with (
        patch("git.Repo.clone_from", side_effect=error),
        patch("os.makedirs"),
        patch("gitbatch.cli.copy.simple_copy_tree"),
    ):
        gitbatch_instance._repos_clone([repo])


def test_repos_clone_file_exists_error(tmp_path: Path, gitbatch_instance: GitBatch) -> None:
    """Test that FileExistsError is handled correctly."""
    gitbatch_instance.config["ignore_existing"] = True

    repo = {
        "url": "https://github.com/example/repo.git",
        "branch": "main",
        "path": None,
        "name": "repo",
        "rel_dest": "./dest",
        "dest": str(tmp_path / "dest"),
    }

    with (
        patch("git.Repo.clone_from"),
        patch("os.makedirs", side_effect=FileExistsError),
        patch.object(gitbatch_instance.logger, "warning") as mock_warning,
    ):
        gitbatch_instance._repos_clone([repo])
        mock_warning.assert_called()


def test_repos_clone_with_path(tmp_path: Path, gitbatch_instance: GitBatch) -> None:
    """Test cloning with a specific subpath."""
    repo = {
        "url": "https://github.com/example/repo.git",
        "branch": "main",
        "path": Path("subdir"),
        "name": "repo",
        "rel_dest": "./dest",
        "dest": str(tmp_path / "dest"),
    }

    with (
        patch("git.Repo.clone_from"),
        patch("os.makedirs"),
        patch("os.path.isdir", return_value=True),
        patch("gitbatch.cli.copy.simple_copy_tree") as mock_copy,
    ):
        gitbatch_instance._repos_clone([repo])
        mock_copy.assert_called_once()


def test_repos_clone_path_not_found(tmp_path: Path, gitbatch_instance: GitBatch) -> None:
    """Test that missing subpath raises an error."""
    repo = {
        "url": "https://github.com/example/repo.git",
        "branch": "main",
        "path": Path("nonexistent"),
        "name": "repo",
        "rel_dest": "./dest",
        "dest": str(tmp_path / "dest"),
    }

    with (
        patch("git.Repo.clone_from"),
        patch("os.makedirs"),
        patch("os.path.isdir", return_value=False),
        pytest.raises(SystemExit),
    ):
        gitbatch_instance._repos_clone([repo])


def test_file_exist_handler(gitbatch_instance: GitBatch) -> None:
    """Test that file existence is handled correctly."""
    # Test with ignore_existing=True
    gitbatch_instance.config["ignore_existing"] = True
    with patch.object(gitbatch_instance.logger, "warning") as mock_warning:
        gitbatch_instance._file_exist_handler()
        mock_warning.assert_called_once_with("Error: directory already exists")

    # Test with ignore_existing=False
    gitbatch_instance.config["ignore_existing"] = False
    with patch.object(gitbatch_instance.log, "sysexit") as mock_log:
        gitbatch_instance._file_exist_handler()
        mock_log.assert_called_once()


def test_run(gitbatch_instance: GitBatch) -> None:
    """Test that run method executes correctly."""
    with patch("os.path.isfile") as mock_isfile:
        mock_isfile.return_value = True

        with (
            patch.object(GitBatch, "_repos_from_file") as mock_repos_from_file,
            patch.object(GitBatch, "_repos_clone") as mock_repos_clone,
        ):
            mock_repos_from_file.return_value = []
            gitbatch_instance.run()

            mock_isfile.assert_called_once()
            mock_repos_from_file.assert_called_once()
            mock_repos_clone.assert_called_once()

        # Test with non-existent file
        mock_isfile.reset_mock()
        mock_isfile.return_value = False

        with patch.object(gitbatch_instance.log, "sysexit") as mock_log:
            gitbatch_instance.run()
            mock_log.assert_called_once()
