============================
How to add your own criteria
============================

In this how-to you will learn how to add your own criteria to LFS.

The goal of this how-to is to create a criterion for which the :term:`shop
manager` can enter a SKU and decide (via operators) whether the criterion is
valid if the product with the entered SKU is in the cart or not.

You can :download:`download the example application
<product_criterion.tar.gz>` here.

Create an application
=====================

First you need to create a default :term:`Django` application (or use an
existing one) to put your plugin in. If you do not know how to do
this, please refer to the excellent `Django tutorial
<http://docs.djangoproject.com/en/dev/intro/tutorial01/>`_.

Implement the Criterion Model
=============================

The main part of the application is a criterion model that must
inherit from the ``Criterion`` base class.

Create the Class
----------------

.. code-block:: python

    class ProductCriterion(Criterion):
        value = models.CharField(max_length=100)

The only attribute we need is the value the :term:`shop manager` will save for
the criterion. The attribute can have any type you need. In this example we use
a simple character field. The entered SKU is checked against the products in the
cart. Depending on the chosen operator, the criterion is valid if the product is
in the cart or if it is not.

Implement the necessary methods
-------------------------------

In the next steps we implement all methods that are needed to make
the criterion work. In this case these are ``get_operators`` and ``is_valid``.

The ``get_operators`` method needs to return the available operators for this
criterion. It is a list of lists: the first value is an integer and the
second value is the name of the operator.

.. code-block:: python

    def get_operators(self):
        return [
            [0, _("Is in cart")],
            [1, _("Is not in cart")],
        ]

The ``is_valid`` method needs to return a boolean. If it returns ``True``, the
criterion is considered valid; if it returns ``False``, the criterion is
considered not valid.

.. code-block:: python

    def is_valid(self):
        if self.product:
            return self.value == self.product.sku
        elif self.cart:
            result = any([self.value == item.product.sku for item in self.cart.get_items()])
            return result if self.operator == 0 else not result
        else:
            return False

.. note::

    Within the ``is_valid`` method (as in all methods of the ``Criterion``
    class) the following attributes are available:

        product
            This is only set when the criterion is called from the product
            detail view; otherwise it is ``None``.

        cart
            The current cart of the current user.

        request
            The current request.

Plug in the Criterion
=====================

Now that the code is ready, you can plug in your own criterion:

#. Add your application to ``INSTALLED_APPS``::

     INSTALLED_APPS = [
          ...
          "product_criterion",
     ]

#. Add the class to the :ref:`LFS_CRITERIA <settings_lfs_criteria>` setting::

     LFS_CRITERIA = [
         ...
         ["product_criterion.models.ProductCriterion", _("Product Criterion")],
     ]

#. As all criteria are models, create and apply the migration of your app::

     $ python manage.py makemigrations product_criterion
     $ python manage.py migrate

#. Restart the shop. The criterion is now available for selection,
   for instance in the criteria tab of a discount.

And that's it
=============

You should now see your criterion in the criteria tab of ``Discounts``, for
instance. You can enter a product SKU and select one of the operators
mentioned above.

Good to know
============

* You can also create criteria with select or multiple select fields. See the
  :ref:`API <api_criterion>` or the default ``Country`` criterion in
  ``lfs.criteria.models`` for more.

* You can override more than the two methods mentioned above. See the
  :ref:`Criterion API <api_criterion>` for the methods the base class
  provides.

See Also
========

* :doc:`Criteria concept </user/concepts/criteria>`
* :ref:`Criterion API <api_criterion>`
* Look at the default criteria in ``lfs.criteria.models`` to see how they
  are implemented.
