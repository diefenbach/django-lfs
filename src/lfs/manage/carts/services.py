from datetime import datetime, date
from typing import Dict, Any, Optional, TypedDict

from django.db.models import Q, QuerySet
from django.http import HttpRequest

from lfs.cart.models import Cart
from lfs.customer.models import Customer

from lfs.core.utils import day_range


class CartFilterService:
    """Service for filtering carts based on various criteria."""

    def filter_carts(self, queryset: QuerySet, filters: Dict[str, Any]) -> QuerySet:
        """Filter carts based on session filters.

        ``name`` matches the first name, last name or user name of the cart's customer, ignoring case. ``start`` and
        ``end`` are calendar days (YYYY-MM-DD) in the shop's time zone; both days are included. An empty or invalid
        day leaves that side open.
        """
        # Handle case where filters might be a string (corrupted session data)
        if not isinstance(filters, dict):
            filters = {}

        name = str(filters.get("name", "")).strip()
        if name:
            queryset = queryset.filter(
                Q(user__first_name__icontains=name)
                | Q(user__last_name__icontains=name)
                | Q(user__username__icontains=name)
            )

        start_dt, end_dt = day_range(
            self.parse_iso_date(filters.get("start", "")), self.parse_iso_date(filters.get("end", ""))
        )
        if start_dt:
            queryset = queryset.filter(modification_date__gte=start_dt)
        if end_dt:
            queryset = queryset.filter(modification_date__lt=end_dt)
        return queryset

    def parse_iso_date(self, date_string: str) -> Optional[date]:
        """Parse ISO format date string (YYYY-MM-DD) and return a date."""
        if not date_string or not str(date_string).strip():
            return None

        try:
            return datetime.strptime(date_string, "%Y-%m-%d").date()
        except ValueError:
            return None

    def format_iso_date(self, date_obj: datetime | date) -> str:
        """Format date as ISO format string (YYYY-MM-DD)."""
        if not date_obj:
            return ""

        return date_obj.strftime("%Y-%m-%d")


class CartSummary(TypedDict):
    """Totals of one cart: gross total, number of items and the names of its products."""

    total: float
    item_count: float
    products: list[str]


class CartWithData(CartSummary):
    """A cart with its totals and its customer, if any."""

    cart: Cart
    customer: Customer | None


class CartDataService:
    """Service for calculating cart data and totals."""

    def get_cart_summary(self, cart: Cart, request: HttpRequest) -> CartSummary:
        """Get summary data for a cart including totals and products."""
        total = 0
        item_count = 0
        products = []

        for item in cart.get_items():
            total += item.get_price_gross(request)
            item_count += item.amount
            products.append(item.product.get_name())

        return {
            "total": total,
            "item_count": item_count,
            "products": products,
        }

    def get_carts_with_data(self, carts: QuerySet[Cart] | list[Cart], request: HttpRequest) -> list[CartWithData]:
        """Get list of carts with calculated data with batched customer lookup."""
        # Handle None or empty carts list
        if not carts:
            return []

        # Collect keys for batched customer lookup
        user_ids = set()
        sessions = set()
        for cart in carts:
            if getattr(cart, "user_id", None):
                user_ids.add(cart.user_id)
            elif getattr(cart, "session", None):
                sessions.add(cart.session)

        # Fetch customers in batches
        customers_by_user = {}
        customers_by_session = {}
        if user_ids:
            for cust in Customer.objects.filter(user_id__in=user_ids):
                if getattr(cust, "user_id", None) is not None:
                    customers_by_user[cust.user_id] = cust
        if sessions:
            for cust in Customer.objects.filter(session__in=sessions):
                if getattr(cust, "session", None) is not None:
                    customers_by_session[cust.session] = cust

        carts_with_data = []
        for cart in carts:
            summary = self.get_cart_summary(cart, request)

            # Resolve customer from maps without per-cart queries
            customer = None
            if getattr(cart, "user_id", None):
                customer = customers_by_user.get(cart.user_id)
            elif getattr(cart, "session", None):
                customer = customers_by_session.get(cart.session)

            carts_with_data.append(
                {
                    "cart": cart,
                    "total": summary["total"],
                    "item_count": summary["item_count"],
                    "products": summary["products"],
                    "customer": customer,
                }
            )

        return carts_with_data
