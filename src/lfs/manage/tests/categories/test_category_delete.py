"""Deleting a category in the management interface, through its confirmation dialog and the delete view: the manager
chooses whether the subcategories move up one level or are deleted with it; products are never deleted. That only a
POST deletes is tested in lfs/manage/tests/test_delete_views.py."""

import pytest
from django.urls import reverse

from lfs.catalog.models import Category, Product

pytestmark = pytest.mark.django_db


def category(name: str, parent: Category | None = None, position: int = 10) -> Category:
    """Create a category with the level the tree gives it."""
    level = parent.level + 1 if parent else 1
    return Category.objects.create(
        name=name, slug=name.lower().replace(" ", "-"), parent=parent, position=position, level=level
    )


def children(parent: Category | None) -> list[tuple[str, int, int]]:
    """Return name, position and level of the children of ``parent`` in their order."""
    return list(Category.objects.filter(parent=parent).order_by("position").values_list("name", "position", "level"))


def delete(manager, category: Category, **data: str):
    """Post the delete dialog of ``category``."""
    return manager.post(reverse("lfs_manage_delete_category", kwargs={"id": category.id}), data)


def dialog(manager, category: Category) -> str:
    """Return the HTML of the delete dialog of ``category``."""
    return manager.get(reverse("lfs_manage_delete_category_confirm", kwargs={"id": category.id})).content.decode()


def test_moving_up_hangs_the_children_under_the_grandparent_in_place_of_the_deleted_category(manager):
    """Bug caught: the children of a deleted subcategory jumped to the top level instead of one level up, and lost
    their place in the tree."""
    top = category("Top")
    before = category("Before", top, 10)
    deleted = category("Deleted", top, 20)
    after = category("After", top, 30)
    first = category("First", deleted, 10)
    second = category("Second", deleted, 20)
    grandchild = category("Grandchild", first)

    response = delete(manager, deleted, subcategories="move")

    assert response.status_code == 302
    assert not Category.objects.filter(pk=deleted.pk).exists()
    assert children(top) == [("Before", 10, 2), ("First", 20, 2), ("Second", 30, 2), ("After", 40, 2)]
    assert children(first) == [("Grandchild", 10, 3)]
    assert children(None) == [("Top", 10, 1)]
    assert {before.pk, after.pk, second.pk, grandchild.pk} <= set(Category.objects.values_list("pk", flat=True))


def test_moving_up_is_the_default_when_no_choice_is_posted(manager):
    """Bug caught: a post without the choice (an older dialog still open in a browser) moved the children to the
    top level or deleted them."""
    top = category("Top")
    deleted = category("Deleted", top)
    category("Child", deleted)

    delete(manager, deleted)

    assert children(top) == [("Child", 10, 2)]


def test_moving_up_from_a_top_level_category_makes_the_children_top_level(manager):
    """Bug caught: the children of a deleted top-level category kept a dangling level or were put at the end."""
    deleted = category("Deleted", position=10)
    category("Other", position=20)
    child = category("Child", deleted)
    category("Grandchild", child)

    delete(manager, deleted, subcategories="move")

    assert children(None) == [("Child", 10, 1), ("Other", 20, 1)]
    assert children(child) == [("Grandchild", 10, 2)]


def test_deleting_the_subcategories_deletes_the_whole_subtree_but_no_product(manager):
    """Bug caught: "delete" only deleted the category itself and moved its subtree, or deleted the products of the
    deleted categories."""
    top = category("Top")
    category("Before", top, 10)
    deleted = category("Deleted", top, 20)
    category("After", top, 30)
    child = category("Child", deleted)
    grandchild = category("Grandchild", child)
    lamp = Product.objects.create(name="Lamp", slug="lamp")
    chair = Product.objects.create(name="Chair", slug="chair")
    grandchild.products.add(lamp)
    deleted.products.add(chair)
    top.products.add(chair)

    response = delete(manager, deleted, subcategories="delete")

    assert response.status_code == 302
    assert not Category.objects.filter(pk__in=[deleted.pk, child.pk, grandchild.pk]).exists()
    assert children(top) == [("Before", 10, 2), ("After", 20, 2)]
    assert set(Product.objects.values_list("name", flat=True)) == {"Lamp", "Chair"}
    assert list(lamp.categories.all()) == []
    assert list(chair.categories.all()) == [top]


def test_an_unknown_choice_is_rejected_and_nothing_is_deleted(manager):
    """Bug caught: a forged or mistyped value fell through to one of the two actions and deleted something."""
    top = category("Top")
    deleted = category("Deleted", top)
    child = category("Child", deleted)

    response = delete(manager, deleted, subcategories="everything")

    assert response.status_code == 400
    assert children(top) == [("Deleted", 10, 2)]
    assert children(deleted) == [("Child", 10, 3)]
    assert Category.objects.filter(pk=child.pk).exists()


def test_a_category_without_subcategories_is_deleted_whatever_the_choice(manager):
    """Bug caught: deleting a leaf category needed a choice the dialog does not show."""
    top = category("Top")
    deleted = category("Deleted", top, 10)
    category("Other", top, 20)

    delete(manager, deleted)

    assert children(top) == [("Other", 10, 2)]


def test_the_dialog_offers_the_choice_with_the_consequences_when_there_are_subcategories(manager):
    """Bug caught: the dialog claimed that the subcategories are deleted too, although they were moved, and gave no
    choice."""
    top = category("Top")
    deleted = category("Deleted", top)
    child = category("Child", deleted)
    category("Grandchild", child)
    category("Second", deleted, 20)

    html = dialog(manager, deleted)

    assert "will also be deleted" not in html
    assert 'name="subcategories" value="move"' in html
    assert 'value="move" checked' in html
    assert 'name="subcategories" value="delete"' in html
    assert "under “Top”" in html
    assert "The 2 subcategories move up one level" in html
    assert "together with its 3 subcategories, including nested ones" in html
    assert "Products are not deleted" in html


def test_the_dialog_names_the_top_level_when_a_top_level_category_has_subcategories(manager):
    """Bug caught: the dialog named no target, or a wrong parent, for the children of a top-level category."""
    deleted = category("Deleted")
    category("Child", deleted)

    html = dialog(manager, deleted)

    assert "to the top level" in html
    assert "The 1 subcategory moves up one level" in html


def test_the_dialog_offers_no_choice_without_subcategories(manager):
    """Bug caught: the choice showed for a category without subcategories, where it means nothing."""
    deleted = category("Deleted")

    html = dialog(manager, deleted)

    assert 'name="subcategories"' not in html
    assert "Are you sure you want to delete this category?" in html
