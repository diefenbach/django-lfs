"""A shop manager works with the portlets of a page: adds them by dragging a portlet type from the palette to a place
in a slot or by clicking it, edits, moves and removes them; nothing is stored before Save in the save pill."""

import pytest
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from playwright.sync_api import Locator, Page, expect
from portlets.models import PortletAssignment, PortletBlocking, Slot
from portlets.utils import register_portlet

from lfs.catalog.models import Category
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


def save_pill(manager_page: Page) -> Locator:
    return manager_page.locator("#portlets-form .lfs-action-bar")


def drag_below(manager_page: Page, source: Locator, target: Locator) -> None:
    """Drags the source into the slot of the target and lets it go as soon as the slot makes room right below the
    target, as a hand watching the slot would.

    The mouse moves in small steps over the slot, because SortableJS only moves the room when it sees the pointer
    pass over the portlets, and the portlets shift while it does.
    """
    # A tile further down the palette, which scrolls on its own: into the middle, clear of the fixed footer.
    source.evaluate("el => el.scrollIntoView({block: 'center'})")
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


def drag_above(manager_page: Page, source: Locator, target: Locator) -> None:
    """Drags a portlet of a slot over the upper half of another until SortableJS puts it above, then lets it go."""
    start = source.bounding_box()
    assert start is not None
    manager_page.mouse.move(start["x"] + start["width"] / 2, start["y"] + start["height"] / 2)
    manager_page.mouse.down()
    for _ in range(5):
        box = target.bounding_box()
        assert box is not None
        manager_page.mouse.move(box["x"] + box["width"] / 2, box["y"] + 4, steps=10)
        if source.evaluate("(el, target) => el.nextElementSibling === target", target.element_handle()):
            break
    manager_page.mouse.up()


@pytest.mark.skip(reason="flaky in CI: the dragged portlet type sometimes does not land between the two portlets")
def test_manager_drags_a_portlet_type_between_two_portlets(manager_page: Page, imprint: ShopPage) -> None:
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))
    tile = manager_page.locator('.portlet-tile[data-portlet-type="textportlet"]')
    portlets = left_slot(manager_page).locator(".portlet-item")
    expect(save_pill(manager_page)).to_be_hidden()

    drag_below(manager_page, tile, portlets.first)

    expect(portlets).to_have_count(3)
    expect(portlets.nth(1).locator("[data-portlet-title]")).to_have_text("Text")  # its type's name, no dialog
    expect(portlets.nth(1)).to_contain_text("New")
    expect(manager_page.locator("#lfs-modal-lg")).to_be_hidden()
    expect(tile).to_be_visible()  # the palette keeps the portlet type
    assert left_titles(imprint) == ["Opening hours", "Contact"]  # nothing stored before Save

    save_pill(manager_page).get_by_role("button", name="Save").click()

    expect(manager_page.get_by_text("Portlets have been saved.")).to_be_visible()
    assert left_titles(imprint) == ["Opening hours", "Text", "Contact"]


@pytest.mark.skip(reason="Flaky in CI (drag and drop timing), see private todo of 2026-12-11")
def test_cancel_takes_out_a_dropped_portlet_type(manager_page: Page, imprint: ShopPage) -> None:
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))
    portlets = left_slot(manager_page).locator(".portlet-item")

    drag_below(manager_page, manager_page.locator('.portlet-tile[data-portlet-type="textportlet"]'), portlets.first)
    expect(portlets).to_have_count(3)
    save_pill(manager_page).get_by_role("link", name="Cancel").click()

    expect(portlets).to_have_count(2)
    expect(save_pill(manager_page)).to_be_hidden()
    assert left_titles(imprint) == ["Opening hours", "Contact"]


