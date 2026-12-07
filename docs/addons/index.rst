.. _addons:

=======
Add-ons
=======

Optional features of LFS come as separate packages. Each add-on is installed the same way:

#. Install the package, e.g. ``pip install lfs-stripe`` (with lfs-starter: ``uv sync --extra stripe``).
#. Add its app to ``INSTALLED_APPS``, after ``*LFS_APPS``.
#. Include its URLs in the project's ``urls.py``, if it has any.
#. Set its settings, if it has any, and run ``python manage.py migrate``.

The default theme shows the add-ons in the shop automatically once they are installed. Your own theme
uses the template tags named on each page.

.. toctree::
   :maxdepth: 1

   stripe.rst
   paypal.rst
   bulk_prices.rst
   samples.rst
   carousel.rst
   cookie_consent.rst
   gtm.rst
