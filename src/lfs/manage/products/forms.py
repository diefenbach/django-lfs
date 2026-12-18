"""Forms of a product's tabs in the management, and of its variants."""

from decimal import Decimal

from django import forms
from django.forms import ModelForm, ChoiceField
from django.forms.utils import ErrorList
from django.forms.widgets import Select, HiddenInput
from django.template.defaultfilters import slugify
from django.urls import reverse
from django.utils.translation import pgettext, pgettext_lazy


import lfs.core.utils
from lfs.catalog.models import Product
from lfs.catalog.units import UNIT_FIELDS, unit_names
from lfs.catalog.models import Property
from lfs.catalog.models import PropertyOption
from lfs.catalog.settings import CHOICES
from lfs.catalog.settings import CHOICES_YES
from lfs.catalog.settings import CATEGORY_VARIANT_CHOICES
from lfs.catalog.settings import PRODUCT_TEMPLATES
from lfs.catalog.settings import PRODUCT_TYPE_FORM_CHOICES
from lfs.core.widgets.checkbox import LFSCheckboxInput
from lfs.manage.forms import SEO_LABELS, CheckboxClassMixin
from lfs.manage.static_blocks.forms import setup_static_block_field
from lfs.settings import lfs_setting

# The labels of a product's fields in every product form of the management.
LABELS = {
    "active": pgettext_lazy("manage", "Active"),
    "sub_type": pgettext_lazy("manage", "Product type"),
    "name": pgettext_lazy("manage", "Name"),
    "slug": pgettext_lazy("manage", "Slug"),
    "manufacturer": pgettext_lazy("manage", "Manufacturer"),
    "sku": pgettext_lazy("manage", "SKU"),
    "sku_manufacturer": pgettext_lazy("manage", "Manufacturer SKU"),
    "price": pgettext_lazy("manage", "Price"),
    "tax": pgettext_lazy("manage", "Tax"),
    "price_calculator": pgettext_lazy("manage", "Price calculator"),
    "short_description": pgettext_lazy("manage", "Short description"),
    "description": pgettext_lazy("manage", "Description"),
    "for_sale": pgettext_lazy("manage", "For sale"),
    "for_sale_price": pgettext_lazy("manage", "For sale price"),
    "static_block": pgettext_lazy("manage", "Static block"),
    "template": pgettext_lazy("manage", "Product template"),
    "active_price_calculation": pgettext_lazy("manage", "Active price calculation"),
    "price_calculation": pgettext_lazy("manage", "Price calculation"),
    "price_unit": pgettext_lazy("manage", "Price unit"),
    "unit": pgettext_lazy("manage", "Quantity field unit"),
    "type_of_quantity_field": pgettext_lazy("manage", "Type of quantity field"),
    "base_price_unit": pgettext_lazy("manage", "Base price unit"),
    "base_price_amount": pgettext_lazy("manage", "Base price amount"),
    # A variant's checkboxes: use its own value instead of the parent's.
    "active_name": pgettext_lazy("manage", "Active name"),
    "active_sku": pgettext_lazy("manage", "Active SKU"),
    "active_price": pgettext_lazy("manage", "Active price"),
    "active_short_description": pgettext_lazy("manage", "Active short description"),
    "active_description": pgettext_lazy("manage", "Active description"),
    # Named like the field of the parent, which the variant takes or overrides.
    "active_for_sale": pgettext_lazy("manage", "For sale"),
    "active_for_sale_price": pgettext_lazy("manage", "Active for sale price"),
    "active_related_products": pgettext_lazy("manage", "Active related products"),
    "active_static_block": pgettext_lazy("manage", "Active static block"),
    # Stock tab
    "weight": pgettext_lazy("manage", "Weight"),
    "width": pgettext_lazy("manage", "Width"),
    "height": pgettext_lazy("manage", "Height"),
    "length": pgettext_lazy("manage", "Length"),
    "manage_stock_amount": pgettext_lazy("manage", "Manage stock amount"),
    "stock_amount": pgettext_lazy("manage", "Stock amount"),
    "manual_delivery_time": pgettext_lazy("manage", "Manual delivery time"),
    "delivery_time": pgettext_lazy("manage", "Delivery time"),
    "deliverable": pgettext_lazy("manage", "Deliverable"),
    "order_time": pgettext_lazy("manage", "Order time"),
    "ordered_at": pgettext_lazy("manage", "Ordered at"),
    "active_dimensions": pgettext_lazy("manage", "Active dimensions"),
    "packing_unit": pgettext_lazy("manage", "Amount per packing unit"),
    "packing_unit_unit": pgettext_lazy("manage", "Packing unit"),
    "active_packing_unit": pgettext_lazy("manage", "Active packing unit"),
    # SEO tab
    **SEO_LABELS,
    "active_meta_title": pgettext_lazy("manage", "Active meta title"),
    "active_meta_description": pgettext_lazy("manage", "Active meta description"),
    "active_meta_keywords": pgettext_lazy("manage", "Active meta keywords"),
    # Variants tab
    "category_variant": pgettext_lazy("manage", "Category variant"),
    "variants_display_type": pgettext_lazy("manage", "Variants display type"),
}
HELP_TEXTS = {
    "name": pgettext_lazy("manage", "The name of the product."),
    "slug": pgettext_lazy("manage", "The unique last part of the product's URL."),
    "sku": pgettext_lazy("manage", "Your unique article number of the product."),
}
ERRORS = {"slug": {"unique": pgettext_lazy("manage", "A product with this slug already exists.")}}


