"""Makes the titles of static block files and product attachments readable where they are still the raw file name
or were cut off when they were stored.

Before LFS 1.19.0 an upload was titled with its file name (``MW_Bauplan_2021.pdf``), cut to 50 characters; now it gets
a readable title (``MW Bauplan 2021``). The command gives the files uploaded before the same title, once after
upgrading.
"""

import os
import re
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from lfs.catalog.models import File, ProductAttachment, readable_file_title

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


# A suffix Django's storage adds to a file name that is already taken, at the end of the name without extension:
# "_" and 7 random letters or digits, or "_" and a small number in older versions. Uploading a stored file again
# stacks them ("price_list_2_aB3xY9z.pdf").
DJANGO_NAME_SUFFIX = re.compile(r"_(?:[A-Za-z0-9]{7}|[0-9]{1,2})$")


def _comparable(text: str) -> str:
    """``text`` with the separators ``readable_file_title`` replaces made spaces, in lower case."""
    return " ".join(text.replace("_", " ").split()).lower()


def _looks_random(suffix: str) -> bool:
    """Whether a suffix matched by ``DJANGO_NAME_SUFFIX`` looks random rather than like a word ("_aktuell")."""
    return suffix[1:].isdigit() or any(char.isdigit() or char.isupper() for char in suffix[2:])


def _names_without_suffixes(file_name: str, random_only: bool) -> list[str]:
    """``file_name`` and the names left after removing one Django suffix after another from its end, longest first;
    with ``random_only`` it stops at a suffix that looks like a word."""
    stem, extension = os.path.splitext(file_name)
    names = [file_name]
    while (suffix := DJANGO_NAME_SUFFIX.search(stem)) and suffix.start() > 0:
        if random_only and not _looks_random(suffix.group()):
            break
        stem = stem[: suffix.start()]
        names.append(stem + extension)
    return names


def completed_title(item: File | ProductAttachment) -> str | None:
    """The readable title of the uploaded file name if the title of the file was cut off when it was stored, else None.

    A title counts as cut off when it is the start, but not the whole, of the stored file name or of the name without
    the suffixes Django added to a name already taken (``x_aB3xY9z.pdf``, see ``DJANGO_NAME_SUFFIX``), raw
    (``MW_Bauplan_20``, ``x.pd``) or readable (``MW Bauplan 20``), compared in any case. The completed title comes from
    the shortest of these names that still holds the title, or that the title runs past into a suffix. A title equal
    to the readable title of one of the names is complete and stays.
    """
    title = _comparable(item.title or "")
    if any(
        title == _comparable(readable_file_title(name))
        for name in _names_without_suffixes(item.file_name, random_only=False)
    ):
        return None
    names = _names_without_suffixes(item.file_name, random_only=True)
    if not any(_comparable(name).startswith(title) for name in names):
        return None
    for name in reversed(names):
        readable = readable_file_title(name)
        if _comparable(name).startswith(title) or title.startswith(_comparable(readable) + " "):
            return readable
    return None


class Command(BaseCommand):
    """Replaces each raw title (see ``is_raw_title``) by the readable title the shop shows (``display_title``), and
    each title cut off when it was stored by the readable title of the uploaded file name (see ``completed_title``),
    both cut to the field's length and saved through ``save()``; titles written by hand stay as they are.
    ``--dry-run`` lists the changes instead."""

    help = (
        "Make the titles of static block files and product attachments readable where they are the file name or were "
        "cut off"
    )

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
                if is_raw_title(item):
                    new_title = item.display_title
                else:
                    new_title = completed_title(item) or ""
                new_title = new_title[:max_length]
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
