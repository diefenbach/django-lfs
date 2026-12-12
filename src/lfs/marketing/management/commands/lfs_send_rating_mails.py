"""Sends the due rating mails, for a daily cron job: the same mails the button on the management's rating mails page
sends."""

from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from lfs.manage.review_mails.services import RatingMailService


class Command(BaseCommand):
    """Sends a rating mail to each order that is due (``lfs.marketing.utils.get_orders_due_for_rating_mail``) and marks
    the orders as mailed. Only with ``--bcc`` does each mail go as a copy to the shop's notification addresses too. A
    mail that fails is logged with its traceback and its order stays due for the next run. Runs that overlap (a second
    cron job, or the button in the management) never mail the same order twice."""

    help = "Send the due rating mails to the customers, without a copy to the shop unless --bcc is given"

    def add_arguments(self, parser: CommandParser) -> None:
        """Adds --dry-run and --bcc."""
        parser.add_argument("--dry-run", action="store_true", help="Only print how many rating mails are due")
        parser.add_argument(
            "--bcc", action="store_true", help="Send a copy of each mail to the shop's notification addresses"
        )

    def handle(self, *args: Any, **options: Any) -> None:
        """Sends the mails (or only counts them with --dry-run) and reports how many."""
        service = RatingMailService()
        orders = list(service.get_orders_for_rating_mails())
        if options["dry_run"]:
            self.stdout.write(f"{len(orders)} rating mails are due")
            return
        sent, failed = service.send_rating_mails_batch(orders, include_bcc=options["bcc"])
        self.stdout.write(f"Sent {len(sent)} rating mails" + (f", {failed} failed" if failed else ""))
