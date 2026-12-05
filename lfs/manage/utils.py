"""Helpers shared by the views of the management."""

from datetime import date, datetime, time, timedelta
from typing import Any

from django.http import HttpRequest, HttpResponse
from django.template.loader import render_to_string
from django.utils import timezone

from lfs.catalog.models import Category


def day_range(start: date | None, end: date | None) -> tuple[datetime | None, datetime | None]:
    """Turn the calendar days ``start`` and ``end`` of a date filter into aware datetimes in the shop's time zone.

    Returns the start of ``start`` and the start of the day after ``end``, so that ``>= start`` and ``< end``
    include both days completely. A missing day gives ``None``.
    """
    start_dt = timezone.make_aware(datetime.combine(start, time.min)) if start else None
    end_dt = timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min)) if end else None
    return start_dt, end_dt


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
