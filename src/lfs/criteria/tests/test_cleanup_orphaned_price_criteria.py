"""The command cleanup_orphaned_price_criteria deletes the criteria of shipping and payment method prices that are gone
(left behind by deleting a price before LFS 1.18.6), and leaves every other criterion alone."""

import io

import pytest
from django.core.management import call_command

from lfs.criteria.models import CartPriceCriterion, Criterion, WeightCriterion
from lfs.discounts.models import Discount
from lfs.payment.models import PaymentMethod, PaymentMethodPrice
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice

pytestmark = pytest.mark.django_db


@pytest.fixture
def criteria() -> dict[str, Criterion]:
    """Criteria of a kept shipping price, a kept payment price, a shipping method and a discount, and the criteria
    of a deleted shipping price and a deleted payment price, as deleting a price left them behind."""
    shipping = ShippingMethod.objects.create(name="Express")
    payment = PaymentMethod.objects.create(name="Invoice")
    shipping_price = ShippingMethodPrice.objects.create(shipping_method=shipping, price=2.0)
    payment_price = PaymentMethodPrice.objects.create(payment_method=payment, price=1.0)
    gone_shipping = ShippingMethodPrice.objects.create(shipping_method=shipping, price=3.0)
    gone_payment = PaymentMethodPrice.objects.create(payment_method=payment, price=4.0)
    gt = Criterion.GREATER_THAN
    result = {
        "shipping_price": CartPriceCriterion.objects.create(content=shipping_price, operator=gt, value=1),
        "payment_price": CartPriceCriterion.objects.create(content=payment_price, operator=gt, value=2),
        "method": CartPriceCriterion.objects.create(content=shipping, operator=gt, value=3),
        "discount": CartPriceCriterion.objects.create(content=Discount.objects.create(value=5), operator=gt, value=4),
        "orphan": WeightCriterion.objects.create(content=gone_shipping, operator=gt, value=5),
        "orphan2": CartPriceCriterion.objects.create(content=gone_payment, operator=gt, value=6),
    }
    # What deleting a price left behind before its criteria were deleted with it.
    ShippingMethodPrice.objects.filter(pk=gone_shipping.pk)._raw_delete(using="default")
    PaymentMethodPrice.objects.filter(pk=gone_payment.pk)._raw_delete(using="default")
    return result


def test_deletes_the_criteria_of_deleted_prices_and_keeps_the_rest(criteria):
    out = io.StringIO()

    call_command("cleanup_orphaned_price_criteria", stdout=out)

    kept = ["shipping_price", "payment_price", "method", "discount"]
    assert sorted(Criterion.objects.values_list("pk", flat=True)) == sorted(criteria[key].pk for key in kept)
    assert not WeightCriterion.objects.exists()
    assert CartPriceCriterion.objects.count() == 4
    assert "Removed 2 criteria of deleted prices" in out.getvalue()


def test_dry_run_lists_the_orphaned_criteria_and_deletes_nothing(criteria):
    out = io.StringIO()

    call_command("cleanup_orphaned_price_criteria", "--dry-run", stdout=out)

    assert Criterion.objects.count() == 6
    orphan = criteria["orphan"]
    assert f"#{orphan.pk} Weight: " in out.getvalue()
    assert f"of shipping method price {orphan.content_id}\n" in out.getvalue()
    assert "Would remove 2 criteria of deleted prices" in out.getvalue()


def test_without_orphans_nothing_is_deleted(criteria):
    Criterion.objects.filter(pk__in=[criteria["orphan"].pk, criteria["orphan2"].pk]).delete()

    call_command("cleanup_orphaned_price_criteria", stdout=io.StringIO())

    assert Criterion.objects.count() == 4
