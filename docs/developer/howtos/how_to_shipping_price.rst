=============================================
How to add your own shipping price calculator
=============================================

In this how-to you will learn how to add your own shipping price calculator.

Create an application
=====================

First you need to create a default Django application (or use an existing one)
to put your plugin in. If you do not know how to do this, please
refer to the excellent `Django tutorial
<http://docs.djangoproject.com/en/dev/intro/tutorial01/>`_.


Implement the ``ShippingMethodPriceCalculator`` class
======================================================

The main part of the plugin is a class that must provide a certain
API.

Create the class
----------------

Create a class that inherits from ``lfs.plugins.ShippingMethodPriceCalculator``:


.. code-block:: python

    from lfs.plugins import ShippingMethodPriceCalculator

    class MyShippingMethodPriceCalculator(ShippingMethodPriceCalculator):
        pass

Add the ``get_price_net`` and ``get_price_gross`` methods
----------------------------------------------------------

LFS calls these methods to display the shipping price or to calculate
the total price of the cart or order. They return ``Decimal`` amounts rounded to cents (see :doc:`/developer/money`);
``MoneyAmounts`` rounds the net price and adds the rounded tax, so gross is net plus tax.

.. code-block:: python

    def get_price_net(self):
        # This doesn't make much sense, but the net price is always 11.00
        return Decimal("11.00")

    def get_price_gross(self):
        return MoneyAmounts.from_net(Decimal("11.00"), self.get_tax_rate()).gross

The complete plugin
===================

Here are all the pieces put together into the complete plugin:

.. code-block:: python

    from decimal import Decimal

    from lfs.core.money import MoneyAmounts
    from lfs.plugins import ShippingMethodPriceCalculator

    class MyShippingMethodPriceCalculator(ShippingMethodPriceCalculator):
        def get_price_net(self):
            # This doesn't make much sense, but the net price is always 11.00
            return Decimal("11.00")

        def get_price_gross(self):
            return MoneyAmounts.from_net(Decimal("11.00"), self.get_tax_rate()).gross

Plug in your price calculator
=============================

Now that the code is ready, you can plug in your shipping method price
calculator:

#. Add the class to the :ref:`LFS_SHIPPING_METHOD_PRICE_CALCULATORS
   <settings_lfs_shipping_price_calculators>` setting.

#. If you are using models (which is completely up to you), add the application
   to ``INSTALLED_APPS`` and run ``python manage.py migrate``.

#. :doc:`Add a new shipping method </user/howtos/how_to_shipping_method>` and
   select your price calculator in the field ``Price calculator``.

#. Save the shipping method.

Further hints
=============

* Within the ``ShippingMethodPriceCalculator`` the current request and the
  shipping method are available as instance variables::

    self.request
    self.shipping_method

* Through the ``request`` you have access to the current cart (in case you need
  it)::

    from lfs.cart.utils import get_cart
    cart = get_cart(self.request)

* Through the ``request`` you have access to the current customer (in case you need
  it)::

    from lfs.customer.utils import get_customer
    customer = get_customer(self.request)

With the example above, a shipping method with a tax of 19 % costs 11.00 net and 13.09 gross.
