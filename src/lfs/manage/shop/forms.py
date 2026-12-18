"""Forms of the shop's preferences in the management: its data and its default values."""

from django import forms
from django.forms import ClearableFileInput
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Field, Fieldset, Layout

from lfs.core.models import Shop
from lfs.manage.order_states import order_states
from lfs.manage.static_blocks.forms import setup_static_block_field

DATA_LABELS = {
    "name": pgettext_lazy("manage", "Name"),
    "shop_owner": pgettext_lazy("manage", "Shop owner"),
    "city": pgettext_lazy("manage", "City"),
    "from_email": pgettext_lazy("manage", "Sender email"),
    "notification_emails": pgettext_lazy("manage", "Notification emails"),
    "description": pgettext_lazy("manage", "Description"),
    "image": pgettext_lazy("manage", "Image"),
    "static_block": pgettext_lazy("manage", "Static block"),
    "checkout_type": pgettext_lazy("manage", "Checkout type"),
    "confirm_toc": pgettext_lazy("manage", "Confirm terms and conditions"),
    "back_in_stock_notifications": pgettext_lazy("manage", "Back-in-stock notifications"),
    "privacy_policy_url": pgettext_lazy("manage", "Privacy policy page"),
    "rating_mail_delay": pgettext_lazy("manage", "Rating mail delay (days)"),
    "rating_mail_max_age": pgettext_lazy("manage", "Rating mail maximum age (days)"),
    "google_analytics_id": pgettext_lazy("manage", "Google Analytics ID"),
    "ga_site_tracking": pgettext_lazy("manage", "Google Analytics site tracking"),
    "ga_ecommerce_tracking": pgettext_lazy("manage", "Google Analytics e-commerce tracking"),
}
DATA_HELP_TEXTS = {
    "city": pgettext_lazy("manage", "Where the shop is. The dashboard shows the weather there."),
    "back_in_stock_notifications": pgettext_lazy(
        "manage",
        "Customers can leave their email address on a product that is not deliverable and get one mail when it is "
        "deliverable again.",
    ),
    "privacy_policy_url": pgettext_lazy(
        "manage", "Path or URL of the page with the privacy policy, e.g. /page/datenschutz/."
    ),
    "rating_mail_delay": pgettext_lazy(
        "manage", "Days after an order is closed until its customer is asked to rate the products."
    ),
    "rating_mail_max_age": pgettext_lazy("manage", "Orders closed longer ago than this get no rating mail."),
}


class ShopDataForm(forms.ModelForm):
    """Form to edit shop data."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["image"].widget = ClearableFileInput()
        # Stored as a list of state numbers; the shop's states include its own (LFS_EXTRA_ORDER_STATES).
        self.fields["rating_mail_states"] = forms.TypedMultipleChoiceField(
            label=pgettext_lazy("manage", "Rating mail order states"),
            help_text=pgettext_lazy(
                "manage", "Orders in these states get a rating mail; none chosen, no rating mails are sent."
            ),
            choices=order_states,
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
        labels = DATA_LABELS
        help_texts = DATA_HELP_TEXTS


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
        labels = {
            "price_calculator": pgettext_lazy("manage", "Price calculator"),
            "default_country": pgettext_lazy("manage", "Default shipping country"),
            "invoice_countries": pgettext_lazy("manage", "Invoice countries"),
            "shipping_countries": pgettext_lazy("manage", "Shipping countries"),
            "delivery_time": pgettext_lazy("manage", "Delivery time"),
            "shipping_costs_page": pgettext_lazy("manage", "Shipping costs page"),
            "return_days": pgettext_lazy("manage", "Return days"),
            "return_fees": pgettext_lazy("manage", "Return fees"),
            "return_method": pgettext_lazy("manage", "Return method"),
            "return_policy_url": pgettext_lazy("manage", "Return policy page"),
        }
        help_texts = {
            "shipping_costs_page": pgettext_lazy(
                "manage", 'The note "inc. VAT" below prices links to this page; without a page it is plain text.'
            ),
            "return_days": pgettext_lazy("manage", "Days to return a product; 0 means no returns."),
            "return_policy_url": pgettext_lazy(
                "manage", "Path or URL of the page with the return policy, e.g. /page/widerrufsbelehrung/."
            ),
        }
