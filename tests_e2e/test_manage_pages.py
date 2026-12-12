"""A shop manager adds a page in the management interface."""

from playwright.sync_api import Page, expect

from lfs.page.models import Page as ShopPage


def test_manager_adds_a_page_without_script_errors(manager_page: Page, shop, django_db_reset_sequences: None) -> None:
    """The add dialog once carried a jQuery script, which threw in the management: it loads no jQuery. The pages
    management needs the root page, which has the id 1 in every shop (``lfs_init``); the sequences start anew, so that
    the page added here is it also after other tests created pages."""
    errors: list[str] = []
    manager_page.on("pageerror", lambda error: errors.append(str(error)))
    manager_page.goto("/manage/no-pages")

    manager_page.get_by_role("button", name="Add Your First Page").click()
    modal = manager_page.locator("#lfs-modal-lg")
    modal.get_by_role("textbox", name="Title").fill("Imprint")
    modal.get_by_role("textbox", name="Slug").fill("imprint")
    modal.get_by_role("button", name="Add Page").click()

    expect(manager_page.get_by_role("complementary").get_by_role("link", name="Imprint")).to_be_visible()
    assert ShopPage.objects.filter(slug="imprint").exists()
    assert errors == []
