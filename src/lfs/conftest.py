"""Fixtures shared by the tests of all LFS apps; the management's tests add their own in lfs/manage/tests/."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.backends.db import SessionStore
from django.core.cache import cache
from django.core.management import call_command
from django.test import RequestFactory

from lfs.core.models import Shop
from lfs.core.utils import get_default_shop


@pytest.fixture(autouse=True)
def empty_cache() -> None:
    """Start every test with an empty cache: LFS caches carts, products, criteria and shops by id, and SQLite hands
    out the same ids again after a test's rollback, so a test could see the cached data of an earlier one."""
    cache.clear()


@pytest.fixture
def shop(db) -> Shop:
    """LFS's default shop with its countries, payment methods and the other data of the fixture lfs_shop.xml."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    return get_default_shop()


@pytest.fixture
def request_(db) -> RequestFactory:
    """A GET request of an anonymous visitor with a saved session, as the shop's views get it."""
    request = RequestFactory().get("/")
    request.user = AnonymousUser()
    request.session = SessionStore()
    request.session.save()
    return request


@pytest.fixture
def media_root(settings, tmp_path) -> str:
    """Store uploaded files (images, downloads, thumbnails) in a temporary folder of the test."""
    settings.MEDIA_ROOT = str(tmp_path)
    return settings.MEDIA_ROOT
