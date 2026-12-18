"""Form helpers shared by the forms of the management interface.

The management's forms set their own labels, help texts and errors with the translation context "manage" instead of
taking them from the models: a model's ``verbose_name`` has no context, so the catalog of an app installed before
lfs.core (the shop's theme, Django's admin) would translate it with the shop's wording.
"""

from typing import Any

from django.db.models import Model
from django.forms import ModelForm, modelform_factory
from django.forms.widgets import CheckboxInput
from django.utils.translation import pgettext_lazy

CHECKBOX_CLASS = "form-check-input"

SEO_LABELS = {
    "meta_title": pgettext_lazy("manage", "Meta title"),
    "meta_description": pgettext_lazy("manage", "Meta description"),
    "meta_keywords": pgettext_lazy("manage", "Meta keywords"),
}


def seo_form(model: type[Model]) -> type[ModelForm]:
    """Return the form of the SEO tab of a category, manufacturer, page or the shop: its meta title, description and
    keywords, labelled by the management."""
    return modelform_factory(model, fields=tuple(SEO_LABELS), labels=SEO_LABELS)


class CheckboxClassMixin:
    """
    Mixin for a management form whose template renders its checkboxes itself (``{{ form.field }}``) instead of through
    crispy: gives every checkbox Bootstrap's ``form-check-input``, so it shows in the management's palette and lines
    up with its ``form-check-label``. A widget that the form replaces after ``super().__init__()`` does not get the
    class; set such a widget on the field or in ``Meta.widgets`` instead.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, CheckboxInput):
                classes = field.widget.attrs.get("class", "").split()
                if CHECKBOX_CLASS not in classes:
                    field.widget.attrs["class"] = " ".join([*classes, CHECKBOX_CLASS])
