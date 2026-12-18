"""A shop manager chooses the static block of a product or category in a select with a search by block name. The
pencil beside it opens the saved block for editing; while another choice is unsaved it is disabled, so it cannot lead
away from the page and lose that choice. The "Also used in" text below names the other users of the saved block only
while that block is chosen."""

import re

from django.urls import reverse
from playwright.sync_api import Page, expect

from lfs.catalog.models import Category, Product, StaticBlock


def choose(page: Page, label: str, search: str, block: str) -> None:
    """Types ``search`` into the static block select labelled ``label`` and picks ``block`` from the results."""
    page.get_by_role("combobox", name=label, exact=True).fill(search)
    page.get_by_role("listbox", name=label, exact=True).get_by_role("option", name=block, exact=True).click()


def pencil_of(page: Page, field: str):
    """The pencil beside the static block select with the id ``field``."""
    # Not by role or title: without a block to open it has no href, and its title changes.
    return page.locator(f"#{field}").locator("..").locator("a.btn")


def test_the_pencil_opens_only_the_saved_static_block(manager_page: Page, shop) -> None:
    guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
    StaticBlock.objects.create(name="Intro", html="<p>Intro</p>")
    lamp = Product.objects.create(name="Lamp", slug="lamp", static_block=guide)
    Product.objects.create(name="Bulb", slug="bulb", static_block=guide)
    back = reverse("lfs_manage_product_data", kwargs={"id": lamp.id})
    guide_url = f"/manage/static-block/{guide.id}/data?next={back}"

    manager_page.goto(back)
    pencil = pencil_of(manager_page, "id_static_block")
    usage = manager_page.get_by_text("Also used in: Bulb")
    expect(pencil).to_have_attribute("href", guide_url)
    expect(pencil).to_have_attribute("title", "Edit static block")
    expect(usage).to_be_visible()

    # Another block, unsaved: the pencil would leave the page and lose the choice, so it says to save first.
    choose(manager_page, "Static block", "intro", "Intro")
    expect(pencil).not_to_have_attribute("href", re.compile(".*"))
    expect(pencil).to_have_attribute("aria-disabled", "true")
    expect(pencil).to_have_attribute("title", "Save first to edit this block")
    expect(usage).to_be_hidden()
    pencil.click()
    expect(manager_page).to_have_url(re.compile(re.escape(back) + "$"))

    # No block, unsaved: the same.
    choose(manager_page, "Static block", "", "No static block")
    expect(pencil).to_be_visible()
    expect(pencil).to_have_attribute("aria-disabled", "true")

    # The saved block again: the pencil opens it and its users show again.
    choose(manager_page, "Static block", "gui", "Guide")
    expect(pencil).to_have_attribute("href", guide_url)
    expect(pencil).not_to_have_attribute("aria-disabled", "true")
    expect(usage).to_be_visible()

    # Cancel brings back the saved block, also in the pencil.
    choose(manager_page, "Static block", "intro", "Intro")
    manager_page.get_by_role("link", name="Cancel").click()
    expect(pencil).to_have_attribute("href", guide_url)
    expect(usage).to_be_visible()
    expect(manager_page.locator(".ts-control .item")).to_have_text("Guide")


def test_the_search_finds_a_block_by_name_and_saving_stores_it(manager_page: Page, shop) -> None:
    for name in ("Delivery", "Garden guide", "Lamp guide", "Opening hours"):
        StaticBlock.objects.create(name=name, html=f"<p>{name}</p>")
    lights = Category.objects.create(name="Lights", slug="lights")

    manager_page.goto(f"/manage/category/{lights.id}/data")
    pencil = pencil_of(manager_page, "id_static_block_below")
    expect(pencil).to_be_hidden()

    manager_page.get_by_role("combobox", name="Static block below", exact=True).fill("guide")
    results = manager_page.get_by_role("listbox", name="Static block below", exact=True).get_by_role("option")
    expect(results).to_have_text(["Garden guide", "Lamp guide"])  # in the order of the list, by name
    results.filter(has_text="Lamp guide").click()
    expect(pencil).to_have_attribute("aria-disabled", "true")
    manager_page.get_by_role("button", name="Save", exact=True).click()

    expect(manager_page.get_by_text("Category data has been saved.")).to_be_visible()
    # Saved: now the pencil opens the block.
    expect(pencil).to_have_attribute("href", re.compile(r"/manage/static-block/\d+/data\?next="))
    lights.refresh_from_db()
    assert lights.static_block_below.name == "Lamp guide"
    assert lights.static_block_above is None


def test_after_a_rejected_save_the_text_follows_the_chosen_block(manager_page: Page, shop) -> None:
    """A rejected save shows the posted block, not the saved one; the text about the saved block's users must not show
    under it."""
    guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
    StaticBlock.objects.create(name="Intro", html="<p>Intro</p>")
    lamp = Product.objects.create(name="Lamp", slug="lamp", static_block=guide)
    Product.objects.create(name="Bulb", slug="bulb", static_block=guide)
    back = reverse("lfs_manage_product_data", kwargs={"id": lamp.id})
    manager_page.goto(back)

    choose(manager_page, "Static block", "intro", "Intro")
    manager_page.get_by_label("Slug").fill("lamp shade")
    manager_page.get_by_role("button", name="Save", exact=True).click()

    expect(manager_page.locator(".invalid-feedback")).to_be_visible()
    expect(manager_page.locator(".ts-control .item")).to_have_text("Intro")
    # Intro is still unsaved, so the pencil does not open it.
    expect(pencil_of(manager_page, "id_static_block")).to_have_attribute("aria-disabled", "true")
    expect(manager_page.get_by_text("Also used in: Bulb")).to_be_hidden()


def test_the_preview_shows_the_chosen_block_without_leaving_the_page(manager_page: Page, shop) -> None:
    """The pencil opens only the saved block; the preview shows any chosen block, also an unsaved one, in place."""
    guide = StaticBlock.objects.create(name="Guide", html="<p>Guide text</p>")
    StaticBlock.objects.create(name="Intro", html="<p>Intro text</p>")
    lamp = Product.objects.create(name="Lamp", slug="lamp", static_block=guide)
    back = reverse("lfs_manage_product_data", kwargs={"id": lamp.id})

    manager_page.goto(back)
    preview_button = (
        manager_page.locator("#id_static_block").locator("..").get_by_role("button", name="Preview Static Block")
    )
    choose(manager_page, "Static block", "intro", "Intro")
    preview_button.click()

    preview = manager_page.get_by_role("dialog")
    expect(preview.get_by_role("heading", name="Preview Static Block: Intro")).to_be_visible()
    expect(preview.get_by_text("Intro text")).to_be_visible()
    preview.get_by_role("button", name="Close").first.click()
    # Still on the page, with the unsaved choice.
    expect(manager_page).to_have_url(re.compile(re.escape(back) + "$"))
    expect(manager_page.locator(".ts-control .item")).to_have_text("Intro")

    # Nothing chosen: nothing to show.
    choose(manager_page, "Static block", "", "No static block")
    expect(preview_button).to_be_hidden()
