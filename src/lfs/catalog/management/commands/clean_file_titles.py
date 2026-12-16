"""Makes the titles of static block files and product attachments readable where they are still the raw file name.

Before LFS 1.18.6 an upload was titled with its file name (``MW_Bauplan_2021.pdf``); now it gets a readable title
(``MW Bauplan 2021``). The command gives the files uploaded before the same title, once after upgrading.
"""

import os
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from lfs.catalog.models import File, ProductAttachment

KINDS: tuple[tuple[type[File] | type[ProductAttachment], str], ...] = (
    (File, "Static block file"),
    (ProductAttachment, "Product attachment"),
)


def is_raw_title(item: File | ProductAttachment) -> bool:
    """Whether the title of the file is still the raw file name: empty, the name of the stored file, or ending with
    the extension of the stored file (in any case). Other titles were written by hand."""
    title = item.title or ""
    extension = os.path.splitext(item.file_name)[1]
    return not title or title == item.file_name or bool(extension and title.lower().endswith(extension.lower()))


class Command(BaseCommand):
    """Replaces each raw title (see ``is_raw_title``) by the readable title the shop shows (``display_title``), saved
    through ``save()``; titles written by hand stay as they are. ``--dry-run`` lists the changes instead."""

    help = "Make the titles of static block files and product attachments readable where they are the file name"

    def add_arguments(self, parser: CommandParser) -> None:
        """Adds ``--dry-run``."""
        parser.add_argument("--dry-run", action="store_true", help="List the changes instead of saving them")

    def handle(self, *args: Any, **options: Any) -> None:
        """Lists each title to clean (id, old and new title), saves it unless it is a dry run, and reports the
        counts."""
        counts = []
        for model, label in KINDS:
            max_length = model._meta.get_field("title").max_length
            count = 0
            for item in model.objects.order_by("pk"):
                if not is_raw_title(item):
                    continue
                new_title = item.display_title[:max_length]
                if not new_title or new_title == item.title:
                    continue
                self.stdout.write(f"{label} #{item.pk}: {item.title!r} -> {new_title!r}")
                if not options["dry_run"]:
                    item.title = new_title
                    item.save()
                count += 1
            counts.append(count)
        verb = "Would clean" if options["dry_run"] else "Cleaned"
        self.stdout.write(
            f"{verb} {sum(counts)} titles ({counts[0]} static block files, {counts[1]} product attachments)"
        )
