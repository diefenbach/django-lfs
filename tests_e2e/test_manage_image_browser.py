"""The image browser of the text editor loads its images when it opens, not with every management page."""

from playwright.sync_api import Page, expect

from lfs.catalog.models import Image, StaticBlock


def test_management_page_does_not_load_the_image_browser(manager_page: Page, shop) -> None:
    requests: list[str] = []
    manager_page.on("request", lambda request: requests.append(request.url))

    manager_page.goto("/manage/static-blocks")
    manager_page.wait_for_load_state("networkidle")

    assert [url for url in requests if "/tinymce/image-browser/" in url] == []


def test_manager_opens_the_image_browser_from_the_text_editor(manager_page: Page, shop) -> None:
    static_block = StaticBlock.objects.create(name="Shipping info", html="<p>Free shipping.</p>")
    Image.objects.create(title="Red roses", alt="Red roses", image="red-roses.jpg")

    manager_page.goto(f"/manage/static-block/{static_block.id}/data")
    manager_page.locator(".tox-tinymce").get_by_role("button", name="Insert/edit image").click()
    manager_page.get_by_role("dialog", name="Insert/Edit Image").get_by_role("button", name="Browse files").click()

    browser = manager_page.locator("#imageBrowserModal")
    expect(browser).to_be_visible()
    expect(browser.locator(".image-card")).to_have_text(["Red roses"])
