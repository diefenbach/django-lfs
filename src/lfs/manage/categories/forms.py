from django import forms
from django.urls import reverse

from lfs.catalog.models import Category
from lfs.catalog.settings import CATEGORY_TEMPLATES
from lfs.core.widgets.image import LFSImageInput
from lfs.manage.static_blocks.forms import setup_static_block_field


class CategoryAddForm(forms.ModelForm):
    """Form to add a new category."""

    class Meta:
        model = Category
        fields = ("name", "slug")
        widgets = {"slug": forms.TextInput(attrs={"data-slug-from": "name"})}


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


class CategoryDeleteForm(forms.Form):
    """The choice of the delete dialog (manage/categories/delete_category.html) for the subcategories of the category:
    move them up one level (the default, also when nothing is posted) or delete them with it. Any other value makes
    the form invalid."""

    MOVE = "move"
    DELETE = "delete"

    subcategories = forms.ChoiceField(choices=[(MOVE, MOVE), (DELETE, DELETE)], required=False)

    def clean_subcategories(self) -> str:
        """Return the chosen action, ``move`` when none was posted."""
        return self.cleaned_data["subcategories"] or self.MOVE
