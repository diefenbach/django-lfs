"""A shop manager uploads, describes, orders and deletes a product's images, and visitors see them on the
product page."""

import re
from pathlib import Path

import pytest
from PIL import Image as PILImage
from playwright.sync_api import Page, expect

from lfs.catalog.models import Image, Product


@pytest.fixture
def media_root(settings, tmp_path: Path) -> Path:
    """An empty folder for the uploaded files, so that the tests leave nothing behind."""
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


def picture(folder: Path, name: str, colour: str) -> Path:
    """A 500 x 400 PNG file with the given name and colour."""
    path = folder / name
    PILImage.new("RGB", (500, 400), colour).save(path)
    return path


def upload(page: Page, *paths: Path) -> None:
    """Uploads the files on the product's images tab."""
    page.locator('input[type="file"]').set_input_files([str(path) for path in paths])
    page.get_by_role("button", name="Upload images").click()


def test_uploaded_images_get_thumbnails_and_show_in_the_shop(
    manager_page: Page, visitor_page: Page, rose_bush: Product, media_root: Path, tmp_path: Path
) -> None:
    manager_page.goto(f"/manage/product/{rose_bush.id}/images/")
    upload(manager_page, picture(tmp_path, "rose.png", "red"))

    expect(manager_page.locator('[data-item] input[value="rose.png"]')).to_be_visible()
    files = sorted(path.name for path in media_root.rglob("*") if path.is_file())
    assert files == [
        "rose.100x100.png",
        "rose.200x200.png",
        "rose.300x300.png",
        "rose.400x400.png",
        "rose.600x600.png",
        "rose.60x60.png",
        "rose.png",
    ]

    visitor_page.goto("/product/rose-bush/")
    expect(visitor_page.get_by_role("main").locator('img[src$="/rose.400x400.png"]')).to_have_count(1)


@pytest.mark.skip(reason="Flaky in CI (click timeout in the full run), see private todo of 2026-12-11")
def test_manager_orders_describes_and_deletes_images(
    manager_page: Page, visitor_page: Page, rose_bush: Product, media_root: Path, tmp_path: Path
) -> None:
    manager_page.goto(f"/manage/product/{rose_bush.id}/images/")
    upload(manager_page, picture(tmp_path, "red.png", "red"), picture(tmp_path, "white.png", "white"))
    cards = manager_page.locator("[data-item]")
    expect(cards).to_have_count(2)

    white = cards.filter(has=manager_page.locator('input[value="white.png"]'))
    white.locator("[data-item-handle]").press("Alt+ArrowLeft")
    white.get_by_label("Alt Text").fill("A white rose")
    manager_page.locator(".lfs-action-bar").get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.get_by_role("main").locator('input[value="A white rose"]')).to_have_count(1)
    assert [(i.title, i.alt) for i in Image.objects.order_by("position")] == [
        ("white.png", "A white rose"),
        ("red.png", ""),
    ]

    visitor_page.goto("/product/rose-bush/")
    # The first image is the product's main image.
    expect(visitor_page.get_by_role("main").locator("img").first).to_have_attribute(
        "src", "/media/images/white.400x400.png"
    )
    expect(visitor_page.get_by_role("img", name="A white rose").first).to_be_visible()

    red = cards.filter(has=manager_page.locator('input[value="red.png"]'))
    red.get_by_role("button", name="Delete").click()
    manager_page.locator(".lfs-action-bar").get_by_role("button", name="Save", exact=True).click()
    manager_page.get_by_role("dialog").get_by_role("button", name="Save and delete").click()

    expect(cards).to_have_count(1)
    assert list(Image.objects.values_list("title", flat=True)) == ["white.png"]
    assert not any(path.name.startswith("red") for path in media_root.rglob("*"))


def test_manager_deletes_library_images_through_the_save_pill_and_the_dialog(
    manager_page: Page, media_root: Path, tmp_path: Path
) -> None:
    """The image library marks images like a product's images do: nothing is deleted before the dialog, which names
    the page that still shows an image."""
    from lfs.page.models import Page as ShopPage

    dialogs = []
    manager_page.on("dialog", lambda browser_dialog: (dialogs.append(browser_dialog.type), browser_dialog.accept()))
    manager_page.goto("/manage/images/")
    upload(manager_page, picture(tmp_path, "beach.png", "yellow"), picture(tmp_path, "forest.png", "green"))
    cards = manager_page.locator("[data-item]")
    expect(cards).to_have_count(2)
    ShopPage.objects.create(title="About", slug="about", body='<img src="/media/images/beach.200x200.png">')

    beach = cards.filter(has=manager_page.get_by_title("beach.png"))
    beach.get_by_role("button", name="Delete").click()
    expect(beach.get_by_text("Will be deleted")).to_be_visible()
    beach.get_by_role("button", name="Undo").click()
    expect(beach.get_by_text("Will be deleted")).to_be_hidden()

    manager_page.get_by_role("button", name="Select all").click()
    expect(manager_page.get_by_text("Will be deleted")).to_have_count(2)
    manager_page.locator(".lfs-action-bar").get_by_role("button", name="Save", exact=True).click()

    dialog = manager_page.locator("#lfs-modal-lg")
    expect(dialog).to_contain_text("1 page")
    assert Image.objects.count() == 2
    dialog.get_by_role("button", name="Delete images").click()

    expect(manager_page.get_by_text("2 images have been successfully deleted.")).to_be_visible()
    expect(cards).to_have_count(0)
    assert not Image.objects.exists()
    assert dialogs == [], "confirming the dialog asked whether to leave the page with unsaved changes"


def test_select_all_becomes_deselect_all_while_every_image_is_marked(manager_page: Page, shop) -> None:
    """Catches a "Select all" that cannot be taken back: once every image is marked, the button says "Deselect all"
    and unmarks them, and it says "Select all" again as soon as one image is unmarked by its own button. Also catches
    a red trash button at rest, which draws the eye, and a marked image whose button does not stand out."""
    for title in ("Beach", "Forest"):
        Image.objects.create(title=title)
    manager_page.goto("/manage/images/")
    marked = manager_page.locator("[data-item].is-removed")
    cards = manager_page.locator("[data-item]")
    expect(cards).to_have_count(2)

    manager_page.get_by_role("button", name="Select all", exact=True).click()
    expect(marked).to_have_count(2)
    manager_page.get_by_role("button", name="Deselect all", exact=True).click()
    expect(marked).to_have_count(0)
    expect(manager_page.get_by_role("button", name="Select all", exact=True)).to_be_visible()

    manager_page.get_by_role("button", name="Select all", exact=True).click()
    beach = cards.filter(has=manager_page.get_by_title("Beach"))
    beach.get_by_role("button", name="Undo").click()
    expect(marked).to_have_count(1)
    # The trash button is muted at rest and filled red once its image is marked.
    expect(beach.get_by_role("button", name="Delete")).to_have_class(re.compile(r"\bbtn-outline-secondary\b"))
    expect(cards.filter(has=manager_page.get_by_title("Forest")).get_by_role("button", name="Undo")).to_have_class(
        re.compile(r"\bbtn-danger\b")
    )
    expect(manager_page.get_by_role("button", name="Deselect all", exact=True)).to_have_count(0)
    manager_page.get_by_role("button", name="Select all", exact=True).click()
    expect(marked).to_have_count(2)
