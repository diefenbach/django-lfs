"""The rounding rule of LFS 2.0 through the checkout: every amount the customer sees on its own (unit price, line,
shipping, payment, discount, voucher) is rounded to cents, totals are the sums of the rounded parts, and the order
stores exactly what the cart and the check-and-pay page showed and what the order mail shows.

The explicit cases come from the analysis of real orders (net prices, percentage vouchers and discounts, prices with
a half cent, fractional quantities, packing units); the table at the end checks the same rules for random carts."""

import datetime
import random
import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

import pytest
from django.core import mail
from django.urls import reverse

from lfs.cart.models import Cart, CartItem
from lfs.catalog.models import Product
from lfs.catalog.settings import CHOICES_YES
from lfs.discounts.models import Discount
from lfs.discounts.settings import DISCOUNT_TYPE_ABSOLUTE, DISCOUNT_TYPE_PERCENTAGE
from lfs.order.models import Order
from lfs.payment.models import PaymentMethod
from lfs.payment.settings import BY_INVOICE
from lfs.tax.models import Tax
from lfs.voucher.models import Voucher
from lfs.voucher.settings import ABSOLUTE, PERCENTAGE

pytestmark = pytest.mark.django_db

GROSS = "lfs.gross_price.calculator.GrossPriceCalculator"
NET = "lfs.net_price.calculator.NetPriceCalculator"
TODAY = datetime.date.today()


def shown(value: float) -> Decimal:
    """The amount as the ``currency`` filter shows it."""
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def is_cents(value: float) -> bool:
    """Whether the stored float is a whole number of cents (no digits beyond the cent, apart from float storage)."""
    return Decimal(repr(value)) == Decimal(repr(value)).quantize(Decimal("0.01"))


def mail_amounts(body: str) -> dict:
    """The amounts of the order section of the order mail: item totals, voucher, shipping, payment, total and VAT."""
    order_section = body.split("Order:", 1)[1]

    def amount(text: str) -> Decimal:
        return Decimal(text.replace(",", ""))

    number = r"(-?[\d,]+\.\d\d) EUR"
    voucher = re.search(r"Voucher \(\w+\) - " + number, order_section)
    return {
        "items": [amount(a) for a in re.findall(r"^Total: " + number, order_section, re.MULTILINE)],
        "voucher": amount(voucher.group(1)) if voucher else Decimal("0.00"),
        "shipping": amount(re.search(r"^Shipping method: " + number, order_section, re.MULTILINE).group(1)),
        "payment": amount(re.search(r"^Payment method: " + number, order_section, re.MULTILINE).group(1)),
        "total": amount(re.search(r"^ Total: " + number, order_section, re.MULTILINE).group(1)),
        "tax": amount(re.search(r"^Inclusive VAT: " + number, order_section, re.MULTILINE).group(1)),
    }


@dataclass
class Line:
    price: float
    amount: float = 1
    rate: float = 19
    calculator: str = GROSS
    packing_unit: float | None = None


@dataclass
class Case:
    lines: list[Line]
    shipping: float = 0
    payment: float = 0
    voucher: tuple[int, float] | None = None  # (kind_of, value), the absolute one with 19 % tax
    discounts: list[tuple[int, float]] = field(default_factory=list)  # (type, value), each with 19 % tax


@pytest.fixture
def buy(customer_client, customer, standard_shipping):
    """Put the case into the customer's cart, look at the cart and check-and-pay, place the order, and return
    (order, what the cart page showed, what check-and-pay showed)."""

    def buy(case: Case) -> tuple[Order, dict, dict]:
        cart = Cart.objects.get(user=customer.user)
        cart.get_items().delete()
        for i, line in enumerate(case.lines):
            product = Product.objects.create(
                name=f"Product {i}",
                slug=f"product-{i}",
                sku=f"sku-{i}",
                price=line.price,
                tax=Tax.objects.get_or_create(rate=line.rate)[0],
                price_calculator=line.calculator,
                active=True,
            )
            if line.packing_unit:
                product.active_packing_unit = CHOICES_YES
                product.packing_unit = line.packing_unit
                product.save()
                data = {"action": "add-to-cart", "product_id": product.pk, "quantity": line.amount}
                customer_client.post(reverse("lfs_add_to_cart"), data)
            else:
                CartItem.objects.create(cart=cart, product=product, amount=line.amount)

        tax_19 = Tax.objects.get_or_create(rate=19)[0]
        standard_shipping.price = case.shipping
        standard_shipping.save()
        PaymentMethod.objects.filter(pk=BY_INVOICE).update(price=case.payment, tax=tax_19)
        for type_, value in case.discounts:
            Discount.objects.create(name=f"Discount {value}", type=type_, value=value, tax=tax_19, active=True)
        if case.voucher:
            kind_of, value = case.voucher
            Voucher.objects.create(
                number="V1",
                kind_of=kind_of,
                value=value,
                tax=tax_19 if kind_of == ABSOLUTE else None,
                start_date=TODAY,
                end_date=TODAY,
                active=True,
            )
            customer_client.post(reverse("lfs_set_voucher"), {"voucher": "V1"})

        cart_page = customer_client.get(reverse("lfs_cart")).context
        check_and_pay = customer_client.get(reverse("lfs_checkout_check_and_pay")).context
        mail.outbox.clear()
        customer_client.post(reverse("lfs_checkout_check_and_pay"))
        return Order.objects.get(), _shown_parts(cart_page), _shown_parts(check_and_pay)

    return buy


