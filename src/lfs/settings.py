"""The apps and Django settings every LFS project needs, and the defaults of LFS's own settings.

A project imports the named constants below instead of copying their values, for example
``INSTALLED_APPS = ["my_theme", *LFS_APPS, ...]`` or ``AUTHENTICATION_BACKENDS = LFS_AUTHENTICATION_BACKENDS``.
Values that differ between projects (paths, URLs, ``SITE_ID``) stay in the project. Of LFS's own settings
(``LFS_CURRENCY``, ...) a project sets only those it wants to change; LFS reads every other one through
``lfs_setting()`` with the default in ``DEFAULTS``.
"""

from collections.abc import Callable
from typing import Any

from django.conf import settings
from django.utils.translation import pgettext_lazy

# Django apps, LFS, and the add-ons LFS needs, in an order that works. LFS's theme comes first, so its templates win
# over those of Django's admin (registration/) and of the add-ons; a shop's own theme goes before all of them.
LFS_APPS = [
    "lfs.theme",
    "crispy_forms",
    "crispy_bootstrap5",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sites",
    "django.contrib.flatpages",
    "django.contrib.redirects",
    "django.contrib.sitemaps",
    "django_countries",
    "localflavor",
    "captcha",  # no longer used by LFS; kept so the include("captcha.urls") in existing projects keeps working
    "reviews",
    "portlets",
    "postal",
    "lfs.addresses",
    "lfs.caching",
    "lfs.cart",
    "lfs.catalog",
    "lfs.checkout",
    "lfs.cookie_consent",
    "lfs.core",
    "lfs.criteria",
    "lfs.customer",
    "lfs.customer_tax",
    "lfs.discounts",
    "lfs.gross_price",
    "lfs.mail",
    "lfs.manage",
    "lfs.marketing",
    "lfs.manufacturer",
    "lfs.net_price",
    "lfs.order",
    "lfs.order_numbers",
    "lfs.page",
    "lfs.payment",
    "lfs.portlet",
    "lfs.search",
    "lfs.shipping",
    "lfs.supplier",
    "lfs.tax",
    "lfs.utils",
    "lfs.voucher",
    "lfs.contact",
]

# Customers log in with their e-mail address; the model backend keeps the username login of the management.
LFS_AUTHENTICATION_BACKENDS = [
    "lfs.customer.auth.EmailBackend",
    "django.contrib.auth.backends.ModelBackend",
]

# For TEMPLATES[0]["OPTIONS"]["context_processors"]. LFS's templates use the request, the user, the messages
# ("You have been logged in.", ...) and LFS's own context (shop, cart, ...).
LFS_CONTEXT_PROCESSORS = [
    "django.template.context_processors.request",
    "django.contrib.auth.context_processors.auth",
    "django.contrib.messages.context_processors.messages",
    "lfs.core.context_processors.main",
]

LFS_STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]

# LFS's migrations use AutoField ids; with BigAutoField (the default of startproject) Django would want to change
# every LFS table.
LFS_DEFAULT_AUTO_FIELD = "django.db.models.AutoField"

# The forms of the theme and the management are rendered with Bootstrap 5.
LFS_CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"
LFS_CRISPY_TEMPLATE_PACK = "bootstrap5"

# django-reviews lets visitors review only the models listed here; without it nobody can review a product.
LFS_REVIEWS_MODELS = ["catalog.product"]
# django-reviews asks this function whether an object may be reviewed: only active products.
LFS_REVIEWS_IS_REVIEWABLE = "lfs.catalog.utils.is_reviewable"

