"""Deletes the back-in-stock notifications that were not confirmed within 7 days."""

import datetime
from typing import Any

from django.core.management.base import BaseCommand
from django.utils import timezone

from lfs.catalog.models import BackInStockSubscription

# Days a customer has to click the link of the confirmation mail.
CONFIRMATION_DAYS = 7


class Command(BaseCommand):
    """Deletes unconfirmed back-in-stock notifications older than 7 days; confirmed ones keep waiting. Run by
    ``lfs_cleanup``."""

    help = "Remove back-in-stock notifications that were not confirmed within 7 days"

    def handle(self, *args: Any, **options: Any) -> None:
        """Deletes them and reports how many."""
        cutoff = timezone.now() - datetime.timedelta(days=CONFIRMATION_DAYS)
        count, _ = BackInStockSubscription.objects.filter(confirmed__isnull=True, created__lt=cutoff).delete()
        self.stdout.write(f"Removed {count} unconfirmed back-in-stock notifications")
