from django import forms
from django.forms import ClearableFileInput
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Field, Fieldset, Layout

from lfs.core.models import Shop
from lfs.order.settings import ORDER_STATES
from lfs.manage.static_blocks.forms import setup_static_block_field


class ShopDataForm(forms.ModelForm):
    """Form to edit shop data."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["image"].widget = ClearableFileInput()
        # Stored as a list of state numbers; the shop's states include its own (LFS_EXTRA_ORDER_STATES).
        self.fields["rating_mail_states"] = forms.TypedMultipleChoiceField(
            label=Shop._meta.get_field("rating_mail_states").verbose_name,
            help_text=Shop._meta.get_field("rating_mail_states").help_text,
            choices=ORDER_STATES,
            coerce=int,
            required=False,
            widget=forms.CheckboxSelectMultiple,
        )
        setup_static_block_field(self, "static_block", reverse("lfs_manage_shop_data"))
        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.layout = Layout(
            Fieldset(
                pgettext_lazy("manage", "General"),
                "name",
                "shop_owner",
                "city",
                css_class="lfs-form-section",
            ),
            Fieldset(
                pgettext_lazy("manage", "E-Mails"),
                "from_email",
                "notification_emails",
                css_class="lfs-form-section",
            ),
            Fieldset(
                pgettext_lazy("manage", "Checkout"),
                "checkout_type",
                "confirm_toc",
                css_class="lfs-form-section",
            ),
            Fieldset(
                pgettext_lazy("manage", "Back-in-stock notifications"),
                "back_in_stock_notifications",
                "privacy_policy_url",
                css_class="lfs-form-section",
            ),
            Fieldset(
                pgettext_lazy("manage", "Rating mails"),
                "rating_mail_states",
                "rating_mail_delay",
                "rating_mail_max_age",
                css_class="lfs-form-section",
                css_id="rating-mails",  # the rating mails page links here
            ),
            Fieldset(
                pgettext_lazy("manage", "Google"),
                "google_analytics_id",
                "ga_site_tracking",
                "ga_ecommerce_tracking",
                css_class="lfs-form-section",
            ),
            Fieldset(
                pgettext_lazy("manage", "Content"),
                "description",
                "image",
                "static_block",
                css_class="lfs-form-section",
            ),
        )

    class Meta:
        model = Shop
        fields = (
            "name",
            "shop_owner",
            "city",
            "from_email",
            "notification_emails",
            "description",
            "image",
            "static_block",
            "checkout_type",
            "confirm_toc",
            "back_in_stock_notifications",
            "privacy_policy_url",
            "rating_mail_states",
            "rating_mail_delay",
            "rating_mail_max_age",
            "google_analytics_id",
            "ga_site_tracking",
            "ga_ecommerce_tracking",
        )


class ShopDefaultValuesForm(forms.ModelForm):
    """Form to edit shop default values."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.layout = Layout(
            Fieldset(
                pgettext_lazy("manage", "General"),
                "price_calculator",
                "delivery_time",
                "shipping_costs_page",
                css_class="lfs-form-section",
            ),
            Fieldset(
                pgettext_lazy("manage", "Countries"),
                "default_country",
                Field("invoice_countries", wrapper_class="lfs-checkbox-list"),
                Field("shipping_countries", wrapper_class="lfs-checkbox-list"),
                css_class="lfs-form-section",
            ),
            Fieldset(
                pgettext_lazy("manage", "Returns"),
                "return_days",
                "return_fees",
                "return_method",
                "return_policy_url",
                css_class="lfs-form-section",
            ),
        )

    class Meta:
        model = Shop
        fields = (
            "price_calculator",
            "default_country",
            "invoice_countries",
            "shipping_countries",
            "delivery_time",
            "shipping_costs_page",
            "return_days",
            "return_fees",
            "return_method",
            "return_policy_url",
        )
        widgets = {
            "invoice_countries": forms.CheckboxSelectMultiple,
            "shipping_countries": forms.CheckboxSelectMultiple,
        }
