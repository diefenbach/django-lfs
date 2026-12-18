import hashlib

# django imports
from django.conf import settings
from django import forms
from django.utils.translation import pgettext_lazy
from django.core.cache import cache
from django.db import models
from django.template.loader import render_to_string

# portlets
from portlets.models import Portlet

# lfs imports
import lfs.core.utils


class CategoriesPortlet(Portlet):
    """Portlet to display categories."""

    start_level = models.PositiveSmallIntegerField(default=1)
    expand_level = models.PositiveSmallIntegerField(default=1)

    class Meta:
        app_label = "portlet"

    def __str__(self):
        return "%s" % self.id

    def render(self, context):
        """Renders the portlet as html."""
        # Calculate current categories
        request = context.get("request")

        product = context.get("product")
        category = context.get("category")
        current_object = category or product

        if current_object is None:
            object_id = None
        else:
            object_id = current_object.id

        # Per portlet and its settings: two portlets on one page, or a portlet whose title or levels were
        # changed, must not show cached HTML of another configuration.
        cache_key = "%s-categories-portlet-%s-%s-%s-%s-%s-%s" % (
            settings.CACHE_MIDDLEWARE_KEY_PREFIX,
            current_object.__class__.__name__,
            object_id,
            self.id,
            self.start_level,
            self.expand_level,
            self.title,
        )
        # the title may hold spaces
        cache_key = hashlib.md5(cache_key.encode("utf-8"), usedforsecurity=False).hexdigest()
        result = cache.get(cache_key)
        if result is not None:
            return result

        current_categories = lfs.core.utils.get_current_categories(request, current_object)

        ct = lfs.core.utils.CategoryTree(current_categories, self.start_level, self.expand_level)
        category_tree = ct.get_category_tree()

        result = render_to_string(
            "lfs/portlets/categories.html",
            request=request,
            context={
                "title": self.title,
                "categories": category_tree,
                "product": product,
                "category": category,
            },
        )

        cache.set(cache_key, result)

        return result

    def form(self, **kwargs):
        return CategoriesPortletForm(instance=self, **kwargs)


class CategoriesPortletForm(forms.ModelForm):
    """Form for CategoriesPortlet."""

    class Meta:
        model = CategoriesPortlet
        exclude = ()
        labels = {
            "title": pgettext_lazy("manage", "Title"),
            "start_level": pgettext_lazy("manage", "Start level"),
            "expand_level": pgettext_lazy("manage", "Expand level"),
        }
