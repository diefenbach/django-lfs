"""Forms to add and edit a manufacturer in the management."""

from django import forms
from django.utils.translation import pgettext_lazy

from lfs.core.widgets.image import LFSImageInput
from lfs.manufacturer.models import Manufacturer

LABELS = {
    "name": pgettext_lazy("manage", "Name"),
    "slug": pgettext_lazy("manage", "Slug"),
    "short_description": pgettext_lazy("manage", "Short description"),
    "description": pgettext_lazy("manage", "Description"),
    "image": pgettext_lazy("manage", "Image"),
}
ERRORS = {"slug": {"unique": pgettext_lazy("manage", "A manufacturer with this slug already exists.")}}


class ManufacturerAddForm(forms.ModelForm):
    """Form to add a new manufacturer."""

    class Meta:
        model = Manufacturer
        fields = ("name", "slug")
        widgets = {"slug": forms.TextInput(attrs={"data-slug-from": "name"})}
        labels = LABELS
        error_messages = ERRORS


class ManufacturerForm(forms.ModelForm):
    """Form to edit manufacturer data."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["image"].widget = LFSImageInput()

    class Meta:
        model = Manufacturer
        fields = (
            "name",
            "slug",
            "short_description",
            "description",
            "image",
        )
        labels = LABELS
        error_messages = ERRORS
