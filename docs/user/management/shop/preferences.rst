.. index:: Google Analytics, Price Calculator

.. _preferences:

=============
Shop Settings
=============

The shop settings hold what applies to the whole shop, for example its name, its e-mail addresses and its order
numbers. They are changed under "Shop" > "Shop settings".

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
* "Carousel", only with the add-on :doc:`lfs-carousel </addons/carousel>`

On all tabs, "Save" and "Cancel" appear at the bottom of the screen as soon as a field changes. "Save" saves the
changes, "Cancel" discards them.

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
    The owner of the shop. Search engines read it from the structured data of the start page and the product pages
    (as organisation and seller). Without it, the shop name is used.

City
    Where the shop is, such as ``Seligenstadt``. The greeting on the :ref:`dashboard <dashboard_management>` shows
    the weather there. Leave it empty to show no weather.

E-Mails
^^^^^^^

Sender email
    The sender of all e-mails the shop sends.

Notification emails
    The addresses that get the notifications of the shop, e.g. about new orders, and the messages of the contact
    form. Separate several addresses by commas or line breaks. Without an address, the contact form sends no message
    and asks the visitor to contact the shop another way.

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
    If checked (the default), a product that is not deliverable shows a form instead of the cart button. Customers
    leave their e-mail address there and get one mail when the product is deliverable again (see
    :ref:`back_in_stock_management`). Uncheck it to remove the form. No mail goes out then, and the stored
    notifications wait until it is checked again.

Privacy policy page
    Path or URL of the page with the privacy policy, e.g. ``/page/datenschutz/``. The back-in-stock form links to it.
    Leave it empty to show no link.

Rating mails
^^^^^^^^^^^^

Rating mail order states
    The order states whose orders get a :ref:`rating mail <rating_mails_management>`. The default is "Closed". Choose
    "Sent" too if orders often stay sent. With no state chosen, no rating mails are sent.

Rating mail delay (days)
    The days after an order's last change of state until it is due for a rating mail. The default is 14.

Rating mail maximum age (days)
    Orders whose state changed longer ago than this many days get no rating mail. The default is 60. It must be
    longer than the delay.

Google
^^^^^^

Google Analytics ID
    The Google Analytics ID of the shop.

Google Analytics site tracking
    If checked, the shop is tracked with Google Analytics.

Google Analytics e-commerce tracking
    If checked, orders are tracked with the e-commerce feature of Google Analytics.

.. note::

    The default theme does not use these fields. They take effect only in a theme that includes the template tags
    ``google_analytics_tracking`` and ``google_analytics_ecommerce`` (from ``lfs_tags``). For Google Tag Manager, use
    the add-on lfs-gtm, which brings LFS's cookie consent banner.

Content
^^^^^^^

Description
    The description of the shop, displayed on the start page.

Image
    The logo of the shop. The default theme shows it in the header. Without an image it shows the LFS logo. Drop an image file on the upload area, or click the area to choose a file. The image is
    stored with "Save".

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
    The :doc:`page </user/management/html/page>` about the shipping costs. Below the prices on category pages, in
    the search results and on the product page, the note ``*inc. VAT`` (or ``*exc. VAT``) links to it. Without a page
    the note is plain text. Choose an active page, because customers cannot open an inactive one.

Countries
^^^^^^^^^

Default shipping country
    Preselected in addresses. It is used to calculate the shipping costs as long as the customer has not selected
    a country.

Invoice countries
    The countries customers can select in the invoice address. Check each one. A long list scrolls.

Shipping countries
    The countries customers can select in the shipping address. Check each one. A long list scrolls.

.. note::

    The lists offer the countries in the database. Add more in Django's admin under ``Core / Countries`` (see
    :doc:`/introduction/getting_started`).

Returns
^^^^^^^

LFS writes the return policy into the structured data (schema.org ``MerchantReturnPolicy``) of every product, so
search engines can show it. It does so only once the "Return policy page" is set. Until then LFS makes no statement
about returns. Check the other fields before setting the page. Their defaults are 14 days and free return.

Return days
    The days a customer has to return a product. ``0`` means no returns.

Return fees
    Who pays the return:

    * "Free return"
    * "Customer pays the return"

Return method
    How the product is returned:

    * "By mail"
    * "In store"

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
    The number of the last order. The next order gets this number plus one.

    Saving changes this number only when it was edited, so orders placed while the tab is open keep their numbers.
    If an order was placed after the tab was opened, a changed number is not saved, and LFS asks to check it again.

    A number is refused if the next order number it gives already belongs to an order. To start again at 1, e.g. in
    a new year, change the format as well (``2027-%05d``).

Format
    The format of the order number. ``%d`` stands for the number, ``%04d`` for the number with at least four
    digits. For example, ``ACME-%04d`` gives ``ACME-0001``. An empty format gives the plain number. A format that
    cannot turn the number into an order number, e.g. one without a placeholder or with two, is refused.

.. index:: SEO

.. _preferences_seo:

.. rst-class:: lfs-tab

SEO tab
-------

.. image:: /images/manage_shop_seo.png
   :alt: The SEO tab of the preferences

This tab optimizes the start page for search engines.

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

This tab assigns :term:`portlets` to the shop. Categories, products and pages inherit them unless they block them.

To add, edit, delete and sort portlets, see :ref:`Managing portlets <portlets_concepts_manage>`.

.. _preferences_units:

.. index:: Units

.. rst-class:: lfs-tab

Units tab
---------

This tab holds the units of the shop, such as ``pcs.``, ``Paket``, ``qm`` or ``lfm``. The product forms offer them
in the order of this list. A product uses them for:

* the price unit
* the quantity field unit
* the packing unit
* the base price unit

Add
    Type the name into the empty field below the list and click "Add" (or press Enter). The new unit appears at the
    end of the list, marked "New".

Rename
    Change the name in its field. Saving renames the unit in all products that use it as well.

Reorder
    Drag a unit by its handle to another place, or focus the handle and press Alt+Arrow up or down.

Delete
    Click the trash button of a unit. It is marked "Will be deleted" until the button is clicked again. A unit that
    products still use cannot be deleted. Saving is then refused with the number of these products, and nothing is
    changed. Choose another unit for these products first.

"Save" stores all changes of the list at once. "Cancel" discards them. Each name can be used only once and can have
at most 20 characters.

A product keeps a unit that is no longer in the list. Its form still shows the unit, and saving the product does not
remove it.
