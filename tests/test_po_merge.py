"""Tests of the git merge driver bin/po-merge: real merges in a throwaway git repository with the driver registered
as bin/setup registers it."""

import subprocess
import sys
from pathlib import Path

import pytest

DRIVER = Path(__file__).resolve().parents[1] / "bin" / "po-merge"

HEADER = """# German translations.
msgid ""
msgstr ""
"POT-Creation-Date: 2026-12-12 12:26+0100\\n"
"Language: de\\n"
"Content-Type: text/plain; charset=utf-8\\n"
"""


def entry(msgid: str, msgstr: str, source: str = "history.txt:1", fuzzy: bool = False) -> str:
    """Return a .po entry as sphinx-intl writes it."""
    flag = "#, fuzzy\n" if fuzzy else ""
    return f'#: {source}\n{flag}msgid "{msgid}"\nmsgstr "{msgstr}"\n'


def po(*entries: str, header: str = HEADER) -> str:
    """Return a .po file with ``header`` and ``entries``."""
    return "\n".join((header, *entries))


def git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run git in ``repo``."""
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)  # noqa: S603, S607 - test's own git


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a git repository whose .po files merge with bin/po-merge."""
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "config", "merge.po.driver", f"{sys.executable} {DRIVER} %O %A %B")
    (tmp_path / ".gitattributes").write_text("*.po merge=po\n")
    return tmp_path


def merge(repo: Path, base: str, ours: str, theirs: str) -> subprocess.CompletedProcess[str]:
    """Commit ``base``, change it to ``theirs`` on a branch and to ``ours`` on main, and merge the branch into main."""
    path = repo / "messages.po"
    path.write_text(base)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    git(repo, "checkout", "-q", "-b", "theirs")
    path.write_text(theirs)
    git(repo, "commit", "-q", "-am", "theirs")
    git(repo, "checkout", "-q", "main")
    path.write_text(ours)
    git(repo, "commit", "-q", "-am", "ours")
    return git(repo, "merge", "--no-edit", "theirs")


def test_keeps_the_entries_both_sides_added_with_their_translations(repo: Path) -> None:
    old = entry("Fixed a bug.", "Einen Fehler behoben.")
    ours_new = entry("Added a sandbox.", "Eine Sandbox hinzugefügt.")
    theirs_new = entry("Removed SOLR_ENABLED.", "SOLR_ENABLED entfernt.")

    result = merge(repo, po(old), po(old, ours_new), po(old, theirs_new))

    assert result.returncode == 0, result.stdout + result.stderr
    # Their entry keeps its place behind the entry it follows on their side.
    assert (repo / "messages.po").read_text() == po(old, theirs_new, ours_new)


def test_takes_a_translation_changed_on_one_side_and_an_entry_added_on_the_other(repo: Path) -> None:
    old = entry("Fixed a bug.", "Fehler behoben.", fuzzy=True)
    fixed = entry("Fixed a bug.", "Einen Fehler behoben.")
    added = entry("Added a sandbox.", "Eine Sandbox hinzugefügt.")

    result = merge(repo, po(old), po(old, added), po(fixed))

    assert result.returncode == 0, result.stdout + result.stderr
    assert (repo / "messages.po").read_text() == po(fixed, added)


def test_drops_an_entry_one_side_removed(repo: Path) -> None:
    kept = entry("Fixed a bug.", "Einen Fehler behoben.")
    old = entry("The sandbox runs on port 8000.", "Die Sandbox läuft auf Port 8000.")
    new = entry("The sandbox runs on port 8042.", "Die Sandbox läuft auf Port 8042.")
    added = entry("Added lfs_seed.", "lfs_seed hinzugefügt.")

    result = merge(repo, po(kept, old), po(kept, new), po(kept, old, added))

    assert result.returncode == 0, result.stdout + result.stderr
    # Their entry followed the removed one, which stood behind ``kept``.
    assert (repo / "messages.po").read_text() == po(kept, added, new)


def test_a_moved_source_reference_alone_is_no_change(repo: Path) -> None:
    old = entry("Fixed a bug.", "Fehler behoben.", source="history.txt:10")
    moved = entry("Fixed a bug.", "Fehler behoben.", source="history.txt:14")
    translated = entry("Fixed a bug.", "Einen Fehler behoben.", source="history.txt:10")

    result = merge(repo, po(old), po(moved), po(translated))

    assert result.returncode == 0, result.stdout + result.stderr
    assert (repo / "messages.po").read_text() == po(translated)


def test_stops_with_conflict_markers_when_both_sides_translated_an_entry_differently(repo: Path) -> None:
    old = entry("Fixed a bug.", "Fehler behoben.", fuzzy=True)
    ours = entry("Fixed a bug.", "Einen Fehler behoben.")
    theirs = entry("Fixed a bug.", "Einen Bug behoben.")

    result = merge(repo, po(old), po(ours), po(theirs))

    assert result.returncode != 0
    assert "CONFLICT" in result.stdout
    text = (repo / "messages.po").read_text()
    assert "<<<<<<<" in text and "Einen Fehler behoben." in text and "Einen Bug behoben." in text


