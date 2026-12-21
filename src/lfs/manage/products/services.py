from datetime import datetime, date
from typing import Any, Optional

from django.db.models import QuerySet

from lfs.catalog.models import Product
from lfs.catalog.product_filters import filter_products


class ProductFilterService:
    """Service for filtering products based on various criteria."""

    def filter_products(
        self, queryset: QuerySet[Product], filters: Any, *, low_stock_threshold: int, query: str = ""
    ) -> QuerySet[Product]:
        """Filter products by the search ``query`` and the filters stored in the session (see
        ``lfs.catalog.product_filters``). The stock filter ``low`` lists the products whose stock runs low up to
        ``low_stock_threshold`` (the threshold of the user's dashboard tile "Low stock"). Filters that are no dict
        (corrupted session data) are ignored."""
        if not isinstance(filters, dict):
            filters = {}
        status = filters.get("status", "").strip()
        return filter_products(
            queryset,
            query=query,
            name=filters.get("name", ""),
            sku=filters.get("sku", ""),
            sub_type=filters.get("sub_type", "").strip(),
            price_calculator=filters.get("price_calculator", "").strip(),
            out_of_stock=filters.get("stock") == "out",
            low_stock_threshold=low_stock_threshold if filters.get("stock") == "low" else None,
            active={"active": True, "inactive": False}.get(status),
        )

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
        if isinstance(date_obj, datetime):
            return date_obj.strftime("%Y-%m-%d")
        return date_obj.strftime("%Y-%m-%d")


class ProductDataService:
    """Service for enriching product data."""

    def get_product_summary(self, product):
        """Get summary data for a product."""
        return {
            "categories": ", ".join([cat.name for cat in product.categories.all()[:3]]),
            "price": product.get_price(None),
            "stock": product.stock_amount if product.manage_stock_amount else None,
            "active": product.active,
        }
