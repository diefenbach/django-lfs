"""A shop manager assigns a product to categories in the categories tab: the chosen categories show as chips with
their path above a tree whose branches are collapsed unless they hold a chosen category, and a filter finds a
category by name."""

from playwright.sync_api import Page, expect

from lfs.catalog.models import Category, Product


def test_manager_assigns_categories_with_chips_tree_and_filter(manager_page: Page, shop) -> None:
    garden = Category.objects.create(name="Garden", slug="garden", position=10)
    interior = Category.objects.create(name="Interior", slug="interior", position=20)
    fences = Category.objects.create(name="Fences", slug="fences", parent=garden)
    wooden = Category.objects.create(name="Wooden", slug="wooden", parent=fences)
    lamps = Category.objects.create(name="Lamps", slug="lamps", parent=interior)
    product = Product.objects.create(name="Picket", slug="picket", active=True)
    product.categories.add(wooden)

    manager_page.goto(f"/manage/product/{product.id}/categories/")
    chips = manager_page.locator("[data-category-chips]")
    pill = manager_page.locator(".lfs-action-bar")

    # The chosen category is a chip with its path; its branch is open, the other one collapsed.
    expect(chips).to_have_text("Garden › Fences › Wooden")
    expect(manager_page.get_by_label("Wooden")).to_be_visible()
    expect(manager_page.get_by_label("Lamps")).to_be_hidden()

    # The filter finds a category in a collapsed branch and shows it with its parents.
    manager_page.get_by_label("Filter categories").fill("lam")
    expect(manager_page.get_by_label("Lamps")).to_be_visible()
    expect(manager_page.get_by_label("Interior")).to_be_visible()
    expect(manager_page.get_by_label("Garden")).to_be_hidden()

    # The chip's × unchecks its category, checking adds a chip; both are changes to save. Cancel restores the
    # stored choice.
    expect(pill).to_be_hidden()
    chips.get_by_role("button", name="Remove").click()
    expect(manager_page.get_by_label("Wooden")).not_to_be_checked()
    expect(pill).to_be_visible()
    manager_page.get_by_label("Lamps").check()
    expect(chips).to_have_text("Interior › Lamps")
    pill.get_by_role("button", name="Cancel").click()
    expect(chips).to_have_text("Garden › Fences › Wooden")
    expect(manager_page.get_by_label("Lamps")).not_to_be_checked()
    expect(manager_page.get_by_label("Garden")).to_be_visible()

    # Saving stores what is checked.
    manager_page.get_by_label("Filter categories").fill("lam")
    manager_page.get_by_label("Lamps").check()
    pill.get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.get_by_text("Categories have been saved.")).to_be_visible()
    assert set(product.categories.all()) == {wooden, lamps}
