.. index:: Google Analytics, Price Calculator

.. _preferences:

=============
Shop Settings
=============

This section describes the settings of the shop (``Shop / Shop settings``).

.. _preferences_tabs:

Tabs
====

The preferences have these tabs, from left to right:

* :ref:`Data <preferences_shop>`
* :ref:`Default Values <preferences_default_values>`
* :ref:`Order Numbers <preferences_order_numbers>`
* :ref:`SEO <preferences_seo>`
* :ref:`Portlets <preferences_portlets>`
* :ref:`Units <preferences_units>`
* ``Carousel``, only with the add-on :doc:`lfs-carousel </addons/carousel>`

On all tabs, ``Save`` and ``Cancel`` appear at the bottom of the screen as soon as you change a field: ``Save``
saves the changes, ``Cancel`` discards them.

.. _preferences_shop:

.. rst-class:: lfs-tab

Data tab
--------

.. image:: /images/manage_shop_data.png
   :alt: The Data tab of the shop preferences

General
^^^^^^^

Name
    The name of the shop. It is part of the title of every page and therefore important for search engines.

Shop owner
    The owner of the shop, used in several places, e.g. on the thank-you page.

City
    Where the shop is, such as ``Seligenstadt``. The greeting on the :ref:`dashboard <dashboard_management>` shows
    the weather there; leave it empty to show no weather.

E-Mails
^^^^^^^

Sender email
    The sender of all e-mails the shop sends.

Notification emails
    The addresses that get the notifications of the shop, e.g. about new orders, and the messages of the contact
    form. Separate several addresses by commas or line breaks. Without one, the contact form sends no message and
    asks the visitor to contact the shop another way.

Checkout
^^^^^^^^

Checkout type
    Anonymous and Authenticated
        The customer can register and log in, or check out without registering.

    Anonymous only
        Customers check out without registering.

    Authenticated only
        Customers have to register and log in to check out.

Confirm terms and conditions
    If checked, customers have to confirm the terms and conditions of the shop to check out.

Back-in-stock notifications
^^^^^^^^^^^^^^^^^^^^^^^^^^^

Back-in-stock notifications
    If checked (the default), a product that is not deliverable shows a form instead of the cart button: customers
    leave their e-mail address and get one mail when the product is deliverable again (see
    :ref:`back_in_stock_management`). Uncheck it to remove the form; no mail goes out then, and the stored
    notifications wait until you check it again.

Privacy policy page
    Path or URL of the page with your privacy policy, e.g. ``/page/datenschutz/``. The back-in-stock form links to
    it; leave it empty to show no link.

Rating mails
^^^^^^^^^^^^

Rating mail order states
    The order states whose orders get a :ref:`rating mail <rating_mails_management>`; ``Closed`` by default. Choose
    ``Sent`` too if your orders often stay sent. With no state chosen, no rating mails are sent.

Rating mail delay (days)
    The days after an order's last change of state until it is due for a rating mail; 14 by default.

Rating mail maximum age (days)
    Orders whose state changed longer ago than this many days get no rating mail; 60 by default. It must be longer
    than the delay.

Google
^^^^^^

Google Analytics ID
    The Google Analytics ID of the shop.

Google Analytics site tracking
    If checked, the shop is tracked with Google Analytics.

Google Analytics e-commerce tracking
    If checked, orders are tracked with the e-commerce feature of Google Analytics.

.. note::

    The default theme does not use these fields: they take effect only in a theme that includes the
    template tags ``google_analytics_tracking`` and ``google_analytics_ecommerce`` (from ``lfs_tags``). For Google
    Tag Manager use the add-on lfs-gtm, which brings up LFS's cookie consent banner.

Content
^^^^^^^

Description
    The description of the shop, displayed on the start page.

Image
    The image of the shop. Drop an image file on the upload area or click it to choose one; it is stored with
    ``Save``.

Static block
    A :doc:`static block </user/management/html/static_block>` displayed on the start page.

.. _preferences_default_values:

.. rst-class:: lfs-tab

Default Values tab
------------------

.. image:: /images/manage_shop_default_values.png
   :alt: The Default Values tab of the shop preferences

General
^^^^^^^

Price calculator
    The price calculator of all products that do not select one themselves.