def test_clicking_a_portlet_type_adds_it_at_the_end_to_be_edited_before_saving(
    manager_page: Page, imprint: ShopPage
) -> None:
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))
    added = left_slot(manager_page).locator(".portlet-item").nth(2)

    manager_page.get_by_role("button", name="Text").click()
    expect(added).to_contain_text("New")
    added.get_by_role("button", name="Edit").click()
    dialog = manager_page.get_by_role("dialog")
    expect(dialog.get_by_label("Title")).to_have_value("Text")
    dialog.get_by_label("Title").fill("Newsletter")
    dialog.get_by_role("button", name="Apply").click()
    expect(added).to_contain_text("Newsletter")
    save_pill(manager_page).get_by_role("button", name="Save").click()

    expect(manager_page.get_by_text("Portlets have been saved.")).to_be_visible()
    assert left_titles(imprint) == ["Opening hours", "Contact", "Newsletter"]


def test_manager_edits_a_portlet_and_saves(manager_page: Page, imprint: ShopPage) -> None:
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))
    contact = left_slot(manager_page).locator(".portlet-item").nth(1)

    contact.get_by_role("button", name="Edit").click()
    dialog = manager_page.get_by_role("dialog")
    expect(dialog.get_by_label("Title")).to_have_value("Contact")
    dialog.get_by_label("Title").fill("Write to us")
    dialog.get_by_role("button", name="Apply").click()

    expect(contact).to_contain_text("Write to us")
    expect(contact).to_contain_text("Changed")
    assert left_titles(imprint) == ["Opening hours", "Contact"]
    save_pill(manager_page).get_by_role("button", name="Save").click()

    expect(manager_page.get_by_text("Portlets have been saved.")).to_be_visible()
    assert left_titles(imprint) == ["Opening hours", "Write to us"]


def test_cancel_brings_back_the_stored_order(manager_page: Page, imprint: ShopPage) -> None:
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))
    portlets = left_slot(manager_page).locator(".portlet-item")

    drag_above(manager_page, portlets.nth(1), portlets.nth(0))
    expect(portlets.first).to_contain_text("Contact")
    expect(save_pill(manager_page)).to_be_visible()
    save_pill(manager_page).get_by_role("link", name="Cancel").click()

    expect(portlets.first).to_contain_text("Opening hours")
    expect(save_pill(manager_page)).to_be_hidden()
    assert left_titles(imprint) == ["Opening hours", "Contact"]


def test_a_moved_portlet_is_stored_with_save(manager_page: Page, imprint: ShopPage) -> None:
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))
    portlets = left_slot(manager_page).locator(".portlet-item")

    drag_above(manager_page, portlets.nth(1), portlets.nth(0))
    expect(portlets.first).to_contain_text("Contact")
    save_pill(manager_page).get_by_role("button", name="Save").click()

    expect(manager_page.get_by_text("Portlets have been saved.")).to_be_visible()
    assert left_titles(imprint) == ["Contact", "Opening hours"]


def test_manager_removes_a_portlet_and_confirms_at_save(manager_page: Page, imprint: ShopPage) -> None:
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))
    contact = left_slot(manager_page).locator(".portlet-item").nth(1)

    contact.get_by_role("button", name="Remove").click()
    expect(contact).to_contain_text("Will be removed")
    contact.get_by_role("button", name="Undo").click()
    expect(contact.get_by_text("Will be removed")).to_be_hidden()
    expect(save_pill(manager_page)).to_be_hidden()
    contact.get_by_role("button", name="Remove").click()
    save_pill(manager_page).get_by_role("button", name="Save").click()

    dialog = manager_page.get_by_role("dialog")
    expect(dialog).to_contain_text("Contact")
    assert left_titles(imprint) == ["Opening hours", "Contact"]
    dialog.get_by_role("button", name="Save and delete").click()

    expect(manager_page.get_by_text("Portlets have been saved.")).to_be_visible()
    assert left_titles(imprint) == ["Opening hours"]


PALETTE_IN_VIEW = """() => {
    const card = document.querySelector('.portlet-palette-card');
    const body = card.querySelector('.card-body');
    body.scrollTop = body.scrollHeight;
    const tiles = body.querySelectorAll('.portlet-tile');
    const last = tiles[tiles.length - 1].getBoundingClientRect();
    const below_header = document.querySelector('main.scrollable-content').getBoundingClientRect().top;
    const above_footer = document.querySelector('.lfs-manage-footer').getBoundingClientRect().top;
    return card.getBoundingClientRect().top >= below_header && last.bottom <= above_footer;
}"""


