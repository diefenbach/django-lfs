"""Downloads on the product page: the attachments tab and the files of the static block, one row per file with its
title, description, type and size; an attachment opens in a new tab, a static block file downloads."""

from html.parser import HTMLParser

import re

import pytest
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.urls import reverse

from lfs.catalog.models import File, Product, ProductAttachment, StaticBlock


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
    assert [row["text"] for row in rows(client)] == [
        "Data sheet Dimensions and colours PDF · 8 bytes (opens in a new tab)",
        "Installation PDF · 8 bytes (opens in a new tab)",
    ]


def test_the_row_opens_the_file_in_a_new_tab(client, decking):
    urls = [attachment.get_url() for attachment in decking.attachments.order_by("position")]

    assert [(row["href"], row["target"]) for row in rows(client)] == [(url, "_blank") for url in urls]


def list_rows(html: str, list_class: str) -> list[str]:
    """The download rows of one list on the product page."""
    section = re.search(rf'<div class="attachment-list {list_class}">(.*?)</div>\s*</div>', html, re.S)
    assert section, f"no {list_class} on the page"
    return re.findall(r'<a class="attachment-row".*?</a>', section.group(1), re.S)


def meta(row: str) -> str:
    """The type and size line of a row, with whitespace collapsed."""
    return " ".join(re.search(r'<small class="attachment-meta">(.*?)</small>', row, re.S).group(1).split())


@pytest.mark.django_db
@pytest.mark.usefixtures("shop", "media_root")
class TestTypeAndSize:
    @pytest.fixture
    def drill(self) -> Product:
        cache.clear()
        block = StaticBlock.objects.create(name="Safety", html="<p>Read me</p>", display_files=True)
        return Product.objects.create(name="Drill", slug="drill", price=10, active=True, static_block=block)

    def attach(
        self, product: Product, title: str, name: str, content: bytes, description: str = ""
    ) -> ProductAttachment:
        attachment = ProductAttachment(title=title, description=description, product=product)
        attachment.file.save(name, ContentFile(content))
        return attachment

    def block_file(self, product: Product, title: str, name: str, content: bytes, description: str = "") -> File:
        file = File(title=title, slug=title.lower(), description=description, content=product.static_block)
        file.file.save(name, ContentFile(content))
        return file

    def page(self, client) -> str:
        return client.get(reverse("lfs_product", args=["drill"])).content.decode()

    def test_an_attachment_shows_the_type_and_size_of_its_file(self, client, drill):
        self.attach(drill, "Operating manual", "manual.pdf", b"x" * 2048)

        [row] = list_rows(self.page(client), "attachments")

        assert meta(row) == "PDF · 2.0 KB"

    def test_a_static_block_file_shows_title_description_type_and_size_like_an_attachment(self, client, drill):
        sheet = self.block_file(drill, "Safety sheet", "safety.pdf", b"x" * 2048, description="Read before use")

        [row] = list_rows(self.page(client), "static-block-files")

        assert "Safety sheet" in row
        assert "Read before use" in row
        assert meta(row) == "PDF · 2.0 KB"
        assert f'href="{sheet.get_absolute_url()}"' in row

    def test_a_file_without_extension_shows_only_its_size(self, client, drill):
        self.block_file(drill, "Readme", "README", b"abc")

        [row] = list_rows(self.page(client), "static-block-files")

        assert meta(row) == "3 bytes"

    def test_files_missing_on_the_storage_still_show_the_page_without_a_size(self, client, drill):
        manual = self.attach(drill, "Operating manual", "manual.pdf", b"%PDF")
        sheet = self.block_file(drill, "Safety sheet", "safety.pdf", b"%PDF")
        manual.file.storage.delete(manual.file.name)
        sheet.file.storage.delete(sheet.file.name)

        html = self.page(client)

        [attachment_row] = list_rows(html, "attachments")
        [file_row] = list_rows(html, "static-block-files")
        assert "Operating manual" in attachment_row
        assert "Safety sheet" in file_row
        assert meta(attachment_row) == meta(file_row) == "PDF"

    def test_rows_show_the_readable_title_without_extension_and_underscores(self, client, drill):
        self.attach(drill, "MW_Bauplan_Terrasse_2021.pdf", "plan.pdf", b"%PDF")
        self.block_file(drill, "Sicherheits_Datenblatt.pdf", "sheet.pdf", b"%PDF")

        html = self.page(client)

        [attachment_row] = list_rows(html, "attachments")
        [file_row] = list_rows(html, "static-block-files")
        assert '<span class="attachment-title">MW Bauplan Terrasse 2021</span>' in attachment_row
        assert '<span class="attachment-title">Sicherheits Datenblatt</span>' in file_row
