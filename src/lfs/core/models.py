# django imports
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

# lfs imports
from lfs.checkout.settings import CHECKOUT_TYPES
from lfs.checkout.settings import CHECKOUT_TYPE_SELECT
from lfs.core.fields.thumbs import ImageWithThumbsField
from lfs.catalog.models import DeliveryTime
from lfs.catalog.models import StaticBlock
from lfs.settings import lfs_setting
from lfs.core.fields.settings_choices import SettingsChoicesCharField
from lfs.core.validators import validate_link
from lfs.order.settings import CLOSED

# schema.org values of MerchantReturnPolicy.returnFees and .returnMethod
RETURN_FEES_CHOICES = [
    ("FreeReturn", pgettext_lazy("manage", "Free return")),
    ("ReturnFeesCustomerResponsibility", pgettext_lazy("manage", "Customer pays the return")),
]
RETURN_METHOD_CHOICES = [
    ("ReturnByMail", pgettext_lazy("manage", "By mail")),
    ("ReturnInStore", pgettext_lazy("manage", "In store")),
]


class Country(models.Model):
    """Holds country relevant data for the shop."""

    code = models.CharField(_("Country code"), max_length=2)
    name = models.CharField(_("Name"), max_length=100)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "Countries"
        ordering = ("name",)
        app_label = "core"


class ActionGroup(models.Model):
    """Actions of a action group can be displayed on several parts of the web
    page.

    **Attributes**:

    name
        The name of the group.
    """

    name = models.CharField(_("Name"), blank=True, max_length=100, unique=True)

    class Meta:
        ordering = ("name",)
        app_label = "core"

    def __str__(self):
        return self.name

    def get_actions(self):
        """Returns the actions of this group."""
        return self.actions.filter(active=True)


class Action(models.Model):
    """A action is a link which belongs to a action groups.

    **Attributes**:

    group
        The belonging group.

    title
        The title of the menu tab.

    link
        The link to the object.

    active
        If true the tab is displayed.

    position
        the position of the tab within the menu.

    parent
        Parent tab to create a tree.
    """

    active = models.BooleanField(_("Active"), default=False)
    title = models.CharField(_("Title"), max_length=40)
    link = models.CharField(_("Link"), max_length=100, validators=[validate_link])
    group = models.ForeignKey(ActionGroup, models.CASCADE, verbose_name=_("Group"), related_name="actions")
    position = models.IntegerField(_("Position"), default=999)
    parent = models.ForeignKey("self", models.SET_NULL, verbose_name=_("Parent"), blank=True, null=True)

    def __str__(self):
        return self.title

    class Meta:
        ordering = ("position",)
        app_label = "core"


def default_rating_mail_states() -> list[int]:
    """The order states that get a rating mail in a new shop: closed only."""
    return [CLOSED]


