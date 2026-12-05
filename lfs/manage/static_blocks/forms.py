"""Forms of the static blocks, and the select with which other pages (category, product, shop) choose a block."""

from typing import Any
from urllib.parse import urlencode

from django import forms
from django.forms.renderers import BaseRenderer
from django.db.models import Model, Q
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.safestring import SafeString, mark_safe
from django.utils.translation import gettext, gettext_lazy as _

from lfs.catalog.models import Category, Product, StaticBlock
from lfs.catalog.settings import VARIANT
from lfs.core.models import Shop

# The most pages named under a block select; a block can sit on hundreds of products.
MAX_USAGE_LINKS = 10


class FileUploadForm(forms.Form):
    """Simple form for file uploads in FilesView."""

    pass  # No form fields needed - we handle file uploads directly in the view


class SelectWithEditLink(forms.Select):
    """A select with a pencil button beside it that opens the chosen object for editing.

    ``edit_url`` holds ``{id}`` where the chosen object's id goes. The button carries it as ``data-edit-url``, so the
    page can follow a new choice before it is saved; with nothing chosen the button is hidden.
    """

    def __init__(self, edit_url: str, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.edit_url = edit_url

    def render(
        self, name: str, value: Any, attrs: dict[str, Any] | None = None, renderer: BaseRenderer | None = None
    ) -> str:
        """Return the select and the button in one input group."""
        select = super().render(name, value, attrs, renderer)
        label = _("Edit static block")
        if value:
            link = format_html(' href="{}"', self.edit_url.replace("{id}", str(value)))
        else:
            link = mark_safe(" hidden")
        return format_html(
            '<div class="input-group">{}<a class="btn btn-outline-secondary d-flex align-items-center"{} '
            'data-edit-url="{}" title="{}" aria-label="{}"><i class="bi bi-pencil" aria-hidden="true"></i></a></div>',
            select,
            link,
            self.edit_url,
            label,
            label,
        )


def setup_static_block_field(form: forms.ModelForm, name: str, back_url: str) -> None:
    """Turn the static block field ``name`` of ``form`` into a searchable select of all blocks by name.

    Beside the chosen block a button opens it for editing, so the manager need not search it in the list; after saving
    the block they come back to ``back_url``. Below it the help text names the other pages that show the saved block,
    since a change to it shows there too; the select carries the saved block's id as ``data-saved-value`` so the page
    hides that text while another block is chosen.
    """
    field = form.fields[name]
    block_id = getattr(form.instance, f"{name}_id", None)
    if block_id:
        field.help_text = static_block_usage(block_id, exclude=form.instance)
    # A real id that the reverse accepts, swapped for the placeholder the page fills in.
    edit_url = reverse("lfs_manage_static_block", kwargs={"id": 0}).replace("/0/", "/{id}/")
    edit_url += "?" + urlencode({"next": back_url}, safe="/")
    field.widget = SelectWithEditLink(
        edit_url=edit_url, attrs={"data-static-block-select": True, "data-saved-value": block_id or ""}
    )
    # After the widget, as setting the choices hands them to the widget.
    field.choices = [("", _("No static block"))] + [(sb.id, sb.name) for sb in StaticBlock.objects.order_by("name")]


def static_block_usage(block_id: int, exclude: Model) -> SafeString | str:
    """Return links to the pages other than ``exclude`` that show the static block, or "" if there are none.

    Categories come first, then the start page, then products; a variant counts only when it shows its own block.
    Only the first ``MAX_USAGE_LINKS`` are links, the rest is counted.
    """
    categories = Category.objects.filter(Q(static_block_above_id=block_id) | Q(static_block_below_id=block_id))
    shops = Shop.objects.filter(static_block_id=block_id)
    products = (
        Product.objects.filter(static_block_id=block_id)
        .exclude(sub_type=VARIANT, active_static_block=False)
        .select_related("parent")
    )
    if isinstance(exclude, Category):
        categories = categories.exclude(pk=exclude.pk)
    elif isinstance(exclude, Shop):
        shops = shops.exclude(pk=exclude.pk)
    elif isinstance(exclude, Product):
        products = products.exclude(pk=exclude.pk)

    links = [(reverse("lfs_manage_category", kwargs={"id": c.pk}), c.name) for c in categories.order_by("name")]
    if shops.exists():
        links.append((reverse("lfs_manage_shop_data"), gettext("Start page")))
    total = len(links) + products.count()
    room = max(MAX_USAGE_LINKS - len(links), 0)
    links += [
        (reverse("lfs_manage_product_data", kwargs={"id": p.pk}), p.get_name())
        for p in products.order_by("name")[:room]
    ]
    if not links:
        return ""
    html = format_html_join(", ", '<a href="{}">{}</a>', links[:MAX_USAGE_LINKS])
    html = format_html("{} {}", _("Also used in:"), html)
    rest = total - min(total, MAX_USAGE_LINKS)
    if rest:
        html = format_html("{} {}", html, gettext("and %(count)s more") % {"count": rest})
    return html
