.. index:: Signals

.. _signals:

=======
Signals
=======

Signals let a project or add-on react to what happens in the shop. For instance, it sends a mail when an order is
paid, or clears its own caches when a product changes. LFS defines its signals in ``lfs.core.signals``. A receiver
connects to them.

Each signal below comes with the moment LFS sends it, its sender and its keyword arguments.

Connecting a receiver
=====================

Put the receivers into a module of the app, for instance ``listeners.py``. Import it in the ``ready()`` method of the
app's configuration. So the receivers are connected once when Django starts:

.. code-block:: python

    # myshop/listeners.py
    from django.dispatch import receiver

    from lfs.core.signals import order_paid


    @receiver(order_paid)
    def order_paid_listener(sender, **kwargs):
        order = sender
        ...

.. code-block:: python

    # myshop/apps.py
    from django.apps import AppConfig


    class MyShopConfig(AppConfig):
        name = "myshop"

        def ready(self):
            from . import listeners  # noqa: F401

LFS connects its own receivers the same way. ``lfs.caching``, ``lfs.catalog``, ``lfs.core`` and ``lfs.mail`` each
have a ``listeners`` module.

Always accept ``**kwargs``. Django passes the signal itself as ``signal``. And a receiver keeps working when LFS adds
an argument.

All signals are sent with ``send()``. So an exception in a receiver is not caught. It reaches the view that sent the
signal.

Shop
====

shop_changed
    Sent after the shop preferences have been saved in the management interface (``lfs.manage.shop.views``). This
    applies to the tabs "Data", "Default Values", "Order Numbers" and "SEO".

    Sender: the shop (``lfs.core.models.Shop``). No further arguments.

    LFS clears the whole cache (``lfs.caching``).

Catalog
=======

cart_changed
    Sent when the customer changes the cart in the shop (``lfs.cart.views``):

    * after adding a product (``add_to_cart``, also with its accessories),
    * after adding an accessory on the added-to-cart page (``add_accessory_to_cart``),
    * after deleting an item (``delete_cart_item``),
    * after changing the amounts in the cart (``refresh_cart``).

    In ``refresh_cart`` it is sent after the amounts are saved and before the shipping and payment methods are
    checked. The valid methods may depend on the cart's price.

    Sender: the cart (``lfs.cart.models.Cart``). Arguments: ``request``.

    LFS clears the cached cart (``lfs.caching``).

    .. code-block:: python

        @receiver(cart_changed)
        def cart_changed_listener(sender, request, **kwargs):
            cart = sender
            request.session["myshop_cart_items"] = cart.get_amount_of_items()

category_changed
    Sent in the management interface:

    * after the products of a category have been saved (tab "Products" of the category),
    * when the categories of a product are saved (tab "Categories" of the product). It is sent once for each category
      the product was in before the change, and once for each category it is in afterwards.

    Sender: the category (``lfs.catalog.models.Category``). No further arguments.

    LFS clears the caches of the category (``lfs.caching``).

product_changed
    Sent after a product has been changed in the management interface:

    * tab "Images": images added, updated or removed, or "Activate images" switched,
    * tab "Attachments": attachments added, updated or removed,
    * tab "Variants": saved with the save pill,
    * tabs "Accessories" and "Related products": saved with the save pill.

    It is also sent for every product whose unit was renamed on the tab "Units" of the shop preferences
    (``lfs.catalog.units.save_units``).

    Sender: the product (``lfs.catalog.models.Product``). Arguments: ``request``, from the tabs "Images" and
    "Attachments" only. The other places send no arguments, so use ``kwargs.get("request")``.

    LFS clears the caches of the product (``lfs.caching``).

    .. code-block:: python

        @receiver(product_changed)
        def product_changed_listener(sender, **kwargs):
            product = sender
            cache.delete(f"myshop-product-teaser-{product.pk}")

Marketing
=========

topseller_changed
    Sent when the list of topsellers is saved in the management interface (``lfs.manage.topsellers.views``). It is
    sent once for each product removed from the list, before its entry is deleted. Adding or reordering products
    does not send it.

    Sender: the topseller entry (``lfs.marketing.models.Topseller``), not the product. Its product is
    ``sender.product``. No further arguments.

    LFS clears the topseller caches (``lfs.caching``).

Order
=====

