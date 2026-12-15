"""Deletes the criteria of shipping and payment method prices that are gone. Deleting a price left its criteria behind
before LFS 1.18.6; now they are deleted with it, so the command is run once after upgrading."""

from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand, CommandParser
from django.db.models import Q

from lfs.criteria.models import Criterion
from lfs.payment.models import PaymentMethodPrice
from lfs.shipping.models import ShippingMethodPrice


class Command(BaseCommand):
    """Deletes the criteria whose shipping or payment method price does not exist any more; criteria of anything else
    are left alone. ``--dry-run`` lists them instead."""

    help = "Remove criteria of shipping and payment method prices that have been deleted"

    def add_arguments(self, parser: CommandParser) -> None:
        """Adds ``--dry-run``."""
        parser.add_argument("--dry-run", action="store_true", help="List the criteria instead of removing them")

    def handle(self, *args: Any, **options: Any) -> None:
        """Lists the criteria of deleted prices, deletes them unless it is a dry run, and reports how many."""
        orphaned = Q(pk__in=[])
        for model in (ShippingMethodPrice, PaymentMethodPrice):
            content_type = ContentType.objects.get_for_model(model)
            orphaned |= Q(content_type=content_type) & ~Q(content_id__in=model.objects.values("pk"))
        orphans = Criterion.objects.filter(orphaned).select_related("content_type").order_by("pk")
        for criterion in orphans:
            owner = criterion.content_type.model_class()._meta.verbose_name
            self.stdout.write(f"#{criterion.pk} {criterion.get_content_object()} of {owner} {criterion.content_id}")
        count = orphans.count()
        if options["dry_run"]:
            self.stdout.write(f"Would remove {count} criteria of deleted prices")
            return
        orphans.delete()
        self.stdout.write(f"Removed {count} criteria of deleted prices")
