=============================
How to add your own templates
=============================

General
=======

Templates decide how the page of a product or category looks. LFS ships with several default templates. A project can add
its own.

* All registered templates for categories can be selected in the "View" tab of the :doc:`Category Management
  Interface </user/management/catalog/categories>`.
* All registered templates for products can be selected in the "Data" tab of the :doc:`Product Management interface
  </user/management/catalog/products>`.

The default templates show which information is available in the templates. Own template tags can add more
functionality.

Categories
==========

To add a template for categories, set ``CATEGORY_TEMPLATES`` in the project's settings. The setting replaces LFS's
list. So copy LFS's entries from ``lfs.settings.DEFAULTS`` and add the new ones at the end. Each entry is a dictionary.
A category stores the position of its template in the list, so do not reorder or remove entries that are in use.

Example 1
---------

.. code-block:: python

    from django.utils.translation import pgettext_lazy

    {
        "file": "lfs/catalog/categories/product/default.html",
        "image": "/media/lfs/icons/product_default.png",
        "name": pgettext_lazy("manage", "Category with products"),
    },

Which means:

file:
    The path of the template, as Django's template loaders find it. A template in ``lfs/catalog/categories/product/``
    displays the products of a category.

image:
    The absolute path to the preview image (not used anymore).

name:
    The display name of the template. It is shown in the template select box.

Example 2
---------

.. code-block:: python

    {
        "file": "lfs/catalog/categories/category/default.html",
        "image": "/media/lfs/icons/category_square.png",
        "name": pgettext_lazy("manage", "Category with subcategories"),
    },

Which means:

file:
    The path of the template, as Django's template loaders find it. Only a template in
    ``lfs/catalog/categories/category/`` displays the subcategories of a category; every other template displays its
    products.

image:
    The absolute path to the preview image (not used anymore).

name:
    The display name of the template. It is shown in the template select box.

Products
========

To add a template for products, set ``PRODUCT_TEMPLATES`` in the project's settings. Again, it holds LFS's entries
from ``lfs.settings.DEFAULTS`` and the new ones at the end. A product, too, stores the position of its template in the
list.

Example
-------

.. code-block:: python

    {
        "file": "lfs/catalog/products/product_inline.html",
        "image": "/media/lfs/icons/product_default.png",
        "name": pgettext_lazy("manage", "Default"),
    },

Which means:

file:
    The path of the template, as Django's template loaders find it.

image:
    The absolute path to the preview image (not used anymore).

name
    The display name of the template. It is shown in the template select box.