order_created
    Sent by ``lfs.order.utils.add_order``. This happens after the order has been created from the cart, with its
    items, and before the cart is deleted. In the shop's checkout, ``lfs.payment.utils.process_payment`` calls
    ``add_order``.

    Sender: the order (``lfs.order.models.Order``). Arguments: ``cart`` and ``request``. ``cart`` is the cart the
    order was created from, still in the database.

    LFS itself does not connect a receiver.

    .. code-block:: python

        @receiver(order_created)
        def order_created_listener(sender, cart, request, **kwargs):
            order = sender
            for item in cart.get_items():
                ...

order_submitted
    Sent by ``lfs.payment.utils.process_payment`` after the customer has placed the order on the check-and-pay page:

    * for a payment method without a module: after the order has been created,
    * for a payment module that creates the order immediately (``PM_ORDER_IMMEDIATELY``): after the order has been
      created and the module has processed the payment.

    It is not sent for a payment module that creates the order later, for instance after the payment at the
    provider.

    Sender: the order (``lfs.order.models.Order``). Arguments: ``request``.

    LFS sends the order received mail (``lfs.mail``). It does not when
    :ref:`LFS_SEND_ORDER_MAIL_ON_CHECKOUT <settings_email>` is ``False``.

order_state_changed
    Sent when the state of an order is changed on the order's page in the management interface
    (``lfs.manage.orders.views.ChangeOrderStateView``). It is sent after the order has been saved and after
    ``order_sent`` or ``order_paid``. It is also sent when the new state is the same as the old one.

    Sender: the order (``lfs.order.models.Order``). Arguments:

    * ``order``: the same order,
    * ``request``,
    * ``old_state``: the state's id before the change, an ``int``.

    The new state is ``order.state``.

    LFS itself does not connect a receiver. Together with :ref:`LFS_EXTRA_ORDER_STATES <settings_orders>`, it allows
    actions for a shop's own order states.

    .. code-block:: python

        @receiver(order_state_changed)
        def order_state_changed_listener(sender, order, request, old_state, **kwargs):
            if order.state == DELIVERED and old_state != DELIVERED:
                ...

order_sent
    Sent when the state of an order is set to "Sent" on the order's page in the management interface. It is also sent
    when the order already had this state.

    Sender: the order (``lfs.order.models.Order``). Arguments: ``request``.

    LFS sends the order sent mail (``lfs.mail``).

order_paid
    Sent when the state of an order is set to "Paid" on the order's page in the management interface. It is also sent
    when the order already had this state. Payment modules do not send it.

    Sender: the order (``lfs.order.models.Order``). Arguments: ``request``.

    LFS sends the order paid mail (``lfs.mail``).

    .. code-block:: python

        @receiver(order_paid)
        def order_paid_listener(sender, request, **kwargs):
            order = sender
            erp.export_order(order.number)

Property
========

property_type_changed
    Sent when a property is saved in the management interface and its type has changed, for instance from text field
    to select field.

    Sender: the property (``lfs.catalog.models.Property``). No further arguments.

    LFS deletes all values of the property stored for products (``lfs.catalog``).

product_removed_property_group
    Sent when a product is removed from a property group in the management interface. This happens on the tabs
    "Properties" and "Variants" of the product, and on the tab "Products" of the property group. It is sent once for
    each product and group, after the product has been removed from the group.

    Sender: the property group (``lfs.catalog.models.PropertyGroup``). Arguments: ``product``.

    LFS deletes the product's values for the properties of the group (``lfs.catalog``).

User
====

customer_added
    Sent when a visitor registers in the shop. This happens on the login page (``lfs.customer.views.login``) or on
    the login page of the checkout (``lfs.checkout.views.login``). It is sent after the user has been created and
    before the user is logged in.

    Sender: the new user (``django.contrib.auth.models.User``), not the customer. No further arguments.

    LFS sends the mail about the new customer (``lfs.mail``).

    .. code-block:: python

        @receiver(customer_added)
        def customer_added_listener(sender, **kwargs):
            user = sender
            newsletter.subscribe(user.email)

Signals that LFS does not send
==============================

These signals are defined in ``lfs.core.signals``, but LFS never sends them. A receiver connected to them is only
called when the project's own code sends them.

featured_changed
    Not sent. LFS connects no receiver.

lfs_sorting_changed
    Not sent. LFS connects no receiver.

manufacturer_changed
    Not sent. ``lfs.caching`` connects a receiver that clears the cached product lists of the manufacturer (the
    sender). So code that changes the products of a manufacturer may send it:
    ``manufacturer_changed.send(manufacturer)``.

.. seealso::

    `Django signals <https://docs.djangoproject.com/en/5.2/topics/signals/>`_
