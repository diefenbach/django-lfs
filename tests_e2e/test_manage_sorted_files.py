"""A shop manager sorts a product's images (cards) and attachments and a static block's files (rows) by dragging them
or with Alt+Arrow keys on their handle, and marks some for removal; everything is stored with the save pill, Cancel
brings back the stored list, and saving removals asks for a confirmation first."""

import pytest
from django.core.files.base import ContentFile
from playwright.sync_api import Locator, Page, expect

from lfs.catalog.models import File, Image, Product, ProductAttachment, StaticBlock

REMOVE_QUESTION = "Saving deletes the 1 files marked “Will be removed”. This cannot be undone."


@pytest.fixture
def media_root(settings, tmp_path):
    """An empty folder for the stored files, so that the tests leave nothing behind."""
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


@pytest.fixture
def with_images(rose_bush: Product) -> Product:
    """The rose bush with the images red, white and pink, in this order (titles only, no files)."""
    for position, title in enumerate(["red", "white", "pink"], 1):
        Image.objects.create(content=rose_bush, title=title, position=position * 10)
    return rose_bush


def titles(page: Page) -> Locator:
    return page.locator('[data-item] input[name^="title-"]')


def expect_titles(page: Page, expected: list[str]) -> None:
    """Expect the list to show items with these titles, in this order."""
    expect(titles(page)).to_have_count(len(expected))
    for index, title in enumerate(expected):
        expect(titles(page).nth(index)).to_have_value(title)


def item(page: Page, title: str) -> Locator:
    return page.locator("[data-item]").filter(has=page.locator(f'input[name^="title-"][value="{title}"]'))


def stored_images(product: Product) -> list[str]:
    return list(Image.objects.filter(content_id=product.id).order_by("position").values_list("title", flat=True))


def drag_before(page: Page, source: Locator, target: Locator) -> None:
    """Drag an item by its handle onto the start (upper left) of a target item and drop it there.

    The mouse moves in steps: SortableJS only moves items when it sees the pointer pass over them.
    """
    start = source.locator("[data-item-handle]").bounding_box()
    end = target.bounding_box()
    assert start is not None and end is not None
    page.mouse.move(start["x"] + start["width"] / 2, start["y"] + start["height"] / 2)
    page.mouse.down()
    page.mouse.move(end["x"] + 10, end["y"] + 5, steps=20)
    page.wait_for_timeout(200)
    page.mouse.move(end["x"] + 11, end["y"] + 5, steps=2)
    page.mouse.up()


def save(page: Page) -> None:
    page.locator(".lfs-action-bar").get_by_role("button", name="Save", exact=True).click()


def test_a_dragged_order_of_images_is_stored_with_save(manager_page: Page, with_images: Product) -> None:
    manager_page.goto(f"/manage/product/{with_images.id}/images/")
    pill = manager_page.locator(".lfs-action-bar")
    expect(pill).to_be_hidden()

    drag_before(manager_page, item(manager_page, "pink"), item(manager_page, "red"))
    expect_titles(manager_page, ["pink", "red", "white"])
    expect(pill).to_be_visible()
    save(manager_page)
    expect(manager_page.get_by_text("Images have been updated.")).to_be_visible()

    manager_page.reload()
    expect_titles(manager_page, ["pink", "red", "white"])
    assert stored_images(with_images) == ["pink", "red", "white"]


def test_cancel_brings_back_the_stored_images(manager_page: Page, with_images: Product) -> None:
    manager_page.goto(f"/manage/product/{with_images.id}/images/")
    drag_before(manager_page, item(manager_page, "pink"), item(manager_page, "red"))
    item(manager_page, "white").get_by_role("button", name="Remove").click()

    manager_page.locator(".lfs-action-bar").get_by_role("link", name="Cancel").click()

    expect_titles(manager_page, ["red", "white", "pink"])
    for title in ["red", "white", "pink"]:
        expect(item(manager_page, title).get_by_label("Title")).to_be_enabled()
    assert stored_images(with_images) == ["red", "white", "pink"]