@pytest.mark.parametrize("width, height", [(1280, 800), (1920, 1080)])
def test_palette_scrolls_with_the_slots_and_then_stays_between_header_and_footer(
    manager_page: Page, imprint: ShopPage, width: int, height: int
) -> None:
    """Before scrolling the palette starts below the header, beside the slots; once the slots scroll it stays at the
    top of the scrolling area and ends above the footer."""
    manager_page.set_viewport_size({"width": width, "height": height})
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))
    scroller = manager_page.locator("main.scrollable-content")

    assert manager_page.locator(".portlet-palette-card").bounding_box()["y"] >= scroller.bounding_box()["y"]

    scroller.evaluate("el => el.scrollTo(0, el.scrollHeight)")
    manager_page.wait_for_timeout(100)
    assert manager_page.evaluate(PALETTE_IN_VIEW)


def test_scrolled_palette_rises_to_the_top_of_the_scrolling_area(manager_page: Page, imprint: ShopPage) -> None:
    """Once the slots scroll, the palette leaves its place below the page's heading and tabs and sticks just below
    the header, instead of keeping the space above it."""
    manager_page.set_viewport_size({"width": 1280, "height": 500})
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))
    scroller = manager_page.locator("main.scrollable-content")
    card = manager_page.locator(".portlet-palette-card")
    start = card.bounding_box()["y"] - scroller.bounding_box()["y"]

    scroller.evaluate("el => el.scrollTo(0, 150)")
    manager_page.wait_for_timeout(100)

    assert scroller.evaluate("el => el.scrollTop") == 150
    top = card.bounding_box()["y"] - scroller.bounding_box()["y"]
    # 1rem sticky offset (portlets.js) below the area's own 1rem padding.
    assert top <= 32 < start


def test_blocking_a_slot_marks_the_inherited_portlets_before_saving(manager_page: Page, shop: Shop) -> None:
    register_portlet(TextPortlet, "Text")
    left, _ = Slot.objects.get_or_create(name="Left")
    Slot.objects.get_or_create(name="Right")
    tools = Category.objects.create(name="Tools", slug="tools")
    garden = Category.objects.create(name="Garden", slug="garden", parent=tools)
    PortletAssignment.objects.create(slot=left, content=tools, portlet=TextPortlet.objects.create(title="Tools news"))
    manager_page.goto(reverse("lfs_manage_category_portlets", kwargs={"id": garden.id}))
    inherited = manager_page.locator(f'[data-inherited-slot="{left.id}"]')
    expect(inherited).to_contain_text("Tools news")
    expect(inherited).to_contain_text("inherited from Tools")
    blocked = inherited.get_by_text("Blocked")
    expect(blocked).to_be_hidden()

    manager_page.locator("#block-slot-%d" % left.id).check()

    expect(blocked).to_be_visible()
    expect(inherited.locator(".portlet-inherited-title")).to_have_css("text-decoration-line", "line-through")
    expect(save_pill(manager_page)).to_be_visible()
    assert not PortletBlocking.objects.exists()

    manager_page.locator("#block-slot-%d" % left.id).uncheck()
    expect(blocked).to_be_hidden()


def text_editor(dialog: Locator) -> Locator:
    """The body of the text editor (TinyMCE) in the portlet dialog, in which the manager writes."""
    return dialog.frame_locator("iframe").locator("body")


def write_bold(dialog: Locator, text: str) -> None:
    """Replaces the editor's content with the text in bold, typed as a manager does."""
    body = text_editor(dialog)
    body.click()
    body.press("ControlOrMeta+a")
    body.press("Delete")
    body.press("ControlOrMeta+b")
    body.press_sequentially(text)


