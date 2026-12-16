from django import forms
from django.urls import reverse
from django.utils.translation import pgettext_lazy

from lfs.catalog.models import Category
from lfs.catalog.settings import CATEGORY_TEMPLATES
from lfs.core.widgets.image import LFSImageInput
from lfs.manage.static_blocks.forms import setup_static_block_field

LABELS = {
    "name": pgettext_lazy("manage", "Name"),
    "slug": pgettext_lazy("manage", "Slug"),
    "short_description": pgettext_lazy("manage", "Short description"),
    "description": pgettext_lazy("manage", "Description"),
    "exclude_from_navigation": pgettext_lazy("manage", "Exclude from navigation"),
    "image": pgettext_lazy("manage", "Image"),
    # The model's labels are "Static block Above" and "Static block Below".
    "static_block_above": pgettext_lazy("manage", "Static block above"),
    "static_block_below": pgettext_lazy("manage", "Static block below"),
    "template": pgettext_lazy("manage", "Category template"),
    "show_all_products": pgettext_lazy("manage", "Show all products"),
}
ERRORS = {"slug": {"unique": pgettext_lazy("manage", "A category with this slug already exists.")}}


class CategoryAddForm(forms.ModelForm):
    """Form to add a new category."""

    class Meta:
        model = Category
        fields = ("name", "slug")
        widgets = {"slug": forms.TextInput(attrs={"data-slug-from": "name"})}
        labels = LABELS
        error_messages = ERRORS


class CategoryForm(forms.ModelForm):
    """Form to edit category data."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["image"].widget = LFSImageInput()

        back = reverse("lfs_manage_category", kwargs={"id": self.instance.pk})
        for name in ("static_block_above", "static_block_below"):
            setup_static_block_field(self, name, back)

    class Meta:
        model = Category
        fields = (
            "name",
            "slug",
            "short_description",
            "description",
            "exclude_from_navigation",
            "image",
            "static_block_above",
            "static_block_below",
        )
        labels = LABELS
        error_messages = ERRORS


class CategoryViewForm(forms.ModelForm):
    """Form to edit category view settings."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        choices = [(index, d["name"]) for (index, d) in enumerate(CATEGORY_TEMPLATES)]
        self.fields["template"].widget = forms.Select(choices=choices)

    class Meta:
        model = Category
        fields = (
            "template",
            "show_all_products",
        )
        labels = LABELS


class CategoryDeleteForm(forms.Form):
    """The choice of the delete dialog (manage/categories/delete_category.html) for the subcategories of the category:
    move them up one level (the default, also when nothing is posted) or delete them with it. Any other value makes
    the form invalid."""

    MOVE = "move"
    DELETE = "delete"

    subcategories = forms.ChoiceField(
        label=pgettext_lazy("manage", "Subcategories"),
        choices=[
            (MOVE, pgettext_lazy("manage", "Move subcategories up one level")),
            (DELETE, pgettext_lazy("manage", "Delete subcategories as well")),
        ],
        required=False,
    )

    def clean_subcategories(self) -> str:
        """Return the chosen action, ``move`` when none was posted."""
        return self.cleaned_data["subcategories"] or self.MOVE
