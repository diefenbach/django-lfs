"""The migrations that store the amounts of orders and order items as Decimal: every amount keeps the cents LFS
showed and charged for it (the stored float rounded half up, as the filter ``currency`` and PayPal did), not the
cents a cast in the database would give."""

from decimal import Decimal

import pytest
from django.contrib.contenttypes.models import ContentType
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def back_to_the_latest_migrations():
    """Leave the test database fully migrated for the other tests, also when a test fails half way."""
    yield
    executor = MigrationExecutor(connection)
    executor.migrate(executor.loader.graph.leaf_nodes())


BEFORE = [("order", "0006_settings_independent_fields")]


def migrate(targets):
    """Migrate the test database to the targets and return the models of that state."""
    executor = MigrationExecutor(connection)
    executor.migrate(targets)
    executor.loader.build_graph()
    return executor.loader.project_state(targets).apps


def latest():
    executor = MigrationExecutor(connection)
    return [key for key in executor.loader.graph.leaf_nodes() if key[0] == "order"]


def test_order_amounts_keep_the_cents_that_were_shown_and_charged():
    old = migrate(BEFORE)
    content_type = ContentType.objects.get_for_model(ContentType)
    order = old.get_model("order", "Order").objects.create(
        state=0,
        price=881.2849999999999,  # shown and charged as 881.28; a cast in PostgreSQL gives 881.29
        tax=140.70975630252103,
        shipping_price=0.1 + 0.2,
        shipping_tax=0.0,
        voucher_price=-3.5,
        sa_content_type_id=content_type.id,
        sa_object_id=1,
        ia_content_type_id=content_type.id,
        ia_object_id=1,
    )
    item = order.items.create(
        price_gross=45.974999999999994,  # 3 * 15.325, shown as 45.97
        price_net=38.63445378151261,
        tax=7.340546218487394,
        product_price_gross=15.325,  # the float below 15.325, shown as 15.32
        product_amount=2.145624,
    )
    without_amount = order.items.create(price_gross=1.0, product_amount=None)

    new = migrate(latest())

    order = new.get_model("order", "Order").objects.get(pk=order.pk)
    assert (order.price, order.tax, order.shipping_price, order.voucher_price) == (
        Decimal("881.28"),
        Decimal("140.71"),
        Decimal("0.30"),
        Decimal("-3.50"),
    )
    OrderItem = new.get_model("order", "OrderItem")
    item = OrderItem.objects.get(pk=item.pk)
    assert (item.price_gross, item.price_net, item.tax, item.product_price_gross, item.product_amount) == (
        Decimal("45.97"),
        Decimal("38.63"),
        Decimal("7.34"),
        Decimal("15.32"),
        Decimal("2.145624"),
    )
    assert OrderItem.objects.get(pk=without_amount.pk).product_amount is None
