import os
from dataclasses import replace
from pathlib import Path
from typing import Literal

import pytest
from harness.builders import (
    make_host_darwin,
    make_host_linux,
    make_session,
    make_session_darwin,
    make_spec_darwin,
    make_spec_linux,
)

from launcher.lib.host_state import (
    DeclaredDir,
    DeclaredFile,
    MaskedPath,
    _common_host_state,
)
from launcher.lib.launch_config.darwin.compute import (
    compute_launch_config as compute_darwin,
)
from launcher.lib.launch_config.linux.compute import (
    compute_launch_config as compute_linux,
)
from launcher.lib.launch_config.shared import get_wrapper_config_warnings

HOME = Path("/home/someone")
WORKSPACE = HOME / "project"


def _declared_file(
    path: Path,
    mode: Literal["rw", "ro"],
    hops: tuple[Path, ...] = (),
) -> DeclaredFile:
    return DeclaredFile(
        unexpanded_path=str(path),
        expanded_path=path,
        mode=mode,
        exists=True,
        parent_symlinks=(),
        hops=hops,
        unfollowed_symlink=None,
    )


def _declared_dir(path: Path, mode: Literal["rw", "ro"]) -> DeclaredDir:
    return DeclaredDir(
        unexpanded_path=str(path),
        expanded_path=path,
        mode=mode,
        exists=True,
        parent_symlinks=(),
        hops=(),
        unfollowed_symlink=None,
        inner_symlinks=(),
    )


def _mask(
    path: Path,
    kind: Literal["dir", "file"],
    *,
    hops: tuple[Path, ...] = (),
    exists: bool = True,
) -> MaskedPath:
    return MaskedPath(
        unexpanded_path=str(path),
        expanded_path=path,
        kind=kind,
        exists=exists,
        is_dir=kind == "dir" and exists and not hops,
        hops=hops,
        unfollowed_symlink=None,
        is_tracked=False,
    )


def _warning_for(names: tuple[str, ...]) -> str:
    if len(names) == 1:
        listed = names[0]
        verb = "is"
        pronoun = "it"
    elif len(names) == 2:
        listed = f"{names[0]} and {names[1]}"
        verb = "are"
        pronoun = "them"
    else:
        listed = f"{', '.join(names[:-1])} and {names[-1]}"
        verb = "are"
        pronoun = "them"
    return (
        f"[WARN][agent-sandbox.nix] {listed} {verb} writable inside the sandbox. "
        f"Add {pronoun} to roFiles to prevent the agent editing {pronoun}."
    )


@pytest.mark.parametrize(
    "name", ["flake.nix", "flake.lock", "shell.nix", "default.nix"]
)
def test_each_present_config_file_warns_when_writable(name: str) -> None:
    path = WORKSPACE / name
    host = make_host_linux(wrapper_config_files=(path,))

    assert get_wrapper_config_warnings(host) == [_warning_for((name,))]


def test_no_warning_when_the_config_file_is_absent() -> None:
    host = make_host_linux()

    assert get_wrapper_config_warnings(host) == []


def test_multiple_writable_files_produce_one_warning() -> None:
    files = (WORKSPACE / "flake.nix", WORKSPACE / "flake.lock", WORKSPACE / "shell.nix")
    host = make_host_linux(wrapper_config_files=files)

    assert get_wrapper_config_warnings(host) == [
        _warning_for(("flake.nix", "flake.lock", "shell.nix"))
    ]


def test_a_ro_file_protects_the_config_file() -> None:
    path = WORKSPACE / "flake.nix"
    host = make_host_linux(
        declared=(_declared_file(path, "ro"),),
        wrapper_config_files=(path,),
    )

    assert get_wrapper_config_warnings(host) == []


def test_a_masked_file_protects_the_config_file() -> None:
    path = WORKSPACE / "flake.nix"
    host = make_host_linux(
        masked=(_mask(path, "file"),),
        wrapper_config_files=(path,),
    )

    assert get_wrapper_config_warnings(host) == []


def test_a_ro_dir_protects_the_config_file() -> None:
    path = WORKSPACE / "flake.nix"
    host = make_host_linux(
        declared=(_declared_dir(WORKSPACE, "ro"),),
        wrapper_config_files=(path,),
    )

    assert get_wrapper_config_warnings(host) == []


def test_a_masked_dir_protects_the_config_file() -> None:
    path = WORKSPACE / "flake.nix"
    host = make_host_linux(
        masked=(_mask(WORKSPACE, "dir"),),
        wrapper_config_files=(path,),
    )

    assert get_wrapper_config_warnings(host) == []


