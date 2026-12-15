"""Filtering orders by state, payment method, days and customer name or order number, as the order list of the
management does.

The management parses its form and session values and calls ``filter_orders``; add-ons call it with typed values, so
both find the same orders.
"""

import datetime
from typing import Literal

from django.db.models import Q, QuerySet

from lfs.core.utils import day_range
from lfs.order.models import Order
import lfs.order.settings


def filter_orders(
    orders: QuerySet[Order],
    *,
    state: int | Literal["open"] | None = None,
    payment_method_id: int | None = None,
    start: datetime.date | None = None,
    end: datetime.date | None = None,
    name: str = "",
) -> QuerySet[Order]:
    """Returns the ``orders`` that match every given filter; a filter that is None or empty is left open.

    ``state`` is a state code, or ``"open"`` for all ``OPEN_ORDER_STATES``. ``start`` and ``end`` are days in the
    shop's time zone, both included. ``name`` matches the customer's first or last name or the order number, ignoring
    case.
    """
    name = name.strip()
    if name:
        orders = orders.filter(
            Q(customer_lastname__icontains=name) | Q(customer_firstname__icontains=name) | Q(number__icontains=name)
        )
    if state == "open":
        orders = orders.filter(state__in=lfs.order.settings.OPEN_ORDER_STATES)
    elif state is not None:
        orders = orders.filter(state=state)
    if payment_method_id is not None:
        orders = orders.filter(payment_method_id=payment_method_id)
    start_dt, end_dt = day_range(start, end)
    if start_dt:
        orders = orders.filter(created__gte=start_dt)
    if end_dt:
        orders = orders.filter(created__lt=end_dt)
    return orders