Delivery time
    The delivery time used when none can be calculated for a product.

Shipping costs page
    The :doc:`page </user/management/html/page>` about the shipping costs. The note ``*inc. VAT`` (or ``*exc.
    VAT``) below the prices on category pages, in the search results and on the product page links to it; without a
    page the note is plain text. Choose an active page, as customers cannot open an inactive one.

Countries
^^^^^^^^^

Default shipping country
    Preselected in addresses. It is used to calculate the shipping costs as long as the customer has not selected
    a country.

Invoice countries
    The countries customers can select in the invoice address: check each one. A long list scrolls.

Shipping countries
    The countries customers can select in the shipping address: check each one. A long list scrolls.

.. note::

    The lists offer the countries in the database; add more in Django's admin under ``Core / Countries`` (see
    :doc:`/introduction/getting_started`).

Returns
^^^^^^^

LFS writes the return policy into the structured data (schema.org ``MerchantReturnPolicy``) of every product, so
search engines can show it, but only once the ``Return policy page`` is set: until then LFS makes no statement
about returns. Check the other fields before you set the page; their defaults are 14 days and free return.

Return days
    The days a customer has to return a product; ``0`` means no returns.

Return fees
    ``Free return`` or ``Customer pays the return``.

Return method
    ``By mail`` or ``In store``.

Return policy page
    Path or URL of the page with the return policy, e.g. ``/page/return-policy/``. Without it the shop publishes no
    return policy.

.. _preferences_order_numbers:

.. index:: Order Numbers

.. rst-class:: lfs-tab

Order Numbers tab
-----------------

.. image:: /images/manage_shop_order_numbers.png
   :alt: The Order Numbers tab of the preferences

Last order number
    The number of the last order. The next order gets this number plus one. Saving changes this number only when you
    edited it, so orders placed while the tab is open keep their numbers. If an order was placed after you opened the
    tab, a changed number is not saved and you are asked to check it again. A number is refused if the next order
    number it gives already belongs to an order; to start again at 1, e.g. in a new year, change the format as well
    (``2027-%05d``).

Format
    The format of the order number. ``%d`` stands for the number, ``%04d`` for the number with at least four
    digits, e.g. ``ACME-%04d`` gives ``ACME-0001``. A format without exactly one such placeholder is refused.

.. index:: SEO

.. _preferences_seo:

.. rst-class:: lfs-tab

SEO tab
-------

.. image:: /images/manage_shop_seo.png
   :alt: The SEO tab of the preferences

This tab is used to optimize the start page for search engines.

Meta title
    Displayed in the title tag of the start page. The default is ``<name>``, the name of the shop.

Meta description
    Displayed in the meta description tag of the start page.

Meta keywords
    Displayed in the meta keywords tag of the start page.

.. _preferences_portlets:

.. index:: Portlets

.. rst-class:: lfs-tab

Portlets tab
------------

.. image:: /images/manage_shop_portlets.png
   :alt: The Portlets tab of the preferences

This tab is used to assign :term:`portlets` to the shop. Categories, products and pages inherit them unless they
block them.

To add, edit, delete and sort portlets see :ref:`Managing portlets <portlets_concepts_manage>`.

.. _preferences_units:

.. index:: Units

.. rst-class:: lfs-tab

Units tab
---------

This tab holds the units of the shop, such as ``pcs.``, ``Paket``, ``qm`` or ``lfm``. The product forms offer them, in
the order of this list, for the price unit, the quantity field unit, the packing unit and the base price unit of a
product.

Add
    Type the name into the empty field below the list and click ``Add`` (or press Enter). The new unit appears at
    the end of the list, marked ``New``.

Rename
    Change the name in its field. Saving renames the unit in all products that use it as well.

Reorder
    Drag a unit by its handle to another place, or focus the handle and press Alt+Arrow up or down.

Delete
    Click the trash button of a unit; it is marked ``Will be deleted`` until you click the button again. A unit that
    products still use cannot be deleted: saving is refused with the number of these products, and nothing is
    changed. Choose another unit for these products first.

``Save`` stores all changes of the list at once; ``Cancel`` discards them. Each name can be used only once and can
have at most 20 characters.

A product keeps a unit that is no longer in the list: its form still shows it, and saving the product does not
remove it.
