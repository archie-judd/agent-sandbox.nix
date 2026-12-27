import os
import shutil
import subprocess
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
from launcher.lib.git_state import GitState
from launcher.lib.host_state import (
    WORKSPACE_INNER_SYMLINK_DEPTH,
    HostStateLinux,
    MaskedPath,
    _common_host_state,
    _get_declared_paths,
    _get_inner_symlinks,
    _find_glob_candidates,
    _get_masked_paths,
    _parse_mask_rules,
    get_unexposed_masks,
    match_paths_for_glob_patterns,
)
from launcher.lib.launch_checks import get_launch_refusals
from launcher.lib.launch_config.darwin import seatbelt
from launcher.lib.launch_config.darwin.compute import (
    compute_launch_config as compute_darwin,
)
from launcher.lib.launch_config.linux.binds import get_declared_binds, get_mask_binds
from launcher.lib.launch_config.linux.compute import (
    compute_launch_config as compute_linux,
)
from launcher.lib.launch_config.shared import get_tracked_mask_warnings

HOME = Path("/home/someone")
WORKSPACE = HOME / "project"
EMPTY_FILE = "/nix/store/empty"
STORE_FILE = Path(os.path.realpath(os.__file__))


def _mask(
    path: Path,
    kind: Literal["dir", "file"] = "file",
    *,
    exists: bool = True,
    is_dir: bool | None = None,
    hops: tuple[Path, ...] = (),
    unfollowed_symlink: str | None = None,
    is_tracked: bool = False,
) -> MaskedPath:
    return MaskedPath(
        unexpanded_path=str(path),
        expanded_path=path,
        kind=kind,
        exists=exists,
        is_dir=(kind == "dir" and exists and not hops) if is_dir is None else is_dir,
        hops=hops,
        unfollowed_symlink=unfollowed_symlink,
        is_tracked=is_tracked,
    )


def _git(common_dir: Path = WORKSPACE / ".git") -> GitState:
    return GitState(
        common_dir=common_dir,
        repo_root=common_dir.parent,
        work_tree_root=common_dir.parent,
        protected_dirs=(),
        protected_files={},
        readonly_dirs=(),
    )


def _refusals(*masked: MaskedPath, git: GitState | None = None) -> tuple[str, ...]:
    host = make_host_darwin(masked=masked, git=git)
    return get_launch_refusals(make_spec_darwin(), host)


def test_a_masked_file_in_the_workspace_launches() -> None:
    assert _refusals(_mask(WORKSPACE / ".env")) == ()


def test_a_masked_dir_in_the_workspace_launches() -> None:
    assert _refusals(_mask(WORKSPACE / "secrets", "dir")) == ()


def test_a_relative_mask_is_refused() -> None:
    assert _refusals(_mask(Path(".env"))) == (
        ".env: declared as maskedFile but is not an absolute path; write it out "
        "in full or use $HOME",
    )


def test_a_mask_outside_every_exposed_path_launches() -> None:
    assert _refusals(_mask(HOME / ".ssh", "dir")) == ()


def test_a_mask_outside_every_exposed_path_is_unexposed() -> None:
    inside = _mask(WORKSPACE / ".env")
    outside = _mask(HOME / ".ssh", "dir")
    host = make_host_darwin(masked=(inside, outside))

    assert get_unexposed_masks(host) == [outside]


def test_a_masked_dir_containing_the_workspace_is_refused() -> None:
    assert _refusals(_mask(HOME, "dir")) == (
        f"{HOME}: declared as maskedDir but it contains {WORKSPACE}, which the "
        "sandbox binds separately. Overlapping masks are not supported",
    )


def test_a_mask_inside_the_git_directory_is_refused() -> None:
    assert _refusals(_mask(WORKSPACE / ".git" / "objects", "dir"), git=_git()) == (
        f"{WORKSPACE / '.git' / 'objects'}: declared as maskedDir but it is inside "
        f"the git directory {WORKSPACE / '.git'}, which cannot be masked",
    )