# The defaults of LFS's own settings; lfs_setting() reads them. The values are plain literals: this module is
# imported by projects' settings modules, so it must not import other LFS modules.
DEFAULTS: dict[str, Any] = {
    # Addresses
    "LFS_ADDRESS_MODEL": "lfs.addresses.models.Address",
    "LFS_INVOICE_ADDRESS_FORM": "lfs.addresses.forms.InvoiceAddressForm",
    "LFS_SHIPPING_ADDRESS_FORM": "lfs.addresses.forms.ShippingAddressForm",
    "LFS_INVOICE_COMPANY_NAME_REQUIRED": False,
    "LFS_INVOICE_EMAIL_REQUIRED": True,
    "LFS_INVOICE_PHONE_REQUIRED": True,
    "LFS_SHIPPING_COMPANY_NAME_REQUIRED": False,
    "LFS_SHIPPING_EMAIL_REQUIRED": False,
    "LFS_SHIPPING_PHONE_REQUIRED": False,
    "LFS_AUTO_UPDATE_DEFAULT_ADDRESSES": True,
    "LFS_CHECKOUT_NOT_REQUIRED_ADDRESS": "shipping",
    # Checkout, registration and contact
    "LFS_ONE_PAGE_CHECKOUT_FORM": "lfs.checkout.forms.OnePageCheckoutForm",
    "LFS_REGISTER_FORM": "lfs.customer.forms.RegisterForm",
    "LFS_CONTACT_FORM": "lfs.contact.forms.ContactForm",
    # Catalog
    "CATEGORY_TEMPLATES": [
        {
            "file": "lfs/catalog/categories/product/default.html",
            "image": "/media/lfs/icons/product_default.png",
            "name": pgettext_lazy("manage", "Category with products"),
        },
        {
            "file": "lfs/catalog/categories/category/default.html",
            "image": "/media/lfs/icons/category_square.png",
            "name": pgettext_lazy("manage", "Category with subcategories"),
        },
    ],
    "PRODUCT_TEMPLATES": [
        {
            "file": "lfs/catalog/products/product_inline.html",
            "image": "/media/lfs/icons/product_default.png",
            "name": pgettext_lazy("manage", "Default"),
        },
    ],
    "LFS_THUMBNAIL_SIZES": ((60, 60), (100, 100), (200, 200), (300, 300), (400, 400), (600, 600)),
    "LFS_DELETE_FILES": True,
    "LFS_DELETE_IMAGES": True,
    "LFS_FORCE_INTEGER_QUANTITY": False,
    "LFS_PRODUCTS_SORTING": "effective_price",
    # Orders and payment
    "LFS_HIDDEN_ORDER_STATES": [],
    "LFS_EXTRA_ORDER_STATES": [],
    "LFS_SEND_ORDER_MAIL_ON_CHECKOUT": True,
    "LFS_PAYMENT_METHOD_PROCESSORS": [],
    # Shop
    "LFS_COOKIE_CONSENT": False,
    "LFS_CURRENCY": "EUR",
    "LFS_IS_LOCAL": False,
    "LFS_SITEMAPS": {},
    # Plug-ins and the rest
    "LFS_AFTER_ADD_TO_CART": "lfs_added_to_cart",
    "LFS_DOCS": "https://docs.django-lfs.com/",
    "LFS_SHOW_GITHUB_STAR": False,
    "LFS_SHOW_BUG_REPORT_LINK": False,
    "LFS_RECENT_PRODUCTS_LIMIT": 5,
    "LFS_ORDER_NUMBER_GENERATOR": "lfs.order_numbers.models.OrderNumberGenerator",
    "LFS_PRICE_CALCULATORS": [
        ["lfs.gross_price.calculator.GrossPriceCalculator", pgettext_lazy("manage", "Price includes tax")],
        ["lfs.net_price.calculator.NetPriceCalculator", pgettext_lazy("manage", "Price excludes tax")],
    ],
    "LFS_SHIPPING_METHOD_PRICE_CALCULATORS": [
        ["lfs.shipping.calculator.GrossShippingMethodPriceCalculator", pgettext_lazy("manage", "Price includes tax")],
        ["lfs.shipping.calculator.NetShippingMethodPriceCalculator", pgettext_lazy("manage", "Price excludes tax")],
    ],
    "LFS_CRITERIA": [
        ["lfs.criteria.models.CartPriceCriterion", pgettext_lazy("manage", "Cart price")],
        ["lfs.criteria.models.CombinedLengthAndGirthCriterion", pgettext_lazy("manage", "Combined length and girth")],
        ["lfs.criteria.models.CountryCriterion", pgettext_lazy("manage", "Country")],
        ["lfs.criteria.models.HeightCriterion", pgettext_lazy("manage", "Height")],
        ["lfs.criteria.models.LengthCriterion", pgettext_lazy("manage", "Length")],
        ["lfs.criteria.models.WidthCriterion", pgettext_lazy("manage", "Width")],
        ["lfs.criteria.models.WeightCriterion", pgettext_lazy("manage", "Weight")],
        ["lfs.criteria.models.ShippingMethodCriterion", pgettext_lazy("manage", "Shipping method")],
        ["lfs.criteria.models.PaymentMethodCriterion", pgettext_lazy("manage", "Payment method")],
    ],
}


def lfs_setting(name: str) -> Any:
    """Return the project's setting ``name``, or LFS's default when the project does not set it.

    Raises KeyError for a name that has no default here.
    """
    return getattr(settings, name, DEFAULTS[name])


def settings_module_getattr(module: str, names: dict[str, str]) -> Callable[[str], Any]:
    """Return a module ``__getattr__`` that keeps an app's former module-level names of settings working.

    ``names`` maps each former name (``INVOICE_ADDRESS_FORM``) to its setting (``LFS_INVOICE_ADDRESS_FORM``). The
    value is read through ``lfs_setting()`` when the name is accessed, so add-ons and themes that import it keep
    working. Any other name raises AttributeError, as for a normal module.
    """

    def __getattr__(name: str) -> Any:
        if name in names:
            return lfs_setting(names[name])
        raise AttributeError(f"module {module!r} has no attribute {name!r}")

    return __getattr__
