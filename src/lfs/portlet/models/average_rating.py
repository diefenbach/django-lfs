# django imports
from django import forms
from django.template.loader import render_to_string
from django.utils.translation import pgettext_lazy

# portlets imports
from portlets.models import Portlet

# reviews imports
import reviews.utils


class AverageRatingPortlet(Portlet):
    """Portlet to display the average rating for a product; for a variant, the rating of its parent, which the
    reviews belong to."""

    # The name of the portlet type in the management (lfs.manage.portlets.views.portlet_type_name).
    name = pgettext_lazy("manage", "Average rating")

    class Meta:
        app_label = "portlet"

    def __str__(self):
        return "%s" % self.id

    def render(self, context):
        """Renders the portlet as html."""
        product = context.get("product")
        request = context.get("request")

        if product is None:
            average = False
            amount = 0
        else:
            average, amount = reviews.utils.get_average_for_instance(product.get_parent())

        return render_to_string(
            "lfs/portlets/average_rating.html",
            request=request,
            context={
                "title": self.title,
                "average": average,
                "amount": amount,
            },
        )

    def form(self, **kwargs):
        return AverageRatingForm(instance=self, **kwargs)


class AverageRatingForm(forms.ModelForm):
    """Form for the AverageRatingPortlet."""

    class Meta:
        model = AverageRatingPortlet
        exclude = ()
        labels = {"title": pgettext_lazy("manage", "Title")}
