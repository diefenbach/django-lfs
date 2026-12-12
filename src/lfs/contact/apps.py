"""App configuration of the contact form."""

from django.apps import AppConfig


class ContactConfig(AppConfig):
    """The contact form and the system checks for the former package lfs-contact."""

    name = "lfs.contact"

    def ready(self) -> None:
        """Register the system checks."""
        from lfs.contact import checks  # noqa: F401 - registers the checks
