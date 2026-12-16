"""A shop manager works with categories in the management: sorts the tree (drag & drop starts locked, is unlocked
with the lock button, and the browser remembers the choice across page loads) and edits a category's data."""

from collections.abc import Callable

from playwright.sync_api import Locator, Page, Response, Route, expect

from lfs.catalog.models import Category
from tests_e2e.test_manage_product_lists import IMAGE_BROWSER, answer_and_wait_for_the_swap


def category(name: str, position: int) -> Category:
    return Category.objects.create(name=name, slug=name.lower(), position=position, level=1)


SORT_URL = "**/manage/sort-categories*"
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


# SortableJS lets moved items slide into their new place (`animation` in categories.js) and marks them with the
# property `animated` meanwhile.
TREE_IS_STILL = "() => ![...document.querySelectorAll('#level-1 li')].some(li => li.animated)"


def drag_to_upper_edge(page: Page, source: Locator, target: Locator) -> None:
    """Drags a category by its handle to the upper edge of a target, so that it lands above it (see
    `move_to_upper_edge`)."""
    move_to_upper_edge(page, source, target)
    page.mouse.up()


def move_to_upper_edge(page: Page, source: Locator, target: Locator) -> None:
    """Moves a category by its handle to the upper edge of a target, without dropping it yet.

    The mouse moves in steps, because SortableJS only moves an item when it sees the pointer pass over the other
    items, and like a hand it waits after each step until the tree stands still: SortableJS ignores the pointer over
    an item that is still sliding. Without the wait a busy machine sent the last steps while the target was still
    sliding, and the category stayed among the target's children it had passed on the way.
    """
    start = source.bounding_box()
    assert start is not None
    x, y = start["x"] + start["width"] / 2, start["y"] + start["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    end = target.bounding_box()
    assert end is not None
    steps = 20
    dx, dy = (end["x"] + end["width"] / 2 - x) / steps, (end["y"] + 2 - y) / steps
    for step in range(1, steps + 1):
        page.wait_for_function(TREE_IS_STILL)
        page.mouse.move(x + dx * step, y + dy * step)


def drag_above(page: Page, source: Locator, target: Locator) -> None:
    """Drags a category above a target (see `drag_to_upper_edge`) and waits until the new order is saved."""
    with page.expect_response("**/manage/sort-categories*") as response:
        drag_to_upper_edge(page, source, target)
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


def garden_tree() -> tuple[Category, Category, Category, Category]:
    """Garden with Tools (with Spades) and Plants, and Kitchen beside Garden."""
    garden = category("Garden", position=10)
    kitchen = category("Kitchen", position=20)
    tools = Category.objects.create(name="Tools", slug="tools", parent=garden, position=10, level=2)
    plants = Category.objects.create(name="Plants", slug="plants", parent=garden, position=20, level=2)
    Category.objects.create(name="Spades", slug="spades", parent=tools, position=10, level=3)
    return garden, kitchen, tools, plants


def parents() -> dict[str, str | None]:
    return {c.name: c.parent.name if c.parent else None for c in Category.objects.select_related("parent")}


def test_a_category_without_children_offers_a_drop_area_for_one(manager_page: Page, shop) -> None:
    """A category becomes the first child of another by being dropped into its empty list of children; that list
    stays open and has a height while drag & drop is unlocked, also after collapsing all. (Dragging itself is
    SortableJS's job; with the tree shifting under the pointer it cannot be replayed reliably here.)"""
    garden, kitchen, tools, plants = garden_tree()
    manager_page.goto(f"/manage/category/{kitchen.id}/data")
    drop_area = manager_page.locator(f"#category_{plants.id} > ul")
    manager_page.locator("#toggle-dnd").click()
    manager_page.locator("#collapse-all").click()
    manager_page.locator(f"#category_{garden.id} > .item-content .toggle-btn").click()

    expect(drop_area).to_be_visible()
    assert drop_area.bounding_box()["height"] >= 16
    # A list with children still collapses.
    expect(manager_page.locator(f"#category_{tools.id} > ul")).to_be_hidden()

    # Locked, nothing can be dropped: no gaps in the tree.
    manager_page.locator("#toggle-dnd").click()
    expect(drop_area).to_have_css("min-height", "0px")


def test_search_results_cannot_be_sorted(manager_page: Page, shop) -> None:
    """Search results are a flat list without the parents; sorting them would make every result a top-level
    category."""
    garden, kitchen, tools, plants = garden_tree()
    manager_page.goto(f"/manage/category/{garden.id}/data")
    manager_page.locator("#toggle-dnd").click()
    manager_page.goto(f"/manage/category/{plants.id}/data?q=s")

    expect(manager_page.locator(f"#category_{tools.id}")).to_be_visible()
    expect(manager_page.locator(".drag-handle").first).to_be_hidden()
    expect(manager_page.locator("#toggle-dnd")).to_be_hidden()
    assert parents() == {"Garden": None, "Kitchen": None, "Tools": "Garden", "Plants": "Garden", "Spades": "Tools"}


def test_the_tree_can_be_sorted_again_after_a_search(manager_page: Page, shop) -> None:
    garden, kitchen, tools, plants = garden_tree()
    manager_page.goto(f"/manage/category/{garden.id}/data")
    manager_page.locator("#toggle-dnd").click()
    search = manager_page.get_by_role("searchbox", name="Search categories")

    search.fill("s")
    expect(manager_page.locator(f"#category_{garden.id}")).to_be_hidden()
    expect(manager_page.locator("#toggle-dnd")).to_be_hidden()
    expect(manager_page.locator(f"#category_{tools.id} .drag-handle")).to_be_hidden()

    search.fill("")
    expect(manager_page.locator(f"#category_{garden.id}")).to_be_visible()
    expect(manager_page.locator("#toggle-dnd")).to_be_visible()
    drag_above(
        manager_page,
        manager_page.locator(f"#category_{kitchen.id} .drag-handle"),
        manager_page.locator(f"#category_{garden.id}"),
    )
    assert list(Category.objects.filter(parent=None).order_by("position").values_list("name", flat=True)) == [
        "Kitchen",
        "Garden",
    ]


def test_sorting_reports_that_it_was_saved(manager_page: Page, shop) -> None:
    lights = category("Lights", position=10)
    furniture = category("Furniture", position=20)
    manager_page.goto(f"/manage/category/{lights.id}/data")
    manager_page.locator("#toggle-dnd").click()

    drag_above(
        manager_page,
        manager_page.locator(f"#category_{furniture.id} .drag-handle"),
        manager_page.locator(f"#category_{lights.id}"),
    )
    expect(manager_page.get_by_text("The categories have been sorted.")).to_be_visible()


def test_a_drag_goes_on_while_the_page_swaps_in_something_else(manager_page: Page, shop) -> None:
    """Every management page loads the image browser of the text editor once it is shown. Each swap of htmx set the
    tree up anew, which broke off a drag started before that answer came: the category was not sorted."""
    lights = category("Lights", position=10)
    furniture = category("Furniture", position=20)
    held: list[Route] = []
    manager_page.route(IMAGE_BROWSER, lambda route: held.append(route))
    manager_page.goto(f"/manage/category/{lights.id}/data")
    manager_page.locator("#toggle-dnd").click()

    move_to_upper_edge(
        manager_page,
        manager_page.locator(f"#category_{furniture.id} .drag-handle"),
        manager_page.locator(f"#category_{lights.id}"),
    )
    assert len(held) == 1
    answer_and_wait_for_the_swap(manager_page, held[0])
    with manager_page.expect_response(SORT_URL):
        manager_page.mouse.up()

    assert list(Category.objects.order_by("position").values_list("name", flat=True)) == ["Furniture", "Lights"]


def test_sorting_that_fails_says_so_and_shows_the_stored_tree_again(manager_page: Page, shop) -> None:
    lights = category("Lights", position=10)
    furniture = category("Furniture", position=20)
    manager_page.goto(f"/manage/category/{lights.id}/data")
    manager_page.locator("#toggle-dnd").click()
    manager_page.route("**/manage/sort-categories*", lambda route: route.fulfill(status=500, body="Server Error"))
    items = manager_page.locator("#level-1 > li .category-link")

    drag_to_upper_edge(
        manager_page,
        manager_page.locator(f"#category_{furniture.id} .drag-handle"),
        manager_page.locator(f"#category_{lights.id}"),
    )

    expect(manager_page.get_by_text("The categories could not be sorted.")).to_be_visible()
    expect(items).to_have_text(["Lights", "Furniture"])
    # The tree from the server can be sorted again.
    manager_page.unroute("**/manage/sort-categories*")
    drag_above(
        manager_page,
        manager_page.locator(f"#category_{furniture.id} .drag-handle"),
        manager_page.locator(f"#category_{lights.id}"),
    )
    assert list(Category.objects.order_by("position").values_list("name", flat=True)) == ["Furniture", "Lights"]


def test_save_button_floats_at_bottom_of_screen_while_editing_category_data(manager_page: Page, shop) -> None:
    """The data form is taller than the screen; the save button stays reachable without scrolling to its end."""
    decking = Category.objects.create(name="Decking", slug="decking")
    manager_page.set_viewport_size({"width": 1280, "height": 720})
    manager_page.goto(f"/manage/category/{decking.id}/data")
    manager_page.get_by_label("Name").fill("Terrace decking")
    save = manager_page.get_by_role("button", name="Save", exact=True)

    expect(save).to_be_in_viewport()
    # Above the fixed footer, which would otherwise cover it.
    footer_top = manager_page.locator("footer").bounding_box()["y"]
    assert save.bounding_box()["y"] + save.bounding_box()["height"] <= footer_top

    save.click()
    expect(manager_page.get_by_label("Name")).to_have_value("Terrace decking")
    decking.refresh_from_db()
    assert decking.name == "Terrace decking"


def test_cancel_resets_the_category_data_to_the_stored_values(manager_page: Page, shop) -> None:
    """Cancel discards what the manager typed, also in the text editor, and saves nothing."""
    decking = Category.objects.create(name="Decking", slug="decking", description="<p>Hard wood.</p>")
    manager_page.goto(f"/manage/category/{decking.id}/data")
    editor = manager_page.frame_locator("#id_description_ifr").locator("body")
    expect(editor).to_have_text("Hard wood.")

    manager_page.get_by_label("Name").fill("Terrace decking")
    editor.click()
    editor.press("ControlOrMeta+a")
    editor.press_sequentially("Soft wood.")
    manager_page.get_by_role("link", name="Cancel").click()

    expect(manager_page.get_by_label("Name")).to_have_value("Decking")
    expect(editor).to_have_text("Hard wood.")
    decking.refresh_from_db()
    assert (decking.name, decking.description) == ("Decking", "<p>Hard wood.</p>")


def test_header_adds_and_deletes_categories(manager_page: Page, shop) -> None:
    """Adding a top category, adding a subcategory and deleting are header buttons like on every other page."""
    decking = Category.objects.create(name="Decking", slug="decking")
    manager_page.goto(f"/manage/category/{decking.id}/data")

    expect(manager_page.get_by_role("link", name="View in shop")).to_be_visible()
    expect(manager_page.get_by_role("button", name="Add Top Category")).to_be_visible()
    manager_page.get_by_role("button", name="Add Category", exact=True).click()
    expect(manager_page.get_by_role("dialog")).to_contain_text("Add subcategory to “Decking”")

    manager_page.keyboard.press("Escape")
    manager_page.get_by_role("button", name="Delete Category").click()
    expect(manager_page.get_by_role("dialog").get_by_text("Decking", exact=True)).to_be_visible()


def test_deleting_a_category_with_the_choice_to_delete_its_subcategories_deletes_them(manager_page: Page, shop) -> None:
    """The choice sits outside the dialog's form and is tied to it by its form attribute: if that were lost, the
    browser would not post it and the subcategories would be moved instead of deleted."""
    decking = Category.objects.create(name="Decking", slug="decking", level=1)
    boards = Category.objects.create(name="Boards", slug="boards", parent=decking, level=2)
    Category.objects.create(name="Screws", slug="screws", parent=boards, level=3)
    manager_page.goto(f"/manage/category/{decking.id}/data")

    manager_page.get_by_role("button", name="Delete Category").click()
    dialog = manager_page.get_by_role("dialog")
    expect(dialog.get_by_label("Move subcategories up one level (to the top level)")).to_be_checked()
    dialog.get_by_label("Delete subcategories as well").check()
    dialog.get_by_role("button", name="Delete Category").click()

    expect(manager_page.get_by_text("Category has been deleted.")).to_be_visible()
    assert not Category.objects.exists()


def test_view_and_seo_tabs_have_the_save_pill_with_cancel(manager_page: Page, shop) -> None:
    """Every form tab of a category saves and cancels from the same pill at the bottom of the screen."""
    decking = Category.objects.create(name="Decking", slug="decking", meta_title="Old title")

    manager_page.goto(f"/manage/category/{decking.id}/view")
    pill = manager_page.locator(".lfs-action-bar")
    show_all = manager_page.get_by_label("Show all products")  # on by default
    show_all.uncheck()
    expect(pill.get_by_role("button", name="Save", exact=True)).to_be_visible()
    pill.get_by_role("link", name="Cancel").click()
    expect(show_all).to_be_checked()

    manager_page.goto(f"/manage/category/{decking.id}/seo")
    title = manager_page.get_by_label("Meta title")
    title.fill("New title")
    pill.get_by_role("link", name="Cancel").click()
    expect(title).to_have_value("Old title")
    title.fill("New title")
    pill.get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.get_by_text("SEO data has been saved.")).to_be_visible()
    decking.refresh_from_db()
    assert decking.meta_title == "New title"


