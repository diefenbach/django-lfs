"""Saving the criteria tab of a discount, customer tax, payment or shipping method with htmx: the answer shows the
success message itself, so it is not left in the storage for the next page, which may be the shop."""

import pytest
from django.urls import reverse

from lfs.criteria.models import CartPriceCriterion
from lfs.customer_tax.models import CustomerTax
from lfs.discounts.models import Discount
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod

pytestmark = pytest.mark.django_db

CRITERIA_TABS = [
    (lambda: Discount.objects.create(name="Summer", value=10.0), "lfs_manage_discount_criteria"),
    (lambda: CustomerTax.objects.create(rate=19.0), "lfs_manage_customer_tax_criteria"),
    (lambda: PaymentMethod.objects.create(name="Invoice"), "lfs_manage_payment_method_criteria"),
    (lambda: ShippingMethod.objects.create(name="Standard"), "lfs_manage_shipping_method_criteria"),
]


@pytest.mark.parametrize(("create", "url_name"), CRITERIA_TABS, ids=["discount", "tax", "payment", "shipping"])
def test_htmx_save_shows_the_message_and_does_not_leave_it_for_the_shop(manager, create, url_name):
    obj = create()

    response = manager.post(
        reverse(url_name, kwargs={"id": obj.id}),
        {
            "type-1": "lfs.criteria.models.CartPriceCriterion",
            "operator-1": str(CartPriceCriterion.GREATER_THAN),
            "position-1": "10",
            "value-1": "100",
        },
        HTTP_HX_REQUEST="true",
    )

    content = response.content.decode()
    assert 'value="100.0"' in content
    assert "Criteria have been saved." in content
    assert "Criteria have been saved." not in manager.get("/").content.decode()
