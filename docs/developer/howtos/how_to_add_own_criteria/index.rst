============================
How to add your own criteria
============================

Criteria decide when something applies in the shop, for instance whether a shipping method is offered for the
current cart.

In the example criterion, the :term:`shop manager` enters a SKU. An operator decides whether the criterion is valid when the
product with the entered SKU is in the cart, or when it is not.

:download:`Download the example application <product_criterion.tar.gz>` here.

Create an application
=====================

First create a default :term:`Django` application for the plugin, or use an existing one. The excellent `Django
tutorial <http://docs.djangoproject.com/en/dev/intro/tutorial01/>`_ shows how.

Implement the Criterion Model
=============================

The main part of the application is a criterion model. It must inherit from the ``Criterion`` base class.

Create the Class
----------------

.. code-block:: python

    class ProductCriterion(Criterion):
        value = models.CharField(max_length=100)

The only attribute needed is the value the :term:`shop manager` saves for the criterion. The attribute can have any
type. This example uses a simple character field. The entered SKU is checked against the products in the cart.
Depending on the chosen operator, the criterion is valid if the product is in the cart or if it is not.

Implement the necessary methods
-------------------------------

The next steps implement all methods the criterion needs to work. In this case, these are ``get_operators`` and
``is_valid``.

The ``get_operators`` method returns the available operators for this criterion. It is a list of lists. The first
value is an integer, the second value is the name of the operator.

.. code-block:: python

    def get_operators(self):
        return [
            [0, _("Is in cart")],
            [1, _("Is not in cart")],
        ]

The ``is_valid`` method returns a boolean. If it returns ``True``, the criterion is considered valid. If it returns
``False``, the criterion is considered not valid.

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

    Within the ``is_valid`` method, as in all methods of the ``Criterion`` class, these attributes are available:

        product
            This is only set when the criterion is called from the product detail view. Otherwise it is ``None``.

        cart
            The current cart of the current user.

        request
            The current request.

Plug in the Criterion
=====================

With the code ready, plug in the own criterion:

#. Add the application to ``INSTALLED_APPS``::

     INSTALLED_APPS = [
          ...
          "product_criterion",
     ]

#. Add the class to the :ref:`LFS_CRITERIA <settings_lfs_criteria>` setting::

     LFS_CRITERIA = [
         ...
         ["product_criterion.models.ProductCriterion", _("Product Criterion")],
     ]

#. All criteria are models. So create and apply the migration of the app::

     $ python manage.py makemigrations product_criterion
     $ python manage.py migrate

#. Restart the shop. The criterion is now available for selection, for instance in the criteria tab of a discount.

And that's it
=============

The criterion now shows, for instance, in the criteria tab of "Discounts". Enter a product SKU and select one of the
operators mentioned above.

Good to know
============

* Criteria can also have select or multiple select fields. See the :ref:`API <api_criterion>` or the default
  ``Country`` criterion in ``lfs.criteria.models`` for more.

* More than the two methods mentioned above can be overridden. See the :ref:`Criterion API <api_criterion>` for the
  methods the base class provides.

See Also
========

* :doc:`Criteria concept </user/concepts/criteria>`
* :ref:`Criterion API <api_criterion>`
* The default criteria in ``lfs.criteria.models`` show how criteria are implemented.
