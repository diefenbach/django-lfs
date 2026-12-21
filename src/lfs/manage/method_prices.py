"""The Prices tab of a shipping or payment method (manage/method_prices/prices_tab.html): the rows the tab shows and
saving them in one go with the save pill.

The tab's form sends, for each stored price, its price and priority as ``price-<id>`` and ``priority-<id>``, the ids
of the stored prices marked "Will be deleted" as ``remove_price`` (their fields are disabled then), and for each row
added on the page its price and priority as ``new_price`` and ``new_priority``, in pairs. Saving validates every row
that is kept; when one is invalid nothing is stored and the tab shows the rows as sent with the errors at them.

The criteria of a stored price are edited in a modal of their own and saved there at once (``criteria_saved``).
"""

from dataclasses import dataclass
from itertools import zip_longest
from typing import List, Optional, Tuple

from django import forms
from django.db import models, transaction
from django.http import HttpRequest, HttpResponse, QueryDict
from django.shortcuts import render
from django.utils.translation import pgettext_lazy


class MethodPriceForm(forms.ModelForm):
    """The price and priority of one price of a shipping or payment method; subclasses name the model."""

    price = forms.DecimalField(label=pgettext_lazy("manage", "Price"), min_value=0, max_digits=12, decimal_places=2)
    priority = forms.IntegerField(label=pgettext_lazy("manage", "Priority"))

    class Meta:
        fields = ("price", "priority")


@dataclass
class PriceRow:
    """A row of the Prices tab: the form of a stored price (``form.instance.pk``) or of a new one, and whether the row
    is marked for removal."""

    form: MethodPriceForm
    removed: bool = False


def _stored(price: models.Model, form_class: type[MethodPriceForm], removed: bool = False) -> PriceRow:
    """The row of a stored price with its stored values, the price with two decimals."""
    return PriceRow(form_class(instance=price, initial={"price": f"{price.price:.2f}"}), removed=removed)


def price_rows(
    method: models.Model, form_class: type[MethodPriceForm], data: Optional[QueryDict] = None
) -> List[PriceRow]:
    """The rows the Prices tab of ``method`` shows: the stored prices, or, with the ``data`` of a save, the rows as
    sent (bound forms, so they carry their errors), the new rows last. A stored price the form did not send (added
    elsewhere meanwhile) is shown as stored."""
    if data is None:
        return [_stored(price, form_class) for price in method.prices.all()]

    removed = set(data.getlist("remove_price"))
    rows = []
    for price in method.prices.all():
        if str(price.pk) in removed:
            rows.append(_stored(price, form_class, removed=True))
        elif f"price-{price.pk}" in data:
            sent = {"price": data[f"price-{price.pk}"], "priority": data.get(f"priority-{price.pk}", "")}
            rows.append(PriceRow(form_class(sent, instance=price)))
        else:
            rows.append(_stored(price, form_class))
    for price, priority in zip_longest(data.getlist("new_price"), data.getlist("new_priority"), fillvalue=""):
        new_price = method.prices.model(**{method.prices.field.name: method})
        rows.append(PriceRow(form_class({"price": price, "priority": priority}, instance=new_price)))
    return rows


def save_prices(
    method: models.Model, form_class: type[MethodPriceForm], data: QueryDict
) -> Tuple[bool, List[PriceRow]]:
    """Store the prices of ``method`` as the Prices tab sent them (see the module): delete the marked ones, save the
    changed and new ones, and number all by their priorities (10, 20, ...). Ids that are no price of ``method`` are
    ignored. Returns whether it saved, and the rows as sent, which show the errors when it did not; then nothing has
    been changed."""
    rows = price_rows(method, form_class, data)
    kept = [row for row in rows if not row.removed]
    # Every row is validated (no short circuit), so each shows its own errors.
    if not all([row.form.is_valid() for row in kept if row.form.is_bound]):
        return False, rows

    with transaction.atomic():
        for row in rows:
            if row.removed:
                row.form.instance.delete()
            elif row.form.is_bound:
                row.form.save()
        for position, price in enumerate(method.prices.order_by("priority", "pk"), 1):
            if price.priority != position * 10:
                price.priority = position * 10
                price.save(update_fields=["priority"])
    return True, rows


def criteria_saved(request: HttpRequest, price: models.Model, criteria_url_name: str) -> HttpResponse:
    """The htmx answer to saving the criteria of ``price`` in its modal: the criteria for the price's row on the Prices
    tab and the request's messages, both out of band (manage/method_prices/price_criteria_saved.html). Only that part
    of the tab changes, so changes to the prices that are not saved yet stay; ``criteria_url_name`` is the URL name of
    the modal, for the row's button."""
    return render(
        request,
        "manage/method_prices/price_criteria_saved.html",
        {"price": price, "criteria_url_name": criteria_url_name},
    )
