"""Product page: the static block tab lists its files under "Downloads", and shows no empty heading without files."""

import pytest
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import File, Product, StaticBlock


@pytest.fixture
def product(db):
    """A product whose static block may list files."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    block = StaticBlock.objects.create(name="Care", html="<p>Oil it once a year.</p>", display_files=True)
    return Product.objects.create(name="Fence", slug="fence", active=True, price=10, static_block=block)


def block_tab(client) -> str:
    html = client.get(reverse("lfs_product", kwargs={"slug": "fence"})).content.decode()
    start = html.index('class="block-tab"')
    return html[start : html.index("</div>", start)]


def test_no_downloads_heading_without_files(client, product):
    """The heading stood alone above an empty list on every product with such a block."""
    tab = block_tab(client)

    assert "Oil it once a year." in tab
    assert "Downloads" not in tab


def test_files_stand_under_downloads(client, product):
    File.objects.create(content=product.static_block, title="Care guide", slug="care-guide", file="files/care.pdf")

    tab = block_tab(client)

    assert "Downloads" in tab and "Care guide" in tab
