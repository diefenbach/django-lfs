"""The command cleanup_orphaned_criteria deletes the criteria whose owner (shipping or payment method, their prices,
discount, customer tax) is gone, as deleting an owner left them behind before LFS 1.18.6, and leaves the criteria of
every living owner alone."""

import io

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.db.models import Model

from lfs.criteria.models import CartPriceCriterion, Criterion, WeightCriterion
from lfs.customer_tax.models import CustomerTax
from lfs.discounts.models import Discount
from lfs.payment.models import PaymentMethod, PaymentMethodPrice
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice

pytestmark = pytest.mark.django_db


def _owners() -> list[Model]:
    """One owner of criteria of each kind; the shipping method is inactive."""
    shipping = ShippingMethod.objects.create(name="Express", active=False)
    payment = PaymentMethod.objects.create(name="Invoice")
    return [
        shipping,
        payment,
        ShippingMethodPrice.objects.create(shipping_method=shipping, price=2.0),
        PaymentMethodPrice.objects.create(payment_method=payment, price=1.0),
        Discount.objects.create(name="Spring", value=5),
        CustomerTax.objects.create(rate=19),
    ]


def _criterion(owner: Model, value: int) -> Criterion:
    return CartPriceCriterion.objects.create(content=owner, operator=Criterion.GREATER_THAN, value=value)


def _remove(owner: Model) -> None:
    """Delete ``owner`` without its criteria, as deleting it did before LFS 1.18.6."""
    type(owner).objects.filter(pk=owner.pk)._raw_delete(using="default")


@pytest.fixture
def kept() -> list[int]:
    """The ids of the criteria of living owners of every kind."""
    return [_criterion(owner, 10).pk for owner in _owners()]


@pytest.fixture
def orphans(kept) -> list[int]:
    """The ids of the criteria of gone owners: two of a shipping method, one of each other kind (one of them a weight
    criterion)."""
    owners = _owners()
    shipping, payment, shipping_price, payment_price, discount, customer_tax = owners
    ids = [_criterion(owner, 20).pk for owner in owners]
    ids.append(WeightCriterion.objects.create(content=shipping, operator=Criterion.GREATER_THAN, value=30).pk)
    # Prices before their methods: deleting a method in the database would take its prices with it.
    for owner in [shipping_price, payment_price, shipping, payment, discount, customer_tax]:
        _remove(owner)
    return ids


def test_deletes_the_criteria_of_gone_owners_and_keeps_those_of_living_ones(kept, orphans):
    """Catches orphans that stay, criteria of living owners (also of an inactive method) that are deleted, and the
    child rows of a criterion (cart price, weight) that stay without their criterion."""
    out = io.StringIO()

    call_command("cleanup_orphaned_criteria", stdout=out)

    assert sorted(Criterion.objects.values_list("pk", flat=True)) == sorted(kept)
    assert CartPriceCriterion.objects.count() == 6
    assert not WeightCriterion.objects.exists()
    assert out.getvalue().splitlines() == [
        "customer tax: 1",
        "discount: 1",
        "payment method: 1",
        "payment method price: 1",
        "shipping method: 2",
        "shipping method price: 1",
        "Removed 7 orphaned criteria",
    ]


def test_dry_run_counts_the_orphaned_criteria_and_deletes_nothing(kept, orphans):
    """Catches a dry run that deletes."""
    out = io.StringIO()

    call_command("cleanup_orphaned_criteria", "--dry-run", stdout=out)

    assert Criterion.objects.count() == 13
    assert WeightCriterion.objects.count() == 1
    assert "shipping method: 2\n" in out.getvalue()
    assert out.getvalue().endswith("Would remove 7 orphaned criteria\n")


def test_without_orphans_nothing_is_deleted(kept):
    out = io.StringIO()

    call_command("cleanup_orphaned_criteria", stdout=out)

    assert sorted(Criterion.objects.values_list("pk", flat=True)) == sorted(kept)
    assert out.getvalue() == "Removed 0 orphaned criteria\n"


def test_keeps_the_criteria_of_an_owner_whose_model_is_not_installed(kept):
    """Catches deleting the criteria of an add-on that is only uninstalled for now: its owners cannot be checked."""
    gone_model = ContentType.objects.create(app_label="removed_addon", model="zone")
    Criterion.objects.create(content_type=gone_model, content_id=1, operator=Criterion.GREATER_THAN)
    out = io.StringIO()

    call_command("cleanup_orphaned_criteria", stdout=out)

    assert Criterion.objects.count() == 7
    assert (
        out.getvalue() == "Kept 1 criteria of removed_addon.zone, which is not installed\nRemoved 0 orphaned criteria\n"
    )
