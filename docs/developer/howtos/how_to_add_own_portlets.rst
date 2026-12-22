.. _how_to_add_own_portlets:

=======================
How to add own portlets
=======================

Portlets are the boxes beside the main content of a shop page, for instance the cart. A :term:`portlet` type is a
model that inherits from ``portlets.models.Portlet``. This gives it a ``title``. The model
renders itself for the shop and offers a form for the management. Once it is registered, the "Add new portlet" card of
every "Portlets" tab offers it as a tile. LFS's own portlets in ``lfs/portlet/models/`` are the examples to follow.

The model
=========

.. code-block:: python

    from django import forms
    from django.db import models
    from django.template.loader import render_to_string
    from django.utils.translation import gettext_lazy as _
    from portlets.models import Portlet


    class OpeningHoursPortlet(Portlet):
        """Shows the opening hours of the shop."""

        name = _("Opening hours")

        hours = models.CharField(_("Hours"), max_length=100, default="Mon-Fri 9-18")

        def render(self, context):
            """Renders the portlet for the shop."""
            return render_to_string(
                "my_addon/opening_hours_portlet.html", {"title": self.title, "hours": self.hours}
            )

        def form(self, **kwargs):
            """Returns the form of the management (its fields have the prefix ``portlet``)."""
            return OpeningHoursPortletForm(instance=self, **kwargs)


    class OpeningHoursPortletForm(forms.ModelForm):
        class Meta:
            model = OpeningHoursPortlet
            exclude = ()

``name``
    The name of the portlet type in the management. It shows on its tile, as the tooltip of its icon on the portlets
    of a slot, and in the heading of its dialog. Mark it for translation. Without it, the name the type was
    registered with is shown. That name is translated only if the catalogs contain it.

Defaults of the form
    A portlet type dropped into a slot is added at once, without a dialog. It gets the name of its type as ``title``
    and the initial values of its form for all other fields. The form must accept these values. Give every required
    field a default. Only a type whose form is invalid with its initial values opens its dialog right after the
    drop, to be filled in.

Icon
    The tiles and the portlets of a slot show the Bootstrap icon of their type. LFS's own types have their own icons.
    Any other type shows ``bi-puzzle``.

Registration
============

Register the type after the migrations of django-portlets, as ``lfs/portlet/management.py`` does for LFS's own
portlets. Do it in a module that Django imports, such as the add-on's ``models.py`` or a module imported in its
``AppConfig.ready()``:

.. code-block:: python

    from django.db.models.signals import post_migrate
    from django.dispatch import receiver
    from portlets.utils import register_portlet


    @receiver(post_migrate)
    def register_my_portlets(sender, **kwargs):
        if sender.name == "portlets":
            register_portlet(OpeningHoursPortlet, "Opening hours")

The registered name must be unique among the portlet types. A registration can be switched off (``active``) in the
database. Then its tile is gone, and portlets of the type can no longer be added.
