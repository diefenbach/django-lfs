"""Helpers shared by the portlets."""

from django.template import Context

from lfs.catalog.models import Category


def current_category_with_children(context: Context) -> list[Category]:
    """Returns the category of the page, or the current category of its product, with all its children.

    Empty on a page without category or for a product in no category, so that a portlet limited to the current
    category shows no products there.
    """
    obj = context.get("category") or context.get("product")
    if obj is None:
        return []
    category = obj if isinstance(obj, Category) else obj.get_current_category(context.get("request"))
    if category is None:
        return []
    return [category, *category.get_all_children()]