def show_quantities_without_trailing_zeros(form: forms.ModelForm, *names: str) -> None:
    """Let the form show the stored quantities ``names`` as entered: they have six decimal places in the database, so
    a stock of 12 would otherwise show as 12.000000."""
    for name in names:
        value = form.initial.get(name)
        if isinstance(value, Decimal) and value.is_finite():
            form.initial[name] = Decimal(format(value.normalize(), "f"))


def setup_unit_fields(form: forms.ModelForm) -> None:
    """Let the unit fields of ``form`` (those of ``UNIT_FIELDS`` it has) offer the shop's units, in their order.

    A product's unit that is no longer one of the shop's units is offered too, so the form shows it and saving the
    product keeps it; any other value is refused. Call it before the form's widgets get their CSS classes.
    """
    names = unit_names()
    for name in UNIT_FIELDS:
        if name not in form.fields:
            continue
        current = getattr(form.instance, name, "")
        choices = [("", "---------")] + [(unit, unit) for unit in names]
        if current and current not in names:
            choices.append((current, current))
        form.fields[name] = forms.ChoiceField(label=form.fields[name].label, choices=choices, required=False)


class ProductFilterForm(forms.Form):
    """Form for filtering products in the management interface."""

    name = forms.CharField(
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-control form-control-sm", "placeholder": pgettext_lazy("manage", "Filter by name...")}
        ),
        # Not "Name": the product pages show this filter beside the product's own field "Name".
        label=pgettext_lazy("manage", "Filter by name"),
    )
    sku = forms.CharField(
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-control form-control-sm", "placeholder": pgettext_lazy("manage", "SKU")}
        ),
        label=pgettext_lazy("manage", "SKU"),
    )
    sub_type = forms.ChoiceField(
        required=False,
        choices=[("", pgettext_lazy("manage", "All"))] + list(PRODUCT_TYPE_FORM_CHOICES),
        widget=forms.Select(attrs={"class": "form-control form-control-sm"}),
        label=pgettext_lazy("manage", "Product type"),
    )
    price_calculator = forms.ChoiceField(
        required=False,
        choices=[],  # Will be populated in __init__
        widget=forms.Select(attrs={"class": "form-control form-control-sm"}),
        label=pgettext_lazy("manage", "Price calculator"),
    )
    status = forms.ChoiceField(
        required=False,
        choices=[
            ("", pgettext_lazy("manage", "All")),
            ("active", pgettext_lazy("manage", "Active")),
            ("inactive", pgettext_lazy("manage", "Inactive")),
        ],
        widget=forms.Select(attrs={"class": "form-control form-control-sm"}),
        label=pgettext_lazy("manage", "Status"),
    )
    stock = forms.ChoiceField(
        required=False,
        choices=[
            ("", pgettext_lazy("manage", "All")),
            ("out", pgettext_lazy("manage", "Out of stock")),
            ("low", pgettext_lazy("manage", "Low stock")),
        ],
        widget=forms.Select(attrs={"class": "form-control form-control-sm"}),
        label=pgettext_lazy("manage", "Stock"),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Mark the default shop's price calculator in the choices
        default_calc = lfs.core.utils.get_default_shop().price_calculator

        # Build price calculator choices with default indicator
        calc_choices = [("", pgettext_lazy("manage", "All"))]
        for calc in lfs_setting("LFS_PRICE_CALCULATORS"):
            if calc[0] == default_calc:
                label = pgettext("manage", "%(calculator)s (default)") % {"calculator": calc[1]}
            else:
                label = calc[1]
            calc_choices.append((calc[0], label))

        self.fields["price_calculator"].choices = calc_choices


class PropertyOptionForm(ModelForm):
    """Form to add/edit property options."""

    class Meta:
        model = PropertyOption
        fields = ("name",)
        labels = {"name": pgettext_lazy("manage", "Name")}


class PropertyForm(ModelForm):
    """Form to add/edit properties."""

    class Meta:
        model = Property
        fields = ("name",)
        labels = {"name": pgettext_lazy("manage", "Name")}


class ProductVariantSimpleForm(ModelForm):
    """Variants add form."""

    def __init__(self, all_properties, *args, **kwargs):
        super(ProductVariantSimpleForm, self).__init__(*args, **kwargs)
        self.fields["slug"].required = False
        for prop_dict in all_properties:
            prop = prop_dict["property"]
            property_group = prop_dict["property_group"]
            property_group_id = property_group.pk if property_group else 0
            property_group_name = property_group.name if property_group else pgettext_lazy("manage", "Local")
            field_label = '<span class="property-group-label">[%s]</span> %s' % (property_group_name, prop.name)
            choices = [("all", pgettext_lazy("manage", "All")), ("", "---")]
            choices.extend(list(prop.options.values_list("pk", "name")))
            self.fields["property_%s_%s" % (property_group_id, prop.id)] = ChoiceField(
                label=field_label, choices=choices, required=False
            )
            self.initial["property_%s_%s" % (property_group_id, prop.id)] = "all"

    class Meta:
        model = Product
        fields = (
            "slug",
            "name",
            "price",
        )
        labels = LABELS
        help_texts = HELP_TEXTS
        error_messages = ERRORS


class ProductVariantCreateForm(ModelForm):
    """Form used to create product variant for specific set of options"""

    def __init__(self, options=None, product=None, *args, **kwargs):
        super(ProductVariantCreateForm, self).__init__(*args, **kwargs)
        self.fields["slug"].required = False
        self.options = options
        self.product = product

    def prepare_slug(self, slug):
        for option in self.options:
            property_group_id, property_id, option_id = option.split("|")
            o = PropertyOption.objects.get(pk=option_id)
            if slug:
                slug += "-"
            slug += slugify(o.name)

        product_slug = self.product.slug
        if product_slug is None:
            product_slug = ""
        if product_slug + slug.replace("-", "") == "":
            slug = ""
        else:
            slug = "%s-%s" % (product_slug, slug)
            slug = slug.rstrip("-")

        # create unique slug
        slug = slug[:80]
        new_slug = slug
        counter = 1
        while Product.objects.filter(slug=new_slug).exists():
            new_slug = "%s-%s" % (slug[: (79 - len(str(counter)))], counter)
            counter += 1
        slug = new_slug

        return slug

    def clean(self):
        cleaned_data = super(ProductVariantCreateForm, self).clean()
        slug = self.prepare_slug(cleaned_data.get("slug", ""))
        cleaned_data["slug"] = slug

        return cleaned_data

    class Meta:
        model = Product
        fields = (
            "slug",
            "name",
        )
        labels = LABELS
        help_texts = HELP_TEXTS
        error_messages = ERRORS


class CategoryVariantForm(ModelForm):
    """Form to choose which variant of a product category pages show (and, without a fixed default variant, which
    one the product page opens with): one of ``CATEGORY_VARIANT_CHOICES``. Any other value, such as the id of a
    single variant (offered before 1.19.0), is invalid."""

    category_variant = forms.TypedChoiceField(
        label=LABELS["category_variant"],
        choices=CATEGORY_VARIANT_CHOICES,
        coerce=int,
        widget=Select(attrs={"class": "form-select", "aria-describedby": "category-variant-help"}),
    )

    class Meta:
        model = Product
        fields = ("category_variant",)
        labels = LABELS
        help_texts = HELP_TEXTS
        error_messages = ERRORS


class DisplayTypeForm(ModelForm):
    """Form to add/edit product's sub types."""

    class Meta:
        model = Product
        fields = ("variants_display_type",)
        labels = LABELS
        help_texts = HELP_TEXTS
        error_messages = ERRORS
        widgets = {"variants_display_type": Select(attrs={"class": "form-select"})}


class ProductAddForm(forms.ModelForm):
    """
    Form to add a new product.
    """

    def __init__(self, *args, **kwargs):
        super(ProductAddForm, self).__init__(*args, **kwargs)
        self.fields["sub_type"].choices = PRODUCT_TYPE_FORM_CHOICES

    class Meta:
        model = Product
        fields = ("sub_type", "name", "slug")
        labels = LABELS
        help_texts = HELP_TEXTS
        error_messages = ERRORS
        widgets = {"slug": forms.TextInput(attrs={"data-slug-from": "name"})}


class ProductDataForm(CheckboxClassMixin, forms.ModelForm):
    """
    Form to add and edit master data of a product, including its type (not "Variant", which only variants have).
    """

    class Meta:
        model = Product
        fields = (
            "active",
            "sub_type",
            "name",
            "slug",
            "manufacturer",
            "sku",
            "sku_manufacturer",
            "price",
            "tax",
            "price_calculator",
            "short_description",
            "description",
            "for_sale",
            "for_sale_price",
            "static_block",
            "template",
            "active_price_calculation",
            "price_calculation",
            "price_unit",
            "unit",
            "type_of_quantity_field",
            "active_base_price",
            "base_price_unit",
            "base_price_amount",
        )
        labels = LABELS
        help_texts = HELP_TEXTS
        error_messages = ERRORS

    active_base_price = forms.IntegerField(
        label=pgettext_lazy("manage", "Active base price"),
        required=False,
        widget=LFSCheckboxInput(check_test=lambda v: v != 0),
    )

    def __init__(self, *args, **kwargs):
        super(ProductDataForm, self).__init__(*args, **kwargs)
        show_quantities_without_trailing_zeros(self, "base_price_amount")

        self.fields["sub_type"].choices = PRODUCT_TYPE_FORM_CHOICES
        choices = [(index, d["name"]) for (index, d) in enumerate(PRODUCT_TEMPLATES)]
        self.fields["template"].widget = forms.Select(choices=choices)
        setup_static_block_field(
            self, "static_block", reverse("lfs_manage_product_data", kwargs={"id": self.instance.pk})
        )
        setup_unit_fields(self)

        # Add Bootstrap classes to form fields
        for field_name, field in self.fields.items():
            if hasattr(field.widget, "attrs"):
                widget_class = field.widget.__class__.__name__
                if widget_class in [
                    "TextInput",
                    "EmailInput",
                    "URLInput",
                    "NumberInput",
                    "Textarea",
                    "DateInput",
                    "DateTimeInput",
                ]:
                    field.widget.attrs["class"] = field.widget.attrs.get("class", "") + " form-control"
                elif isinstance(field.widget, Select):
                    field.widget.attrs["class"] = field.widget.attrs.get("class", "") + " form-select"

    def clean(self):
        super(ProductDataForm, self).clean()
        if self.instance:
            redirect_to = self.data.get("redirect_to", "")
            if redirect_to != "":
                lfs.core.utils.set_redirect_for(self.instance.get_absolute_url(), redirect_to)
            else:
                lfs.core.utils.remove_redirect_for(self.instance.get_absolute_url())

        if self.data.get("active_base_price", 0):
            if self.data.get("base_price_amount", "") == "":
                self.errors["base_price_amount"] = ErrorList([pgettext_lazy("manage", "This field is required.")])

        return self.cleaned_data


class VariantDataForm(CheckboxClassMixin, forms.ModelForm):
    """
    Form to add and edit master data of a variant.
    """

    class Meta:
        model = Product
        fields = (
            "active",
            "active_name",
            "name",
            "slug",
            "manufacturer",
            "active_sku",
            "sku",
            "sku_manufacturer",
            "active_price",
            "price",
            "price_calculator",
            "active_short_description",
            "short_description",
            "active_description",
            "description",
            "for_sale_price",
            "active_for_sale",
            "active_for_sale_price",
            "active_related_products",
            "active_static_block",
            "static_block",
            "template",
            "active_base_price",
            "base_price_unit",
            "base_price_amount",
        )
        labels = LABELS
        help_texts = HELP_TEXTS
        error_messages = ERRORS

    active_base_price = forms.IntegerField(label=pgettext_lazy("manage", "Active base price"), required=False)

    def __init__(self, *args, **kwargs):
        super(VariantDataForm, self).__init__(*args, **kwargs)
        show_quantities_without_trailing_zeros(self, "base_price_amount")
        self.fields["active_base_price"].widget = Select(choices=CHOICES)
        setup_static_block_field(
            self, "static_block", reverse("lfs_manage_product_data", kwargs={"id": self.instance.pk})
        )
        setup_unit_fields(self)
        # Add Bootstrap classes to form fields
        for field_name, field in self.fields.items():
            if hasattr(field.widget, "attrs"):
                widget_class = field.widget.__class__.__name__
                if widget_class in [
                    "TextInput",
                    "EmailInput",
                    "URLInput",
                    "NumberInput",
                    "Textarea",
                    "DateInput",
                    "DateTimeInput",
                ]:
                    field.widget.attrs["class"] = field.widget.attrs.get("class", "") + " form-control"
                elif isinstance(field.widget, Select):
                    field.widget.attrs["class"] = field.widget.attrs.get("class", "") + " form-select"

    def clean(self):
        super().clean()  # also has the slug checked for uniqueness
        if self.instance:
            redirect_to = self.data.get("redirect_to", "")
            if redirect_to != "":
                lfs.core.utils.set_redirect_for(self.instance.get_absolute_url(), redirect_to)
            else:
                lfs.core.utils.remove_redirect_for(self.instance.get_absolute_url())

        if self.data.get("active_base_price") == str(CHOICES_YES):
            if self.data.get("base_price_amount", "") == "":
                self.errors["base_price_amount"] = ErrorList([pgettext_lazy("manage", "This field is required.")])

        return self.cleaned_data


class PaginationDataForm(forms.Form):
    page = forms.IntegerField(label=pgettext_lazy("manage", "Page"), widget=HiddenInput)


class ProductStockForm(CheckboxClassMixin, forms.ModelForm):
    """
    Form to add and edit stock data of a product.
    """

    def __init__(self, *args, **kwargs):
        super(ProductStockForm, self).__init__(*args, **kwargs)
        setup_unit_fields(self)
        show_quantities_without_trailing_zeros(self, "stock_amount", "packing_unit")

        if kwargs.get("instance").is_variant():
            self.fields["active_packing_unit"].widget = Select(choices=CHOICES)

        # Add Bootstrap classes to form fields
        for field_name, field in self.fields.items():
            if hasattr(field.widget, "attrs"):
                widget_class = field.widget.__class__.__name__
                if widget_class in [
                    "TextInput",
                    "EmailInput",
                    "URLInput",
                    "NumberInput",
                    "Textarea",
                    "DateInput",
                    "DateTimeInput",
                ]:
                    field.widget.attrs["class"] = field.widget.attrs.get("class", "") + " form-control"
                elif widget_class in ["Select"]:
                    field.widget.attrs["class"] = field.widget.attrs.get("class", "") + " form-select"

    class Meta:
        model = Product
        fields = (
            "weight",
            "width",
            "height",
            "length",
            "manage_stock_amount",
            "stock_amount",
            "manual_delivery_time",
            "delivery_time",
            "deliverable",
            "order_time",
            "ordered_at",
            "active_dimensions",
            "packing_unit",
            "packing_unit_unit",
            "active_packing_unit",
        )
        labels = LABELS
        help_texts = HELP_TEXTS
        error_messages = ERRORS
        widgets = {"active_packing_unit": LFSCheckboxInput(check_test=lambda v: v != 0)}


class SEOForm(CheckboxClassMixin, ModelForm):
    """Form to edit the SEO data of a product; a variant uses its own values only where its checkbox is set."""

    class Meta:
        model = Product
        fields = (
            "active_meta_title",
            "meta_title",
            "active_meta_description",
            "meta_description",
            "active_meta_keywords",
            "meta_keywords",
        )
        labels = LABELS
        help_texts = HELP_TEXTS
        error_messages = ERRORS