def test_a_skipped_mask_does_not_protect_the_config_file() -> None:
    path = WORKSPACE / "flake.nix"
    host = make_host_linux(
        masked=(_mask(path, "file", hops=(HOME / "private" / "flake.nix",)),),
        wrapper_config_files=(path,),
    )

    assert get_wrapper_config_warnings(host) == [_warning_for(("flake.nix",))]


def test_a_skipped_ro_file_does_not_protect_the_config_file() -> None:
    path = WORKSPACE / "flake.nix"
    host = make_host_linux(
        declared=(_declared_file(path, "ro", hops=(HOME / "private" / "flake.nix",)),),
        wrapper_config_files=(path,),
    )

    assert get_wrapper_config_warnings(host) == [_warning_for(("flake.nix",))]


def test_a_rw_file_does_not_protect_the_config_file() -> None:
    path = WORKSPACE / "flake.nix"
    host = make_host_linux(
        declared=(_declared_file(path, "rw"),),
        wrapper_config_files=(path,),
    )

    assert get_wrapper_config_warnings(host) == [_warning_for(("flake.nix",))]


def test_the_host_state_records_only_existing_config_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    home = Path(os.path.realpath(tmp_path))
    workspace = home / "project"
    workspace.mkdir()
    for name in ("flake.nix", "flake.lock", "default.nix"):
        (workspace / name).write_text("")
    (workspace / "shell.nix").mkdir()
    monkeypatch.setenv("HOME", str(home))
    closure = home / "closure"
    closure.write_text("")
    spec = replace(
        make_spec_linux(),
        workspace_dir=str(workspace),
        closure_paths_file=closure,
    )

    state = _common_host_state(spec)

    assert state["wrapper_config_files"] == (
        workspace / "flake.nix",
        workspace / "flake.lock",
        workspace / "default.nix",
    )


def test_the_host_state_records_config_files_that_are_symlinks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    home = Path(os.path.realpath(tmp_path))
    workspace = home / "project"
    workspace.mkdir()
    (workspace / "flake.nix").write_text("")
    (home / "shell.nix").write_text("")
    (workspace / "shell.nix").symlink_to(home / "shell.nix")
    monkeypatch.setenv("HOME", str(home))
    closure = home / "closure"
    closure.write_text("")
    spec = replace(
        make_spec_linux(),
        workspace_dir=str(workspace),
        closure_paths_file=closure,
    )

    state = _common_host_state(spec)

    assert state["wrapper_config_files"] == (
        workspace / "flake.nix",
        workspace / "shell.nix",
    )
    assert state["wrapper_config_symlinks"] == (workspace / "shell.nix",)


def test_a_symlinked_config_file_warns_even_when_masked() -> None:
    path = WORKSPACE / "shell.nix"
    host = make_host_linux(
        wrapper_config_files=(path,),
        wrapper_config_symlinks=(path,),
        masked=(_mask(path, "file", hops=(HOME / "shell.nix",)),),
    )

    assert get_wrapper_config_warnings(host) == [
        (
            "[WARN][agent-sandbox.nix] shell.nix is a symlink, which masking "
            "cannot protect. The agent can replace it. Make it a regular file "
            "to prevent this."
        )
    ]


def test_symlinked_and_regular_config_files_warn_separately() -> None:
    files = (WORKSPACE / "flake.lock", WORKSPACE / "shell.nix", WORKSPACE / "flake.nix")
    host = make_host_linux(
        wrapper_config_files=files,
        wrapper_config_symlinks=files[1:],
    )

    assert get_wrapper_config_warnings(host) == [
        _warning_for(("flake.lock",)),
        (
            "[WARN][agent-sandbox.nix] shell.nix and flake.nix are symlinks, "
            "which masking cannot protect. The agent can replace them. Make "
            "them regular files to prevent this."
        ),
    ]


def test_linux_launch_config_includes_the_warning() -> None:
    path = WORKSPACE / "flake.nix"
    host = make_host_linux(wrapper_config_files=(path,))

    config = compute_linux(make_spec_linux(), host, make_session())

    assert _warning_for(("flake.nix",)) in config.warnings


def test_darwin_launch_config_includes_the_warning() -> None:
    path = WORKSPACE / "flake.nix"
    host = make_host_darwin(wrapper_config_files=(path,))

    config = compute_darwin(make_spec_darwin(), host, make_session_darwin())

    assert _warning_for(("flake.nix",)) in config.warnings
