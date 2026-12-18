"""A shop manager drops files on the upload zones of the management (dropzone.js): on the product's Images tab the
dropped images fill the selection that Upload stores, on a static block's Files tab and a product's Attachments tab
dropped files are uploaded at once, on a form's single file field the dropped file is stored with
Save and forgotten with Cancel. Files the field does not accept are refused with a message, and a file dropped beside
a zone does not make the browser open it."""

import base64
import io
from pathlib import Path

import pytest
from PIL import Image as PILImage
from playwright.sync_api import JSHandle, Locator, Page, expect

from lfs.catalog.models import Category, Image, Product, StaticBlock
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod

DROP_FILES = "Drop files here or click to choose"
DROP_FILE = "Drop a file here or click to choose"


@pytest.fixture
def media_root(settings, tmp_path: Path) -> Path:
    """An empty folder for the uploaded files, so that the tests leave nothing behind."""
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


def png() -> bytes:
    """A small red PNG image."""
    buffer = io.BytesIO()
    PILImage.new("RGB", (40, 30), "red").save(buffer, format="PNG")
    return buffer.getvalue()


def files(page: Page, *items: tuple[str, str, bytes]) -> JSHandle:
    """A DataTransfer in the page that carries the given files (name, type, content), as a drag from the desktop."""
    payload = [[name, mime, base64.b64encode(content).decode()] for name, mime, content in items]
    return page.evaluate_handle(
        """(items) => {
            const transfer = new DataTransfer();
            for (const [name, type, data] of items) {
                const bytes = Uint8Array.from(atob(data), (c) => c.charCodeAt(0));
                transfer.items.add(new File([bytes], name, {type}));
            }
            return transfer;
        }""",
        payload,
    )


def drop(zone: Locator, transfer: JSHandle) -> None:
    """Drags the files over the zone and drops them there."""
    for event in ("dragenter", "dragover", "drop"):
        zone.dispatch_event(event, {"dataTransfer": transfer})


def test_images_dropped_on_the_product_images_tab_are_uploaded(
    manager_page: Page, rose_bush: Product, media_root: Path
) -> None:
    manager_page.goto(f"/manage/product/{rose_bush.id}/images/")
    zone = manager_page.get_by_text(DROP_FILES)
    drop(zone, files(manager_page, ("rose.png", "image/png", png()), ("tulip.png", "image/png", png())))

    expect(manager_page.locator(".lfs-dropzone")).to_contain_text("rose.png")
    expect(manager_page.locator(".lfs-dropzone")).to_contain_text("tulip.png")
    manager_page.get_by_role("button", name="Upload images").click()

    expect(manager_page.locator("[data-item]")).to_have_count(2)
    assert sorted(image.title for image in Image.objects.all()) == ["rose.png", "tulip.png"]


def test_files_dropped_on_the_files_tab_of_a_static_block_are_uploaded_at_once(
    manager_page: Page, shop, media_root: Path
) -> None:
    block = StaticBlock.objects.create(name="Shipping info")
    manager_page.goto(f"/manage/static-block/{block.id}/files/")

    drop(
        manager_page.get_by_text(DROP_FILES), files(manager_page, ("terms_of_delivery.pdf", "application/pdf", b"%PDF"))
    )

    expect(manager_page.get_by_text("Files have been uploaded successfully.")).to_be_visible()
    expect(manager_page.locator("[data-item]").get_by_role("link", name="terms_of_delivery.pdf")).to_be_visible()
    assert list(block.files.values_list("title", flat=True)) == ["terms of delivery"]


def test_files_dropped_on_the_attachments_tab_are_uploaded_at_once(
    manager_page: Page, rose_bush: Product, media_root: Path
) -> None:
    manager_page.goto(f"/manage/product/{rose_bush.id}/attachments/")

    drop(manager_page.get_by_text(DROP_FILES), files(manager_page, ("care.pdf", "application/pdf", b"%PDF")))

    expect(manager_page.get_by_text("Attachments have been added.")).to_be_visible()
    expect(manager_page.locator("[data-item]").get_by_role("link", name="care.pdf")).to_be_visible()
    assert list(rose_bush.attachments.values_list("title", flat=True)) == ["care"]


def test_a_dropped_file_the_field_does_not_accept_is_refused(
    manager_page: Page, rose_bush: Product, media_root: Path
) -> None:
    manager_page.goto(f"/manage/product/{rose_bush.id}/images/")
    zone = manager_page.get_by_text(DROP_FILES)
    drop(zone, files(manager_page, ("notes.txt", "text/plain", b"hello"), ("rose.png", "image/png", png())))

    message = manager_page.locator(".lfs-dropzone").get_by_role("alert")
    expect(message).to_contain_text("notes.txt")
    # The accepted image is kept, the text file is not.
    assert manager_page.locator('input[type="file"]').evaluate("(input) => [...input.files].map((f) => f.name)") == [
        "rose.png"
    ]


