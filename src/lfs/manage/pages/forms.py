"""Forms to add and edit a page in the management."""

from django.forms import ModelForm
from django.forms.widgets import ClearableFileInput, TextInput
from django.utils.translation import pgettext_lazy

from lfs.page.models import Page

LABELS = {
    "active": pgettext_lazy("manage", "Active"),
    "title": pgettext_lazy("manage", "Title"),
    "slug": pgettext_lazy("manage", "Slug"),
    "exclude_from_navigation": pgettext_lazy("manage", "Exclude from navigation"),
    "short_text": pgettext_lazy("manage", "Short text"),
    "body": pgettext_lazy("manage", "Text"),
    "file": pgettext_lazy("manage", "File"),
}
ERRORS = {"slug": {"unique": pgettext_lazy("manage", "A page with this slug already exists.")}}


class PageForm(ModelForm):
    """Form to edit a page."""

    class Meta:
        model = Page
        exclude = ("position", "meta_title", "meta_description", "meta_keywords")
        widgets = {
            "file": ClearableFileInput,
        }
        labels = LABELS
        error_messages = ERRORS


class PageAddForm(ModelForm):
    """Form to add a page."""

    class Meta:
        model = Page
        fields = ("title", "slug")
        widgets = {"slug": TextInput(attrs={"data-slug-from": "title"})}
        labels = LABELS
        error_messages = ERRORS
