# django imports
from decimal import Decimal

from django.contrib.contenttypes.fields import GenericRelation
from django.db import models
from django.utils.translation import gettext_lazy as _

# lfs imports
from lfs.criteria.base import Criteria


class CustomerTax(models.Model, Criteria):
    """
    Represent a customer tax rate.

    **Attributes**:

    rate
        The tax rate in percent.

    description
        The description of the tax rate.
    """

    rate = models.DecimalField(_("Rate"), max_digits=5, decimal_places=2, default=Decimal("0"))
    description = models.TextField(_("Description"), blank=True)

    # Deleting the customer tax deletes its criteria; they are edited through Criteria.
    criteria_objects = GenericRelation(
        "criteria.Criterion", content_type_field="content_type", object_id_field="content_id"
    )

    class Meta:
        app_label = "customer_tax"
