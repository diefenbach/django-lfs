from decimal import Decimal

from django import forms
from django.forms import ModelForm, ChoiceField
from django.forms.utils import ErrorList
from django.forms.widgets import Select, HiddenInput
from django.template.defaultfilters import slugify
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Fieldset, Field, Div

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
from lfs.manage.forms import CheckboxClassMixin
from lfs.manage.static_blocks.forms import setup_static_block_field
from lfs.settings import lfs_setting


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
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "placeholder": _("Product name")}),
        label=_("Name"),
    )
    sku = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "placeholder": _("SKU")}),
        label=_("SKU"),
    )
    sub_type = forms.ChoiceField(
        required=False,
        choices=[("", _("All Producttypes"))] + list(PRODUCT_TYPE_FORM_CHOICES),
        widget=forms.Select(attrs={"class": "form-control form-control-sm"}),
        label=_("Product Type"),
    )
    price_calculator = forms.ChoiceField(
        required=False,
        choices=[],  # Will be populated in __init__
        widget=forms.Select(attrs={"class": "form-control form-control-sm"}),
        label=_("Price Calculator"),
    )
    status = forms.ChoiceField(
        required=False,
        choices=[
            ("", _("All Status")),
            ("active", _("Active")),
            ("inactive", _("Inactive")),
        ],
        widget=forms.Select(attrs={"class": "form-control form-control-sm"}),
        label=_("Status"),
    )
    stock = forms.ChoiceField(
        required=False,
        choices=[("", _("All stock")), ("out", _("Out of stock")), ("low", _("Low stock"))],
        widget=forms.Select(attrs={"class": "form-control form-control-sm"}),
        label=_("Stock"),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Mark the default shop's price calculator in the choices
        default_calc = lfs.core.utils.get_default_shop().price_calculator

        # Build price calculator choices with default indicator
        calc_choices = [("", _("All Calculators"))]
        for calc in lfs_setting("LFS_PRICE_CALCULATORS"):
            if calc[0] == default_calc:
                label = f"{calc[1]} (Default)"
            else:
                label = calc[1]
            calc_choices.append((calc[0], label))

        self.fields["price_calculator"].choices = calc_choices


class PropertyOptionForm(ModelForm):
    """Form to add/edit property options."""

    class Meta:
        model = PropertyOption
        fields = ("name",)


class PropertyForm(ModelForm):
    """Form to add/edit properties."""

    class Meta:
        model = Property
        fields = ("name",)


class ProductVariantSimpleForm(ModelForm):
    """Variants add form."""

    def __init__(self, all_properties, *args, **kwargs):
        super(ProductVariantSimpleForm, self).__init__(*args, **kwargs)
        self.fields["slug"].required = False
        for prop_dict in all_properties:
            prop = prop_dict["property"]
            property_group = prop_dict["property_group"]
            property_group_id = property_group.pk if property_group else 0
            property_group_name = property_group.name if property_group else _("Local")
            field_label = '<span class="property-group-label">[%s]</span> %s' % (property_group_name, prop.name)
            choices = [("all", _("All")), ("", "---")]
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


class CategoryVariantForm(ModelForm):
    """Form to choose which variant of a product is shown in category listings: one of the general choices
    (``CATEGORY_VARIANT_CHOICES``) or one of the product's variants."""

    def __init__(self, *args, **kwargs):
        super(CategoryVariantForm, self).__init__(*args, **kwargs)
        product = kwargs.get("instance")

        choices = []
        for cv in CATEGORY_VARIANT_CHOICES:
            choices.append(cv)

        for variant in Product.objects.filter(parent=product):
            choices.append([variant.id, "%s (%s)" % (variant.get_name(), variant.variant_position)])

        self.fields["category_variant"].widget = Select(choices=choices, attrs={"class": "form-select"})

    class Meta:
        model = Product
        fields = ("category_variant",)


class DisplayTypeForm(ModelForm):
    """Form to add/edit product's sub types."""

    class Meta:
        model = Product
        fields = ("variants_display_type",)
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

    active_base_price = forms.IntegerField(
        label=_("Active base price"), required=False, widget=LFSCheckboxInput(check_test=lambda v: v != 0)
    )

    def __init__(self, *args, **kwargs):
        super(ProductDataForm, self).__init__(*args, **kwargs)
        show_quantities_without_trailing_zeros(self, "base_price_amount")

        self.fields["sub_type"].choices = PRODUCT_TYPE_FORM_CHOICES
        self.fields["sub_type"].label = pgettext_lazy("Product", "Type")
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
                self.errors["base_price_amount"] = ErrorList([_("This field is required.")])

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

    active_base_price = forms.IntegerField(label=_("Active base price"), required=False)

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
        if self.instance:
            redirect_to = self.data.get("redirect_to", "")
            if redirect_to != "":
                lfs.core.utils.set_redirect_for(self.instance.get_absolute_url(), redirect_to)
            else:
                lfs.core.utils.remove_redirect_for(self.instance.get_absolute_url())

        if self.data.get("active_base_price") == str(CHOICES_YES):
            if self.data.get("base_price_amount", "") == "":
                self.errors["base_price_amount"] = ErrorList([_("This field is required.")])

        return self.cleaned_data


class PaginationDataForm(forms.Form):
    page = forms.IntegerField(label=_("Page"), widget=HiddenInput)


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
        widgets = {"active_packing_unit": LFSCheckboxInput(check_test=lambda v: v != 0)}


class SEOForm(CheckboxClassMixin, ModelForm):
    """Form to add/edit seo properties of a product."""

    def __init__(self, *args, **kwargs):
        super(SEOForm, self).__init__(*args, **kwargs)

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

        # Crispy forms helper for SEO data
        self.helper = FormHelper()
        self.helper.form_method = "post"
        self.helper.form_tag = False  # Don't render form tag, template handles it
        self.helper.layout = Layout(
            Fieldset(
                _("Meta Title"),
                Div(
                    Field("active_meta_title", wrapper_class="col-md-2"),
                    Field("meta_title", wrapper_class="col-md-10"),
                    css_class="row",
                ),
                css_class="lfs-form-section",
            ),
            Fieldset(
                _("Meta Keywords"),
                Div(
                    Field("active_meta_keywords", wrapper_class="col-md-2"),
                    Field("meta_keywords", wrapper_class="col-md-10"),
                    css_class="row",
                ),
                css_class="lfs-form-section",
            ),
            Fieldset(
                _("Meta Description"),
                Div(
                    Field("active_meta_description", wrapper_class="col-md-2"),
                    Field("meta_description", wrapper_class="col-md-10"),
                    css_class="row",
                ),
                css_class="lfs-form-section",
            ),
        )

    class Meta:
        model = Product
        fields = (
            "active_meta_title",
            "meta_title",
            "active_meta_keywords",
            "meta_keywords",
            "active_meta_description",
            "meta_description",
        )
