import logging
from typing import NamedTuple, TypedDict
from urllib.parse import urljoin

# django imports
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.db.models import QuerySet
from django.template.loader import render_to_string
from django.utils.translation import pgettext_lazy

# lfs imports
import lfs.core.utils
import lfs.marketing.utils
from lfs.catalog.models import Product
from lfs.marketing.models import OrderRatingMail
from lfs.order.models import Order

logger = logging.getLogger(__name__)


class RatingMailItem(TypedDict):
    """A product the rating mail asks the customer to review."""

    product_id: int
    product_name: str
    image_url: str


class RatingMailContent(TypedDict):
    """The rendered rating mail of an order and the products it lists."""

    text: str
    html: str
    order_items: list[RatingMailItem]


class RatingMailBatchResult(NamedTuple):
    """What a batch of rating mails came to: the orders mailed, and how many mails failed (their orders stay due).
    An order another run mails or has mailed counts as neither."""

    sent: list[Order]
    failed: int


class RatingMailService:
    """Service for handling rating mail operations."""

    def __init__(self, request=None):
        self.request = request
        self.ctype = ContentType.objects.get_for_model(Product)
        self.site = f"https://{Site.objects.get_current().domain}"
        self.shop = lfs.core.utils.get_default_shop()

    def get_orders_for_rating_mails(self) -> QuerySet[Order]:
        """Get orders that are eligible for rating mails (lfs.marketing.utils.get_orders_due_for_rating_mail)."""
        return lfs.marketing.utils.get_orders_due_for_rating_mail(self.shop)

    def generate_email_content(self, order: Order) -> RatingMailContent:
        """Render the text and HTML rating mail of the order.

        Both list the bought products, a variant as its parent, each with the absolute URL of its image; items whose
        product was deleted are left out."""
        order_items: list[RatingMailItem] = []
        for order_item in order.items.all():
            product = order_item.product
            if not product:
                continue
            if product.is_variant():
                product = product.parent

            image = product.get_image()
            order_items.append(
                {
                    "product_id": product.id,
                    "product_name": product.name,
                    # Absolute, as mail clients have no base URL; an absolute MEDIA_URL (a CDN) is kept as it is. ""
                    # when the product has no image.
                    "image_url": urljoin(self.site, image.image.url_100x100) if image and image.image else "",
                }
            )

        # Generate text content
        text_content = render_to_string(
            "lfs/reviews/rating_mail.txt",
            request=self.request,
            context={
                "order": order,
                "order_items": order_items,
                "content_type_id": self.ctype.id,
                "site": self.site,
            },
        )

        # Generate HTML content
        html_content = render_to_string(
            "lfs/reviews/rating_mail.html",
            request=self.request,
            context={
                "order": order,
                "order_items": order_items,
                "content_type_id": self.ctype.id,
                "site": self.site,
            },
        )

        return {
            "text": text_content,
            "html": html_content,
            "order_items": order_items,
        }

    def send_rating_mail(self, order: Order, is_test: bool = False, include_bcc: bool = False) -> bool:
        """Send the rating mail of ``order`` and mark the order as mailed; returns whether a mail was sent.

        A test mail goes to the shop's notification addresses and marks nothing. Otherwise the order is claimed
        first, in a transaction that holds its row lock while the mail is sent: an order that another run is mailing
        (its row is locked) or has mailed already is skipped and ``False`` returned, so that overlapping runs (the
        cron job and the button in the management) never mail an order twice. If sending fails, the error is raised
        and the transaction rolled back, so the order stays due for the next run.
        """
        if is_test:
            self._send(order, to=self.shop.get_notification_emails(), bcc=[])
            return True

        with transaction.atomic():
            # skip_locked: an order another run holds is left to that run instead of waiting for it.
            if not Order.objects.select_for_update(skip_locked=True).filter(pk=order.pk).exists():
                return False
            # Read after the lock, so that a run that mailed the order and committed since the due orders were
            # read is seen.
            if OrderRatingMail.objects.filter(order=order).exists():
                return False
            OrderRatingMail.objects.create(order=order)
            bcc = self.shop.get_notification_emails() if include_bcc else []
            self._send(order, to=[order.customer_email], bcc=bcc)
        return True

    def _send(self, order: Order, to: list[str], bcc: list[str]) -> None:
        """Render and send the rating mail of ``order``; errors of the mail server are raised."""
        content = self.generate_email_content(order)
        subject = pgettext_lazy("manage", "Please rate your products on ") + self.shop.name
        mail = EmailMultiAlternatives(
            subject=subject, body=content["text"], from_email=self.shop.from_email, to=to, bcc=bcc
        )
        mail.attach_alternative(content["html"], "text/html")
        mail.send()

    def send_rating_mails_batch(
        self, orders: list[Order], is_test: bool = False, include_bcc: bool = False
    ) -> RatingMailBatchResult:
        """Send the rating mails of ``orders`` (see ``send_rating_mail``); a failing mail is logged with its traceback
        and does not stop the others."""
        sent_orders = []
        failed = 0

        for order in orders:
            try:
                if self.send_rating_mail(order, is_test=is_test, include_bcc=include_bcc):
                    sent_orders.append(order)
            except Exception:
                # One failing mail must not stop the others; the order stays due.
                logger.exception("Rating mail for order %s could not be sent", order.pk)
                failed += 1

        return RatingMailBatchResult(sent=sent_orders, failed=failed)
