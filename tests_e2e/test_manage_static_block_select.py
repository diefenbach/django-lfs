"""A shop manager chooses the static block of a product or category in a select with a search by block name. The
pencil beside it opens the chosen block for editing, also before the choice is saved, and the "Also used in" text
below names the other users of the saved block only while that block is chosen."""

from django.urls import reverse
from playwright.sync_api import Page, expect

from lfs.catalog.models import Category, Product, StaticBlock


def choose(page: Page, label: str, search: str, block: str) -> None:
    """Types ``search`` into the static block select labelled ``label`` and picks ``block`` from the results."""
    page.get_by_role("combobox", name=label, exact=True).fill(search)
    page.get_by_role("listbox", name=label, exact=True).get_by_role("option", name=block, exact=True).click()


def test_the_pencil_follows_the_chosen_static_block(manager_page: Page, shop) -> None:
    guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
    intro = StaticBlock.objects.create(name="Intro", html="<p>Intro</p>")
    lamp = Product.objects.create(name="Lamp", slug="lamp", static_block=guide)
    Product.objects.create(name="Bulb", slug="bulb", static_block=guide)
    back = reverse("lfs_manage_product_data", kwargs={"id": lamp.id})

    manager_page.goto(back)
    # By title: without a block to open the pencil has no href, and so no role of a link.
    pencil = manager_page.get_by_title("Edit static block")
    usage = manager_page.get_by_text("Also used in: Bulb")
    expect(pencil).to_have_attribute("href", f"/manage/static-block/{guide.id}/data?next={back}")
    expect(usage).to_be_visible()

    # Another block: the pencil opens it, the text about the saved block's users goes away.
    choose(manager_page, "Static block", "intro", "Intro")
    expect(pencil).to_have_attribute("href", f"/manage/static-block/{intro.id}/data?next={back}")
    expect(usage).to_be_hidden()

    # No block: there is nothing to open.
    choose(manager_page, "Static block", "", "No static block")
    expect(pencil).to_be_hidden()

    # The saved block again: its users show again.
    choose(manager_page, "Static block", "gui", "Guide")
    expect(pencil).to_have_attribute("href", f"/manage/static-block/{guide.id}/data?next={back}")
    expect(usage).to_be_visible()

    # Cancel brings back the saved block, also in the pencil.
    choose(manager_page, "Static block", "intro", "Intro")
    manager_page.get_by_role("link", name="Cancel").click()
    expect(pencil).to_have_attribute("href", f"/manage/static-block/{guide.id}/data?next={back}")
    expect(usage).to_be_visible()
    expect(manager_page.locator(".ts-control .item")).to_have_text("Guide")


def test_the_search_finds_a_block_by_name_and_saving_stores_it(manager_page: Page, shop) -> None:
    for name in ("Delivery", "Garden guide", "Lamp guide", "Opening hours"):
        StaticBlock.objects.create(name=name, html=f"<p>{name}</p>")
    lights = Category.objects.create(name="Lights", slug="lights")

    manager_page.goto(f"/manage/category/{lights.id}/data")
    pencil = manager_page.locator("#id_static_block_below").locator("..").get_by_title("Edit static block")
    expect(pencil).to_be_hidden()

    manager_page.get_by_role("combobox", name="Static block Below", exact=True).fill("guide")
    results = manager_page.get_by_role("listbox", name="Static block Below", exact=True).get_by_role("option")
    expect(results).to_have_text(["Garden guide", "Lamp guide"])  # in the order of the list, by name
    results.filter(has_text="Lamp guide").click()
    expect(pencil).to_be_visible()
    manager_page.get_by_role("button", name="Save", exact=True).click()

    expect(manager_page.get_by_text("Category data has been saved.")).to_be_visible()
    lights.refresh_from_db()
    assert lights.static_block_below.name == "Lamp guide"
    assert lights.static_block_above is None


def test_after_a_rejected_save_the_text_follows_the_chosen_block(manager_page: Page, shop) -> None:
    """A rejected save shows the posted block, not the saved one; the text about the saved block's users must not show
    under it."""
    guide = StaticBlock.objects.create(name="Guide", html="<p>Guide</p>")
    intro = StaticBlock.objects.create(name="Intro", html="<p>Intro</p>")
    lamp = Product.objects.create(name="Lamp", slug="lamp", static_block=guide)
    Product.objects.create(name="Bulb", slug="bulb", static_block=guide)
    back = reverse("lfs_manage_product_data", kwargs={"id": lamp.id})
    manager_page.goto(back)

    choose(manager_page, "Static block", "intro", "Intro")
    manager_page.get_by_label("Slug").fill("lamp shade")
    manager_page.get_by_role("button", name="Save", exact=True).click()

    expect(manager_page.locator(".invalid-feedback")).to_be_visible()
    expect(manager_page.locator(".ts-control .item")).to_have_text("Intro")
    expect(manager_page.get_by_title("Edit static block")).to_have_attribute(
        "href", f"/manage/static-block/{intro.id}/data?next={back}"
    )
    expect(manager_page.get_by_text("Also used in: Bulb")).to_be_hidden()