def test_takes_a_header_field_changed_on_one_side_although_both_sides_re_dated_the_header(repo: Path) -> None:
    old = entry("Fixed a bug.", "Einen Fehler behoben.")
    added = entry("Added a sandbox.", "Eine Sandbox hinzugefügt.")
    ours_header = HEADER.replace("12:26", "13:16")
    their_header = (
        HEADER.replace("12:26", "13:36")
        .replace('"Language: de\\n"', '"Language: de_DE\\n"')
        .replace('charset=utf-8\\n"', 'charset=utf-8\\n"\n"Plural-Forms: nplurals=2; plural=(n != 1);\\n"')
    )

    result = merge(repo, po(old), po(old, added, header=ours_header), po(old, header=their_header))

    assert result.returncode == 0, result.stdout + result.stderr
    # Their changed and added fields, our date: a re-dated header alone is no change worth a conflict.
    merged_header = their_header.replace("13:36", "13:16")
    assert (repo / "messages.po").read_text() == po(old, added, header=merged_header)


def test_stops_with_conflict_markers_when_both_sides_changed_a_header_field_differently(repo: Path) -> None:
    old = entry("Fixed a bug.", "Einen Fehler behoben.")
    ours_header = HEADER.replace('"Language: de\\n"', '"Language: de_DE\\n"')
    their_header = HEADER.replace('"Language: de\\n"', '"Language: de_AT\\n"')

    result = merge(repo, po(old), po(old, header=ours_header), po(old, header=their_header))

    assert result.returncode != 0
    assert "CONFLICT" in result.stdout
    text = (repo / "messages.po").read_text()
    assert "<<<<<<<" in text and "de_DE" in text and "de_AT" in text


def register(checkout: Path) -> None:
    """Register the driver in ``checkout`` as bin/setup does."""
    subprocess.run([sys.executable, "bin/po-merge", "--register"], cwd=checkout, check=True, capture_output=True)  # noqa: S603


@pytest.fixture
def old_branch(tmp_path: Path) -> tuple[Path, Path]:
    """Return a main checkout whose main has bin/po-merge and a worktree on a branch made before it.

    Both changed messages.po since: main added one entry, the old branch another. The driver is registered from the
    main checkout, as bin/setup does there.
    """
    main = tmp_path / "main"
    main.mkdir()
    git(main, "init", "-q", "-b", "main")
    git(main, "config", "user.email", "test@example.com")
    git(main, "config", "user.name", "Test")
    (main / ".gitattributes").write_text("*.po merge=po\n")
    (main / "messages.po").write_text(po(OLD))
    git(main, "add", "-A")
    git(main, "commit", "-q", "-m", "base")
    git(main, "branch", "old")
    (main / "bin").mkdir()
    (main / "bin" / "po-merge").write_text(DRIVER.read_text())
    (main / "messages.po").write_text(po(OLD, MAIN_NEW))
    git(main, "add", "-A")
    git(main, "commit", "-q", "-m", "add the driver and an entry")
    register(main)
    worktree = tmp_path / "old"
    git(main, "worktree", "add", "-q", str(worktree), "old")
    (worktree / "messages.po").write_text(po(OLD, OLD_NEW))
    git(worktree, "commit", "-q", "-am", "an entry on the old branch")
    return main, worktree


OLD = entry("Fixed a bug.", "Einen Fehler behoben.")
MAIN_NEW = entry("Added a sandbox.", "Eine Sandbox hinzugefügt.")
OLD_NEW = entry("Removed SOLR_ENABLED.", "SOLR_ENABLED entfernt.")


def test_a_branch_older_than_the_driver_merges_main_entry_by_entry(old_branch: tuple[Path, Path]) -> None:
    _, worktree = old_branch

    result = git(worktree, "merge", "--no-edit", "main")

    assert result.returncode == 0, result.stdout + result.stderr
    assert (worktree / "messages.po").read_text() == po(OLD, MAIN_NEW, OLD_NEW)


def test_without_the_driver_on_disk_the_merge_stops_with_both_sides_in_the_file(
    old_branch: tuple[Path, Path],
) -> None:
    """Git keeps only our side, without markers, when the driver cannot start: the fallback must not."""
    main, worktree = old_branch
    (main / "bin" / "po-merge").unlink()

    result = git(worktree, "merge", "--no-edit", "main")

    assert result.returncode != 0
    text = (worktree / "messages.po").read_text()
    assert "<<<<<<<" in text and "Eine Sandbox hinzugefügt." in text and "SOLR_ENABLED entfernt." in text