def test_a_masked_dir_containing_the_git_directory_is_refused() -> None:
    git = _git(WORKSPACE / "sub" / ".git")

    refusals = _refusals(_mask(WORKSPACE / "sub", "dir"), git=git)

    assert refusals == (
        f"{WORKSPACE / 'sub'}: declared as maskedDir but it contains "
        f"{WORKSPACE / 'sub' / '.git'}, which the sandbox binds separately. "
        "Overlapping masks are not supported",
    )


def test_a_masked_dir_containing_a_declared_path_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    home = Path(os.path.realpath(tmp_path))
    monkeypatch.setenv("HOME", str(home))
    (home / "state" / "inner").mkdir(parents=True)
    declared = tuple(_get_declared_paths(["$HOME/state/inner"], "rw", "dir", ()))
    declared += tuple(_get_declared_paths(["$HOME/state"], "rw", "dir", ()))
    host = make_host_darwin(
        workspace_dir=home / "project",
        real_home=home,
        declared=declared,
        masked=(_mask(home / "state", "dir"),),
    )

    refusals = get_launch_refusals(make_spec_darwin(), host)

    assert (
        f"{home / 'state'}: declared as maskedDir but it contains "
        f"{home / 'state' / 'inner'}, which the sandbox binds separately. "
        "Overlapping masks are not supported"
    ) in refusals


def test_a_masked_symlink_to_an_exposed_path_is_refused() -> None:
    link = _mask(WORKSPACE / ".env", hops=(WORKSPACE / "config" / ".env",))

    assert _refusals(link) == (
        f"{WORKSPACE / '.env'}: declared as maskedFile but it is a symlink to "
        f"{WORKSPACE / 'config' / '.env'}, which the sandbox still exposes, so "
        "masking the link would not hide it",
    )


def test_a_masked_symlink_out_of_the_sandbox_launches() -> None:
    link = _mask(WORKSPACE / ".env", hops=(HOME / "private" / ".env",))

    assert _refusals(link) == ()


def test_a_mask_with_an_unfollowed_symlink_is_refused() -> None:
    mask = _mask(
        WORKSPACE / "loop" / ".env",
        unfollowed_symlink="it is reached through a symlink loop",
    )

    assert _refusals(mask) == (
        f"{WORKSPACE / 'loop' / '.env'}: declared as maskedFile but it is reached "
        "through a symlink loop",
    )


def test_a_directory_in_masked_files_is_refused() -> None:
    assert _refusals(_mask(WORKSPACE / "secrets", is_dir=True)) == (
        f"{WORKSPACE / 'secrets'}: declared as maskedFile but it is a directory; "
        "declare it in maskedDirs",
    )


def test_a_file_in_masked_dirs_is_refused() -> None:
    assert _refusals(_mask(WORKSPACE / ".env", "dir", is_dir=False)) == (
        f"{WORKSPACE / '.env'}: declared as maskedDir but it is not a directory; "
        "declare it in maskedFiles",
    )


