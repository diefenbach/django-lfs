.. _how_to_add_a_shop_tab:

=====================================
How to add a tab to the shop settings
=====================================

An add-on can add its own tab to the "Shop settings" page of the management interface. This is for settings that
belong to the whole shop.

The add-on provides a view and a template and registers both as a ``ShopTab``. LFS lists the tab after its own tabs.
It serves the view under ``/manage/shop/tabs/<key>/`` (URL name ``lfs_manage_shop_tab``, with the argument ``key``).
So the shop does not include any URLs of the add-on.

The product management page has the same mechanism with ``ProductTab`` and ``register_product_tab`` in
``lfs/manage/products/tabs.py``.

The view
========

The view uses ``lfs.manage.shop.views.ShopTabMixin`` with ``tab_name`` set to the tab's key. The mixin renders
``manage/shop/shop.html`` with the tabs of the page. It puts the registered tab into the context as ``addon_tab``.
The page then includes the tab's template.

LFS calls the view with the request only. Before, it checks the ``manage_shop`` permission. So a user without it gets
a 403 for every tab, registered or not. The view checks the permission as well. So it is safe if it is reached in
another way.

A tab with a form is typically an ``UpdateView`` of the add-on's own model. After saving, it goes back to its tab:

.. code-block:: python

    from django.contrib import messages
    from django.contrib.auth.mixins import PermissionRequiredMixin
    from django.urls import reverse
    from django.utils.translation import gettext_lazy as _
    from django.views.generic import UpdateView

    from lfs.manage.shop.views import ShopTabMixin

    from lfs_gtm.models import GTMSettings


    class GTMSettingsView(PermissionRequiredMixin, ShopTabMixin, UpdateView):
        """The Google Tag Manager tab of the shop settings."""

        tab_name = "gtm"
        permission_required = "core.manage_shop"
        model = GTMSettings
        fields = ["container_id"]

        def get_object(self, queryset=None):
            """Return the settings, created on first use."""
            return GTMSettings.objects.get_or_create(pk=1)[0]

        def get_success_url(self) -> str:
            """Stay on the tab after saving."""
            return reverse("lfs_manage_shop_tab", kwargs={"key": self.tab_name})

        def form_valid(self, form):
            """Save and say so."""
            messages.success(self.request, _("Google Tag Manager has been saved."))
            return super().form_valid(form)

A form with errors is shown again on the tab, inside the shop page, as for the tabs of LFS.

The template
============

The template holds only the content of the tab. ``manage/shop/shop.html`` includes it below the tab navigation, with
the view's context (``form``, ``shop`` and what the view adds). Post the form to the tab's own URL:

.. code-block:: html+django

    {% load i18n crispy_forms_tags %}
    <form class="lfs-form-width" method="post" action="{% url 'lfs_manage_shop_tab' key='gtm' %}">
        {% csrf_token %}
        {{ form|crispy }}
        <button type="submit" class="btn btn-primary">{% translate "Save" %}</button>
    </form>

The class ``lfs-form-width`` makes the form as wide as the window on a phone and at most 48rem on a wider screen, like
the forms of LFS. ``lfs-form-width-narrow`` (at most 32rem) suits a short list such as the units. Leave a wide table
without either. See :ref:`api_manage_widths` for the width rule of the whole management.

A form with several groups of fields shows each group as a light card with its heading inside. Use a ``<fieldset
class="lfs-form-section">`` with a ``<legend>``. In a crispy layout, use ``Fieldset(_("General"), "name", "city",
css_class="lfs-form-section")``. Give a section only to fields that belong together. A single field needs no heading
of its own.

A long list of checkboxes (a ``CheckboxSelectMultiple``) can scroll within the form. For this, its crispy field has
``wrapper_class="lfs-checkbox-list"``, as the shop's countries do: ``Field("countries",
wrapper_class="lfs-checkbox-list")``.

The registration
================

Register the tab in the ``ready()`` method of the add-on's ``AppConfig``:

.. code-block:: python

    from django.apps import AppConfig
    from django.utils.translation import gettext_lazy as _


    class GTMConfig(AppConfig):
        name = "lfs_gtm"

        def ready(self) -> None:
            from lfs.manage.shop.tabs import ShopTab, register_shop_tab
            from lfs_gtm.views import GTMSettingsView

            register_shop_tab(
                ShopTab(
                    key="gtm",
                    label=_("Google Tag Manager"),
                    view=GTMSettingsView.as_view(),
                    template="lfs_gtm/manage/tab.html",
                )
            )

``key``
    The last part of the tab's URL and the ``tab_name`` of its view.

``label``
    The tab's title in the navigation. Use ``gettext_lazy``, so it shows in the manager's language.

``view``
    The view, called with the request only.

``template``
    The template with the tab's content.

All arguments are keyword arguments. Tabs are listed in the order they were registered. Registering a tab with a key
that is already registered replaces it.

* ``unregister_shop_tab(key)`` removes a tab.
* ``shop_tabs()`` returns all registered tabs.
* ``get_shop_tab(key)`` returns the one with ``key`` (or ``None``).

Tests
=====

Test the tab through requests to ``lfs_manage_shop_tab``. Test:

* what the tab shows,
* that saving stores the data and returns to the tab,
* that invalid input shows the errors,
* that a user without the ``manage_shop`` permission is refused.

LFS's own tests of the mechanism are in ``lfs/manage/tests/shop/test_shop_tabs_from_addons.py``.
