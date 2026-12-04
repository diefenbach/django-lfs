from urllib.parse import urlencode

from django import forms
from django.db.models import Q
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.translation import gettext_lazy as _

from lfs.catalog.models import Category, StaticBlock
from lfs.catalog.settings import CATEGORY_TEMPLATES
from lfs.core.widgets.image import LFSImageInput


class SelectWithEditLink(forms.Select):
    """A select with a pencil button beside it that opens the chosen object for editing."""

    def __init__(self, edit_url: str = "", *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.edit_url = edit_url

    def render(self, name, value, attrs=None, renderer=None) -> str:
        """Return the select, and with an ``edit_url`` the select and the button in one input group."""
        select = super().render(name, value, attrs, renderer)
        if not self.edit_url:
            return select
        label = _("Edit static block")
        return format_html(
            '<div class="input-group">{}<a class="btn btn-outline-secondary d-flex align-items-center" href="{}" title="{}" aria-label="{}">'
            '<i class="bi bi-pencil" aria-hidden="true"></i></a></div>',
            select,
            self.edit_url,
            label,
            label,
        )


class CategoryAddForm(forms.ModelForm):
    """Form to add a new category."""

    class Meta:
        model = Category
        fields = ("name", "slug")


class CategoryForm(forms.ModelForm):
    """Form to edit category data."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["image"].widget = LFSImageInput()

        # Set up static_block choices
        static_block_choices = [("", _("No static block"))]
        static_block_choices.extend([(sb.id, sb.name) for sb in StaticBlock.objects.all().order_by("name")])
        for name in ("static_block_above", "static_block_below"):
            # Beside the chosen block a button to edit it, so the manager need not search it in the list; after saving
            # the block they come back to this category.
            block_id = getattr(self.instance, f"{name}_id", None)
            edit_url = ""
            if block_id:
                back = reverse("lfs_manage_category", kwargs={"id": self.instance.pk})
                edit_url = reverse("lfs_manage_static_block", kwargs={"id": block_id})
                edit_url += "?" + urlencode({"next": back}, safe="/")
            self.fields[name].widget = SelectWithEditLink(edit_url=edit_url)
            self.fields[name].choices = static_block_choices
            if block_id:
                self.fields[name].help_text = self._other_categories_using(block_id)

    def _other_categories_using(self, block_id: int) -> str:
        """Return links to the other categories that show the static block above or below their products, or "".

        A change to the block shows there too, so the manager sees whom it concerns before editing it.
        """
        others = (
            Category.objects.filter(Q(static_block_above_id=block_id) | Q(static_block_below_id=block_id))
            .exclude(pk=self.instance.pk)
            .order_by("name")
        )
        if not others:
            return ""
        links = format_html_join(
            ", ",
            '<a href="{}">{}</a>',
            ((reverse("lfs_manage_category", kwargs={"id": c.pk}), c.name) for c in others),
        )
        return format_html("{} {}", _("Also used in:"), links)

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
        choices = [(ord, d["name"]) for (ord, d) in enumerate(CATEGORY_TEMPLATES)]
        self.fields["template"].widget = forms.Select(choices=choices)

    class Meta:
        model = Category
        fields = (
            "template",
            "show_all_products",
        )