def _shown_parts(context) -> dict:
    """The amounts a cart page shows: lines, discounts, voucher, total and tax."""
    return {
        "lines": [
            (shown(i["product_price_gross"]), shown(i["product_price_net"]), shown(i["product_tax"]))
            for i in context["cart_items"]
        ],
        "discounts": [(shown(d["price_gross"]), shown(d["price_net"]), shown(d["tax"])) for d in context["discounts"]],
        "voucher": shown(context["voucher_value"]) if context["display_voucher"] else Decimal("0.00"),
        "voucher_tax": shown(context["voucher_tax"]) if context["display_voucher"] else Decimal("0.00"),
        "total": shown(context["cart_price"]),
        "tax": shown(context["cart_tax"]),
    }


def assert_adds_up(order: Order, cart_page: dict, check_and_pay: dict) -> None:
    """Every amount of the order is in cents, each line is net + tax, the totals are the sums of the shown parts, and
    the cart, check-and-pay and the order mail show the amounts the order stores."""
    items = list(order.items.order_by("id"))
    amounts = [order.price, order.tax, order.shipping_price, order.shipping_tax, order.payment_price]
    amounts += [order.payment_tax, order.voucher_price, order.voucher_tax]
    for item in items:
        amounts += [item.price_gross, item.price_net, item.tax, item.product_price_gross]
        amounts += [item.product_price_net, item.product_tax]
        assert Decimal(repr(item.price_gross)) == Decimal(repr(item.price_net)) + Decimal(repr(item.tax))
    assert all(is_cents(a) for a in amounts), amounts

    lines_gross = sum(shown(i.price_gross) for i in items)  # discounts are lines with negative amounts
    expected_total = lines_gross + shown(order.shipping_price) + shown(order.payment_price) - shown(order.voucher_price)
    expected_tax = sum(shown(i.tax) for i in items) + shown(order.shipping_tax) + shown(order.payment_tax)
    expected_tax -= shown(order.voucher_tax)
    assert shown(order.price) == max(expected_total, Decimal("0.00"))
    assert shown(order.tax) == max(expected_tax, Decimal("0.00"))

    sent = mail_amounts(mail.outbox[0].body)
    assert sent["items"] == [shown(i.price_gross) for i in items]
    assert sent["total"] == shown(order.price)
    assert sent["tax"] == shown(order.tax)
    sent_sum = sum(sent["items"]) + sent["shipping"] + sent["payment"] - sent["voucher"]
    assert sent["total"] == max(sent_sum, Decimal("0.00"))

    product_items = [i for i in items if i.product_id]
    discount_items = [i for i in items if not i.product_id]
    for page in (cart_page, check_and_pay):
        assert page["lines"] == [(shown(i.price_gross), shown(i.price_net), shown(i.tax)) for i in product_items]
        assert page["discounts"] == [
            (-shown(i.price_gross), -shown(i.price_net), -shown(i.tax)) for i in discount_items
        ]
        assert page["voucher"] == shown(order.voucher_price)
        assert all(gross == net + tax for gross, net, tax in page["lines"] + page["discounts"])
    goods = sum(gross for gross, _, _ in cart_page["lines"]) - sum(g for g, _, _ in cart_page["discounts"])
    assert cart_page["total"] == max(goods - cart_page["voucher"], Decimal("0.00"))
    assert check_and_pay["total"] == shown(order.price)
    assert check_and_pay["tax"] == shown(order.tax)


