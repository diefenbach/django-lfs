"""Helpers shared by the views of the management."""

from typing import Any

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse, QueryDict
from django.template.loader import render_to_string

from lfs.catalog.models import Category, readable_file_title

# The empty value of the management: a cell or field without a value shows it, and so does the empty option of a
# select (see the formats in lfs.manage.templatetags.lfs_manage_tags).
EMPTY = "–"


def get_current_page(request, objs, obj, amount):
    """Returns the current page of obj within objs."""
    try:
        page = int((request.POST if request.method == "POST" else request.GET).get("page"))
    except TypeError:
        try:
            idx = tuple(objs).index(obj)
        except ValueError:
            page = 1
        else:
            page = int(idx / amount) + 1

    return page


def cartesian_product(*seqin):
    """Calculates the cartesian product of given lists."""

    # Found in ASPN Cookbook
    def rloop(seqin, comb):
        if seqin:
            for item in seqin[0]:
                newcomb = comb + [item]
                for item in rloop(seqin[1:], newcomb):
                    yield item
        else:
            yield comb

    return rloop(seqin, [])


def update_category_positions(category):
    """Updates the position of the children of the passed category."""
    for i, child in enumerate(Category.objects.filter(parent=category)):
        child.position = (i + 1) * 10
        child.save()


def render_with_messages(request: HttpRequest, template_name: str, context: dict[str, Any]) -> HttpResponse:
    """Render ``template_name`` followed by the request's messages (manage/snippets/messages.html).

    For htmx answers that swap a part of a page which does not render the messages itself: rendering them here shows
    them and takes them out of the storage, so they do not appear later on another page, such as the shop's.
    """
    html = render_to_string(template_name, context, request=request)
    html += render_to_string("manage/snippets/messages.html", request=request)
    return HttpResponse(html)


def upload_title(name: str, max_length: int) -> str:
    """The title of an uploaded file: its name made readable (``MW_Bauplan_2021.pdf`` gives ``MW Bauplan 2021``), or
    the name itself if nothing readable is left (``.pdf``), cut to ``max_length``."""
    return (readable_file_title(name) or name)[:max_length]


def save_sorted_items(items: QuerySet, data: QueryDict, fields: dict[str, int | None]) -> bool:
    """Save a list of files sorted by hand (manage/snippets/sortable_item_handle.html, sortable-items.js).

    Deletes the items marked with ``delete-<id>``, sets each field from ``<field>-<id>`` (cut to the given length, if
    any) and the positions from the order of the posted ``item`` ids; items not posted (uploaded meanwhile) come
    after them in their old order. Ids of other objects and ids that are no numbers are ignored.

    Deleting needs ``confirmed`` (the modal manage/snippets/sortable_items_confirm.html): without it nothing is saved
    and the function returns False.
    """
    by_id = {str(item.pk): item for item in items}
    marked = [pk for pk in by_id if data.get(f"delete-{pk}")]
    if marked and not data.get("confirmed"):
        return False
    for pk in marked:
        by_id.pop(pk).delete()
    posted = [by_id.pop(pk) for pk in dict.fromkeys(data.getlist("item")) if pk in by_id]
    for position, item in enumerate(posted + list(by_id.values()), start=1):
        for field, length in fields.items():
            value = data.get(f"{field}-{item.pk}")
            if value is not None:
                setattr(item, field, value[:length] if length else value)
        item.position = position * 10
        item.save()
    return True