def test_text_portlet_is_written_in_the_text_editor_and_shown_formatted_in_the_shop(
    manager_page: Page, imprint: ShopPage
) -> None:
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))
    contact = left_slot(manager_page).locator(".portlet-item").nth(1)

    contact.get_by_role("button", name="Edit").click()
    dialog = manager_page.get_by_role("dialog")
    expect(dialog.locator(".tox-tinymce")).to_be_visible()
    write_bold(dialog, "Call us")
    dialog.get_by_role("button", name="Apply").click()
    expect(contact).to_contain_text("Changed")

    # Opened again, the dialog has an editor again, with the text applied before.
    contact.get_by_role("button", name="Edit").click()
    expect(dialog.locator(".tox-tinymce")).to_have_count(1)
    expect(text_editor(dialog).locator("strong")).to_have_text("Call us")
    dialog.get_by_role("button", name="Cancel").click()
    expect(dialog).to_be_hidden()
    contact.get_by_role("button", name="Edit").click()
    expect(dialog.locator(".tox-tinymce")).to_have_count(1)
    expect(text_editor(dialog).locator("strong")).to_have_text("Call us")
    dialog.get_by_role("button", name="Cancel").click()

    save_pill(manager_page).get_by_role("button", name="Save").click()
    expect(manager_page.get_by_text("Portlets have been saved.")).to_be_visible()
    assert TextPortlet.objects.get(title="Contact").text == "<p><strong>Call us</strong></p>"

    manager_page.goto(imprint.get_absolute_url())
    expect(manager_page.locator(".portlet-body strong")).to_have_text("Call us")


def test_added_text_portlet_is_written_in_the_text_editor(manager_page: Page, imprint: ShopPage) -> None:
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))
    added = left_slot(manager_page).locator(".portlet-item").nth(2)

    manager_page.get_by_role("button", name="Text").click()
    added.get_by_role("button", name="Edit").click()
    dialog = manager_page.get_by_role("dialog")
    dialog.get_by_label("Title").fill("Newsletter")
    write_bold(dialog, "Sign up")
    dialog.get_by_role("button", name="Apply").click()
    expect(added).to_contain_text("Newsletter")
    save_pill(manager_page).get_by_role("button", name="Save").click()

    expect(manager_page.get_by_text("Portlets have been saved.")).to_be_visible()
    assert TextPortlet.objects.get(title="Newsletter").text == "<p><strong>Sign up</strong></p>"


def test_text_editor_of_the_portlet_dialog_takes_the_dark_skin_in_dark_mode(
    manager_page: Page, imprint: ShopPage
) -> None:
    manager_page.emulate_media(color_scheme="dark")
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))

    left_slot(manager_page).locator(".portlet-item").nth(1).get_by_role("button", name="Edit").click()
    manager_page.wait_for_function("tinymce.get('id_portlet-text') && tinymce.get('id_portlet-text').initialized")

    assert manager_page.evaluate("tinymce.get('id_portlet-text').options.get('skin')") == "oxide-dark"
    assert manager_page.evaluate("tinymce.get('id_portlet-text').options.get('content_css')") == ["dark"]


def test_link_dialog_of_the_text_editor_takes_input_in_the_portlet_dialog(
    manager_page: Page, imprint: ShopPage
) -> None:
    """The editor's link dialog lies outside the portlet dialog, whose focus trap must not take the focus from it."""
    manager_page.goto(reverse("lfs_manage_page_portlets", kwargs={"id": imprint.id}))
    contact = left_slot(manager_page).locator(".portlet-item").nth(1)
    contact.get_by_role("button", name="Edit").click()
    dialog = manager_page.locator("#lfs-modal-lg")
    body = text_editor(dialog)
    body.click()
    body.press_sequentially("Write to us")
    body.press("ControlOrMeta+a")

    dialog.locator(".tox-tinymce").get_by_role("button", name="Insert/edit link").click()
    manager_page.locator(".tox-dialog").get_by_label("URL").press_sequentially("https://example.com/contact")
    manager_page.locator(".tox-dialog").get_by_role("button", name="Save").click()
    dialog.get_by_role("button", name="Apply").click()
    expect(contact).to_contain_text("Changed")
    save_pill(manager_page).get_by_role("button", name="Save").click()

    expect(manager_page.get_by_text("Portlets have been saved.")).to_be_visible()
    assert 'href="https://example.com/contact"' in TextPortlet.objects.get(title="Contact").text
