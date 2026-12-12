import logging
from typing import TypedDict
from urllib.parse import urljoin

# django imports
from django.contrib.contenttypes.models import ContentType
from django.contrib.sites.models import Site
from django.core.mail import EmailMultiAlternatives
from django.db.models import QuerySet
from django.template.loader import render_to_string
from django.utils.translation import gettext_lazy as _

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

    def send_rating_mail(self, order, is_test=False, include_bcc=False):
        """Send rating mail for a given order."""
        # Generate email content
        content = self.generate_email_content(order)

        # Prepare email details
        subject = _("Please rate your products on ") + self.shop.name
        from_email = self.shop.from_email

        if is_test:
            to = self.shop.get_notification_emails()
            bcc = []
        else:
            to = [order.customer_email]
            if include_bcc:
                bcc = self.shop.get_notification_emails()
            else:
                bcc = []

        # Create and send email
        mail = EmailMultiAlternatives(subject=subject, body=content["text"], from_email=from_email, to=to, bcc=bcc)
        mail.attach_alternative(content["html"], "text/html")
        mail.send()

        if not is_test:
            # Only now: an order whose mail failed stays due and is sent with the next run.
            OrderRatingMail.objects.create(order=order)

        return True

    def send_rating_mails_batch(self, orders, is_test=False, include_bcc=False):
        """Send rating mails for multiple orders."""
        sent_orders = []

        for order in orders:
            try:
                self.send_rating_mail(order, is_test=is_test, include_bcc=include_bcc)
                sent_orders.append(order)
            except Exception:
                # One failing mail must not stop the others; the order stays due.
                logger.exception("Rating mail for order %s could not be sent", order.pk)

        return sent_orders
