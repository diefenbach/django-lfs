"""Forms to add and edit a property in the management."""

from django.forms import ModelForm
from django.utils.translation import pgettext_lazy

from lfs.catalog.models import Property
from lfs.manage.forms import CheckboxClassMixin

LABELS = {
    "name": pgettext_lazy("manage", "Name"),
    "title": pgettext_lazy("manage", "Title"),
    "unit": pgettext_lazy("manage", "Unit"),
    "type": pgettext_lazy("manage", "Type"),
    "variants": pgettext_lazy("manage", "For variants"),
    "google_aspect": pgettext_lazy("manage", "Google attribute"),
    "filterable": pgettext_lazy("manage", "Filterable"),
    "configurable": pgettext_lazy("manage", "Configurable"),
    "required": pgettext_lazy("manage", "Required"),
    "display_on_product": pgettext_lazy("manage", "Display on product"),
    "display_price": pgettext_lazy("manage", "Display price"),
    "add_price": pgettext_lazy("manage", "Add price"),
    "decimal_places": pgettext_lazy("manage", "Decimal places"),
    "unit_min": pgettext_lazy("manage", "Min"),
    "unit_max": pgettext_lazy("manage", "Max"),
    "unit_step": pgettext_lazy("manage", "Step"),
    "step_type": pgettext_lazy("manage", "Step type"),
    "step": pgettext_lazy("manage", "Step"),
}


class PropertyAddForm(ModelForm):
    """Form to add a property."""

    class Meta:
        model = Property
        fields = ["name"]
        labels = LABELS


class PropertyDataForm(CheckboxClassMixin, ModelForm):
    """Form to manage all data of a property including type and select field options."""

    class Meta:
        model = Property
        fields = [
            "name",
            "title",
            "unit",
            "type",
            "variants",
            "google_aspect",
            "filterable",
            "configurable",
            "required",
            "display_on_product",
            "display_price",
            "add_price",
            "decimal_places",
            "unit_min",
            "unit_max",
            "unit_step",
            "step_type",
            "step",
        ]
        labels = LABELS
        help_texts = {
            "google_aspect": pgettext_lazy(
                "manage",
                "What the values of the property are for Google. Variants differ by it in the structured data of the "
                "product page; without it the property only names the variant.",
            )
        }
