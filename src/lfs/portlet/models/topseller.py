# django imports
from django import forms
from django.db import models
from django.template.loader import render_to_string
from django.utils.translation import pgettext_lazy

# portlets imports
from portlets.models import Portlet

# lfs imports
import lfs.catalog.utils
import lfs.catalog.models
import lfs.marketing.utils


class TopsellerPortlet(Portlet):
    """Portlet to display recent visited products."""

    # The name of the portlet type in the management (lfs.manage.portlets.views.portlet_type_name).
    name = pgettext_lazy("manage", "Topsellers")

    limit = models.IntegerField(default=5)

    class Meta:
        app_label = "portlet"

    def __str__(self):
        return "%s" % self.id

    def render(self, context):
        """Renders the portlet as html."""
        request = context.get("request")
        current_object = context.get("category") or context.get("product")
        if current_object is None:
            topseller = lfs.marketing.utils.get_topseller(self.limit)
        elif isinstance(current_object, lfs.catalog.models.Product):
            category = current_object.get_current_category(context.get("request"))
            topseller = lfs.marketing.utils.get_topseller_for_category(category, self.limit)
        else:
            topseller = lfs.marketing.utils.get_topseller_for_category(current_object, self.limit)

        return render_to_string(
            "lfs/portlets/topseller.html",
            request=request,
            context={
                "title": self.title,
                "topseller": topseller,
            },
        )

    def form(self, **kwargs):
        return TopsellerForm(instance=self, **kwargs)


class TopsellerForm(forms.ModelForm):
    """Form for the TopsellerPortlet."""

    class Meta:
        model = TopsellerPortlet
        exclude = ()
        labels = {
            "title": pgettext_lazy("manage", "Title"),
            "limit": pgettext_lazy("manage", "Limit"),
        }