def test_the_zone_opens_the_file_dialog_by_click(manager_page: Page, rose_bush: Product) -> None:
    manager_page.goto(f"/manage/product/{rose_bush.id}/images/")
    with manager_page.expect_file_chooser() as chooser:
        manager_page.get_by_text(DROP_FILES).click()
    assert chooser.value.is_multiple()


def test_the_hidden_file_input_keeps_the_keyboard_focus(manager_page: Page, rose_bush: Product) -> None:
    # The zone hides the input only visually, so Tab still reaches it and Enter or Space opens the browser's own file
    # dialog. Whether the keyboard opens that dialog depends on the browser and platform (headless Chromium on Linux
    # does not), so this test checks what the zone controls: an input hidden with display: none or visibility: hidden
    # could not take the focus.
    manager_page.goto(f"/manage/product/{rose_bush.id}/images/")
    file_input = manager_page.locator('input[type="file"]')
    file_input.focus()
    expect(file_input).to_be_focused()


def test_a_file_dropped_beside_a_zone_is_not_opened_by_the_browser(manager_page: Page, rose_bush: Product) -> None:
    manager_page.goto(f"/manage/product/{rose_bush.id}/images/")
    transfer = files(manager_page, ("rose.png", "image/png", png()))

    # dispatchEvent answers false when a listener prevented the default, which is the browser opening the file.
    opened = manager_page.evaluate(
        """(transfer) => ['dragover', 'drop'].map((type) =>
            document.querySelector('#images-list').dispatchEvent(
                new DragEvent(type, {dataTransfer: transfer, bubbles: true, cancelable: true})))""",
        transfer,
    )
    assert opened == [False, False]


def test_an_image_dropped_on_the_category_is_stored_with_save(manager_page: Page, shop, media_root: Path) -> None:
    category = Category.objects.create(name="Roses", slug="roses")
    manager_page.goto(f"/manage/category/{category.id}/data")
    drop(manager_page.get_by_text(DROP_FILE), files(manager_page, ("roses.png", "image/png", png())))

    zone = manager_page.locator(".lfs-dropzone")
    expect(zone).to_contain_text("roses.png")
    expect(zone.locator("img")).to_be_visible()
    category.refresh_from_db()
    assert not category.image

    manager_page.get_by_role("button", name="Save").click()
    expect(manager_page.get_by_text("Current Image")).to_be_visible()
    category.refresh_from_db()
    assert category.image.name == "images/roses.png"


def test_cancel_forgets_an_image_dropped_on_the_category(manager_page: Page, shop, media_root: Path) -> None:
    category = Category.objects.create(name="Roses", slug="roses")
    manager_page.goto(f"/manage/category/{category.id}/data")
    drop(manager_page.get_by_text(DROP_FILE), files(manager_page, ("roses.png", "image/png", png())))

    manager_page.get_by_role("link", name="Cancel").click()

    expect(manager_page.get_by_text(DROP_FILE)).to_be_visible()
    expect(manager_page.locator(".lfs-dropzone")).not_to_contain_text("roses.png")
    category.refresh_from_db()
    assert not category.image
    assert not media_root.exists() or not any(media_root.rglob("*.png"))


def test_more_than_one_file_on_a_single_file_field_takes_none(manager_page: Page, shop) -> None:
    category = Category.objects.create(name="Roses", slug="roses")
    manager_page.goto(f"/manage/category/{category.id}/data")
    zone = manager_page.get_by_text(DROP_FILE)
    drop(zone, files(manager_page, ("a.png", "image/png", png()), ("b.png", "image/png", png())))

    expect(manager_page.locator(".lfs-dropzone").get_by_role("alert")).to_have_text("Please drop only one file here.")
    assert manager_page.locator("#id_image").evaluate("(input) => input.files.length") == 0


@pytest.mark.parametrize("url", ["/manage/payment-method/{id}/data", "/manage/shipping-method/{id}/data"])
def test_an_image_dropped_on_a_payment_or_shipping_method_is_stored_with_save(
    manager_page: Page, shop, media_root: Path, url: str
) -> None:
    """Their forms sent no files before (no multipart encoding), so an image never arrived."""
    method = PaymentMethod.objects.get(pk=1) if "payment" in url else ShippingMethod.objects.create(name="Standard")
    manager_page.goto(url.format(id=method.id))
    drop(manager_page.get_by_text(DROP_FILE), files(manager_page, ("logo.png", "image/png", png())))

    with manager_page.expect_navigation():
        manager_page.get_by_role("button", name="Save").click()

    method.refresh_from_db()
    assert method.image.name == "images/logo.png"
