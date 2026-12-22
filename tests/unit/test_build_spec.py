import json
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

import pytest

from harness.builders import make_spec_darwin, make_spec_linux
from launcher.lib.build_spec import load_build_spec


@pytest.mark.parametrize("platform", ["linux", "darwin"])
@pytest.mark.parametrize("excludes", [(), ("node_modules", "$HOME/reference/vendor")])
def test_symlink_scan_excludes_load_unexpanded(
    tmp_path: Path, platform: str, excludes: tuple[str, ...]
) -> None:
    spec = (
        make_spec_linux(symlink_scan_excludes=excludes)
        if platform == "linux"
        else make_spec_darwin(symlink_scan_excludes=excludes)
    )
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(asdict(spec), default=str))

    with patch("launcher.lib.build_spec.sys.platform", platform):
        loaded = load_build_spec(spec_path)

    assert loaded.symlink_scan_excludes == excludes
    assert loaded == spec
