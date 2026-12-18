.. _addons:

=======
Add-ons
=======

Add-ons add optional features to a shop, for instance card payments with Stripe or bulk prices. Each add-on is a
separate package. Every add-on is installed the same way:

#. Install the package, e.g. ``pip install lfs-stripe``.
#. Add its app to ``INSTALLED_APPS``, after ``*LFS_APPS``.
#. If it has URLs, include them in the project's ``urls.py``. :ref:`installation_addons` lists them.
#. If it has settings, set them. Then run ``python manage.py migrate``.

Once installed, the add-ons show in the shop automatically with the default theme. An own theme uses the template
tags named on each page.

.. toctree::
   :maxdepth: 1

   stripe.rst
   paypal.rst
   bulk_prices.rst
   samples.rst
   carousel.rst
   gtm.rst
