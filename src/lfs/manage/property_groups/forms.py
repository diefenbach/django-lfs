"""Form to add and edit a property group in the management."""

from django.forms import CharField, ModelForm
from django.utils.translation import pgettext_lazy

from lfs.catalog.models import PropertyGroup


class PropertyGroupForm(ModelForm):
    """
    Form to add/edit a property group.
    """

    name = CharField(
        label=pgettext_lazy("manage", "Name"),
        max_length=50,
        required=True,
        strip=True,
        help_text=pgettext_lazy("manage", "Name of the property group"),
    )

    class Meta:
        model = PropertyGroup
        fields = ["name"]
