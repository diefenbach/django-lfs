"""Form helpers shared by the forms of the management interface."""

from typing import Any

from django.forms.widgets import CheckboxInput

CHECKBOX_CLASS = "form-check-input"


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
