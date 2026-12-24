import os
import subprocess
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("git_status", "tags", "curl_status", "http_status", "expected", "message"),
    [
        (0, "", 0, "404", 0, "Ready to release"),
        (1, "", 0, "404", 2, "could not check tags"),
        (0, "existing tag", 0, "404", 2, "already exists on origin"),
        (0, "", 1, "000", 2, "could not check PyPI"),
        (0, "", 0, "500", 2, "PyPI returned HTTP 500"),
        (0, "", 0, "200", 2, "already on PyPI"),
    ],
)
def test_release_check_handles_remote_results(
    tmp_path: Path,
    git_status: int,
    tags: str,
    curl_status: int,
    http_status: str,
    expected: int,
    message: str,
) -> None:
    git = tmp_path / "git"
    git.write_text(
        """#!/bin/sh
case "$1 $2" in
  'branch --show-current') echo main ;;
  'status --porcelain'|'fetch --quiet') ;;
  'rev-parse -q') exit 1 ;;
  'rev-parse HEAD'|'rev-parse origin/main') echo same ;;
  'ls-remote --tags') printf '%s' "$TEST_TAGS"; exit "$TEST_GIT_STATUS" ;;
  *) exit 1 ;;
esac
"""
    )
    git.chmod(0o755)
    curl = tmp_path / "curl"
    curl.write_text('#!/bin/sh\nprintf "%s" "$TEST_HTTP_STATUS"\nexit "$TEST_CURL_STATUS"\n')
    curl.chmod(0o755)
    env = os.environ | {
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        "UV_PUBLISH_TOKEN": "test-token",
        "TEST_GIT_STATUS": str(git_status),
        "TEST_TAGS": tags,
        "TEST_CURL_STATUS": str(curl_status),
        "TEST_HTTP_STATUS": http_status,
    }

    result = subprocess.run(
        ["make", "--no-print-directory", "release-check"],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode == expected
    assert message in result.stdout + result.stderr
