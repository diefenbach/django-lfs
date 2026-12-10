"""Every dashboard tile with a footer fits its cell at every width on the grid at the lowest height, with plenty of
data: its body neither clips nor scrolls (lists show as many entries as fit, see dashboard.js)."""

import datetime

import pytest
from django.utils import timezone
from playwright.sync_api import Page, expect
from reviews.models import Review

from lfs.addresses.models import Address
from lfs.catalog.models import BackInStockSubscription, Product
from lfs.customer.models import Customer
from lfs.manage.dashboard.tiles import TILES
from lfs.manage.models import DashboardSettings
from lfs.order.models import Order, OrderItem
from lfs.order.settings import CLOSED, PAID, SUBMITTED

# The tiles with a footer: a link or a form to their list.
FOOTED = [
    "latest-orders",
    "open-orders",
    "reviews-to-moderate",
    "out-of-stock",
    "due-rating-mails",
    "revenue-today",
    "revenue-month",
    "revenue-year",
    "average-order-value",
    "revenue-per-day",
    "revenue-per-month",
    "orders-per-day",
    "new-customers",
    "latest-reviews",
    "back-in-stock",
    "low-stock",
]

# The overflow of each tile's body and card, in pixels.
OVERFLOW = """() => Object.fromEntries([...document.querySelectorAll('.dashboard-cell[data-key]')].map(cell => {
  const card = cell.querySelector('.card'), body = cell.querySelector('.card-body');
  return [cell.dataset.key, Math.max(body.scrollHeight - body.clientHeight, card.scrollHeight - card.clientHeight)];
}))"""


@pytest.fixture
def busy_shop(rose_bush: Product) -> None:
    """Many orders, reviews, customers and products waited for, with long names."""
    now = timezone.now()
    for i in range(12):
        address = Address.objects.create()
        o = Order.objects.create(
            invoice_address=address,
            shipping_address=address,
            state=(PAID, SUBMITTED, CLOSED)[i % 3],
            price=100 + i,
            number=f"LFS-{i}",
            customer_email=f"c{i}@example.com",
        )
        OrderItem.objects.create(order=o, product=rose_bush, product_name=rose_bush.name, product_amount=1)
        Order.objects.filter(pk=o.pk).update(state_modified=now - datetime.timedelta(days=20))
        Review.objects.create(content=rose_bush, user_name=f"Reviewer {i}", score=4, comment="Nice", active=i % 2)
        Customer.objects.create(session=f"s{i}")
    for i in range(6):
        product = Product.objects.create(
            name=f"Garden gate made of larch planks, {100 + i} x 100 cm, hinged on the right with a lock",
            slug=f"gate-{i}",
            active=True,
            deliverable=False,
            manage_stock_amount=True,
            stock_amount=i,
        )
        for n in range(i + 1):
            BackInStockSubscription.objects.create(product=product, email=f"w{i}-{n}@example.com", confirmed=now)


@pytest.mark.parametrize("keys", [FOOTED, [t.key for t in TILES if t.key not in FOOTED]], ids=["footed", "others"])
@pytest.mark.parametrize("width", [1, 2, 3, 4])
def test_every_tile_with_a_footer_fits_its_cell_at_the_lowest_height(
    manager_page: Page, manager, busy_shop: None, width: int, keys: list[str]
) -> None:
    DashboardSettings.objects.update_or_create(
        user=manager,
        defaults={
            "tiles": [{"key": key, "row": i, "col": 0, "width": width, "height": 1} for i, key in enumerate(keys)]
        },
    )
    manager_page.set_viewport_size({"width": 1440, "height": 900})

    manager_page.goto("/manage/dashboard/")
    expect(manager_page.locator(".dashboard-cell[data-key]")).to_have_count(len(keys))
    manager_page.wait_for_timeout(300)  # the lists are fitted when the tiles have their size

    overflowing = {key: px for key, px in manager_page.evaluate(OVERFLOW).items() if px > 0}
    assert overflowing == {}
