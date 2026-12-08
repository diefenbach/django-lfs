.. _how_to_add_own_addresses:

=============================
How to add your own addresses
=============================

In this how-to you will learn how to add your own addresses to LFS, or rather,
how to adapt the address fields to your needs.

Create an Application
=====================

First you need to create a default :term:`Django` application (or use an
existing one) to put your plugin in. If you do not know how to do
this, please refer to the excellent `Django tutorial
<http://docs.djangoproject.com/en/dev/intro/tutorial01/>`_.

Implement the Address Model
===========================

The main part of the application is an address model that must inherit
from the ``BaseAddress`` class.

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

In this case we add an extra field ``mobile`` to the default address of LFS. In
general, you can add as many fields as you need.

The only LFS-specific things you have to take care of are two attributes:
``values_before_postal`` and ``values_after_postal``. They define the fields
that are displayed before and after the postal address fields. This is used
when the address is displayed in LFS, e.g. in the orders or the customer
management interface. If you add a ``+`` at the end of a field name, there is
no ``div`` around the value. This way you can display fields in one row.

Implement the Address Form
==========================

Another important part is the form that is displayed to the customer when
they need to enter their address. To make things easier, you should
inherit from ``AddressBaseForm``:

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

The only LFS-specific things you have to take care of are two attributes:
``fields_before_postal`` and ``fields_after_postal``. They define the fields
that are displayed before and after the postal address fields. This is used
when the form is displayed in LFS, e.g. on the checkout page or in
the ``my addresses`` section.

Plug in the Components
======================

Now that the code is ready, you can plug in your own address:

#. Add your application to settings.INSTALLED_APPS (before ``*LFS_APPS`` if
   you override the default templates)::

     INSTALLED_APPS = [
          ...
          "my_addresses",
     ]

#. Add the model to the :ref:`LFS_ADDRESS_MODEL <settings_addresses>` setting::

     LFS_ADDRESS_MODEL = "my_addresses.models.MyAddress"

#. Add the forms to the :ref:`LFS_INVOICE_ADDRESS_FORM <settings_addresses>` and
   :ref:`LFS_SHIPPING_ADDRESS_FORM <settings_addresses>` settings::

     LFS_INVOICE_ADDRESS_FORM = "my_addresses.forms.MyAddressForm"
     LFS_SHIPPING_ADDRESS_FORM = "my_addresses.forms.MyAddressForm"

#. As the address is a new model, create and apply the migration of your app::

     $ python manage.py makemigrations my_addresses
     $ python manage.py migrate

#. Restart the shop. The address is now displayed to the shop
   users, for instance on the checkout page.

Good to Know
============

* You can provide different templates to render the addresses. By default LFS
  tries to get the specific template (``address_view.html``). If it doesn't
  exist, it tries to get one of the specific templates
  (``invoice_address_view.html`` or ``shipping_address_view.html``).

* You can provide different templates to render the address forms. By default
  LFS tries to get the specific template (``address_form.html``). If it
  doesn't exist, it tries to get one of the specific templates
  (``invoice_address_form.html`` or ``shipping_address_form.html``).

* By default LFS automatically updates the default addresses to the values of
  the last order. You can change this behaviour by setting
  ``LFS_AUTO_UPDATE_DEFAULT_ADDRESSES`` to False.

See Also
========

* :ref:`Address Settings <settings_addresses>`
