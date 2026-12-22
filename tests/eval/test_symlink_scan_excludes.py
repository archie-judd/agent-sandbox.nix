import json
from typing import Literal

import pytest

from harness.nix_eval import nix_eval


def test_empty_by_default() -> None:
    result = nix_eval()
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["symlink_scan_excludes"] == []


@pytest.mark.parametrize("platform", ["linux", "darwin"])
@pytest.mark.parametrize(
    "excludes",
    [
        [],
        ["node_modules"],
        ["node_modules", "vendor"],
        ["/tmp/reference/vendor"],
        ["$HOME/vendor", "${HOME}/vendor", "~/vendor", "$VENDOR"],
        ["node_modules", "$HOME/reference/vendor"],
        ["rwDirs", "roDirs"],
    ],
)
def test_accepted(platform: Literal["linux", "darwin"], excludes: list[str]) -> None:
    result = nix_eval(platform=platform, symlink_scan_excludes=excludes)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["symlink_scan_excludes"] == excludes


def test_duplicates_are_removed() -> None:
    result = nix_eval(symlink_scan_excludes=["vendor", "vendor"])
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["symlink_scan_excludes"] == ["vendor"]


@pytest.mark.parametrize("excludes", [None, True, "vendor", {"vendor": True}])
def test_non_list_is_rejected(excludes: object) -> None:
    result = nix_eval(symlink_scan_excludes=excludes)
    assert result.returncode != 0
    assert "symlinkScanExcludes must be a list" in result.stderr


@pytest.mark.parametrize(
    "entry",
    [
        "",
        ".",
        "..",
        "relative/vendor",
        "./vendor",
        "../vendor",
        "vendor/",
        "*",
        "**/vendor",
        "/tmp/*/vendor",
        "$HOME/projects/*/vendor",
        "vendor?",
        "vendor[0]",
        None,
        True,
        42,
        {},
        [],
    ],
)
def test_invalid_entry_is_rejected(entry: object) -> None:
    result = nix_eval(symlink_scan_excludes=[entry])
    assert result.returncode != 0
    assert "symlinkScanExcludes entries must be directory names or absolute paths" in result.stderr
