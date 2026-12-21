=============================================
How to add your own shipping price calculator
=============================================

A shipping price calculator computes the price of a shipping method, which the customer sees in the cart and at
the checkout.

Create an application
=====================

First create a default Django application for the plugin, or use an existing one. The excellent `Django tutorial
<http://docs.djangoproject.com/en/dev/intro/tutorial01/>`_ shows how.


Implement the ``ShippingMethodPriceCalculator`` class
======================================================

The main part of the plugin is a class that must provide a certain API.

Create the class
----------------

Create a class that inherits from ``lfs.plugins.ShippingMethodPriceCalculator``:


.. code-block:: python

    from lfs.plugins import ShippingMethodPriceCalculator

    class MyShippingMethodPriceCalculator(ShippingMethodPriceCalculator):
        pass

Add the ``get_price_net`` and ``get_price_gross`` methods
----------------------------------------------------------

LFS calls these methods to display the shipping price, or to calculate the total price of the cart or order. They
return ``Decimal`` amounts rounded to cents (see :doc:`/developer/money`). ``MoneyAmounts`` rounds the net price and
adds the rounded tax, so gross is net plus tax.

.. code-block:: python

    def get_price_net(self):
        # This doesn't make much sense, but the net price is always 11.00
        return Decimal("11.00")

    def get_price_gross(self):
        return MoneyAmounts.from_net(Decimal("11.00"), self.get_tax_rate()).gross

The complete plugin
===================

All pieces put together give the complete plugin:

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

Plug in the price calculator
============================

With the code ready, plug in the shipping method price calculator:

#. Add the class to the :ref:`LFS_SHIPPING_METHOD_PRICE_CALCULATORS <settings_lfs_shipping_price_calculators>`
   setting.

#. If the plugin uses models, add the application to ``INSTALLED_APPS`` and run ``python manage.py migrate``. Models
   are optional.

#. :doc:`Add a new shipping method </user/howtos/how_to_shipping_method>`. Select the price calculator in the field
   "Price calculator".

#. Save the shipping method.

Further hints
=============

* Within the ``ShippingMethodPriceCalculator``, the current request and the shipping method are available as
  instance variables::

    self.request
    self.shipping_method

* The ``request`` gives access to the current cart, if needed::

    from lfs.cart.utils import get_cart
    cart = get_cart(self.request)

* The ``request`` gives access to the current customer, if needed::

    from lfs.customer.utils import get_customer
    customer = get_customer(self.request)

With the example above, a shipping method with a tax of 19 percent costs 11.00 net and 13.09 gross.
