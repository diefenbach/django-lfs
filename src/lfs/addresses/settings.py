"""Former module-level names of the address settings.

The settings themselves (``LFS_ADDRESS_MODEL``, ``LFS_INVOICE_PHONE_REQUIRED``, ...) have their defaults in
``lfs.settings.DEFAULTS`` and are read with ``lfs_setting()``. The names below still work for add-ons and themes
that import them; each access reads the setting anew.
"""

from lfs.settings import settings_module_getattr

__getattr__ = settings_module_getattr(
    __name__,
    {
        "ADDRESS_MODEL": "LFS_ADDRESS_MODEL",
        "SHIPPING_ADDRESS_FORM": "LFS_SHIPPING_ADDRESS_FORM",
        "INVOICE_ADDRESS_FORM": "LFS_INVOICE_ADDRESS_FORM",
        "INVOICE_COMPANY_NAME_REQUIRED": "LFS_INVOICE_COMPANY_NAME_REQUIRED",
        "INVOICE_EMAIL_REQUIRED": "LFS_INVOICE_EMAIL_REQUIRED",
        "INVOICE_PHONE_REQUIRED": "LFS_INVOICE_PHONE_REQUIRED",
        "SHIPPING_COMPANY_NAME_REQUIRED": "LFS_SHIPPING_COMPANY_NAME_REQUIRED",
        "SHIPPING_EMAIL_REQUIRED": "LFS_SHIPPING_EMAIL_REQUIRED",
        "SHIPPING_PHONE_REQUIRED": "LFS_SHIPPING_PHONE_REQUIRED",
        "AUTO_UPDATE_DEFAULT_ADDRESSES": "LFS_AUTO_UPDATE_DEFAULT_ADDRESSES",
        "CHECKOUT_NOT_REQUIRED_ADDRESS": "LFS_CHECKOUT_NOT_REQUIRED_ADDRESS",
    },
)
