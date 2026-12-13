"""The add dialogs of products, categories, manufacturers and pages fill the slug from the name while the manager
types, as Django's ``slugify`` would make it; a slug the manager edits by hand is kept."""

from collections.abc import Callable

import pytest
from django.db.models import Model
from playwright.sync_api import Page, expect

from lfs.catalog.models import Category, Product
from lfs.manufacturer.models import Manufacturer
from lfs.page.models import Page as ShopPage

# (page with the add button, add button, name field, submit button, model)
DIALOGS = {
    "product": ("/manage/products/", "Create Your First Product", "Name", "Add Product", Product),
    "category": ("/manage/categories/no", "Create Your First Category", "Name", "Add Category", Category),
    "manufacturer": ("/manage/manufacturers/no", "Add Manufacturer", "Name", "Add Manufacturer", Manufacturer),
    "page": ("/manage/no-pages", "Add Your First Page", "Title", "Add Page", ShopPage),
}


def open_dialog(manager_page: Page, kind: str) -> Callable[[], None]:
    """Open the add dialog of ``kind`` and return a function that submits it."""
    url, button, _name, submit, _model = DIALOGS[kind]
    manager_page.goto(url)
    manager_page.get_by_role("button", name=button).click()
    modal = manager_page.locator("#lfs-modal-lg")
    return lambda: modal.get_by_role("button", name=submit).click()


@pytest.mark.parametrize("kind", DIALOGS)
def test_typing_the_name_fills_the_slug(manager_page: Page, shop, django_db_reset_sequences: None, kind: str) -> None:
    """Umlauts lose their marks and "ß" is dropped, as in Django's ``slugify``, so the slug is the same as the one
    the server would make. The pages management needs the root page with the id 1 (see test_manage_pages.py)."""
    submit = open_dialog(manager_page, kind)
    modal = manager_page.locator("#lfs-modal-lg")
    _url, _button, name, _submit, model = DIALOGS[kind]

    modal.get_by_role("textbox", name=name).press_sequentially("Größe Äpfel")
    expect(modal.get_by_role("textbox", name="Slug")).to_have_value("groe-apfel")
    submit()

    expect(modal.get_by_role("textbox", name="Slug")).to_be_hidden()
    stored: Model = model.objects.get()
    assert stored.slug == "groe-apfel"


def test_a_slug_edited_by_hand_is_kept(manager_page: Page, shop) -> None:
    submit = open_dialog(manager_page, "category")
    modal = manager_page.locator("#lfs-modal-lg")
    name = modal.get_by_role("textbox", name="Name")
    slug = modal.get_by_role("textbox", name="Slug")

    name.press_sequentially("Garden")
    slug.fill("outdoor")
    name.press_sequentially(" Tools")
    expect(slug).to_have_value("outdoor")
    name.fill("")
    expect(slug).to_have_value("outdoor")
    name.press_sequentially("Patio")
    expect(slug).to_have_value("outdoor")
    submit()

    expect(slug).to_be_hidden()
    assert Category.objects.get().slug == "outdoor"
