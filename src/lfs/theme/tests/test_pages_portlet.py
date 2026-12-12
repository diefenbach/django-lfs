"""The pages portlet: a list of the shop's pages in which the page being read is marked."""

import pytest
from django.core.cache import cache
from django.core.management import call_command
from portlets.models import PortletAssignment, Slot

from lfs.page.models import Page
from lfs.portlet.models import PagesPortlet


@pytest.fixture
def pages(db):
    """Two active pages and a pages portlet in the right slot of the first one."""
    cache.clear()
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    Page.objects.get_or_create(pk=1, defaults={"title": "Root", "slug": "root"})  # the pages root, not listed
    terms = Page.objects.create(title="Terms", slug="terms", active=True, body="Terms")
    imprint = Page.objects.create(title="Imprint", slug="imprint", active=True, body="Imprint")
    portlet = PagesPortlet.objects.create(title="Pages")
    slot, _ = Slot.objects.get_or_create(name="Right")
    PortletAssignment.objects.create(slot=slot, content=terms, portlet=portlet, position=1)
    yield terms, imprint
    cache.clear()


def test_the_page_being_read_is_marked_in_the_pages_portlet(client, pages):
    terms, imprint = pages
    html = client.get(terms.get_absolute_url()).content.decode()
    assert f'<a href="{terms.get_absolute_url()}" aria-current="page">' in html
    assert f'<a href="{imprint.get_absolute_url()}">' in html