def wait_until(page: Page, condition: Callable[[], bool]) -> None:
    """Lets the page work until ``condition`` holds, for five seconds at most."""
    for _ in range(50):
        if condition():
            return
        page.wait_for_timeout(100)
    assert condition()


def test_a_second_sort_waits_for_the_first_to_be_stored(manager_page: Page, shop) -> None:
    """Each sort sends the whole tree; sent at once, a slow first request could be stored after the second and bring
    back the older order. The second is sent only when the first has its answer."""
    lights = category("Lights", position=10)
    furniture = category("Furniture", position=20)
    beds = category("Beds", position=30)
    manager_page.goto(f"/manage/category/{lights.id}/data")
    manager_page.locator("#toggle-dnd").click()
    held: list[Route] = []
    answers: list[Response] = []
    manager_page.route(SORT_URL, lambda route: held.append(route))
    manager_page.on(
        "response", lambda response: answers.append(response) if "sort-categories" in response.url else None
    )

    with manager_page.expect_request(SORT_URL):
        drag_to_upper_edge(
            manager_page,
            manager_page.locator(f"#category_{furniture.id} .drag-handle"),
            manager_page.locator(f"#category_{lights.id}"),
        )
    drag_to_upper_edge(
        manager_page,
        manager_page.locator(f"#category_{beds.id} .drag-handle"),
        manager_page.locator(f"#category_{furniture.id}"),
    )
    manager_page.wait_for_timeout(1500)  # sorting sends half a second after the drop

    assert len(held) == 1
    held[0].continue_()
    wait_until(manager_page, lambda: len(held) == 2)
    held[1].continue_()
    wait_until(manager_page, lambda: len(answers) == 2)
    assert [answer.ok for answer in answers] == [True, True]
    assert list(Category.objects.order_by("position").values_list("name", flat=True)) == ["Beds", "Furniture", "Lights"]
