from django.utils.translation import gettext_lazy as _

from lfs.settings import settings_module_getattr

CHECKOUT_TYPE_SELECT = 0
CHECKOUT_TYPE_ANON = 1
CHECKOUT_TYPE_AUTH = 2
CHECKOUT_TYPES = (
    (CHECKOUT_TYPE_SELECT, _("Anonymous and Authenticated")),
    (CHECKOUT_TYPE_ANON, _("Anonymous only")),
    (CHECKOUT_TYPE_AUTH, _("Authenticated only")),
)
SHIPPING_PREFIX = "shipping"
INVOICE_PREFIX = "invoice"

# The former name of the setting LFS_ONE_PAGE_CHECKOUT_FORM, still imported by add-ons (lfs-stripe); each access
# reads the setting anew.
__getattr__ = settings_module_getattr(__name__, {"ONE_PAGE_CHECKOUT_FORM": "LFS_ONE_PAGE_CHECKOUT_FORM"})
