.. _how_to_add_own_addresses:

=============================
How to add your own addresses
=============================

This how-to adds own addresses to LFS. More precisely, it adapts the address fields to the needs of a shop.

Create an Application
=====================

First create a default :term:`Django` application for the plugin, or use an existing one. The excellent `Django
tutorial <http://docs.djangoproject.com/en/dev/intro/tutorial01/>`_ shows how.

Implement the Address Model
===========================

The main part of the application is an address model. It must inherit from the ``BaseAddress`` class.

.. code-block:: python

    from django.db import models
    from django.utils.translation import gettext_lazy as _

    from lfs.addresses.models import BaseAddress


    class MyAddress(BaseAddress):
        values_before_postal = ("firstname+", "lastname+", "company_name")
        values_after_postal = ("phone", "email")

        company_name = models.CharField(_("Company name"), max_length=50, blank=True, null=True)
        phone = models.CharField(_("Phone"), blank=True, max_length=20)
        mobile = models.CharField(_("Mobile"), blank=True, max_length=20)
        email = models.EmailField(_("E-Mail"), blank=True, null=True, max_length=50)

This example adds an extra field ``mobile`` to the default address of LFS. Any number of fields can be added.

Only two attributes are specific to LFS: ``values_before_postal`` and ``values_after_postal``. They define the fields
that are displayed before and after the postal address fields. LFS uses them when it displays the address, e.g. in the
orders or the customer management interface. A ``+`` at the end of a field name leaves out the ``div`` around the
value. This way, fields can be displayed in one row.

Implement the Address Form
==========================

Another important part is the form in which the customer enters the address. To make things easier, inherit from
``AddressBaseForm``:

.. code-block:: python

    # django imports
    from django import forms

    # lfs imports
    from lfs.addresses.forms import AddressBaseForm

    # my_addresses imports
    from my_addresses.models import MyAddress


    class MyAddressForm(AddressBaseForm):
        fields_before_postal = ("firstname", "lastname", "company_name")
        fields_after_postal = ("phone", "mobile", "email")

        class Meta(AddressBaseForm.Meta):
            model = MyAddress

Only two attributes are specific to LFS: ``fields_before_postal`` and ``fields_after_postal``. They define the fields
that are displayed before and after the postal address fields. LFS uses them when it displays the form, e.g. on the
checkout page or in the ``my addresses`` section.

Plug in the Components
======================

With the code ready, plug in the own address:

#. Add the application to settings.INSTALLED_APPS. If it overrides the default templates, add it before
   ``*LFS_APPS``::

     INSTALLED_APPS = [
          ...
          "my_addresses",
     ]

#. Add the model to the :ref:`LFS_ADDRESS_MODEL <settings_addresses>` setting::

     LFS_ADDRESS_MODEL = "my_addresses.models.MyAddress"

#. Add the forms to the :ref:`LFS_INVOICE_ADDRESS_FORM <settings_addresses>` and :ref:`LFS_SHIPPING_ADDRESS_FORM
   <settings_addresses>` settings::

     LFS_INVOICE_ADDRESS_FORM = "my_addresses.forms.MyAddressForm"
     LFS_SHIPPING_ADDRESS_FORM = "my_addresses.forms.MyAddressForm"

#. The address is a new model. So create and apply the migration of the app::

     $ python manage.py makemigrations my_addresses
     $ python manage.py migrate

#. Restart the shop. The address is now displayed to the shop users, for instance on the checkout page.

Good to Know
============

* Different templates can render the addresses. By default, LFS tries to get the specific template
  (``address_view.html``). If it doesn't exist, LFS tries to get one of the specific templates
  (``invoice_address_view.html`` or ``shipping_address_view.html``).

* Different templates can render the address forms. By default, LFS tries to get the specific template
  (``address_form.html``). If it doesn't exist, LFS tries to get one of the specific templates
  (``invoice_address_form.html`` or ``shipping_address_form.html``).

* By default, LFS automatically updates the default addresses to the values of the last order. To change this, set
  ``LFS_AUTO_UPDATE_DEFAULT_ADDRESSES`` to False.

See Also
========

* :ref:`Address Settings <settings_addresses>`