def test_get_masked_paths_expands_and_resolves(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    home = Path(os.path.realpath(tmp_path))
    monkeypatch.setenv("HOME", str(home))
    (home / "real").mkdir()
    (home / "real" / ".env").touch()
    (home / "linked").symlink_to(home / "real")
    (home / "real" / "dangling").symlink_to(home / "nowhere")

    masked = _get_masked_paths(
        ["$HOME/linked/.env", "~/real/dangling", "$HOME/real/missing"],
        "file",
        Path("/nonexistent/git"),
    )

    assert [m.expanded_path for m in masked] == [
        home / "real" / ".env",
        home / "real" / "dangling",
        home / "real" / "missing",
    ]
    assert [m.exists for m in masked] == [True, True, False]
    assert [m.hops for m in masked] == [(), (home / "nowhere",), ()]
    assert [m.is_dir for m in masked] == [False, False, False]
    assert [m.unfollowed_symlink for m in masked] == [None, None, None]


def test_get_masked_paths_records_the_host_type(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    home = Path(os.path.realpath(tmp_path))
    monkeypatch.setenv("HOME", str(home))
    (home / "dir").mkdir()
    (home / "file").touch()

    masked = _get_masked_paths(["$HOME/dir", "$HOME/file"], "dir", Path("/nonexistent/git"))

    assert [m.is_dir for m in masked] == [True, False]


def test_get_masked_paths_records_an_unfollowed_symlink(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    home = Path(os.path.realpath(tmp_path))
    monkeypatch.setenv("HOME", str(home))
    (home / "loop").symlink_to(home / "loop")

    [mask] = _get_masked_paths(["$HOME/loop/.env"], "file", Path("/nonexistent/git"))

    assert mask.unfollowed_symlink is not None
    assert mask.expanded_path == home / "loop" / ".env"


def _match_globs(
    roots: list[Path],
    masked: list[str],
    kind: Literal["dir", "file"],
    matched_rules: set[int] | None = None,
) -> list[Path]:
    rules = _parse_mask_rules(masked)
    candidates = _find_glob_candidates(roots, rules)
    return list(match_paths_for_glob_patterns(candidates, rules, kind, matched_rules))


def test_glob_masks_files_and_applies_exclusions_in_order(tmp_path: Path) -> None:
    root = Path(os.path.realpath(tmp_path))
    for name in (".env", ".env.local", ".env.example"):
        (root / name).touch()
    (root / ".env.d").mkdir()
    rules = [str(root / ".env*"), f"!{root / '.env.example'}"]
    matched_rules: set[int] = set()

    assert _match_globs(
        [root], rules, "file", matched_rules
    ) == [root / ".env", root / ".env.local"]
    assert matched_rules == {0, 1}


def test_glob_masks_directories_and_ignores_files(tmp_path: Path) -> None:
    root = Path(os.path.realpath(tmp_path))
    (root / "secrets").mkdir()
    (root / "secrets" / "key").touch()
    (root / "visible").touch()

    assert _match_globs([root], [str(root / "*")], "dir") == [
        root / "secrets"
    ]


def test_a_later_inclusion_reincludes_an_excluded_path(tmp_path: Path) -> None:
    root = Path(os.path.realpath(tmp_path))
    (root / ".env").touch()
    (root / ".env.example").touch()
    rules = [
        str(root / ".env*"),
        f"!{root / '.env.example'}",
        str(root / ".env.example"),
    ]

    assert _match_globs([root], rules, "file") == [
        root / ".env",
        root / ".env.example",
    ]


def test_a_single_star_does_not_cross_a_directory_boundary(
    tmp_path: Path,
) -> None:
    root = Path(os.path.realpath(tmp_path))
    (root / "nested").mkdir()
    (root / ".env").touch()
    (root / "nested" / ".env").touch()

    assert _match_globs(
        [root], [str(root / ".env*")], "file"
    ) == [root / ".env"]


def test_a_double_star_matches_zero_or_more_directories(tmp_path: Path) -> None:
    root = Path(os.path.realpath(tmp_path))
    (root / "a" / "b").mkdir(parents=True)
    (root / ".envrc").touch()
    (root / "a" / ".envrc").touch()
    (root / "a" / "b" / ".envrc").touch()

    assert _match_globs(
        [root], [str(root / "**" / ".envrc")], "file"
    ) == [root / ".envrc", root / "a" / ".envrc", root / "a" / "b" / ".envrc"]


def test_recursive_matching_does_not_follow_directory_symlinks(
    tmp_path: Path,
) -> None:
    root = Path(os.path.realpath(tmp_path)) / "root"
    outside = Path(os.path.realpath(tmp_path)) / "outside"
    root.mkdir()
    outside.mkdir()
    (outside / ".envrc").touch()
    (root / "link").symlink_to(outside, target_is_directory=True)

    assert _match_globs(
        [root], [str(root / "**" / ".envrc")], "file"
    ) == []


def test_a_glob_matches_a_symlink_by_the_type_it_points_to(tmp_path: Path) -> None:
    root = Path(os.path.realpath(tmp_path))
    (root / "shared").mkdir()
    (root / "shared" / "envrc").touch()
    (root / ".env.d").symlink_to(root / "shared", target_is_directory=True)
    (root / ".envrc").symlink_to(root / "shared" / "envrc")

    assert _match_globs([root], [str(root / ".env*")], "file") == [root / ".envrc"]
    assert _match_globs([root], [str(root / ".env*")], "dir") == [root / ".env.d"]

@pytest.mark.parametrize("rule", [".env*", "!.env", "!$HOME/../x/.env"])
def test_relative_globs_and_exclusions_are_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, rule: str
) -> None:
    root = Path(os.path.realpath(tmp_path))
    monkeypatch.setenv("PWD", str(root))
    monkeypatch.setenv("HOME", "relative")

    with pytest.raises(SystemExit):
        _match_globs([root], [rule], "file")


def test_an_exclusion_removes_a_literal_inclusion_through_a_symlink(
    tmp_path: Path,
) -> None:
    root = Path(os.path.realpath(tmp_path))
    (root / "real").mkdir()
    (root / "real" / ".env").touch()
    (root / "link").symlink_to(root / "real", target_is_directory=True)
    rules = [str(root / "link" / ".env"), f"!{root / 'real' / '.env'}"]

    assert _match_globs([root], rules, "file") == []


def test_escaped_metacharacters_are_literal(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = Path(os.path.realpath(tmp_path))
    (root / "*").touch()
    (root / "!important").touch()
    monkeypatch.setenv("PWD", str(root))

    assert set(
        _match_globs(
            [root], [str(root / r"\*"), str(root / r"\!important")], "file"
        )
    ) == {root / "*", root / "!important"}


def test_environment_values_do_not_become_glob_syntax(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = Path(os.path.realpath(tmp_path))
    (root / "*").touch()
    monkeypatch.setenv("MASK_ROOT", str(root))
    monkeypatch.setenv("MASK_NAME", "*")

    assert _match_globs(
        [root], ["$MASK_ROOT/$MASK_NAME"], "file"
    ) == [root / "*"]


@pytest.mark.parametrize("suffix", ["?", "[", "\\"])
def test_invalid_glob_syntax_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, suffix: str
) -> None:
    root = Path(os.path.realpath(tmp_path))
    monkeypatch.setenv("PWD", str(root))

    with pytest.raises(SystemExit):
        _match_globs([root], [f"$PWD/.env{suffix}"], "file")


def test_an_unmatched_glob_warns_once_across_roots(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = Path(os.path.realpath(tmp_path))
    first = root / "first"
    second = root / "second"
    first.mkdir()
    second.mkdir()

    assert _get_masked_paths(
        [str(root / "*" / ".env*")],
        "file",
        Path("/nonexistent/git"),
        _find_glob_candidates([first, second], _parse_mask_rules([str(root / "*" / ".env*")])),
    ) == []
    assert capsys.readouterr().err.count("no paths matched") == 1


def test_a_wrong_type_glob_match_is_ignored_without_a_warning(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = Path(os.path.realpath(tmp_path))
    (root / ".env.d").mkdir()

    assert _get_masked_paths(
        [str(root / ".env*")],
        "file",
        Path("/nonexistent/git"),
        _find_glob_candidates([root], _parse_mask_rules([str(root / ".env*")])),
    ) == []
    assert capsys.readouterr().err == ""


def test_globs_are_discovered_in_every_declared_root(
    tmp_path: Path,
) -> None:
    root = Path(os.path.realpath(tmp_path))
    first = root / "first"
    second = root / "second"
    first.mkdir()
    second.mkdir()
    (first / ".env").touch()
    (second / ".env").touch()

    masked = _get_masked_paths(
        [str(root / "*" / ".env")],
        "file",
        Path("/nonexistent/git"),
        _find_glob_candidates([first, second], _parse_mask_rules([str(root / "*" / ".env")])),
    )

    assert {mask.expanded_path for mask in masked} == {
        first / ".env",
        second / ".env",
    }


def test_glob_discovery_uses_declared_roots_in_host_state(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = Path(os.path.realpath(tmp_path))
    home = root / "home"
    workspace = home / "workspace"
    exposed = home / "exposed"
    workspace.mkdir(parents=True)
    exposed.mkdir()
    (exposed / ".env").touch()
    (exposed / ".env.example").touch()
    closure = root / "closure"
    closure.write_text("")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PWD", str(workspace))
    spec = replace(
        make_spec_linux(),
        workspace_dir=str(workspace),
        ro_dirs=(str(exposed),),
        masked_files=(
            str(exposed / ".env*"),
            f"!{exposed / '.env.example'}",
        ),
        closure_paths_file=closure,
    )

    state = _common_host_state(spec)

    assert [mask.expanded_path for mask in state["masked"]] == [exposed / ".env"]
    assert [mask.unexpanded_path for mask in state["masked"]] == [
        str(exposed / ".env*")
    ]


def test_masks_nested_in_a_masked_directory_are_dropped(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = Path(os.path.realpath(tmp_path))
    home = root / "home"
    workspace = home / "workspace"
    (workspace / "a" / "secrets" / "b" / "secrets").mkdir(parents=True)
    (workspace / "a" / "secrets" / "key").touch()
    closure = root / "closure"
    closure.write_text("")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PWD", str(workspace))
    spec = replace(
        make_spec_linux(),
        workspace_dir=str(workspace),
        masked_dirs=(str(workspace / "**" / "secrets"),),
        masked_files=(str(workspace / "a" / "secrets" / "key"),),
        closure_paths_file=closure,
    )

    state = _common_host_state(spec)

    assert [mask.expanded_path for mask in state["masked"]] == [
        workspace / "a" / "secrets"
    ]


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_glob_matches_inside_the_git_directory_are_skipped(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    git = Path(shutil.which("git") or "git")
    root = Path(os.path.realpath(tmp_path))
    home = root / "home"
    workspace = home / "workspace"
    workspace.mkdir(parents=True)
    subprocess.run([str(git), "init", "-q", str(workspace)], check=True)
    (workspace / ".git" / "logs").mkdir(exist_ok=True)
    (workspace / "app" / "logs").mkdir(parents=True)
    closure = root / "closure"
    closure.write_text("")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PWD", str(workspace))
    base = make_spec_linux()
    spec = replace(
        base,
        workspace_dir=str(workspace),
        masked_dirs=(str(workspace / "**" / "logs"),),
        closure_paths_file=closure,
        dependencies=replace(base.dependencies, git=git),
    )

    state = _common_host_state(spec)

    assert [mask.expanded_path for mask in state["masked"]] == [
        workspace / "app" / "logs"
    ]


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_get_masked_paths_reports_tracked_files(tmp_path: Path) -> None:
    git = Path(shutil.which("git") or "git")
    repo = Path(os.path.realpath(tmp_path))
    subprocess.run([str(git), "init", "-q", str(repo)], check=True)
    (repo / "tracked").write_text("x")
    (repo / "ignored").write_text("x")
    (repo / "dir").mkdir()
    (repo / "dir" / "tracked").write_text("x")
    subprocess.run([str(git), "-C", str(repo), "add", "tracked", "dir"], check=True)

    files = _get_masked_paths([str(repo / "tracked"), str(repo / "ignored")], "file", git)
    dirs = _get_masked_paths([str(repo / "dir")], "dir", git)

    assert [m.is_tracked for m in files] == [True, False]
    assert [m.is_tracked for m in dirs] == [True]


def test_mask_binds_cover_dirs_and_files() -> None:
    host = make_host_linux(
        masked=(_mask(WORKSPACE / "secrets", "dir"), _mask(WORKSPACE / ".env"))
    )

    assert get_mask_binds(make_spec_linux(), host) == [
        "--tmpfs",
        str(WORKSPACE / "secrets"),
        "--remount-ro",
        str(WORKSPACE / "secrets"),
        "--ro-bind",
        EMPTY_FILE,
        str(WORKSPACE / ".env"),
    ]


def test_missing_and_symlinked_masks_get_no_bind() -> None:
    host = make_host_linux(
        masked=(
            _mask(WORKSPACE / ".env", exists=False),
            _mask(WORKSPACE / ".envrc", hops=(HOME / "private",)),
        )
    )

    assert get_mask_binds(make_spec_linux(), host) == []


def test_mask_binds_follow_the_workspace_and_declared_binds() -> None:
    host = make_host_linux(masked=(_mask(WORKSPACE / ".env"),))

    args = list(compute_linux(make_spec_linux(), host, make_session()).bwrap_args)

    workspace_bind = args.index("--bind", args.index(str(WORKSPACE)) - 1)
    mask_bind = args.index(str(WORKSPACE / ".env"))
    assert workspace_bind < mask_bind
    assert args[mask_bind - 2 : mask_bind + 1] == [
        "--ro-bind",
        EMPTY_FILE,
        str(WORKSPACE / ".env"),
    ]


TRACKED_WARNING = (
    f"[WARN][agent-sandbox.nix] {WORKSPACE / '.env'} is masked but tracked by git, "
    "so its contents stay readable through git history."
)


def test_a_tracked_mask_warns_on_linux() -> None:
    host = make_host_linux(masked=(_mask(WORKSPACE / ".env", is_tracked=True),))

    config = compute_linux(make_spec_linux(), host, make_session())

    assert TRACKED_WARNING in config.warnings


def test_a_tracked_mask_warns_on_darwin() -> None:
    host = make_host_darwin(masked=(_mask(WORKSPACE / ".env", is_tracked=True),))

    config = compute_darwin(make_spec_darwin(), host, make_session_darwin())

    assert TRACKED_WARNING in config.warnings


def _glob_tracked_host(names: tuple[str, ...]) -> HostStateLinux:
    return make_host_linux(
        masked=tuple(
            replace(
                _mask(WORKSPACE / name, is_tracked=True),
                unexpanded_path="$PWD/*.nix",
            )
            for name in names
        )
    )


def test_two_tracked_glob_matches_are_named_in_one_warning() -> None:
    host = _glob_tracked_host(("flake.nix", "default.nix"))

    assert get_tracked_mask_warnings(host) == [
        (
            f"[WARN][agent-sandbox.nix] {WORKSPACE / 'default.nix'} and "
            f"{WORKSPACE / 'flake.nix'} are masked but tracked by git, so their "
            'contents stay readable through git history. (declared as '
            '"$PWD/*.nix")'
        )
    ]


@pytest.mark.parametrize(
    ("names", "rest"),
    [
        (("a.nix", "b.nix", "c.nix"), "1 other"),
        (("a.nix", "b.nix", "c.nix", "d.nix"), "2 others"),
    ],
)
def test_more_tracked_glob_matches_are_counted(
    names: tuple[str, ...], rest: str
) -> None:
    host = _glob_tracked_host(names)

    assert get_tracked_mask_warnings(host) == [
        (
            f"[WARN][agent-sandbox.nix] {WORKSPACE / 'a.nix'}, "
            f"{WORKSPACE / 'b.nix'} and {rest} are masked but tracked by git, so "
            "their contents stay readable through git history. (declared as "
            '"$PWD/*.nix"). launch.log lists them all.'
        )
    ]


def test_a_single_tracked_glob_match_names_its_rule() -> None:
    mask = replace(
        _mask(WORKSPACE / ".env", is_tracked=True), unexpanded_path="$PWD/.env*"
    )
    host = make_host_linux(masked=(mask,))

    assert get_tracked_mask_warnings(host) == [
        TRACKED_WARNING + ' (declared as "$PWD/.env*")'
    ]


def test_a_tracked_mask_does_not_warn_when_git_is_masked_on_linux() -> None:
    host = make_host_linux(
        masked=(_mask(WORKSPACE / ".env", is_tracked=True),), git_masked=True
    )

    config = compute_linux(make_spec_linux(), host, make_session())

    assert TRACKED_WARNING not in config.warnings


def test_a_tracked_mask_does_not_warn_when_git_is_masked_on_darwin() -> None:
    host = make_host_darwin(
        masked=(_mask(WORKSPACE / ".env", is_tracked=True),), git_masked=True
    )

    config = compute_darwin(make_spec_darwin(), host, make_session_darwin())

    assert TRACKED_WARNING not in config.warnings


def _host_state_with_masks(
    monkeypatch: pytest.MonkeyPatch,
    root: Path,
    workspace: Path,
    *,
    masked_dirs: tuple[str, ...] = (),
    masked_files: tuple[str, ...] = (),
) -> dict[str, object]:
    monkeypatch.setenv("HOME", str(root))
    closure = root / "closure"
    closure.write_text("")
    spec = replace(
        make_spec_linux(),
        workspace_dir=str(workspace),
        masked_dirs=masked_dirs,
        masked_files=masked_files,
        closure_paths_file=closure,
    )
    return dict(_common_host_state(spec))


def test_a_masked_git_dir_turns_git_off(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = Path(os.path.realpath(tmp_path))
    repo = root / "repo"
    (repo / ".git").mkdir(parents=True)

    state = _host_state_with_masks(
        monkeypatch, root, repo, masked_dirs=(str(repo / ".git"),)
    )

    assert state["git"] is None
    assert state["git_masked"] is True
    masked = state["masked"]
    assert isinstance(masked, tuple)
    assert [(mask.expanded_path, mask.kind) for mask in masked] == [
        (repo / ".git", "dir")
    ]


@pytest.mark.parametrize("declared_as", ["dir", "file"])
def test_a_masked_worktree_git_file_is_bound_as_a_file_from_either_list(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, declared_as: str
) -> None:
    root = Path(os.path.realpath(tmp_path))
    worktree = root / "worktree"
    worktree.mkdir()
    (worktree / ".git").write_text("gitdir: /elsewhere/.git/worktrees/x\n")
    entry = (str(worktree / ".git"),)

    state = _host_state_with_masks(
        monkeypatch,
        root,
        worktree,
        masked_dirs=entry if declared_as == "dir" else (),
        masked_files=entry if declared_as == "file" else (),
    )

    assert state["git"] is None
    assert state["git_masked"] is True
    masked = state["masked"]
    assert isinstance(masked, tuple)
    host = make_host_linux(masked=masked, git_masked=True)
    assert get_mask_binds(make_spec_linux(), host) == [
        "--ro-bind",
        EMPTY_FILE,
        str(worktree / ".git"),
    ]


def test_a_git_mask_above_the_workspace_turns_git_off_and_binds_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = Path(os.path.realpath(tmp_path))
    repo = root / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "sub").mkdir()

    state = _host_state_with_masks(
        monkeypatch, root, repo / "sub", masked_dirs=(str(repo / ".git"),)
    )

    assert state["git"] is None
    assert state["git_masked"] is True
    assert state["masked"] == ()


def test_a_mask_on_a_nested_git_dir_leaves_git_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = Path(os.path.realpath(tmp_path))
    repo = root / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "vendor" / ".git").mkdir(parents=True)

    state = _host_state_with_masks(
        monkeypatch, root, repo, masked_dirs=(str(repo / "vendor" / ".git"),)
    )

    assert state["git_masked"] is False


def test_seatbelt_masked_paths() -> None:
    lines = seatbelt.masked_paths(
        [Path("/ws/secrets")], [Path("/ws/a/.env")], [Path("/ws/a")]
    )

    assert lines == [
        "",
        ";; Masked paths — deny every access",
        '(deny file-read* file-write* process-exec (subpath "/ws/secrets"))',
        '(deny network-bind (local unix-socket (subpath "/ws/secrets")))',
        '(deny network-outbound (remote unix-socket (subpath "/ws/secrets")))',
        '(deny file-read* file-write* process-exec (literal "/ws/a/.env"))',
        '(deny network-bind (local unix-socket (path-literal "/ws/a/.env")))',
        '(deny network-outbound (remote unix-socket (path-literal "/ws/a/.env")))',
        ";; ...and their ancestors cannot be renamed out from under them",
        '(deny file-write* (literal "/ws/a"))',
    ]


def test_seatbelt_masked_paths_is_empty_without_masks() -> None:
    assert seatbelt.masked_paths([], [], []) == []


def test_darwin_masks_come_last_with_their_ancestors() -> None:
    nested = WORKSPACE / "a" / "b" / ".env"
    host = make_host_darwin(
        git=_git(),
        masked=(_mask(nested), _mask(WORKSPACE / "gone", exists=False)),
    )

    lines = list(compute_darwin(make_spec_darwin(), host, make_session_darwin()).seatbelt_profile_lines)

    start = lines.index(";; Masked paths — deny every access")
    assert lines[start:] == [
        ";; Masked paths — deny every access",
        f'(deny file-read* file-write* process-exec (literal "{nested}"))',
        f'(deny network-bind (local unix-socket (path-literal "{nested}")))',
        f'(deny network-outbound (remote unix-socket (path-literal "{nested}")))',
        ";; ...and their ancestors cannot be renamed out from under them",
        f'(deny file-write* (literal "{WORKSPACE / "a" / "b"}"))',
        f'(deny file-write* (literal "{WORKSPACE / "a"}"))',
    ]


def test_a_masked_workspace_symlink_gets_no_warning_and_no_bind(tmp_path: Path) -> None:
    root = Path(os.path.realpath(tmp_path))
    workspace = root / "workspace"
    workspace.mkdir()
    (root / "secret").touch()
    (workspace / ".env").symlink_to(root / "secret")
    (workspace / "result").symlink_to(STORE_FILE)
    host = make_host_linux(
        workspace_inner_symlinks=_get_inner_symlinks(
            workspace, (), WORKSPACE_INNER_SYMLINK_DEPTH
        ),
        masked=(
            _mask(workspace / ".env", hops=(root / "secret",)),
            _mask(workspace / "result", hops=(STORE_FILE,)),
        ),
    )

    binds = get_declared_binds(host, [workspace])

    assert binds.warnings == ()
    assert binds.symlink_targets == ()


def test_a_symlink_inside_a_masked_dir_gets_no_warning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    home = Path(os.path.realpath(tmp_path))
    monkeypatch.setenv("HOME", str(home))
    (home / "state").mkdir()
    (home / "secret").touch()
    (home / "state" / "link").symlink_to(home / "secret")
    declared = tuple(_get_declared_paths(["$HOME/state"], "rw", "dir", ()))
    host = make_host_linux(declared=declared, masked=(_mask(home / "state", "dir"),))

    binds = get_declared_binds(host, [home / "state"])

    assert binds.warnings == ()


def test_the_scan_does_not_descend_into_a_masked_dir(tmp_path: Path) -> None:
    workspace = Path(os.path.realpath(tmp_path)) / "workspace"
    (workspace / "hidden" / "deep").mkdir(parents=True)
    (workspace / "hidden" / "deep" / "link").symlink_to(STORE_FILE)
    (workspace / "visible").symlink_to(STORE_FILE)

    found = _get_inner_symlinks(
        workspace, (_mask(workspace / "hidden", "dir"),), None
    )

    assert [inner.physical_path for inner in found] == [workspace / "visible"]


def test_the_scan_does_not_resolve_a_masked_symlink(tmp_path: Path) -> None:
    workspace = Path(os.path.realpath(tmp_path)) / "workspace"
    workspace.mkdir()
    (workspace / "result").symlink_to(STORE_FILE)
    (workspace / "visible").symlink_to(STORE_FILE)

    found = _get_inner_symlinks(
        workspace, (_mask(workspace / "result", hops=(STORE_FILE,)),), None
    )

    assert [inner.physical_path for inner in found] == [workspace / "visible"]
