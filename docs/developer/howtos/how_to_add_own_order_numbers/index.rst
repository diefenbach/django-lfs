==========================================
How to add your own order number generator
==========================================

Overview
========

The order number generator of LFS is pluggable. In this tutorial you will learn
how to add your own.

Please see also the :download:`complete example application
<country_specific_order_numbers.tar.gz>` or refer to the default implementation
of LFS within ``lfs.order_numbers``.

Create an application
=====================

First you need to create a default Django application (or use an existing one).
If you do not know how to do this, please refer to the excellent `Django
tutorial <http://docs.djangoproject.com/en/dev/intro/tutorial01/>`_.

The application should have at least this structure::

    my_order_numbers
        __init__.py
        models.py


Implement the application
=========================

Add the model
-------------

In the ``models.py`` file of your application, create a class called
``OrderNumberGenerator`` that inherits from the OrderNumberGenerator base
class of LFS, and add a method called ``get_next`` to it:

.. code-block:: python

    from lfs.plugins import OrderNumberGenerator as Base

    class OrderNumberGenerator(Base):
        def get_next(self, formatted=True):
            return "DOE-4711"

The ``get_next`` method is called when the customer submits a new order. It
**must** return a string, which becomes the order number of the new
order.

Plug in your order number generator
===================================

Now that the code is ready, you can plug in your order number generator:

#. Add your class to ``settings.py``::

    LFS_ORDER_NUMBER_GENERATOR = "my_order_numbers.models.OrderNumberGenerator"

#. Add your application to ``INSTALLED_APPS``, create its migration (``python manage.py makemigrations <app>``) and
   run ``python manage.py migrate``.

And that's it
=============

You should now see your form in the ``Order Numbers`` tab of
``Shop / Shop settings``, and the ``get_next`` method of your model should be
called to generate a new order number.

Optionally add your own template
================================

The ``Order Numbers`` tab renders the form that your model's ``get_form`` returns, with LFS's template
``manage/shop/tabs/_order_numbers.html``. To change the HTML, put a template with that path into your app and list
the app **before** the LFS apps in ``INSTALLED_APPS``, so that its template takes precedence.

Further hints
=============

* The form is automatically created from the model you provide. However, you can
  provide your own by overriding the ``get_form`` method. :ref:`See the API
  for more <order_number_generator>`.

* If you just want to exclude certain fields from the automatically generated
  form, you can override ``exclude_form_fields``. The return value is
  passed to the exclude attribute of the form's Meta class. :ref:`See the API for
  more <order_number_generator>`.

Available information
=====================

Within the ``get_next`` method of your new class you have access to the
following information:

self.request
    The current request.

self.user
    The current user.

self.customer
    The current customer.

self.cart
    The current cart.

self.order
    The order that is about to be created.

Please note that you also have access to the products of the order through
the ``items`` attribute. For instance:

.. code-block:: python

    for item in self.order.items.all():
        product = item.product

See also the ``Order`` and ``OrderItem`` classes for more information.
