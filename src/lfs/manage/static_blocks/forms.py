"""Forms of the static blocks, and the select with which other pages (category, product, shop) choose a block."""

from typing import Any
from urllib.parse import urlencode

from django import forms
from django.forms.renderers import BaseRenderer
from django.db.models import Model, Q
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.safestring import SafeString, mark_safe
from django.utils.translation import pgettext, pgettext_lazy

from lfs.catalog.models import Category, Product, StaticBlock
from lfs.catalog.settings import VARIANT
from lfs.core.models import Shop

# The most pages named under a block select; a block can sit on hundreds of products.
MAX_USAGE_LINKS = 10


class FileUploadForm(forms.Form):
    """Simple form for file uploads in FilesView."""

    pass  # No form fields needed - we handle file uploads directly in the view


class SelectWithEditLink(forms.Select):
    """A select with two buttons beside it: a preview button (window icon) that shows the chosen object, and a pencil
    that opens the saved object for editing.

    ``preview_url`` holds ``{id}`` where the chosen object's id goes; the page shows the preview in a modal without
    leaving, so it works for an unsaved choice too. ``edit_url`` is the edit page of the saved object, or None when
    nothing is saved; then the pencil is hidden. The page disables the pencil while another choice is unsaved (its
    title then is ``data-unsaved-title``), since following it would leave the page and lose that choice.
    """

    def __init__(self, preview_url: str, edit_url: str | None, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.preview_url = preview_url
        self.edit_url = edit_url

    def render(
        self, name: str, value: Any, attrs: dict[str, Any] | None = None, renderer: BaseRenderer | None = None
    ) -> str:
        """Return the select and the buttons in one input group."""
        select = super().render(name, value, attrs, renderer)
        preview = pgettext_lazy("manage", "Preview Static Block")
        edit = pgettext_lazy("manage", "Edit static block")
        link = format_html(' href="{}"', self.edit_url) if self.edit_url else mark_safe(" hidden")
        return format_html(
            '<div class="input-group">{}'
            '<button type="button" class="btn btn-outline-secondary" data-preview-url="{}" title="{}" '
            'aria-label="{}"{}><i class="bi bi-window" aria-hidden="true"></i></button>'
            '<a class="btn btn-outline-secondary d-flex align-items-center"{} '
            'title="{}" aria-label="{}" data-unsaved-title="{}"><i class="bi bi-pencil" aria-hidden="true"></i></a>'
            "</div>",
            select,
            self.preview_url,
            preview,
            preview,
            mark_safe("" if value else " hidden"),  # noqa: S308 - constant
            link,
            edit,
            edit,
            pgettext_lazy("manage", "Save first to edit this block"),
        )


def setup_static_block_field(form: forms.ModelForm, name: str, back_url: str) -> None:
    """Turn the static block field ``name`` of ``form`` into a searchable select of all blocks by name.

    Beside it a preview button shows the chosen block, and a pencil opens the saved block for editing, so the manager
    need not search it in the list; after saving the block they come back to ``back_url``. Below it the help text names the other pages that show the saved block,
    since a change to it shows there too; the select carries the saved block's id as ``data-saved-value`` so the page
    hides that text while another block is chosen.
    """
    field = form.fields[name]
    block_id = getattr(form.instance, f"{name}_id", None)
    edit_url = None
    if block_id:
        field.help_text = static_block_usage(block_id, exclude=form.instance)
        edit_url = reverse("lfs_manage_static_block", kwargs={"id": block_id})
        edit_url += "?" + urlencode({"next": back_url}, safe="/")
    # A real id that the reverse accepts, swapped for the placeholder the page fills in.
    preview_url = reverse("lfs_preview_static_block", kwargs={"id": 0}).replace("/0", "/{id}")
    field.widget = SelectWithEditLink(
        preview_url=preview_url,
        edit_url=edit_url,
        attrs={"data-static-block-select": True, "data-saved-value": block_id or ""},
    )
    # After the widget, as setting the choices hands them to the widget.
    field.choices = [("", pgettext_lazy("manage", "No static block"))] + [
        (sb.id, sb.name) for sb in StaticBlock.objects.order_by("name")
    ]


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
        links.append((reverse("lfs_manage_shop_data"), pgettext("manage", "Start page")))
    total = len(links) + products.count()
    room = max(MAX_USAGE_LINKS - len(links), 0)
    links += [
        (reverse("lfs_manage_product_data", kwargs={"id": p.pk}), p.get_name())
        for p in products.order_by("name")[:room]
    ]
    if not links:
        return ""
    html = format_html_join(", ", '<a href="{}">{}</a>', links[:MAX_USAGE_LINKS])
    html = format_html("{} {}", pgettext_lazy("manage", "Also used in:"), html)
    rest = total - min(total, MAX_USAGE_LINKS)
    if rest:
        html = format_html("{} {}", html, pgettext("manage", "and %(count)s more") % {"count": rest})
    return html
