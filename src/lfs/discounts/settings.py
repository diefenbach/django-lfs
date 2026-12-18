from django.utils.translation import pgettext_lazy

DISCOUNT_TYPE_ABSOLUTE = 0
DISCOUNT_TYPE_PERCENTAGE = 1

DISCOUNT_TYPE_CHOICES = (
    (DISCOUNT_TYPE_ABSOLUTE, pgettext_lazy("manage", "Absolute")),
    (DISCOUNT_TYPE_PERCENTAGE, pgettext_lazy("manage", "Percentage")),
)
