"""The save pill of a management form shows only while the form has unsaved changes, and leaving the page with
unsaved changes asks first."""

from playwright.sync_api import Dialog, Page, expect

from lfs.catalog.models import Category
from lfs.criteria.models import CartPriceCriterion
from lfs.discounts.models import Discount


def test_save_pill_shows_while_the_form_differs_from_the_stored_values(manager_page: Page, shop) -> None:
    decking = Category.objects.create(name="Decking", slug="decking", meta_title="Old title")
    manager_page.goto(f"/manage/category/{decking.id}/seo")
    pill = manager_page.locator(".lfs-action-bar")
    title = manager_page.get_by_label("Meta title")

    expect(pill).to_be_hidden()
    title.fill("New title")
    expect(pill.get_by_role("button", name="Save", exact=True)).to_be_visible()

    # Typing the stored value again leaves nothing to save.
    title.fill("Old title")
    expect(pill).to_be_hidden()

    title.fill("New title")
    pill.get_by_role("link", name="Cancel").click()
    expect(title).to_have_value("Old title")
    expect(pill).to_be_hidden()


def test_editing_the_text_editor_shows_the_save_pill(manager_page: Page, shop) -> None:
    decking = Category.objects.create(name="Decking", slug="decking", description="<p>Hard wood.</p>")
    manager_page.goto(f"/manage/category/{decking.id}/data")
    pill = manager_page.locator(".lfs-action-bar")
    editor = manager_page.frame_locator("#id_description_ifr").locator("body")
    expect(editor).to_have_text("Hard wood.")
    expect(pill).to_be_hidden()

    editor.click()
    editor.press("End")
    editor.press_sequentially(" Oiled.")
    expect(pill).to_be_visible()

    pill.get_by_role("link", name="Cancel").click()
    expect(editor).to_have_text("Hard wood.")
    expect(pill).to_be_hidden()


def test_leaving_with_unsaved_changes_asks_first(manager_page: Page, shop) -> None:
    """The browser's own dialog asks before the changes are lost; saving and leaving a clean form do not ask."""
    decking = Category.objects.create(name="Decking", slug="decking", meta_title="Old title")
    dialogs: list[str] = []

    def stay(dialog: Dialog) -> None:
        dialogs.append(dialog.type)
        dialog.dismiss()

    manager_page.on("dialog", stay)
    manager_page.goto(f"/manage/category/{decking.id}/seo")
    title = manager_page.get_by_label("Meta title")
    title.fill("New title")

    with manager_page.expect_event("dialog"):
        manager_page.get_by_role("tab", name="View").click()
    assert dialogs == ["beforeunload"]
    expect(title).to_have_value("New title")

    manager_page.get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.get_by_text("SEO data has been saved.")).to_be_visible()
    manager_page.get_by_role("tab", name="View").click()
    expect(manager_page.get_by_label("Show all products")).to_be_visible()
    assert dialogs == ["beforeunload"]
    decking.refresh_from_db()
    assert decking.meta_title == "New title"


def test_save_pill_shows_right_away_when_saving_failed(manager_page: Page, shop) -> None:
    """After a rejected save the page shows the values that were not stored; they still need saving."""
    decking = Category.objects.create(name="Decking", slug="decking")
    manager_page.goto(f"/manage/category/{decking.id}/data")
    manager_page.get_by_label("Slug").fill("terrace decking")
    manager_page.get_by_role("button", name="Save", exact=True).click()

    expect(manager_page.get_by_label("Slug")).to_have_value("terrace decking")
    expect(manager_page.locator(".invalid-feedback")).to_be_visible()
    expect(manager_page.locator(".lfs-action-bar")).to_be_visible()
    decking.refresh_from_db()
    assert decking.slug == "decking"


def test_cancel_after_a_failed_save_brings_back_the_stored_values(manager_page: Page, shop) -> None:
    """The page of a rejected save holds only the rejected values; Cancel loads the stored ones again, without asking
    before leaving."""
    decking = Category.objects.create(name="Decking", slug="decking")
    dialogs: list[str] = []
    manager_page.on("dialog", lambda dialog: (dialogs.append(dialog.type), dialog.dismiss()))
    manager_page.goto(f"/manage/category/{decking.id}/data")
    manager_page.get_by_label("Slug").fill("terrace decking")
    manager_page.get_by_role("button", name="Save", exact=True).click()
    expect(manager_page.locator(".invalid-feedback")).to_be_visible()

    manager_page.locator(".lfs-action-bar").get_by_role("link", name="Cancel").click()

    expect(manager_page.get_by_label("Slug")).to_have_value("decking")
    expect(manager_page.locator(".invalid-feedback")).to_be_hidden()
    expect(manager_page.locator(".lfs-action-bar")).to_be_hidden()
    assert dialogs == []


def test_cancel_removes_an_added_criterion(manager_page: Page, shop) -> None:
    summer = Discount.objects.create(name="Summer sale", value=10.0)
    manager_page.goto(f"/manage/discount/{summer.id}/criteria")
    pill = manager_page.locator(".lfs-action-bar")
    rows = manager_page.locator("tbody.criteria tr.criterion")
    expect(pill).to_be_hidden()

    manager_page.get_by_role("button", name="Add criterion").click()
    expect(rows).to_have_count(1)
    expect(pill).to_be_visible()

    pill.get_by_role("link", name="Cancel").click()
    expect(rows).to_have_count(0)
    expect(pill).to_be_hidden()
    assert list(summer.get_criteria()) == []


def test_removing_a_criterion_is_stored_with_the_save_pill(manager_page: Page, shop) -> None:
    summer = Discount.objects.create(name="Summer sale", value=10.0)
    CartPriceCriterion.objects.create(content=summer, operator=CartPriceCriterion.GREATER_THAN, value=50)
    manager_page.goto(f"/manage/discount/{summer.id}/criteria")
    pill = manager_page.locator(".lfs-action-bar")
    rows = manager_page.locator("tbody.criteria tr.criterion")
    expect(rows).to_have_count(1)
    expect(pill).to_be_hidden()

    rows.first.locator(".criterion-delete-button").click()
    expect(rows.first.get_by_text("Will be removed")).to_be_visible()
    pill.get_by_role("button", name="Save", exact=True).click()

    expect(rows).to_have_count(0)
    expect(pill).to_be_hidden()
    assert list(summer.get_criteria()) == []


def test_going_back_shows_the_stored_values_not_the_ones_given_up(manager_page: Page, shop) -> None:
    """Going back to a page that is loaded again, browsers put the values typed before leaving back into the form,
    unseen by the pill and the widgets set up on the inputs. The manager gave them up on leaving."""
    decking = Category.objects.create(name="Decking", slug="decking", meta_title="Old title")
    manager_page.on("dialog", lambda dialog: dialog.accept())
    manager_page.goto(f"/manage/category/{decking.id}/seo")
    manager_page.get_by_label("Meta title").fill("New title")
    manager_page.get_by_role("tab", name="View").click()
    expect(manager_page.get_by_label("Show all products")).to_be_visible()

    manager_page.go_back()
    manager_page.wait_for_load_state("load")
    manager_page.wait_for_timeout(200)  # the browser puts values back right after the load event

    expect(manager_page.get_by_label("Meta title")).to_have_value("Old title")
    expect(manager_page.locator(".lfs-action-bar")).to_be_hidden()
