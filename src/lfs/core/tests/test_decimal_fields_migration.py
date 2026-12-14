"""The migrations that turn the float prices, rates and quantities of the master data and carts into Decimal fields:
a value moves over unchanged apart from the noise of its float, a value the field cannot hold stops the migration
with the rows to correct, and cart items with quantities no field can hold are deleted."""

from decimal import Decimal

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from lfs.catalog.models import Product

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def back_to_the_latest_migrations():
    """Leave the test database fully migrated for the other tests, also when a test fails half way."""
    yield
    executor = MigrationExecutor(connection)
    executor.migrate(executor.loader.graph.leaf_nodes())


def migrate(targets):
    """Migrate the test database to the targets and return the models of that state."""
    executor = MigrationExecutor(connection)
    executor.migrate(targets)
    executor.loader.build_graph()
    return executor.loader.project_state(targets).apps


def latest(app_label):
    return [key for key in MigrationExecutor(connection).loader.graph.leaf_nodes() if key[0] == app_label]


CATALOG_BEFORE = [("catalog", "0023_move_variant_reviews_to_parent")]
CART_BEFORE = [("cart", "0003_alter_cart_user")]


def test_prices_and_quantities_of_products_move_over_without_float_noise():
    old = migrate(CATALOG_BEFORE)
    product = old.get_model("catalog", "Product").objects.create(
        slug="tiles",
        price=0.1 + 0.2,
        effective_price=19.99,
        for_sale_price=15.32,
        packing_unit=0.715208,
        base_price_amount=0.39215,
        stock_amount=3 * 1.3,
    )
    per_package = old.get_model("catalog", "Product").objects.create(
        slug="boards",
        effective_price=10,
        base_price_amount=0.4681647,  # packages per m2 (1 / 2.136)
    )

    new = migrate(latest("catalog"))

    product = new.get_model("catalog", "Product").objects.get(pk=product.pk)
    assert (product.price, product.effective_price, product.for_sale_price) == (
        Decimal("0.30"),
        Decimal("19.99"),
        Decimal("15.32"),
    )
    assert (product.packing_unit, product.base_price_amount, product.stock_amount) == (
        Decimal("0.715208"),
        Decimal("0.39215"),
        Decimal("3.9"),
    )
    # A base price amount is a factor, not a quantity: more than six decimal places are rounded away.
    assert new.get_model("catalog", "Product").objects.get(pk=per_package.pk).base_price_amount == Decimal("0.468165")


def test_a_price_with_more_than_two_decimal_places_stops_the_migration_with_the_product():
    old = migrate(CATALOG_BEFORE)
    Product = old.get_model("catalog", "Product")
    Product.objects.create(slug="ok", price=9.99, effective_price=9.99)
    odd = Product.objects.create(slug="odd", price=15.325, effective_price=15.32)

    with pytest.raises(ValueError, match=rf"catalog\.Product\.price: 1 value .* \(ids {odd.pk}\b"):
        migrate(latest("catalog"))

    migrate(CATALOG_BEFORE)
    Product.objects.filter(pk=odd.pk).update(price=10, effective_price=10)
    migrate(latest("catalog"))


@pytest.mark.usefixtures("shop")
def test_cart_items_keep_their_quantities_and_items_with_impossible_quantities_are_deleted():
    tiles_product = Product.objects.create(slug="tiles")
    junk_product = Product.objects.create(slug="junk")
    old = migrate(CART_BEFORE)
    cart = old.get_model("cart", "Cart").objects.create(session="s")
    CartItem = old.get_model("cart", "CartItem")
    tiles = CartItem.objects.create(cart=cart, product_id=tiles_product.pk, amount=3 * 0.715208)
    junk = CartItem.objects.create(cart=cart, product_id=junk_product.pk, amount=1e62)

    new = migrate(latest("cart"))

    CartItem = new.get_model("cart", "CartItem")
    assert CartItem.objects.get(pk=tiles.pk).amount == Decimal("2.145624")
    assert not CartItem.objects.filter(pk=junk.pk).exists()
