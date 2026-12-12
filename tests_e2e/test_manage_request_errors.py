"""A request of the management that fails (an error answer of the server, or no answer at all) tells the manager so,
and leaves the page showing what is stored, instead of failing silently."""

from playwright.sync_api import Locator, Page, expect

from lfs.core.models import Action, ActionGroup
from lfs.discounts.models import Discount

FAILED = "The request failed. Please try again."


def fail_with_500(page: Page, url: str) -> None:
    """Let every request to ``url`` be answered with a server error."""
    page.route(url, lambda route: route.fulfill(status=500, body="Server Error"))


def drag_below(page: Page, source: Locator, target: Locator) -> None:
    """Drag an action to the lower edge of a target, so that it lands below it.

    The mouse moves in steps: SortableJS only moves an item when it sees the pointer pass over the other items.
    """
    start = source.bounding_box()
    end = target.bounding_box()
    assert start is not None and end is not None
    page.mouse.move(start["x"] + start["width"] / 2, start["y"] + start["height"] / 2)
    page.mouse.down()
    page.mouse.move(end["x"] + end["width"] / 2, end["y"] + end["height"] - 2, steps=20)
    page.mouse.up()


def test_sorting_actions_that_fails_says_so_and_shows_the_stored_order_again(manager_page: Page, shop) -> None:
    top = ActionGroup.objects.create(name="Top")
    Action.objects.create(title="Imprint", link="/imprint", active=True, group=top, position=10)
    Action.objects.create(title="Contact", link="/contact", active=True, group=top, position=20)
    manager_page.goto("/manage/actions/")
    fail_with_500(manager_page, "**/manage/actions/sort")
    links = manager_page.locator(f'.action-group[data-list="{top.id}"] .action-item')

    drag_below(manager_page, links.nth(0), links.nth(1))

    expect(manager_page.get_by_role("alert").filter(has_text=FAILED)).to_be_visible()
    expect(links).to_have_text(["Imprint", "Contact"])
    assert list(top.actions.order_by("position").values_list("title", flat=True)) == ["Imprint", "Contact"]


def test_adding_a_criterion_that_fails_says_so_and_keeps_the_empty_list(manager_page: Page, shop) -> None:
    summer = Discount.objects.create(name="Summer sale", value=10.0)
    manager_page.goto(f"/manage/discount/{summer.id}/criteria")
    fail_with_500(manager_page, "**/manage/add-criterion*")

    manager_page.get_by_role("button", name="Add criterion").click()

    expect(manager_page.get_by_role("alert").filter(has_text=FAILED)).to_be_visible()
    expect(manager_page.get_by_text("No criteria defined yet")).to_be_visible()


def test_a_dialog_that_cannot_be_loaded_says_so(manager_page: Page, shop) -> None:
    """No answer at all, as when the connection is lost: the click would otherwise do nothing."""
    top = ActionGroup.objects.create(name="Top")
    Action.objects.create(title="Imprint", link="/imprint", active=True, group=top, position=10)
    manager_page.goto("/manage/actions/")
    manager_page.route("**/manage/action/add", lambda route: route.abort())

    manager_page.get_by_role("button", name="Add action").click()

    expect(manager_page.get_by_role("alert").filter(has_text=FAILED)).to_be_visible()
    expect(manager_page.get_by_role("dialog")).to_have_count(0)
