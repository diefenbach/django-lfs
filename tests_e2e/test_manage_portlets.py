"""A shop manager adds portlets to a page by dragging a portlet type from the palette to a place in a slot, or by
clicking it."""

import pytest
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from playwright.sync_api import Locator, Page, expect
from portlets.models import PortletAssignment, Slot
from portlets.utils import register_portlet

from lfs.core.models import Shop
from lfs.page.models import Page as ShopPage
from lfs.portlet.models import TextPortlet


@pytest.fixture
def imprint(shop: Shop) -> ShopPage:
    """A page with two text portlets in its left slot; the right slot is empty."""
    register_portlet(TextPortlet, "Text")
    left, _ = Slot.objects.get_or_create(name="Left")
    Slot.objects.get_or_create(name="Right")
    ShopPage.objects.get_or_create(pk=1, defaults={"title": "Root", "slug": "root"})
    page = ShopPage.objects.create(title="Imprint", slug="imprint", active=True)
    for position, title in enumerate(["Opening hours", "Contact"], start=1):
        PortletAssignment.objects.create(
            slot=left, content=page, portlet=TextPortlet.objects.create(title=title), position=position * 10
        )
    return page


def left_titles(page: ShopPage) -> list[str]:
    """The titles of the portlets in the page's left slot as stored, in their order."""
    assignments = PortletAssignment.objects.filter(
        content_type=ContentType.objects.get_for_model(page), content_id=page.id, slot__name="Left"
    ).order_by("position")
    return [pa.portlet.title for pa in assignments]


def left_slot(manager_page: Page) -> Locator:
    return manager_page.locator(f'.portlet-slot[data-list="{Slot.objects.get(name="Left").id}"]')


def drag_below(manager_page: Page, source: Locator, target: Locator) -> None:
    """Drags the source into the slot of the target and lets it go as soon as the slot makes room right below the
    target, as a hand watching the slot would.

    The mouse moves in small steps over the slot, because SortableJS only moves the room when it sees the pointer
    pass over the portlets, and the portlets shift while it does.
    """
    start, first = source.bounding_box(), target.bounding_box()
    assert start is not None and first is not None
    manager_page.mouse.move(start["x"] + start["width"] / 2, start["y"] + start["height"] / 2)
    manager_page.mouse.down()
    manager_page.mouse.move(first["x"] + first["width"] / 2, first["y"] + 2, steps=20)
    for edge in ["lower", "upper"] * 5:
        if target.evaluate("el => !!el.nextElementSibling?.classList.contains('portlet-tile')"):
            break
        box = target.bounding_box()
        assert box is not None
        y = box["y"] + box["height"] - 2 if edge == "lower" else box["y"] + 2
        manager_page.mouse.move(box["x"] + box["width"] / 2, y, steps=5)
    manager_page.mouse.up()


def test_manager_drags_a_portlet_type_between_two_portlets(manager_page: Page, imprint: ShopPage) -> None:
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))
    tile = manager_page.locator('.portlet-tile[data-portlet-type="textportlet"]')
    portlets = left_slot(manager_page).locator(".portlet-item")

    drag_below(manager_page, tile, portlets.first)
    dialog = manager_page.get_by_role("dialog")
    expect(dialog.get_by_label("Slot")).to_have_value(str(Slot.objects.get(name="Left").id))
    dialog.get_by_label("Title").fill("Newsletter")
    dialog.get_by_role("button", name="Save portlet").click()

    expect(left_slot(manager_page).locator(".portlet-item").nth(1)).to_contain_text("Newsletter")
    assert left_titles(imprint) == ["Opening hours", "Newsletter", "Contact"]
    expect(tile).to_be_visible()  # the palette keeps the portlet type

    manager_page.goto(reverse("lfs_page_view", kwargs={"slug": imprint.slug}))
    expect(manager_page.get_by_text("Newsletter")).to_be_visible()


def test_cancelling_a_dragged_portlet_type_adds_nothing(manager_page: Page, imprint: ShopPage) -> None:
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))

    drag_below(
        manager_page,
        manager_page.locator('.portlet-tile[data-portlet-type="textportlet"]'),
        left_slot(manager_page).locator(".portlet-item").first,
    )
    dialog = manager_page.get_by_role("dialog")
    dialog.get_by_role("button", name="Cancel").click()

    expect(dialog).to_be_hidden()
    expect(left_slot(manager_page).locator(":scope > *:not(.portlet-empty-info)")).to_have_count(2)
    assert left_titles(imprint) == ["Opening hours", "Contact"]


def test_clicking_a_portlet_type_adds_it_at_the_end(manager_page: Page, imprint: ShopPage) -> None:
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))

    manager_page.get_by_role("button", name="Text").click()
    dialog = manager_page.get_by_role("dialog")
    dialog.get_by_label("Title").fill("Newsletter")
    dialog.get_by_role("button", name="Save portlet").click()

    expect(left_slot(manager_page).locator(".portlet-item").nth(2)).to_contain_text("Newsletter")
    assert left_titles(imprint) == ["Opening hours", "Contact", "Newsletter"]