class TestCases:
    def test_net_price_times_quantity_with_19_percent(self, buy):
        """0.05 net x 10 x 1.19 is 0.595, which a float holds as 0.59499..., shown as 0.59."""
        order, *pages = buy(Case([Line(0.05, amount=10, calculator=NET)]))

        item = order.items.get()
        assert (item.price_net, item.tax, item.price_gross) == (0.5, 0.1, 0.6)
        assert order.price == 0.6
        assert_adds_up(order, *pages)

    def test_net_prices_with_7_and_19_percent(self, buy):
        order, *pages = buy(
            Case([Line(10.04, amount=3, rate=7, calculator=NET), Line(0.35, amount=5, calculator=NET)], shipping=4.9)
        )

        items = list(order.items.order_by("id"))
        # 30.12 net + 7 % = 32.2284; 1.75 net + 19 % = 2.0825
        assert [(i.price_net, i.tax, i.price_gross) for i in items] == [(30.12, 2.11, 32.23), (1.75, 0.33, 2.08)]
        assert order.price == 39.21
        assert_adds_up(order, *pages)

    def test_a_unit_price_with_a_half_cent_is_rounded_before_it_is_multiplied(self, buy):
        """15.325 x 3 was stored as 45.974999..., shown as 45.97, while the unit price showed 15.33."""
        order, *pages = buy(Case([Line(15.325, amount=3)]))

        item = order.items.get()
        assert (item.product_price_gross, item.price_gross) == (15.33, 45.99)
        assert_adds_up(order, *pages)

    def test_fractional_quantities(self, buy):
        order, *pages = buy(Case([Line(15.33, amount=2.5), Line(9.99, amount=1.333, calculator=NET)]))

        items = list(order.items.order_by("id"))
        # 38.325 gross; 13.31667 net -> 13.32 net + 2.5308 tax
        assert [i.price_gross for i in items] == [38.33, 15.85]
        assert_adds_up(order, *pages)

    def test_percentage_voucher(self, buy):
        """10 % of 1.15 is 0.11499999... as a float."""
        order, *pages = buy(Case([Line(1.15)], voucher=(PERCENTAGE, 10)))

        assert (order.voucher_price, order.price) == (0.12, 1.03)
        assert_adds_up(order, *pages)

    def test_percentage_discount(self, buy):
        order, *pages = buy(Case([Line(1.15), Line(2.0, rate=7)], discounts=[(DISCOUNT_TYPE_PERCENTAGE, 10)]))

        discount = order.items.get(product=None)
        assert discount.price_gross == -0.32  # 10 % of 3.15 = 0.315
        assert order.price == 2.83
        assert_adds_up(order, *pages)

    def test_discount_and_voucher_that_sum_up(self, buy):
        order, *pages = buy(
            Case(
                [Line(19.99, amount=3, calculator=NET), Line(4.15, amount=2.5, rate=7)],
                shipping=5.95,
                payment=2.5,
                voucher=(PERCENTAGE, 2.5),
                discounts=[(DISCOUNT_TYPE_ABSOLUTE, 3), (DISCOUNT_TYPE_PERCENTAGE, 3)],
            )
        )

        assert order.voucher_number == "V1"
        assert order.items.filter(product=None).count() == 2
        assert_adds_up(order, *pages)

    def test_packing_unit(self, buy):
        """3 m² in packs of 1.3 m² are 3 packs, 3.9000000000000004 m² as a float."""
        order, *pages = buy(Case([Line(12.95, amount=3, packing_unit=1.3)]))

        item = order.items.get()
        assert item.price_gross == 50.51  # 12.95 x 3.9 = 50.505
        assert_adds_up(order, *pages)

    def test_a_voucher_larger_than_the_order_makes_it_free(self, buy):
        order, *pages = buy(Case([Line(3.33, calculator=NET)], shipping=1, voucher=(ABSOLUTE, 50)))

        assert (order.price, order.tax) == (0, 0)
        assert_adds_up(order, *pages)


def random_case(seed: int) -> Case:
    """A cart with one to four lines of gross or net prices, 7 or 19 % tax, whole and fractional quantities, and
    sometimes a percentage voucher, a percentage discount, shipping and payment costs."""
    rng = random.Random(seed)  # noqa: S311 - a fixed table of test cases, no secret
    lines = [
        Line(
            price=rng.randint(1, 20000) / 100 if rng.random() < 0.8 else rng.randint(1000, 200000) / 1000,
            amount=rng.choice([1, 2, 3, 5, 10, 2.5, 1.333, 0.75]),
            rate=rng.choice([7, 19]),
            calculator=rng.choice([GROSS, NET]),
        )
        for _ in range(rng.randint(1, 4))
    ]
    return Case(
        lines,
        shipping=rng.choice([0, 4.9, 5.95, 0.5 * rng.randint(1, 40)]),
        payment=rng.choice([0, 0, 2.5, 1.19]),
        voucher=(PERCENTAGE, rng.choice([2.5, 3, 5, 10])) if rng.random() < 0.5 else None,
        discounts=[(DISCOUNT_TYPE_PERCENTAGE, rng.choice([2, 3, 5]))] if rng.random() < 0.3 else [],
    )


@pytest.mark.parametrize("seed", range(60))
def test_random_carts_add_up(buy, seed):
    assert_adds_up(*buy(random_case(seed)))
