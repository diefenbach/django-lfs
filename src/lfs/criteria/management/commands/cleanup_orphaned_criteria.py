"""Deletes the criteria whose owner is gone. Deleting a shipping or payment method, one of their prices, a discount or
a customer tax left its criteria behind before LFS 1.18.6; now they are deleted with it, so the command is run once
after upgrading."""

from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand, CommandParser

from lfs.criteria.models import Criterion


class Command(BaseCommand):
    """Deletes the criteria whose owner does not exist any more and reports how many per kind of owner. Criteria of a
    model that is not installed (an add-on removed from the settings) are kept, as their owners cannot be checked.
    ``--dry-run`` only counts them."""

    help = "Remove criteria whose owner (shipping or payment method, price, discount, customer tax) has been deleted"

    def add_arguments(self, parser: CommandParser) -> None:
        """Adds ``--dry-run``."""
        parser.add_argument("--dry-run", action="store_true", help="Count the criteria instead of removing them")

    def handle(self, *args: Any, **options: Any) -> None:
        """Counts the orphaned criteria per kind of owner, deletes them unless it is a dry run, and reports the total."""
        owner_types = ContentType.objects.filter(pk__in=Criterion.objects.values("content_type")).order_by("pk")
        counts: dict[str, int] = {}
        total = 0
        for content_type in owner_types:
            criteria = Criterion.objects.filter(content_type=content_type)
            model = content_type.model_class()
            if model is None:
                name = f"{content_type.app_label}.{content_type.model}"
                self.stdout.write(f"Kept {criteria.count()} criteria of {name}, which is not installed")
                continue
            orphans = criteria.exclude(content_id__in=model._base_manager.values("pk"))
            count = orphans.count()
            if count:
                counts[str(model._meta.verbose_name)] = count
                total += count
                if not options["dry_run"]:
                    orphans.delete()
        for name, count in sorted(counts.items()):
            self.stdout.write(f"{name}: {count}")
        verb = "Would remove" if options["dry_run"] else "Removed"
        self.stdout.write(f"{verb} {total} orphaned criteria")