class Shop(models.Model):
    """
    Holds all shop related information.

    name
       The name of the shop. This is used for the the title of the HTML pages

    shop_owner
       The shop owner. This is displayed within several places for instance the
       checkout page

    city
       Where the shop is. The management dashboard shows the weather there.

    from_email
       This e-mail address is used for the from header of all outgoing e-mails

    notification_emails
       This e-mail addresses are used for incoming notification e-mails, e.g.
       received an order. One e-mail address per line.

    description
       A description of the shop

    image
      An image which can be used as default image if a category doesn't have one

    product_cols, product_rows, category_cols
       Upmost format information, which defines how products and categories are
       displayed within several views. These may be inherited by categories and
       sub categories.

    delivery_time
        The default delivery time, which is used if no delivery time can be
        calculated for a product.

    google_analytics_id
       Used to generate google analytics tracker code and e-commerce code. the
       id has the format UA-xxxxxxx-xx and is provided by Google.

    ga_site_tracking
       If selected and the google_analytics_id is given google analytics site
       tracking code is inserted into the HTML source code.

    ga_ecommerce_tracking
       If selected and the google_analytics_id is given google analytics
       e-commerce tracking code is inserted into the HTML source code.

    countries
       Selected countries will be offered to the shop customer tho choose for
       shipping and invoice address.

    default_country
       This country will be used to calculate shipping price if the shop
       customer doesn't have select a country yet.

    use_international_currency_code
        If this is True the international currency code from the current locale
        is used.

    price_calculator
        Class that implements lfs.price.PriceCalculator for calculating product
        price. This is the default price calculator for all products.

    checkout_type
       Decides whether the customer has to login, has not to login or has the
       choice to to login or not to be able to check out.

    confirm_toc
       If this is activated the shop customer has to confirm terms and
       conditions to checkout.

    back_in_stock_notifications
       If this is activated, a product that is not deliverable offers a form
       to get one mail when it is deliverable again (with double opt-in).

    privacy_policy_url
       The page with the shop's privacy policy; forms that ask for an e-mail
       address link to it.

    rating_mail_delay
       Days after an order is closed until it is due for a rating mail.

    rating_mail_max_age
       Orders closed longer ago than this many days get no rating mail.

    shipping_costs_page
       The page about shipping costs; the note "inc. VAT" below prices links
       to it. Without a page the note is plain text.

    rating_mail_states
       The order states (numbers) whose orders get a rating mail, by default
       closed only. Delay and maximum age count from the order's last change
       of state. No state means no rating mails.

    meta*
        This information is used within HTML meta tags of the shop view.
    """

    name = models.CharField(_("Name"), max_length=30)
    shop_owner = models.CharField(_("Shop owner"), max_length=100, blank=True)
    city = models.CharField(
        _("City"),
        max_length=100,
        blank=True,
        help_text=_("Where the shop is. The dashboard shows the weather there."),
    )
    from_email = models.EmailField(_("From e-mail address"))
    notification_emails = models.TextField(_("Notification email addresses"))

    description = models.TextField(_("Description"), blank=True)
    image = ImageWithThumbsField(
        _("Image"), upload_to="images", blank=True, null=True, sizes=((60, 60), (100, 100), (200, 200), (400, 400))
    )
    static_block = models.ForeignKey(
        StaticBlock, models.SET_NULL, verbose_name=_("Static block"), blank=True, null=True, related_name="shops"
    )

    product_cols = models.IntegerField(_("Product cols"), default=1)
    product_rows = models.IntegerField(_("Product rows"), default=10)
    category_cols = models.IntegerField(_("Category cols"), default=1)
    delivery_time = models.ForeignKey(
        DeliveryTime, models.SET_NULL, verbose_name=_("Delivery time"), blank=True, null=True
    )

    google_analytics_id = models.CharField(_("Google Analytics ID"), blank=True, max_length=20)
    ga_site_tracking = models.BooleanField(_("Google Analytics Site Tracking"), default=False)
    ga_ecommerce_tracking = models.BooleanField(_("Google Analytics E-Commerce Tracking"), default=False)

    invoice_countries = models.ManyToManyField(Country, verbose_name=_("Invoice countries"), related_name="invoice")
    shipping_countries = models.ManyToManyField(Country, verbose_name=_("Shipping countries"), related_name="shipping")
    default_country = models.ForeignKey(
        Country, models.SET_NULL, verbose_name=_("Default shipping country"), blank=True, null=True
    )

    use_international_currency_code = models.BooleanField(_("Use international currency codes"), default=False)
    price_calculator = SettingsChoicesCharField(
        choices=lfs_setting("LFS_PRICE_CALCULATORS"),
        max_length=255,
        default=lfs_setting("LFS_PRICE_CALCULATORS")[0][0],
        verbose_name=_("Price calculator"),
    )

    checkout_type = models.PositiveSmallIntegerField(
        _("Checkout type"), choices=CHECKOUT_TYPES, default=CHECKOUT_TYPE_SELECT
    )
    confirm_toc = models.BooleanField(_("Confirm TOC"), default=False)

    meta_title = models.CharField(_("Meta title"), blank=True, default="<name>", max_length=80)
    meta_keywords = models.TextField(_("Meta keywords"), blank=True)
    meta_description = models.TextField(_("Meta description"), blank=True)

    # Return policy, written as schema.org MerchantReturnPolicy into every product offer.
    return_days = models.PositiveSmallIntegerField(
        _("Return days"), default=14, help_text=_("Days to return a product; 0 means no returns.")
    )
    return_fees = models.CharField(_("Return fees"), choices=RETURN_FEES_CHOICES, default="FreeReturn", max_length=40)
    return_method = models.CharField(
        _("Return method"), choices=RETURN_METHOD_CHOICES, default="ReturnByMail", max_length=40
    )
    shipping_costs_page = models.ForeignKey(
        "page.Page",
        models.SET_NULL,
        verbose_name=_("Shipping costs page"),
        blank=True,
        null=True,
        related_name="+",
        help_text=_('The note "inc. VAT" below prices links to this page; without a page it is plain text.'),
    )
    return_policy_url = models.CharField(
        _("Return policy page"),
        blank=True,
        max_length=255,
        help_text=_("Path or URL of the page with the return policy, e.g. /page/widerrufsbelehrung/."),
    )

    back_in_stock_notifications = models.BooleanField(
        _("Back-in-stock notifications"),
        default=True,
        help_text=_(
            "Customers can leave their e-mail address on a product that is not deliverable and get one mail when it "
            "is deliverable again."
        ),
    )
    privacy_policy_url = models.CharField(
        _("Privacy policy page"),
        blank=True,
        max_length=255,
        help_text=_("Path or URL of the page with the privacy policy, e.g. /page/datenschutz/."),
    )
    rating_mail_delay = models.PositiveSmallIntegerField(
        _("Rating mail delay (days)"),
        default=14,
        help_text=_("Days after an order is closed until its customer is asked to rate the products."),
    )
    rating_mail_max_age = models.PositiveSmallIntegerField(
        _("Rating mail maximum age (days)"),
        default=60,
        help_text=_("Orders closed longer ago than this get no rating mail."),
    )
    rating_mail_states = models.JSONField(
        _("Rating mail order states"),
        default=default_rating_mail_states,
        blank=True,
        help_text=_("Orders in these states get a rating mail; none chosen, no rating mails are sent."),
    )

    class Meta:
        permissions = (("manage_shop", "Manage shop"),)
        app_label = "core"

    def __str__(self):
        return self.name

    def clean(self) -> None:
        """Refuses a rating mail maximum age that is not longer than the delay: no order would ever be mailed."""
        if (
            self.rating_mail_delay is not None
            and self.rating_mail_max_age is not None
            and self.rating_mail_max_age <= self.rating_mail_delay
        ):
            raise ValidationError(
                {"rating_mail_max_age": _("The maximum age must be longer than the delay, or no order is mailed.")}
            )

    def get_format_info(self):
        """Returns the global format info."""
        return {
            "product_cols": self.product_cols,
            "product_rows": self.product_rows,
            "category_cols": self.category_cols,
        }

    def get_default_country(self):
        """Returns the default country of the shop."""
        cache_key = "%s-default-country-%s" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, self.id)
        default_country = cache.get(cache_key)
        if default_country:
            return default_country

        default_country = self.default_country
        cache.set(cache_key, default_country)

        return default_country

    def get_notification_emails(self):
        """Returns the notification e-mail addresses as list, split at commas and whitespace, without empty ones."""
        import re

        return [address for address in re.split(r"[\s,]+", self.notification_emails) if address]

    def get_parent_for_portlets(self):
        """Implements contract for django-portlets. Returns always None as there
        is no parent for a shop.
        """
        return None

    def get_meta_title(self):
        """Returns the meta title of the shop."""
        return self.meta_title.replace("<name>", self.name)

    def get_meta_keywords(self):
        """Returns the meta keywords of the shop."""
        return self.meta_keywords.replace("<name>", self.name)

    def get_meta_description(self):
        """Returns the meta description of the shop."""
        return self.meta_description.replace("<name>", self.name)


class Application(models.Model):
    version = models.CharField(_("Version"), blank=True, max_length=10)

    class Meta:
        app_label = "core"
