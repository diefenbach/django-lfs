"""The command clean_file_titles makes the titles of static block files and product attachments readable where they are
still the raw file name (empty, the file's name, or ending with its extension), and leaves titles written by hand
alone; --dry-run only lists the changes."""

import io

import pytest
from django.core.files.base import ContentFile
from django.core.management import call_command

from lfs.catalog.models import File, Product, ProductAttachment, StaticBlock

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop", "media_root")]


def static_block_file(title: str, name: str) -> File:
    file = File(content=StaticBlock.objects.create(name="Downloads"), title=title)
    file.file.save(name, ContentFile(b"content"), save=True)
    return file


def attachment(title: str, name: str) -> ProductAttachment:
    product, _ = Product.objects.get_or_create(slug="rose", defaults={"name": "Rose"})
    item = ProductAttachment(product=product, title=title)
    item.file.save(name, ContentFile(b"%PDF"), save=True)
    return item


def run(*args: str) -> str:
    out = io.StringIO()
    call_command("clean_file_titles", *args, stdout=out)
    return out.getvalue()


def title_of(item: File | ProductAttachment) -> str:
    item.refresh_from_db()
    return item.title


def test_cleans_titles_that_are_still_the_file_name():
    upload_name = static_block_file("MW_Bauplan_Terrasse_2021.pdf", "MW_Bauplan_Terrasse_2021.pdf")
    other_extension_case = attachment("Data_sheet.PDF", "Data_sheet.pdf")
    empty = attachment("", "care_guide.pdf")

    out = run()

    assert title_of(upload_name) == "MW Bauplan Terrasse 2021"
    assert title_of(other_extension_case) == "Data sheet"
    assert title_of(empty) == "care guide"
    assert "Cleaned 3 titles (1 static block files, 2 product attachments)" in out


def test_leaves_titles_written_by_hand_alone():
    # Underscores without an extension: written so by hand, though the shop shows them as spaces.
    by_hand = static_block_file("Terms_of_delivery", "terms.pdf")
    with_dot = attachment("Version 1.2", "manual.pdf")

    out = run()

    assert title_of(by_hand) == "Terms_of_delivery"
    assert title_of(with_dot) == "Version 1.2"
    assert "Cleaned 0 titles" in out


def test_dry_run_lists_the_changes_and_changes_nothing():
    file = static_block_file("price_list.pdf", "price_list.pdf")
    item = attachment("", "care_guide.pdf")

    out = run("--dry-run")

    assert title_of(file) == "price_list.pdf"
    assert title_of(item) == ""
    assert f"Static block file #{file.id}: 'price_list.pdf' -> 'price list'" in out
    assert f"Product attachment #{item.id}: '' -> 'care guide'" in out
    assert "Would clean 2 titles (1 static block files, 1 product attachments)" in out
