"""A shop manager adds, edits and deletes static blocks (reusable HTML snippets) and manages their files."""

import re

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.files.base import ContentFile
from playwright.sync_api import Page, expect

from lfs.catalog.models import File, StaticBlock


@pytest.fixture
def static_block(shop) -> StaticBlock:
    """A static block with a short text."""
    return StaticBlock.objects.create(name="Shipping info", html="<p>Free shipping from 50 EUR.</p>")


@pytest.fixture
def static_block_with_files(static_block: StaticBlock) -> StaticBlock:
    """The static block with three attached files."""
    content_type = ContentType.objects.get_for_model(StaticBlock)
    for position in (1, 2, 3):
        File.objects.create(
            title=f"File {position}",
            file=ContentFile(b"content", name=f"file-{position}.txt"),
            content_type=content_type,
            content_id=static_block.id,
            position=position,
        )
    return static_block


def file_titles(static_block: StaticBlock) -> list[str]:
    """The titles of a static block's files as stored, in their order."""
    return list(static_block.files.order_by("position").values_list("title", flat=True))


def test_manager_creates_first_static_block(manager_page: Page, shop) -> None:
    manager_page.goto("/manage/static-blocks")
    manager_page.get_by_role("button", name="Create Your First Static Block").click()
    dialog = manager_page.get_by_role("dialog")
    dialog.get_by_label("Name").fill("Shipping info")
    dialog.get_by_role("button", name="Add Static Block").click()

    # Wait for the browser to arrive before looking into the database: the click returns before the server has saved.
    expect(manager_page).to_have_url(re.compile(r"/manage/static-block/\d+/data$"))
    expect(manager_page.get_by_role("dialog")).to_be_hidden()
    static_block = StaticBlock.objects.get(name="Shipping info")
    assert manager_page.url.endswith(f"/manage/static-block/{static_block.id}/data")


def test_manager_adds_another_static_block(manager_page: Page, static_block: StaticBlock) -> None:
    manager_page.goto(f"/manage/static-block/{static_block.id}/data")
    manager_page.get_by_role("main").get_by_text("Add Static Block").click()
    dialog = manager_page.get_by_role("dialog")
    # Not by its label: the modal's field has the same id as the page's name field, so its label points there.
    dialog.get_by_role("textbox").fill("Returns")
    dialog.get_by_role("button", name="Add Static Block").click()

    expect(manager_page.get_by_label("Name")).to_have_value("Returns")
    assert StaticBlock.objects.filter(name="Returns").exists()


def test_manager_edits_name_and_text_of_static_block(manager_page: Page, static_block: StaticBlock) -> None:
    manager_page.goto(f"/manage/static-block/{static_block.id}/data")
    manager_page.get_by_label("Name").fill("Delivery")
    editor = manager_page.frame_locator("iframe").locator("body")
    editor.click()
    editor.press("ControlOrMeta+a")
    editor.press_sequentially("Delivery within two days.")
    manager_page.get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.get_by_text("Static block has been saved.")).to_be_visible()

    manager_page.reload()
    expect(manager_page.get_by_label("Name")).to_have_value("Delivery")
    expect(manager_page.frame_locator("iframe").locator("body")).to_have_text("Delivery within two days.")
    static_block.refresh_from_db()
    assert static_block.name == "Delivery"
    assert "Delivery within two days." in static_block.html
    assert "Free shipping" not in static_block.html


def test_manager_deletes_static_block(manager_page: Page, static_block: StaticBlock) -> None:
    manager_page.goto(f"/manage/static-block/{static_block.id}/data")
    manager_page.get_by_role("link", name="Delete Static Block").click()
    manager_page.get_by_role("dialog").get_by_role("button", name="Delete Static Block").click()

    expect(manager_page.get_by_text("No Static Blocks")).to_be_visible()
    assert not StaticBlock.objects.exists()


def test_select_all_selects_and_reflects_every_file(manager_page: Page, static_block_with_files: StaticBlock) -> None:
    manager_page.goto(f"/manage/static-block/{static_block_with_files.id}/files/")
    select_all = manager_page.get_by_label("Select all")
    files = manager_page.get_by_label("Select file")
    expect(files).to_have_count(3)

    select_all.check()
    for i in range(3):
        expect(files.nth(i)).to_be_checked()

    files.first.uncheck()
    expect(select_all).not_to_be_checked()

    files.first.check()
    expect(select_all).to_be_checked()


def test_manager_deletes_one_file(manager_page: Page, static_block_with_files: StaticBlock) -> None:
    manager_page.goto(f"/manage/static-block/{static_block_with_files.id}/files/")
    manager_page.get_by_label("Select file").first.check()
    manager_page.get_by_role("button", name="Delete Selected Files").click()

    expect(manager_page.get_by_text("Files have been deleted successfully.")).to_be_visible()
    expect(manager_page.get_by_label("Select file")).to_have_count(2)
    assert file_titles(static_block_with_files) == ["File 2", "File 3"]


def test_manager_deletes_several_files(manager_page: Page, static_block_with_files: StaticBlock) -> None:
    manager_page.goto(f"/manage/static-block/{static_block_with_files.id}/files/")
    files = manager_page.get_by_label("Select file")
    files.nth(0).check()
    files.nth(2).check()
    manager_page.get_by_role("button", name="Delete Selected Files").click()

    expect(manager_page.get_by_text("Files have been deleted successfully.")).to_be_visible()
    expect(manager_page.get_by_label("Select file")).to_have_count(1)
    assert file_titles(static_block_with_files) == ["File 2"]


def test_editor_speaks_the_language_of_the_management(manager_page: Page, static_block: StaticBlock, settings) -> None:
    """TinyMCE came only in English; a German shop now gets German buttons."""
    settings.LANGUAGE_CODE = "de"

    manager_page.goto(f"/manage/static-block/{static_block.id}/data")

    expect(manager_page.locator(".tox-tinymce").get_by_role("button", name="Fett")).to_be_visible()


def test_manager_searches_static_blocks_in_sidebar(manager_page: Page, static_block: StaticBlock) -> None:
    StaticBlock.objects.create(name="Returns policy")
    manager_page.goto(f"/manage/static-block/{static_block.id}/data")
    sidebar = manager_page.get_by_role("complementary")
    expect(sidebar.get_by_role("link", name="Returns policy")).to_be_visible()

    sidebar.get_by_role("searchbox", name="Search static blocks").fill("Shipping")

    expect(sidebar.get_by_role("link", name="Returns policy")).to_be_hidden()
    expect(sidebar.get_by_role("link", name="Shipping info")).to_be_visible()
    expect(manager_page).to_have_url(re.compile(r"\?q=Shipping$"))