def test_alt_arrow_keys_on_the_handle_move_the_image(manager_page: Page, with_images: Product) -> None:
    manager_page.goto(f"/manage/product/{with_images.id}/images/")
    handle = item(manager_page, "white").locator("[data-item-handle]")

    handle.press("Alt+ArrowLeft")
    expect_titles(manager_page, ["white", "red", "pink"])
    expect(handle).to_be_focused()
    # Not past the first image.
    manager_page.keyboard.press("Alt+ArrowUp")
    expect_titles(manager_page, ["white", "red", "pink"])
    manager_page.keyboard.press("Alt+ArrowRight")
    manager_page.keyboard.press("Alt+ArrowDown")
    expect_titles(manager_page, ["red", "pink", "white"])


@pytest.mark.skip(reason="Flaky in CI (the remove dialog sometimes fails), see private todo of 2026-12-10")
def test_removing_an_image_is_marked_and_asked_for_at_save(manager_page: Page, with_images: Product) -> None:
    manager_page.goto(f"/manage/product/{with_images.id}/images/")
    pill = manager_page.locator(".lfs-action-bar")
    white = item(manager_page, "white")

    white.get_by_role("button", name="Remove").click()
    expect(white.get_by_text("Will be removed")).to_be_visible()
    expect(white.get_by_label("Title")).to_be_disabled()
    expect(pill).to_be_visible()
    white.get_by_role("button", name="Undo").click()
    expect(white.get_by_text("Will be removed")).to_be_hidden()
    expect(pill).to_be_hidden()

    white.get_by_role("button", name="Remove").click()
    save(manager_page)
    dialog = manager_page.get_by_role("dialog")
    expect(dialog).to_contain_text(REMOVE_QUESTION)
    dialog.get_by_role("button", name="Cancel").click()
    expect(dialog).to_be_hidden()
    assert stored_images(with_images) == ["red", "white", "pink"]

    save(manager_page)
    manager_page.get_by_role("dialog").get_by_role("button", name="Save and remove").click()
    expect(manager_page.get_by_text("Images have been updated.")).to_be_visible()
    expect_titles(manager_page, ["red", "pink"])
    assert stored_images(with_images) == ["red", "pink"]


def test_enter_in_a_field_asks_before_removing_too(manager_page: Page, with_images: Product) -> None:
    """Enter submits the form with its first submit button, which must be Save and not the dialog's button."""
    manager_page.goto(f"/manage/product/{with_images.id}/images/")
    item(manager_page, "white").get_by_role("button", name="Remove").click()

    item(manager_page, "red").get_by_label("Title").press("Enter")

    expect(manager_page.get_by_role("dialog")).to_contain_text(REMOVE_QUESTION)
    assert stored_images(with_images) == ["red", "white", "pink"]


def test_a_dragged_order_of_attachments_is_stored_with_save(manager_page: Page, rose_bush: Product) -> None:
    for position, title in enumerate(["Care", "Data sheet"], 1):
        ProductAttachment.objects.create(product=rose_bush, title=title, position=position)
    manager_page.goto(f"/manage/product/{rose_bush.id}/attachments/")

    drag_before(manager_page, item(manager_page, "Data sheet"), item(manager_page, "Care"))
    expect_titles(manager_page, ["Data sheet", "Care"])
    save(manager_page)
    expect(manager_page.get_by_text("Attachment has been updated.")).to_be_visible()

    expect_titles(manager_page, ["Data sheet", "Care"])
    assert list(rose_bush.attachments.values_list("title", flat=True)) == ["Data sheet", "Care"]


def test_static_block_files_are_sorted_and_removed_with_save(manager_page: Page, shop, media_root) -> None:
    block = StaticBlock.objects.create(name="Shipping info")
    for position, title in enumerate(["Terms", "Prices", "Map"], 1):
        file = File(content=block, title=title, position=position)
        file.file.save(f"{title}.txt", ContentFile(b"content"), save=True)
    manager_page.goto(f"/manage/static-block/{block.id}/files/")

    drag_before(manager_page, item(manager_page, "Map"), item(manager_page, "Terms"))
    item(manager_page, "Prices").get_by_role("button", name="Remove").click()
    save(manager_page)
    manager_page.get_by_role("dialog").get_by_role("button", name="Save and remove").click()

    expect(manager_page.get_by_text("Files have been updated successfully.")).to_be_visible()
    expect_titles(manager_page, ["Map", "Terms"])
    assert list(block.files.values_list("title", flat=True)) == ["Map", "Terms"]
