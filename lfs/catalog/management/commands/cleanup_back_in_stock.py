"""Deletes the back-in-stock notifications that were not confirmed within 7 days or whose mail went out more than 30
days ago."""

import datetime
from typing import Any

from django.core.management.base import BaseCommand
from django.utils import timezone

from lfs.catalog.models import BackInStockSubscription

# Days a customer has to click the link of the confirmation mail.
CONFIRMATION_DAYS = 7
# Days a notification is kept after its back-in-stock mail went out.
NOTIFIED_DAYS = 30


class Command(BaseCommand):
    """Deletes unconfirmed back-in-stock notifications older than 7 days and notified ones 30 days after their mail;
    confirmed ones keep waiting. Run by ``lfs_cleanup``."""

    help = "Remove back-in-stock notifications not confirmed within 7 days or notified more than 30 days ago"

    def handle(self, *args: Any, **options: Any) -> None:
        """Deletes them and reports how many."""
        now = timezone.now()
        unconfirmed, _ = BackInStockSubscription.objects.filter(
            confirmed__isnull=True, created__lt=now - datetime.timedelta(days=CONFIRMATION_DAYS)
        ).delete()
        self.stdout.write(f"Removed {unconfirmed} unconfirmed back-in-stock notifications")
        notified, _ = BackInStockSubscription.objects.filter(
            notified__lt=now - datetime.timedelta(days=NOTIFIED_DAYS)
        ).delete()
        self.stdout.write(f"Removed {notified} back-in-stock notifications 30 days after their mail")
