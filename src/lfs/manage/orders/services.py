from datetime import datetime, date
from typing import Any, Dict, Literal, Optional

from django.db.models import QuerySet

from lfs.manage.orders.forms import OPEN
import lfs.order.settings
from lfs.order.filters import filter_orders
from lfs.order.models import Order


class OrderFilterService:
    """Service for filtering orders based on various criteria."""

    def filter_orders(self, queryset: QuerySet[Order], filters: Dict[str, Any]) -> QuerySet[Order]:
        """Filter orders by the filters of the order list stored in the session (see ``lfs.order.filters``).

        ``start`` and ``end`` are calendar days (YYYY-MM-DD) in the shop's time zone; both days are included.
        A state or payment method that is no number, or an empty or invalid day, leaves that filter open.
        """
        if not filters:
            return queryset
        return filter_orders(
            queryset,
            state=self._parse_state(filters.get("state")),
            payment_method_id=self._parse_id(filters.get("payment_method")),
            start=self.parse_iso_date(filters.get("start", "")),
            end=self.parse_iso_date(filters.get("end", "")),
            name=filters.get("name", ""),
        )

    def _parse_state(self, value: Any) -> int | Literal["open"] | None:
        return "open" if value == OPEN else self._parse_id(value)

    def _parse_id(self, value: Any) -> int | None:
        """The number of a non-empty session value, None when it is empty or no number."""
        if not value:
            return None
        try:
            return int(value)
        except (ValueError, TypeError):
            return None

    def parse_iso_date(self, date_string: str) -> Optional[date]:
        """Parse ISO format date string (YYYY-MM-DD) and return a date."""
        if not date_string or not str(date_string).strip():
            return None

        try:
            return datetime.strptime(date_string, "%Y-%m-%d").date()
        except ValueError:
            return None

    def format_iso_date(self, date_obj: datetime | date | str) -> str:
        """Format date as ISO format string (YYYY-MM-DD)."""
        if not date_obj:
            return ""

        # If it's already a string, return as is (assuming it's already in ISO format)
        if isinstance(date_obj, str):
            return date_obj

        return date_obj.strftime("%Y-%m-%d")


class OrderDataService:
    """Service for calculating order data and totals."""

    def get_order_summary(self, order):
        """Get summary data for an order including totals and products."""
        total = order.price
        item_count = sum(item.product_amount for item in order.items.all())
        products = [item.product.get_name() for item in order.items.all() if item.product]

        return {
            "total": total,
            "item_count": item_count,
            "products": products,
        }

    def get_orders_with_data(self, orders):
        """Get list of orders with calculated data."""
        orders_with_data = []

        for order in orders:
            summary = self.get_order_summary(order)

            orders_with_data.append(
                {
                    "order": order,
                    "total": summary["total"],
                    "item_count": summary["item_count"],
                    "products": summary["products"],
                    "customer_name": f"{order.customer_firstname} {order.customer_lastname}".strip(),
                    "state_name": self._get_state_name(order.state),
                }
            )

        return orders_with_data

    def get_order_with_data(self, order):
        """Get a single order enriched with calculated data."""
        if order is None:
            return None
        result = self.get_orders_with_data([order])
        return result[0] if result else None

    def _get_state_name(self, state_id: int) -> str:
        """Get the display name for a state ID, or the ID itself for an unknown or hidden state."""
        for state_tuple in lfs.order.settings.ORDER_STATES:
            if state_tuple[0] == state_id:
                return str(state_tuple[1])
        return str(state_id)
