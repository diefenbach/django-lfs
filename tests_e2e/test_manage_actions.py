"""A shop manager adds, edits, deletes and sorts actions (the shop's navigation links) in the management interface."""

from collections.abc import Callable

import pytest
from playwright.sync_api import Locator, Page, expect

from lfs.core.models import Action, ActionGroup


@pytest.fixture
def top(shop) -> ActionGroup:
    """The action group for the links at the top of the shop."""
    return ActionGroup.objects.create(name="Top")


@pytest.fixture
def footer(shop) -> ActionGroup:
    """The action group for the links in the footer of the shop."""
    return ActionGroup.objects.create(name="Footer")


@pytest.fixture
def new_action(top: ActionGroup) -> Callable[..., Action]:
    """Creates an active action, by default in the top group."""

    def create(title: str, group: ActionGroup = top, position: int = 10) -> Action:
        return Action.objects.create(
            title=title,
            link=f"/{title.lower()}",
            active=True,
            group=group,
            position=position,
        )

    return create


def group_list(page: Page, group: ActionGroup) -> Locator:
    """The list of a group's actions in the sidebar, into which actions are dragged."""
    return page.locator(f'.action-group[data-list="{group.id}"]')


def titles_in(group: ActionGroup) -> list[str]:
    """The titles of a group's actions as stored, in their order."""
    return list(group.actions.order_by("position").values_list("title", flat=True))


def drag(page: Page, source: Locator, target: Locator) -> None:
    """Drags an action to the lower edge of a target, so that it lands below it, and waits until the new order is
    saved.

    The mouse moves in steps: SortableJS only moves an item when it sees the pointer pass over the other items.
    """
    start = source.bounding_box()
    assert start is not None
    with page.expect_response("**/manage/actions/sort") as response:
        page.mouse.move(start["x"] + start["width"] / 2, start["y"] + start["height"] / 2)
        page.mouse.down()
        end = target.bounding_box()
        assert end is not None
        page.mouse.move(end["x"] + end["width"] / 2, end["y"] + end["height"] - 2, steps=20)
        page.mouse.up()
    assert response.value.ok


def test_manager_adds_action(manager_page: Page, new_action, top: ActionGroup, footer: ActionGroup) -> None:
    new_action("Imprint")

    manager_page.goto("/manage/actions/")
    manager_page.get_by_role("button", name="Add action").click()
    dialog = manager_page.get_by_role("dialog")
    dialog.get_by_label("Title").fill("Contact")
    dialog.get_by_label("Link").fill("/contact")
    dialog.get_by_label("Group").select_option(label="Footer")
    dialog.get_by_role("button", name="Add Action").click()

    expect(group_list(manager_page, footer).get_by_role("link", name="Contact")).to_be_visible()
    action = Action.objects.get(title="Contact")
    assert action.link == "/contact"
    assert action.group == footer


def test_manager_edits_action(manager_page: Page, new_action) -> None:
    action = new_action("Imprint")

    manager_page.goto(f"/manage/action/{action.id}/data")
    manager_page.get_by_label("Title").fill("Legal notice")
    manager_page.get_by_role("textbox", name="Link").fill("/legal-notice")
    manager_page.get_by_role("button", name="Save").click()

    expect(manager_page.get_by_role("complementary").get_by_role("link", name="Legal notice")).to_be_visible()
    action.refresh_from_db()
    assert (action.title, action.link) == ("Legal notice", "/legal-notice")


def test_manager_deletes_action(manager_page: Page, new_action) -> None:
    action = new_action("Imprint")
    new_action("Contact", position=20)

    manager_page.goto(f"/manage/action/{action.id}/data")
    manager_page.get_by_role("button", name="Delete action").click()
    manager_page.get_by_role("dialog").get_by_role("button", name="Delete Action").click()

    sidebar = manager_page.get_by_role("complementary")
    expect(sidebar.get_by_role("link", name="Contact")).to_be_visible()
    expect(sidebar.get_by_role("link", name="Imprint")).to_have_count(0)
    assert not Action.objects.filter(pk=action.pk).exists()


def test_manager_reorders_actions_within_group(manager_page: Page, new_action, top: ActionGroup) -> None:
    new_action("Imprint", position=10)
    new_action("Contact", position=20)
    new_action("Privacy", position=30)

    manager_page.goto("/manage/actions/")
    sidebar = manager_page.get_by_role("complementary")
    drag(
        manager_page,
        sidebar.get_by_role("link", name="Imprint"),
        sidebar.get_by_role("link", name="Contact"),
    )

    assert titles_in(top) == ["Contact", "Imprint", "Privacy"]


def test_manager_moves_action_into_empty_group(
    manager_page: Page, new_action, top: ActionGroup, footer: ActionGroup
) -> None:
    new_action("Imprint")
    new_action("Contact", position=20)

    manager_page.goto("/manage/actions/")
    imprint = manager_page.get_by_role("complementary").get_by_role("link", name="Imprint")
    drag(manager_page, imprint, group_list(manager_page, footer))

    expect(group_list(manager_page, footer).get_by_role("link", name="Imprint")).to_be_visible()
    assert titles_in(footer) == ["Imprint"]
    assert titles_in(top) == ["Contact"]


def test_manager_moves_action_into_group_with_actions(
    manager_page: Page, new_action, top: ActionGroup, footer: ActionGroup
) -> None:
    new_action("Imprint")
    new_action("Contact", group=footer)

    manager_page.goto("/manage/actions/")
    sidebar = manager_page.get_by_role("complementary")
    drag(
        manager_page,
        sidebar.get_by_role("link", name="Imprint"),
        sidebar.get_by_role("link", name="Contact"),
    )

    expect(group_list(manager_page, footer).get_by_role("link", name="Imprint")).to_be_visible()
    assert titles_in(footer) == ["Contact", "Imprint"]
    assert titles_in(top) == []


def test_searching_the_sidebar_leaves_the_form_unchanged(manager_page: Page, new_action) -> None:
    """The search keeps its text in a hidden field of the form, so that saving stays on the results; that is no
    change of the action and must not show the save pill or ask before leaving."""
    imprint = new_action("Imprint")
    new_action("Contact")
    manager_page.goto(f"/manage/action/{imprint.id}/data")
    sidebar = manager_page.get_by_role("complementary")

    sidebar.get_by_role("searchbox").fill("Imp")
    expect(sidebar.get_by_role("link", name="Contact")).to_be_hidden()
    expect(manager_page.locator("#search-query")).to_have_value("Imp")

    expect(manager_page.locator(".lfs-action-bar")).to_be_hidden()
    manager_page.get_by_label("Title").fill("Legal notice")
    manager_page.get_by_label("Title").fill("Imprint")
    expect(manager_page.locator(".lfs-action-bar")).to_be_hidden()
