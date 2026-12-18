from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from lfs.settings import lfs_setting, settings_module_getattr

QUANTITY_FIELD_INTEGER = 0
QUANTITY_FIELD_DECIMAL_1 = 1
QUANTITY_FIELD_DECIMAL_2 = 2

QUANTITY_FIELD_TYPES = [
    (QUANTITY_FIELD_INTEGER, pgettext_lazy("manage", "Integer")),
    (QUANTITY_FIELD_DECIMAL_1, pgettext_lazy("manage", "Decimal 0.1")),
    (QUANTITY_FIELD_DECIMAL_2, pgettext_lazy("manage", "Decimal 0.01")),
]

CHOICES_STANDARD = 0
CHOICES_YES = 2
CHOICES_NO = 3
CHOICES = [
    (CHOICES_STANDARD, pgettext_lazy("manage", "Standard")),
    (CHOICES_YES, pgettext_lazy("manage", "Yes")),
    (CHOICES_NO, pgettext_lazy("manage", "No")),
]

STANDARD_PRODUCT = "0"
PRODUCT_WITH_VARIANTS = "1"
VARIANT = "2"
CONFIGURABLE_PRODUCT = "3"

PRODUCT_TYPE_LOOKUP = {
    STANDARD_PRODUCT: pgettext_lazy("manage", "Standard"),
    PRODUCT_WITH_VARIANTS: pgettext_lazy("manage", "Product with variants"),
    VARIANT: pgettext_lazy("manage", "Variant"),
    CONFIGURABLE_PRODUCT: pgettext_lazy("manage", "Configurable product"),
}

PRODUCT_TYPE_CHOICES = [
    (STANDARD_PRODUCT, pgettext_lazy("manage", "Standard")),
    (PRODUCT_WITH_VARIANTS, pgettext_lazy("manage", "Product with variants")),
    (VARIANT, pgettext_lazy("manage", "Variant")),
    (CONFIGURABLE_PRODUCT, pgettext_lazy("manage", "Configurable product")),
]

PRODUCT_TYPE_FORM_CHOICES = [
    (STANDARD_PRODUCT, pgettext_lazy("manage", "Standard")),
    (PRODUCT_WITH_VARIANTS, pgettext_lazy("manage", "Product with variants")),
    (CONFIGURABLE_PRODUCT, pgettext_lazy("manage", "Configurable product")),
]

CATEGORY_VARIANT_DEFAULT = -1
CATEGORY_VARIANT_CHEAPEST_PRICE = -2
CATEGORY_VARIANT_CHEAPEST_BASE_PRICE = -3
CATEGORY_VARIANT_CHEAPEST_PRICES = -4
# Which variant category pages show and, without a fixed default variant, which one the product page opens with
# (see Product.get_default_variant). Shown on the Variants tab of the management only.
CATEGORY_VARIANT_CHOICES = [
    (CATEGORY_VARIANT_DEFAULT, pgettext_lazy("manage", "Default variant")),
    (CATEGORY_VARIANT_CHEAPEST_PRICE, pgettext_lazy("manage", "Variant with the cheapest price")),
    (CATEGORY_VARIANT_CHEAPEST_BASE_PRICE, pgettext_lazy("manage", "Variant with the cheapest base price")),
    (CATEGORY_VARIANT_CHEAPEST_PRICES, pgettext_lazy("manage", "From prices")),
]

LIST = 0
SELECT = 1
VARIANTS_DISPLAY_TYPE_CHOICES = [
    (LIST, pgettext_lazy("manage", "List")),
    (SELECT, pgettext_lazy("manage", "Select")),
]

CONTENT_PRODUCTS = 1
CONTENT_CATEGORIES = 2

CONTENT_CHOICES = (
    (CONTENT_PRODUCTS, _("Products")),
    (CONTENT_CATEGORIES, _("Categories")),
)

DELIVERY_TIME_UNIT_HOURS = 1
DELIVERY_TIME_UNIT_DAYS = 2
DELIVERY_TIME_UNIT_WEEKS = 3
DELIVERY_TIME_UNIT_MONTHS = 4

