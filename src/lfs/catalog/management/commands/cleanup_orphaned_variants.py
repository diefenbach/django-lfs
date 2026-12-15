"""Deletes the variants whose parent product is gone. Deleting a product left its variants behind without a parent
before LFS 1.18.6; now its variants are deleted with it, so the command is run once after upgrading."""

from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from lfs.catalog.models import Product
from lfs.catalog.settings import VARIANT


class Command(BaseCommand):
    """Deletes variants without a parent product, with everything that is deleted with a product (images,
    attachments, property values, cart items); orders keep their items. ``--dry-run`` lists them instead."""

    help = "Remove variants whose parent product has been deleted"

    def add_arguments(self, parser: CommandParser) -> None:
        """Adds ``--dry-run``."""
        parser.add_argument("--dry-run", action="store_true", help="List the variants instead of removing them")

    def handle(self, *args: Any, **options: Any) -> None:
        """Lists the variants without a parent, deletes them unless it is a dry run, and reports how many."""
        orphans = Product.objects.filter(sub_type=VARIANT, parent__isnull=True).order_by("pk")
        for pk, sku, name in orphans.values_list("pk", "sku", "name"):
            self.stdout.write(f"#{pk} {sku} {name}")
        count = orphans.count()
        if options["dry_run"]:
            self.stdout.write(f"Would remove {count} variants without a parent product")
            return
        orphans.delete()
        self.stdout.write(f"Removed {count} variants without a parent product")
