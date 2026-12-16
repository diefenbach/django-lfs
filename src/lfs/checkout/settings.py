from django.utils.translation import pgettext_lazy

from lfs.settings import settings_module_getattr

CHECKOUT_TYPE_SELECT = 0
CHECKOUT_TYPE_ANON = 1
CHECKOUT_TYPE_AUTH = 2
CHECKOUT_TYPES = (
    (CHECKOUT_TYPE_SELECT, pgettext_lazy("manage", "Anonymous and Authenticated")),
    (CHECKOUT_TYPE_ANON, pgettext_lazy("manage", "Anonymous only")),
    (CHECKOUT_TYPE_AUTH, pgettext_lazy("manage", "Authenticated only")),
)
SHIPPING_PREFIX = "shipping"
INVOICE_PREFIX = "invoice"

# The former name of the setting LFS_ONE_PAGE_CHECKOUT_FORM, still imported by add-ons (lfs-stripe); each access
# reads the setting anew.
__getattr__ = settings_module_getattr(__name__, {"ONE_PAGE_CHECKOUT_FORM": "LFS_ONE_PAGE_CHECKOUT_FORM"})
