.. index:: Google Tag Manager

============================
Google Tag Manager (lfs-gtm)
============================

lfs-gtm reports what visitors do in the shop to Google Tag Manager, for instance viewing a product or buying it. It
loads the shop's Google Tag Manager container with Google Consent Mode v2. It pushes these e-commerce events of the
shop to the ``dataLayer``:

* ``view_item_list``
* ``view_item``
* ``add_to_cart``
* ``begin_checkout``
* ``purchase``

Installation
============

lfs-gtm uses the :doc:`cookie consent banner of LFS </developer/cookie_consent>`. Without consent, GTM tracks
nothing. The releases of lfs-gtm for LFS 1.18 declare the consent they need, so the banner appears once lfs-gtm is
installed. With an older release, set ``LFS_COOKIE_CONSENT = True``.

.. code-block:: python

    INSTALLED_APPS = [..., "lfs_gtm"]

    GTM_ID = "GTM-XXXXXXX"

Without ``GTM_ID``, nothing is rendered. So the add-on can be installed everywhere, with the ID set only in
production.

How it works
============

* Until the visitor agrees, Consent Mode denies analytics and advertising.
* When the visitor saves a choice in the banner, lfs-gtm passes it to Google. It removes the cookies of a declined
  category.
* The events carry the products, prices and the order in the GA4 format. The GTM container decides which tags fire
  on them (e.g. GA4). The README of lfs-gtm describes the container.

The default theme includes everything once the add-on is installed.
