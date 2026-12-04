"""A shop manager sorts the category tree in the management: drag & drop starts locked, is unlocked with the lock
button, and the browser remembers the choice across page loads."""

from playwright.sync_api import Locator, Page, expect

from lfs.catalog.models import Category


def category(name: str, position: int) -> Category:
    return Category.objects.create(name=name, slug=name.lower(), position=position, level=1)


YELLOW = "rgb(255, 193, 7)"  # Bootstrap's warning colour of the unlocked lock


def expect_locked(page: Page, handle: Locator) -> None:
    page.mouse.move(0, 0)  # a hovered button shows its hover colour
    lock = page.locator("#toggle-dnd")
    expect(lock.locator(".bi-lock")).to_be_visible()
    expect(lock.locator(".bi-unlock")).to_be_hidden()
    expect(lock).not_to_have_css("background-color", YELLOW)
    expect(handle).to_be_hidden()


def expect_unlocked(page: Page, handle: Locator) -> None:
    page.mouse.move(0, 0)  # a hovered button shows its hover colour
    lock = page.locator("#toggle-dnd")
    expect(lock.locator(".bi-unlock")).to_be_visible()
    expect(lock.locator(".bi-lock")).to_be_hidden()
    expect(lock).to_have_css("background-color", YELLOW)
    expect(handle).to_be_visible()


def drag_above(page: Page, source: Locator, target: Locator) -> None:
    """Drags a category to the upper edge of a target, so that it lands above it, and waits until the new order is
    saved.

    The mouse moves in steps: SortableJS only moves an item when it sees the pointer pass over the other items.
    """
    start = source.bounding_box()
    assert start is not None
    with page.expect_response("**/manage/sort-categories*") as response:
        page.mouse.move(start["x"] + start["width"] / 2, start["y"] + start["height"] / 2)
        page.mouse.down()
        end = target.bounding_box()
        assert end is not None
        page.mouse.move(end["x"] + end["width"] / 2, end["y"] + 2, steps=20)
        page.mouse.up()
    assert response.value.ok


def test_manager_unlocks_drag_and_drop_and_sorts_categories(manager_page: Page, shop) -> None:
    lights = category("Lights", position=10)
    furniture = category("Furniture", position=20)

    manager_page.goto(f"/manage/category/{lights.id}/data")
    lock = manager_page.locator("#toggle-dnd")
    furniture_handle = manager_page.locator(f"#category_{furniture.id} .drag-handle")

    # Locked at first: grey lock, no handles to drag with.
    expect_locked(manager_page, furniture_handle)

    lock.click()
    expect_unlocked(manager_page, furniture_handle)

    drag_above(manager_page, furniture_handle, manager_page.locator(f"#category_{lights.id}"))
    assert list(Category.objects.order_by("position").values_list("name", flat=True)) == ["Furniture", "Lights"]

    # The browser remembers the choice, in both directions.
    manager_page.reload()
    expect_unlocked(manager_page, furniture_handle)

    lock.click()
    manager_page.reload()
    expect_locked(manager_page, furniture_handle)
