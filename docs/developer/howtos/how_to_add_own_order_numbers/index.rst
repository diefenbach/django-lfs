==========================================
How to add your own order number generator
==========================================

Overview
========

The order number generator gives every new order its number. It is pluggable. A project can replace it with its
own.

See also the :download:`complete example application <country_specific_order_numbers.tar.gz>`, or the default
implementation of LFS within ``lfs.order_numbers``.

Create an application
=====================

First create a default Django application, or use an existing one. The excellent `Django tutorial
<http://docs.djangoproject.com/en/dev/intro/tutorial01/>`_ shows how.

The application should have at least this structure::

    my_order_numbers
        __init__.py
        models.py


Implement the application
=========================

Add the model
-------------

In the ``models.py`` file of the application, create a class called ``OrderNumberGenerator``. It inherits from the
OrderNumberGenerator base class of LFS. Add a method called ``get_next`` to it:

.. code-block:: python

    from lfs.plugins import OrderNumberGenerator as Base

    class OrderNumberGenerator(Base):
        def get_next(self, formatted=True):
            return "DOE-4711"

The ``get_next`` method is called when the customer submits a new order. It **must** return a string. The string
becomes the order number of the new order.

Plug in the order number generator
==================================

With the code ready, plug in the order number generator:

#. Add the class to ``settings.py``::

    LFS_ORDER_NUMBER_GENERATOR = "my_order_numbers.models.OrderNumberGenerator"

#. Add the application to ``INSTALLED_APPS``. Create its migration (``python manage.py makemigrations <app>``) and
   run ``python manage.py migrate``.

And that's it
=============

The form now shows in the "Order Numbers" tab of "Shop / Shop settings". The ``get_next`` method of the model is
called to generate a new order number.

Optionally add an own template
==============================

The "Order Numbers" tab renders the form that the model's ``get_form`` returns. It uses LFS's template
``manage/shop/tabs/_order_numbers.html``. To change the HTML, put a template with that path into the app. List the app
**before** the LFS apps in ``INSTALLED_APPS``, so its template takes precedence.

Further hints
=============

* The form is automatically created from the model. To provide an own form, override the ``get_form`` method.
  :ref:`See the API for more <order_number_generator>`.

* To exclude only certain fields from the automatically generated form, override ``exclude_form_fields``. The return
  value is passed to the exclude attribute of the form's Meta class. :ref:`See the API for more
  <order_number_generator>`.

Available information
=====================

Within the ``get_next`` method of the new class, this information is available:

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

The products of the order are available too, through the ``items`` attribute. For instance:

.. code-block:: python

    for item in self.order.items.all():
        product = item.product

See also the ``Order`` and ``OrderItem`` classes for more information.
