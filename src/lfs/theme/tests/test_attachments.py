"""Attachments tab of the product page: one row per file with its title and description; the row opens the file."""

from html.parser import HTMLParser

import pytest
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import Product, ProductAttachment


class AttachmentRows(HTMLParser):
    """Collects per attachment row its link attributes and its text."""

    def __init__(self) -> None:
        super().__init__()
        self.depth = 0
        self.rows: list[dict] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if self.depth:
            self.depth += tag != "i"
        elif tag == "a" and "attachment-row" in (attributes.get("class") or "").split():
            self.depth = 1
            self.rows.append({"href": attributes.get("href"), "target": attributes.get("target"), "text": ""})

    def handle_endtag(self, tag: str) -> None:
        if self.depth and tag != "i":
            self.depth -= 1

    def handle_data(self, data: str) -> None:
        if self.depth:
            self.rows[-1]["text"] += " " + data


@pytest.fixture
def decking(db, settings, tmp_path):
    """A decking board with a data sheet (with description) and an installation guide (without)."""
    settings.MEDIA_ROOT = tmp_path
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    decking = Product.objects.create(name="Decking", slug="decking", active=True, price=10)
    for position, (title, description) in enumerate((("Data sheet", "Dimensions and colours"), ("Installation", ""))):
        attachment = ProductAttachment(product=decking, title=title, description=description, position=position)
        attachment.file.save(f"{title}.pdf", ContentFile(b"%PDF-1.4"))
    return decking


def rows(client) -> list[dict]:
    parser = AttachmentRows()
    parser.feed(client.get(reverse("lfs_product", kwargs={"slug": "decking"})).content.decode())
    return [{**row, "text": " ".join(row["text"].split())} for row in parser.rows]


def test_each_attachment_is_a_row_with_title_and_description(client, decking):
    """They were a bare list of links; the description stood apart from its link."""
    assert [row["text"] for row in rows(client)] == ["Data sheet Dimensions and colours", "Installation"]


def test_the_row_opens_the_file_in_a_new_tab(client, decking):
    urls = [attachment.get_url() for attachment in decking.attachments.order_by("position")]

    assert [(row["href"], row["target"]) for row in rows(client)] == [(url, "_blank") for url in urls]
