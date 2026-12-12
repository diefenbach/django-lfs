"""Fixtures for the cookie consent tests: the default shop and add-ons written on the fly that declare what they
need consent for."""

import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from django.core.management import call_command


@pytest.fixture
def shop(db: None) -> None:
    """LFS's default shop, so the shop's start page renders with the default theme."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)


@pytest.fixture
def make_addon(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[..., str]:
    """Return a function that writes an importable app ``name`` whose AppConfig has ``body`` as class body (for
    example ``lfs_consent = [...]``), and returns the app's name for INSTALLED_APPS.

    Each test uses its own name: Python keeps an imported module, so a second app of the same name would be the first.
    """
    monkeypatch.syspath_prepend(str(tmp_path))

    def make(name: str, body: str = "pass") -> str:
        package = tmp_path / name
        package.mkdir()
        (package / "__init__.py").write_text("")
        (package / "apps.py").write_text(
            f"from django.apps import AppConfig\n\n\nclass Config(AppConfig):\n    name = {name!r}\n    {body}\n"
        )
        monkeypatch.delitem(sys.modules, name, raising=False)
        return name

    return make
