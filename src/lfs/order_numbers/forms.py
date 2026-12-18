"""The management form of the default order number generator."""

from django import forms
from django.utils.translation import pgettext, pgettext_lazy

from lfs.order.models import Order
from lfs.order_numbers.models import OrderNumberGenerator


class CounterChanged(Exception):
    """An order took a number after the page was loaded, so a changed last number was not saved."""


class OrderNumberGeneratorForm(forms.ModelForm):
    """Edits the last order number and the format without rewinding numbers that were issued meanwhile.

    The page sends the last number it showed (``shown_last``) along. Unless the manager changed the number, a save
    writes only the format. A changed number is written only while the stored number is still the shown one, and only
    if the next order number it gives does not exist yet.
    """

    shown_last = forms.IntegerField(widget=forms.HiddenInput)

    class Meta:
        model = OrderNumberGenerator
        fields = ["last", "format"]
        labels = {"last": pgettext_lazy("manage", "Last order number"), "format": pgettext_lazy("manage", "Format")}

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["shown_last"].initial = self.instance.last

    def clean_format(self) -> str:
        """Refuse a format that cannot turn a number into an order number."""
        number_format = self.cleaned_data["format"]
        if number_format:
            try:
                number_format % 1
            except (TypeError, ValueError, KeyError):
                raise forms.ValidationError(
                    pgettext_lazy(
                        "manage", "This format cannot produce an order number. Use %d for the number, e.g. ACME-%04d."
                    )
                )
        return number_format

    def clean(self) -> dict:
        """Refuse a changed last number whose next order number an order already has."""
        cleaned_data = super().clean()
        if self.last_changed() and "format" in cleaned_data:
            next_number = cleaned_data["last"] + 1
            if cleaned_data["format"]:
                next_number = cleaned_data["format"] % next_number
            if Order.objects.filter(number=next_number).exists():
                self.add_error(
                    "last",
                    pgettext("manage", "The next order number would be %(number)s, which an order already has.")
                    % {"number": next_number},
                )
        return cleaned_data

    def last_changed(self) -> bool:
        """Return whether the manager changed the last number the page showed."""
        last, shown_last = self.cleaned_data.get("last"), self.cleaned_data.get("shown_last")
        return last is not None and shown_last is not None and last != shown_last

    def save(self, commit: bool = True) -> OrderNumberGenerator:
        """Save the format, and the last number if the manager changed it.

        Raises ``CounterChanged`` and saves nothing when the manager changed the last number but an order took a
        number after the page was loaded.
        """
        generators = OrderNumberGenerator.objects.filter(pk=self.instance.pk)
        number_format = self.cleaned_data["format"]
        if not self.last_changed():
            generators.update(format=number_format)
        elif not generators.filter(last=self.cleaned_data["shown_last"]).update(
            last=self.cleaned_data["last"], format=number_format
        ):
            raise CounterChanged
        self.instance.refresh_from_db()
        return self.instance