DELIVERY_TIME_UNIT_CHOICES = (
    (DELIVERY_TIME_UNIT_HOURS, pgettext_lazy("Delivery time", "hours")),
    (DELIVERY_TIME_UNIT_DAYS, pgettext_lazy("Delivery time", "days")),
    (DELIVERY_TIME_UNIT_WEEKS, pgettext_lazy("Delivery time", "weeks")),
    (DELIVERY_TIME_UNIT_MONTHS, pgettext_lazy("Delivery time", "months")),
)

DELIVERY_TIME_UNIT_SINGULAR = {
    DELIVERY_TIME_UNIT_HOURS: pgettext_lazy("Delivery time", "hour"),
    DELIVERY_TIME_UNIT_DAYS: pgettext_lazy("Delivery time", "day"),
    DELIVERY_TIME_UNIT_WEEKS: pgettext_lazy("Delivery time", "week"),
    DELIVERY_TIME_UNIT_MONTHS: pgettext_lazy("Delivery time", "month"),
}

PROPERTY_VALUE_TYPE_FILTER = 0
PROPERTY_VALUE_TYPE_DEFAULT = 1
PROPERTY_VALUE_TYPE_DISPLAY = 2
PROPERTY_VALUE_TYPE_VARIANT = 3

PROPERTY_NUMBER_FIELD = 1
PROPERTY_TEXT_FIELD = 2
PROPERTY_SELECT_FIELD = 3

PROPERTY_FIELD_CHOICES = (
    (PROPERTY_NUMBER_FIELD, pgettext_lazy("manage", "Float field")),
    (PROPERTY_TEXT_FIELD, pgettext_lazy("manage", "Text field")),
    (PROPERTY_SELECT_FIELD, pgettext_lazy("manage", "Select field")),
)

# What a property's values are to Google: the schema.org property a ProductGroup's variants differ by (variesBy).
# Only the ones Google supports there and LFS can state as plain text on a variant; suggestedAge and suggestedGender
# would need an audience with fixed values.
PROPERTY_GOOGLE_ASPECT_CHOICES = (
    ("", pgettext_lazy("manage", "None")),
    ("size", pgettext_lazy("manage", "Size")),
    ("color", pgettext_lazy("manage", "Color")),
    ("material", pgettext_lazy("manage", "Material")),
    ("pattern", pgettext_lazy("manage", "Pattern")),
)

PROPERTY_STEP_TYPE_AUTOMATIC = 1
PROPERTY_STEP_TYPE_FIXED_STEP = 2
PROPERTY_STEP_TYPE_MANUAL_STEPS = 3

PROPERTY_STEP_TYPE_CHOICES = (
    (PROPERTY_STEP_TYPE_AUTOMATIC, pgettext_lazy("manage", "Automatic")),
    (PROPERTY_STEP_TYPE_FIXED_STEP, pgettext_lazy("manage", "Fixed step")),
    (PROPERTY_STEP_TYPE_MANUAL_STEPS, pgettext_lazy("manage", "Manual steps")),
)


CAT_PRODUCT_PATH = "lfs/catalog/categories/product"  # category with products
CAT_CATEGORY_PATH = "lfs/catalog/categories/category"  # category with subcategories
PRODUCT_PATH = "lfs/catalog/products"  # product templates
IMAGES_PATH = "/media/lfs/icons"  # Path to template preview images

# The templates offered for categories and products, and the thumbnail sizes of images. They are read once, when
# this module is imported, from the settings CATEGORY_TEMPLATES, PRODUCT_TEMPLATES and LFS_THUMBNAIL_SIZES: the
# models build their field choices and image fields from them when they are defined.
CATEGORY_TEMPLATES = lfs_setting("CATEGORY_TEMPLATES")
PRODUCT_TEMPLATES = lfs_setting("PRODUCT_TEMPLATES")
THUMBNAIL_SIZES = lfs_setting("LFS_THUMBNAIL_SIZES")

# The former names of the settings LFS_DELETE_FILES and LFS_DELETE_IMAGES; each access reads the setting anew.
__getattr__ = settings_module_getattr(
    __name__, {"DELETE_FILES": "LFS_DELETE_FILES", "DELETE_IMAGES": "LFS_DELETE_IMAGES"}
)

SORTING_MAP = (
    {"default": "effective_price", "ftx": "price", "title": _("Price ascending")},
    {"default": "-effective_price", "ftx": "-price", "title": _("Price descending")},
    {"default": "name", "ftx": "name", "title": _("Name ascending")},
    {"default": "-name", "ftx": "-name", "title": _("Name descending")},
)
