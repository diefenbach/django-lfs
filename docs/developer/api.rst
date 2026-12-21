===
API
===

The API is the code a project or add-on builds on to extend LFS:

* plug-ins: own criteria, order number generators, payment processors and price calculators,
* the figures of the shop, such as revenue and stock,
* the building blocks of the management interface.

Plug-ins
========

.. _api_criterion:

Criterion
---------

.. py:class:: lfs.criteria.models.Criterion

    Base class for all criteria.

    **Attributes:**

    cart
        The current cart of the current customer.

    content
        The content object the criterion belongs to.

    operator
        The currently selected operator of the criterion.

    position
        The position of the criterion in the list of criteria of the content object.

    product
        The product, if the criterion is called from a product detail view. Otherwise this is None.

    request
        The current request.

    **Constants:**

    EQUAL, LESS_THAN, LESS_THAN_EQUAL, GREATER_THAN, GREATER_THAN_EQUAL, IS_SELECTED, IS_NOT_SELECTED, IS_VALID, IS_NOT_VALID, CONTAINS
        Integers that represent certain operators.

    INPUT, SELECT, MULTIPLE_SELECT
        Constants that represent the types of selectable values. ``get_value_type`` must return one of them.

    NUMBER_OPERATORS
        A list of operators which can be returned from ``get_operators``.

        .. code-block:: python

            [
                [EQUAL, _(u"Equal to")],
                [LESS_THAN, _(u"Less than")],
                [LESS_THAN_EQUAL, _(u"Less than or equal to")],
                [GREATER_THAN, _(u"Greater than")],
                [GREATER_THAN_EQUAL, _(u"Greater than or equal to")],
            ]


    SELECTION_OPERATORS
        A list of operators which can be returned from ``get_operators``.

        .. code-block:: python

            [
                [IS_SELECTED, _(u"Is selected")],
                [IS_NOT_SELECTED, _(u"Is not selected")],
            ]

    VALID_OPERATORS
        A list of operators which can be returned from ``get_operators``.

        .. code-block:: python

            [
                [IS_VALID, _(u"Is valid")],
                [IS_NOT_VALID, _(u"Is not valid")],
            ]

    STRING_OPERATORS
        A list of operators which can be returned from ``get_operators``.

        .. code-block:: python

            [
                [EQUAL, _(u"Equal to")],
                [CONTAINS, _(u"Contains")],
            ]

    .. py:method:: lfs.criteria.models.Criterion.get_operators

        Returns the selectable operators of the criterion. They are displayed to the shop manager. This is a list of
        lists. The first value is an integer that is stored in the criterion. The second value is the string
        displayed to the shop manager, e.g.:

        .. code-block:: python

            [
                [0, _(u"Equal to")],
                [1, _(u"Less than")],
                [2, _(u"Less than or equal to")],
                [3, _(u"Greater than")],
                [4, _(u"Greater than or equal to")],
            ]

        .. note::

            One of the provided class attributes can be used (see above):

            * NUMBER_OPERATORS
            * SELECTION_OPERATORS
            * VALID_OPERATORS
            * STRING_OPERATORS

    .. py:method:: lfs.criteria.models.Criterion.get_selectable_values(request)

        Returns the selectable values as a list of dictionaries (see below). This is only called when
        ``get_value_type`` returns SELECT or MULTIPLE_SELECT.

        .. code-block:: python

            [
                {
                    "id": 0,
                    "name": "Name 0",
                    "selected": False,
                },
                {
                    "id": 1,
                    "name": "Name 1",
                    "selected": True,
                },
            ]

    .. py:method:: lfs.criteria.models.Criterion.get_template(request)

        Returns the template to render the criterion. An own template extends ``manage/criteria/base.html``. It fills
        its blocks ``criteria``, ``operators`` or ``values``.

    .. py:method:: lfs.criteria.models.Criterion.get_value_type

        Returns the type of the selectable values field. Must return one of:

        * self.INPUT
        * self.SELECT
        * self.MULTIPLE_SELECT

        The management shows MULTIPLE_SELECT values as checkboxes. Above more than eight values, it shows a search
        field. The checked values reach ``update`` as a list. The list is empty when none is checked.

    .. py:method:: lfs.criteria.models.Criterion.get_value

        Returns the current value of the criterion.

    .. py:method:: lfs.criteria.models.Criterion.is_valid(request, product=None)

        Returns ``True`` if the criterion is valid, otherwise ``False``.

    .. py:method:: lfs.criteria.models.Criterion.render(request, row_id=None)

        Renders the criterion as a row of the management's criteria form.

        ``row_id`` names the row's fields (``type-<row_id>``, ``operator-<row_id>``, ``value-<row_id>``). It defaults
        to ``ex<id>`` for a stored criterion and to a new random id otherwise.

        Each row sends its id in the hidden input ``criterion``. So the form sends the ids in the order of its rows.
        The criteria are saved in this order.

    .. py:method:: lfs.criteria.models.Criterion.update(value)

        Updates the value of the criterion.

        **Parameters:**

        value
            The value the shop user has entered for the criterion.

.. _order_number_generator:

OrderNumberGenerator
--------------------

.. py:class::  lfs.plugins.OrderNumberGenerator

    The base class all order number generators should inherit from.

    **Attributes:**

    cart

        The current cart of the customer.

    customer

        The customer of the order.

    order

        The order for which a new number is generated.

    request

        The current request.

    user

        The user of the order.

    .. py:method:: lfs.plugins.OrderNumberGenerator.get_form(**kwargs)

        Returns the form that is used in the shop preferences of the management interface.

        All parameters are passed to the form.

    .. py:method:: lfs.plugins.OrderNumberGenerator.get_next(formatted=True)

        Returns the next order number as a string. Derived classes must implement this method.

        **Parameters:**

        formatted
            If True, the number is returned in the stored format. The format is based on Python's string formatting
            operators, e.g. ``%04d``.

    .. py:method:: lfs.plugins.OrderNumberGenerator.exclude_form_fields

        Returns a list of fields that are excluded from the model form. See also ``get_form``.

    .. py:method:: lfs.plugins.OrderNumberGenerator.init(request, order)

        Initializes the order number generator. LFS calls this method automatically.

.. _payment_method_proccessor:

PaymentMethodProcessor
----------------------

.. py:class:: lfs.plugins.PaymentMethodProcessor(request, cart=None, order=None)

    The base class all third-party payment method processors should inherit from.

    **Attributes:**

    cart
        The current cart. This is only set when the create order time is ACCEPTED.

    order
        The current order. This is only set when the create order time is IMMEDIATELY.

    request
        The current request.

    .. py:method:: lfs.plugins.PaymentMethodProcessor.get_create_order_time

        Returns the time when the order should be created. It is one of:

        PM_ORDER_IMMEDIATELY
            The order is created immediately before the payment is processed.

        PM_ORDER_ACCEPTED
            The order is created when the payment has been processed and accepted.

    .. py:method:: lfs.plugins.PaymentMethodProcessor.get_pay_link

        Returns a link to the payment service to pay the current order. It is displayed on the thank-you page and in
        the order confirmation e-mail. So the customer can pay the order again if something has gone wrong.

    .. py:method:: lfs.plugins.PaymentMethodProcessor.process

        Implements the processing of the payment method. Returns a dictionary with several status codes (see
        below).

        **Return Values:**

        These values are returned in a dictionary.

        accepted (mandatory)
            Indicates whether the payment has been accepted. If this is ``False``, the customer stays on the checkout
            page and sees ``message`` (if given). If this is ``True``, the customer is redirected to next_url (if
            given).

        message (optional)
            This message is displayed on the checkout page when the order is not accepted.

        message_location (optional)
            The location where the message is displayed.

        next_url (optional)
            The URL the customer is redirected to after the payment has been processed. Without it, the customer is
            redirected to the default thank-you page.

        order_state (optional)
            The state the order should be set to. Only PAID is possible. Without it, the order stays in SUBMITTED.

.. _price_calculator:

PriceCalculator
---------------

.. py:class:: lfs.plugins.PriceCalculator(request, product, **kwargs)

    The base class that price calculators must inherit from.

    Every price a calculator returns is a ``Decimal`` rounded to cents by the rule in :doc:`money`. With a price that
    includes tax, the gross price is rounded and the tax is its rounded share. With a price that excludes tax, the net
    price is rounded and the rounded tax is added. Gross is always net plus tax, and the product page shows the unit
    price that the cart charges. Tax rates are ``Decimal`` percentages (``Decimal("19")``). The base class implements
    every getter. An own calculator needs only ``price_includes_tax`` and the getters it changes.

    A calculator written for LFS 1.x that returns floats keeps working in LFS 2.0. LFS converts the float where it
    calls the getter and rounds it to cents. It emits a ``DeprecationWarning`` that names the calculator. LFS 2.1 will
    no longer accept floats.

    **Attributes:**

    product
        The product for which the price is calculated.

    request
        The current request.

    .. py:method:: lfs.plugins.PriceCalculator.get_base_price(with_properties=True, amount=1)

        Returns the base price of the product.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_base_price_net(with_properties=True, amount=1)

        Returns the net base price of the product.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_base_price_gross(with_properties=True, amount=1)

        Returns the gross base price of the product.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_base_packing_price(with_properties=True, amount=1)

        Returns the base packing price of the product.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_base_packing_price_net(with_properties=True, amount=1)

        Returns the base packing net price of the product.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_base_packing_price_gross(with_properties=True, amount=1)

        Returns the base packing gross price of the product.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_customer_tax(with_properties=True, amount=1)

        Returns the calculated tax for the current customer and product.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the taxes of the default
            properties are added to the price.

        amount
            The amount of products for which the tax is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_customer_tax_rate

        Returns the tax rate for the current customer and product.

    .. py:method:: lfs.plugins.PriceCalculator.get_effective_price(amount=1)

        The effective price is used for sorting and filtering. Usually it is the same as the value of get_price. In
        some cases it may differ, e.g. if an eco tax is added to the product price.

        **Parameters:**

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_for_sale_price(with_properties=True, amount=1)

        Returns the sale price for the product.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_for_sale_price_net(with_properties=True, amount=1)

        Returns the sale net price for the product.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_for_sale_price_gross(with_properties=True, amount=1)

        Returns the sale gross price for the product.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_price(with_properties=True, amount=1)

        Returns the stored price of the product without any tax calculations. It takes variants, properties and sale
        prices into account, though.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_price_net(with_properties=True, amount=1)

        Returns the net price of the product.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_price_gross(with_properties=True, amount=1)

        Returns the real gross price of the product. This is the base of all price and tax calculations.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_standard_price(with_properties=True, amount=1)

        Always returns the stored standard price of the product, whether the product is on sale or not. For the real
        price of the product, use ``get_price`` instead.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_standard_price_net(with_properties=True, amount=1)

        Always returns the standard net price of the product, whether the product is on sale or not. For the real net
        price of the product, use ``get_price_net`` instead.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_standard_price_gross(with_properties=True, amount=1)

        Always returns the gross standard price of the product, whether the product is on sale or not. For the real
        gross price of the product, use ``get_price_gross`` instead.

        **Parameters:**

        with_properties
            If the instance is a configurable product and with_properties is True, the prices of the default
            properties are added to the price.

        amount
            The amount of products for which the price is calculated.

    .. py:method:: lfs.plugins.PriceCalculator.get_product_tax(with_properties=True)

        Returns the calculated tax of the current product, independent of the customer.

    .. py:method:: lfs.plugins.PriceCalculator.get_product_tax_rate

        Returns the stored tax rate of the product. For a variant, it returns the parent's tax rate.

    .. py:method:: lfs.plugins.PriceCalculator.price_includes_tax

        Returns True if the stored price includes tax, otherwise False.

.. _shipping_method_price_calculator:

ShippingMethodPriceCalculator
-----------------------------

.. py:class:: lfs.plugins.ShippingMethodPriceCalculator(request, shipping_method)

    The base class all third-party shipping method price calculators should inherit from.

    Like a ``PriceCalculator``, it returns ``Decimal`` amounts rounded to cents, and gross is net plus tax. A calculator
    written for LFS 1.x that returns floats works with a ``DeprecationWarning``.

    **Attributes:**

    request
        The current request.

    shipping_method
        The shipping method for which the price is calculated.

    .. py:method:: lfs.plugins.ShippingMethodPriceCalculator.get_price

        Returns the stored price without any calculations.

    .. py:method:: lfs.plugins.ShippingMethodPriceCalculator.get_price_gross

        Returns the gross price of the shipping method.

    .. py:method:: lfs.plugins.ShippingMethodPriceCalculator.get_price_net

        Returns the net price of the shipping method.

    .. py:method:: lfs.plugins.ShippingMethodPriceCalculator.get_tax

        Returns the total tax of the shipping method.

    .. py:method:: lfs.plugins.ShippingMethodPriceCalculator.get_tax_rate

        Returns the tax rate of the shipping method.

.. _api_shop_figures:

Shop figures
============

The management dashboard and the order list compute their figures with the following functions. They live outside
the management, so an add-on (such as a report or an assistant) gets the same numbers. Days are calendar days in the
shop's time zone (``TIME_ZONE``). A period includes its first and its last day.

Revenue and orders
------------------

.. py:data:: lfs.order.figures.NOT_REVENUE_STATES

    The order states that bring no money: Canceled, Payment failed and Payment flagged.

.. py:function:: lfs.order.figures.revenue_orders()

    Returns the orders that count as revenue: all orders except those in ``NOT_REVENUE_STATES``. Submitted orders
    and custom states count.

.. py:function:: lfs.order.figures.get_sales_summary(start, end, until=None)

    Returns the figures of the days ``start`` to ``end`` and of the same days a year earlier. The result is
    ``{"period", "previous_year", "change_percent"}``.

    * ``period`` and ``previous_year`` are ``{"revenue", "tax", "orders", "average_order_value"}``. These are the
      gross order prices of ``revenue_orders``, their tax, the number of these orders and their average order value
      (``None`` without orders).
    * ``change_percent`` is the change of the revenue in whole percent. It is ``None`` when the previous year had no
      revenue.

    With the datetime ``until``, the period ends at that moment. The previous year ends at the same moment a year
    earlier. The dashboard passes the current moment for today, this month and this year.

.. py:function:: lfs.order.figures.get_period_revenue(start, end, until=None)

    Returns the revenue of ``get_sales_summary`` as ``{"revenue", "previous", "change"}``. ``change`` is the
    difference in whole percent, or ``None`` when the previous year had no revenue.

.. py:function:: lfs.order.figures.get_average_order_value(start, end, until=None)

    Returns the average order value of ``get_sales_summary`` as ``{"value", "previous", "change"}``. A period without
    orders has ``None``.

.. py:function:: lfs.order.figures.get_top_products(start, end, limit=5)

    Returns the ``limit`` products sold most (by quantity) in revenue orders of the days ``start`` to ``end``. Each
    is ``{"product_id", "name", "sku", "quantity", "revenue"}``. They are sorted by quantity, most first, then by
    name. ``name`` and ``sku`` are those the product was sold under. ``revenue`` is the gross price of its order
    items.

.. py:function:: lfs.order.filters.filter_orders(orders, *, state=None, payment_method_id=None, start=None, end=None, name="")

    Returns the orders of the queryset ``orders`` that match every given filter, as the order list of the management
    does.

    * ``state`` is a state code, or ``"open"`` for all open states (``lfs.order.settings.OPEN_ORDER_STATES``).
    * ``start`` and ``end`` are days.
    * ``name`` matches the customer's first or last name.

    A filter that is ``None`` or empty is left open.

Stock
-----

Only products that manage their stock count. A product with variants counts through its variants.

.. py:function:: lfs.catalog.stock.out_of_stock()
.. py:function:: lfs.catalog.stock.low_stock(threshold)

    The rules as ``Q`` objects. They match the active products and variants (``Product.active_q()``, products with
    variants left out) that manage their stock and have:

    * none left (``out_of_stock``),
    * more than none and at most ``threshold`` (``low_stock``).

.. py:function:: lfs.catalog.stock.get_products_out_of_stock()

    Returns the number of products out of stock, as the product list shows them. A product with variants counts once
    when one of its variants is out of stock. Returns ``None`` when no product manages its stock.

.. py:function:: lfs.catalog.stock.count_out_of_stock()
.. py:function:: lfs.catalog.stock.count_low_stock(threshold)

    Return the number of products and variants out of stock or running low, each variant on its own. This is how the
    dashboard's tiles count them. ``count_out_of_stock`` returns ``None`` when no product manages its stock.

.. py:function:: lfs.catalog.stock.get_out_of_stock(limit=8)
.. py:function:: lfs.catalog.stock.get_low_stock(threshold, limit=8)

    Return the ``limit`` products and variants with the least stock that are out of stock or running low. ``None``
    as ``limit`` returns all. Each is ``{"product_id", "name", "stock"}``. They are sorted by stock, least first, then
    by name and in the order of the variants. A variant is named with its options (``Shirt – Size M``).

.. py:function:: lfs.catalog.stock.get_stock_variants(rule, product_ids)

    ``rule`` is ``out_of_stock()`` or ``low_stock(threshold)``. The function looks at each of the products
    ``product_ids`` with a variant that ``rule`` matches. For each, it returns
    ``{"variants": [{"product_id", "options", "stock"}, ...], "total": n}``: these variants, least stock first, and
    the number of all its variants. The product list filtered by stock shows them.

.. py:function:: lfs.catalog.stock.get_shelf_warmers(days=90, limit=5)

    Returns the ``limit`` active products with the most stock that did not sell. ``None`` as ``limit`` returns all.
    A product counts when no revenue order of the last ``days`` days contains it, and it exists for ``days`` days at
    least. Each is ``{"product_id", "name", "stock", "last_sold"}``. ``last_sold`` is ``None`` when the product never
    sold.

Products
--------

.. py:function:: lfs.catalog.product_filters.filter_products(products, *, query="", name="", sku="", sub_type="", price_calculator="", out_of_stock=False, low_stock_threshold=None, active=None)

    Returns the products of the queryset ``products`` that match every given filter, as the product list of the
    management does.

    * ``query`` matches the name or the SKU, ``name`` the name or the short description, ``sku`` the SKU. Each
      ignores case.
    * ``sub_type`` is a product type of ``lfs.catalog.settings``.
    * ``price_calculator`` is the dotted path of a price calculator. The shop's own calculator also matches the
      products without one.
    * ``out_of_stock`` and ``low_stock_threshold`` keep the products out of stock or running low up to that
      threshold. A product with variants counts for its variants, as the list filtered by stock shows them.
    * ``active`` is ``True`` or ``False``.

    A filter that is empty, ``False`` or ``None`` is left open.

.. py:function:: lfs.catalog.guest_prices.get_guest_prices(product)

    Returns the gross prices of ``product`` for one piece, as a guest in the shop's default country sees them. The
    result is ``{"price", "for_sale", "for_sale_price"}``: the standard price, whether the product is for sale, and
    the for sale price (``None`` when it is not for sale). A product with variants has the prices of its default
    variant.

    It needs no request of the shop. So code without one (an add-on's own process, a management command) gets the
    prices the price calculator gives a new guest.

Management
==========

.. _api_load_on_scroll:

Lists that load on scroll
-------------------------

The lists of the management interface show one page of their rows. They load the next page when its end scrolls into
view. A list of an add-on does the same with ``lfs.manage.load_on_scroll``:

.. py:function:: lfs.manage.load_on_scroll.get_page(request, items, per_page, current=None)

    Returns the page of ``items`` (a queryset or a list) that the request asks for with its parameter ``page``.
    Without the parameter, it is the first page. With ``current``, it is the page that holds this item, as in the
    lists beside a detail page.

    Give the queryset an unambiguous order, for instance ending with the id. So no row is shown on two pages.

    Pass ``LIST_PAGE_SIZE`` as ``per_page`` for a list and ``SIDEBAR_PAGE_SIZE`` for the list beside a detail page.
    Both are in ``lfs.manage.load_on_scroll``. So every list of the management loads the same number of rows.

.. py:class:: lfs.manage.load_on_scroll.LoadOnScrollMixin

    For a template view. It answers the request for a further page with the template ``rows_template_name`` instead
    of the whole page.

The rows template renders the rows of the page. It ends with the snippet ``manage/snippets/load_more.html``. The
snippet loads the next page and keeps the parameters of the request (filters, search, sorting). The page template
includes the rows template where the rows go. The rows template of a table with four columns::

    {% for product in page %}
        <tr>...</tr>
    {% endfor %}
    {% include "manage/snippets/load_more.html" with page=page colspan=4 %}

* ``colspan`` is the number of columns of a table. Without it, the snippet is a ``div``.
* A list beside a detail page also includes the snippet with ``before=True`` before its rows. This loads the pages
  before the open item.
* Rows may be rendered into the answer of another URL, e.g. an htmx action that shows the list again. Then
  ``list_path`` in the context names the list's path. So the next rows load from the list instead of that URL.
* The snippet ``manage/snippets/list_count.html`` with ``count=page.paginator.count`` shows the number of all rows.

.. _api_list_ordering:

Lists ordered by their column headers
-------------------------------------

These main lists of the management show the newest entries first: orders, customers, carts, reviews, products,
back-in-stock notifications and the sent rating mails. A click on a column header orders them by that column. A
second click reverses the order. The choice is kept in the session per list. So the next rows and the list beside a
detail page keep it. A list of an add-on does the same with ``lfs.manage.list_ordering``:

.. py:class:: lfs.manage.list_ordering.ListOrdering(name, columns, default)

    The columns a list can be ordered by.

    * ``columns`` maps a column to the field it orders by.
    * ``default`` is the column of the order without a choice (descending: the newest first).
    * ``name`` keys the choice in the session.

    Its methods:

    * ``apply(items, session)`` orders a queryset as chosen.
    * ``context(session)`` returns ``ordering`` and ``ordering_order`` for the headers.
    * ``choose(session, column)`` stores a click. An unknown column changes nothing.

.. py:class:: lfs.manage.list_ordering.SetListOrderingView

    The view of a header's link, with a URL ``…/set-ordering/<str:ordering>/``. Set ``list_ordering``, and
    ``list_url_name`` for the list it returns to.

A header is the snippet ``manage/snippets/sortable_header.html``. It shows the direction of the ordered column and
tells screen readers with ``aria-sort``::

    {% url 'my_addon_set_ordering' 'created' as sort_url %}{% translate "Created" context "manage" as sort_label %}
    {% include "manage/snippets/sortable_header.html" with url=sort_url column="created" label=sort_label %}

.. _api_manage_formats:

Formats of values
-----------------

The management shows each kind of value in one format. It uses the filters of the template library
``lfs_manage_tags``. Use them in the templates of an add-on too::

    {% load lfs_manage_tags %}
    {{ order.created|short_datetime }}  {# 14.12.2026 08:50, 12/14/2026 8:50 a.m. #}
    {{ voucher.start_date|short_date }}  {# 14.12.2026 #}
    {{ order.price|currency }}           {# 1.021,96 EUR, with the shop's currency #}
    {{ tax.rate|percent }}               {# 19 %, 5,5 % #}
    {{ item.amount|quantity }}           {# 2, 2,5 #}
    {{ product.sku|or_dash }}            {# – without a value #}
    {{ product.active|active_badge }}    {# the badge Active or Inactive #}
    {{ order.state|order_state }}        {# Paid, the management's name of the state #}

* ``short_datetime`` and ``short_date`` use the language's ``SHORT_DATETIME_FORMAT`` and ``SHORT_DATE_FORMAT`` in the
  shop's time zone, without weekday.
* Every filter but ``active_badge`` and ``order_state`` shows "–" for an empty value: ``None`` or an empty string. 0
  is a value.
* ``lfs.core.utils.format_percent`` is the percentage format for Python code, such as the ``__str__`` of a tax.

``order_state`` names an order state in the management's words (context ``manage``). Python code uses
``lfs.manage.order_states.order_state_name`` or ``order_states()``. ``order.get_state_display`` is the shop's name,
which the theme may word for customers. A state a project adds (``LFS_EXTRA_ORDER_STATES``) keeps its own name in
both.

Number fields of the management are number inputs (``type="number"``). The browser shows the number in its language.
It sends it with a decimal point, as htmx and the scripts of the management read it. Render the value of such an
input with ``unlocalize``.

.. _api_sorted_lists:

Lists sorted by hand
--------------------

The images and attachments of a product and the files of a static block are sorted by drag and drop. They are saved
with the save pill. A list of an add-on works the same way. It uses the script ``lfs/manage/js/sortable-items.js``
(every management page loads it), three snippets, and a helper for the view.

The list is an element with ``data-sortable-items`` inside the form of the save pill. Each item in it has
``data-item`` and includes the two snippets with the item's id::

    <form method="post">
        {% csrf_token %}
        <table class="table">
            <tbody data-sortable-items>
                {% for file in files %}
                    <tr data-item>
                        <td>{% include "manage/snippets/sortable_item_handle.html" with id=file.id %}</td>
                        <td><input type="text" name="title-{{ file.id }}" value="{{ file.title }}" class="form-control"></td>
                        <td>{% include "manage/snippets/sortable_item_remove.html" %}</td>
                    </tr>
                {% endfor %}
            </tbody>
        </table>
        {% include "manage/snippets/save_pill.html" %}
        {% include "manage/snippets/sortable_items_confirm.html" %}
    </form>

``sortable_item_handle.html`` holds:

* the handle, which moves the item with Alt+Arrow keys,
* the hidden input ``item``, which sends the ids in the order shown,
* ``delete-<id>``, which is sent while the item is marked for deletion.

``sortable_item_remove.html`` is the trash button with the badge "Will be deleted". A marked item's fields are
disabled. The button is grey (``btn-outline-secondary lfs-item-remove``) and turns red on hover and focus. While its
item is marked, it is filled red (``btn-danger``). Every list that marks rows for deletion uses this look. Its button
has the class ``lfs-item-remove``. Its script calls ``lfsMarkRemoveButton(button, marked)`` (``shared.js``) when the
mark changes.

``sortable_items_confirm.html`` is the modal that asks before saving while items are marked. Its button submits the
form with ``confirmed``. Include it after the save pill, because Enter in a field submits the form with its first
submit button.

The items can be dragged anywhere but on their fields. Give the list fields of its own (such as a title). The save
pill sees a changed order by the order of the fields.

``select_all_items.html`` is the button "Select all". It marks every item of its form. While every item is marked,
it says "Deselect all" and takes the marks back. Its label follows each mark and each htmx swap.

A list that is not sorted (the global images) uses the trash button alone. Its items carry ``data-item`` and a field
with ``data-item-delete``. This field is enabled while the item is marked.

``upload_images.html`` is the upload form below a list of images (the global images and a product's "Images" tab).
Its parameter ``action`` is the URL it posts to.

.. py:function:: lfs.manage.utils.save_sorted_items(items, data, fields)

    Saves the posted list ``data`` (``request.POST``) for ``items``, a queryset of objects with a ``position`` field:

    * It deletes the items marked with ``delete-<id>``.
    * It sets each field named in ``fields`` from ``<field>-<id>``. The dictionary maps a field to the length the
      value is cut to, or ``None``.
    * It numbers the items 10, 20, 30 … in the posted order. Items that were not posted follow in their stored order.

    Ids of other objects are ignored. Deleting needs ``confirmed``. Without it, nothing is saved and the function
    returns ``False``. Otherwise it returns ``True``.

.. _api_manage_widths:

Widths of the management pages
------------------------------

The management uses one width rule. A page of an add-on should follow it:

* Some content stands in a container with the class ``lfs-form-width``. This container is as wide as the window on a
  phone and at most 48rem on a wider screen. It holds:

  * a single column of fields (labels above the fields), also with a rich text editor, an upload area or a single
    search field,
  * a small edit table with one or two text columns (files, carousel, property options).

  There are no forms with two columns. A variant shows its product's value under its field
  (``manage/snippets/inherited_value.html``). The current image of a category or manufacturer stands above its
  upload field (``manage/snippets/image_field.html``).
* Data tables, lists, pickers and grids take the full width of the content. A table stands in a ``<div
  class="table-responsive">``. So it scrolls sideways on a phone instead of the page.
* A page with a list on the left has the classes ``col-12 lfs-sidebar`` on its ``<aside>`` and ``col-12 col-md`` on
  its ``<main>``. From 768 pixels (``md``), the list is 22% of the window wide, at least 15rem and at most 22rem. The
  content takes the rest. On a phone, the list stands above the content.
* An image grid (``row row-cols-…`` with the class ``lfs-image-grid``) shows as many columns as fit from 1920 pixels.
  So its cards keep about the size they have at 1440 pixels.

.. _api_page_header:

Page header, title and empty state
----------------------------------

Every management page has the same head. A page of an add-on should have it too.

Its browser title is "Object – Area – LFS". On a list or a page of its own, it is "Area – LFS". The block ``title``
of the page ends with ``" – "``, and ``manage/base.html`` adds ``LFS``::

    {% block title %}{{ page.title }} – {% translate "Pages" context "manage" %} – {% endblock %}

The header is the tag ``page_header`` of ``lfs_manage_tags``. It renders ``manage/snippets/page_header.html``:

* the breadcrumb as the page's only ``<h1>``. It starts with ``section``, which is named like the page's menu item.
* the header actions in this order: add, further actions, delete, view in shop. From 992 pixels (``lg``), the actions
  stand in a row. On a narrower window, they fold into one "Actions" menu.

The tag takes named arguments only:

``section``
    The first item of the breadcrumb (required). ``section_url`` makes it a link, for example to the list.

``title``
    The object the page shows. Left out on lists and pages of their own.

``count``
    The number of entries of a list, shown beside the heading.

``add_url``, ``add_label``, ``delete_url``, ``delete_label``
    The URLs of the dialogs to add an object and to delete this one, and the labels of their buttons. The dialogs
    open in ``#modal-body-lg``.

``view_url``
    The object in the shop, opened in a new tab as "View in shop". Where the object has no page in the shop,
    ``preview_url`` shows a preview in ``#modal-body-xl`` instead.

The content between ``page_header`` and ``endpage_header`` is rendered as further actions after adding. These are
buttons with the classes ``btn btn-sm btn-outline-primary`` and ``type="button"``. ::

    {% load lfs_manage_tags %}
    {% translate "Pages" context "manage" as header_section %}
    {% url "lfs_add_page" as header_add_url %}
    {% translate "Add Page" context "manage" as header_add_label %}
    {% page_header section=header_section title=page.title add_url=header_add_url add_label=header_add_label %}
        <button type="button" class="btn btn-sm btn-outline-primary" hx-get="…" hx-target="#modal-body-lg">…</button>
    {% endpage_header %}

An area without objects shows ``manage/snippets/empty_state.html`` below the header. It takes:

* ``icon``: a Bootstrap icon such as ``bi-file-earmark-text``,
* ``heading``: e.g. "No pages",
* ``text``: optional,
* ``add_url`` and ``add_label``, where objects can be added. Label them like the header's add action.

A list whose filter matches nothing shows the snippet too. It passes ``reset_url``, the view that resets its filter,
for the button "Reset filters".

The main menu comes from ``lfs.manage.menu``. Its groups have a fixed order: catalog, sales, marketing, content,
shop, system. Their items are sorted by their names in the language of the management.

.. _api_dialogs:

Dialogs
-------

The dialogs of the management interface load with htmx into the shared large modal (``hx-target="#modal-body-lg"``).
They send their title out of band into its header (``<h5 id="modal-title-lg" class="modal-title"
hx-swap-oob="true">``).

Their buttons stand in one order, as in the save pill: "Cancel" on the left, the primary button on the right. The
primary button says what happens ("Add shipping method", "Save and remove"), never a bare "Save" or "Delete". The
snippet ``manage/snippets/dialog_buttons.html`` renders this row::

    {% translate "Add shipping method" context "manage" as label %}
    {% include "manage/snippets/dialog_buttons.html" with label=label icon="plus-circle" only %}

* ``icon`` is a Bootstrap icon without ``bi-``.
* ``danger=True`` makes the button red, for what deletes or removes.
* ``form_id`` names the form it submits, when the row sits outside the form.
* ``confirmed=True`` submits with ``confirmed=1`` and closes the modal. This is for the dialogs that confirm saving a
  tab.

Include it with ``only``, so a ``form`` or ``label`` of the page does not leak into it.

A delete dialog extends ``manage/snippets/delete_dialog.html`` and fills its blocks:

* ``title`` and ``submit_label``, both "Delete X",
* ``question``,
* ``details``: ``<dt>``/``<dd>`` pairs of real fields of what is deleted,
* ``consequences`` (optional): one sentence about what happens to dependent data,
* ``action``: the URL the form posts to,
* optionally ``choices`` (inputs with ``form="delete-dialog-form"``) and ``form_fields`` (hidden inputs).

The snippet adds the buttons and the note that the deletion cannot be undone::

    {% extends "manage/snippets/delete_dialog.html" %}
    {% load i18n %}

    {% block title %}{% translate "Delete shipping method" context "manage" %}{% endblock %}
    {% block submit_label %}{% translate "Delete shipping method" context "manage" %}{% endblock %}
    {% block question %}{% translate "Are you sure you want to delete this shipping method?" context "manage" %}{% endblock %}
    {% block details %}
        <dt class="col-sm-4">{% translate "Name" context "manage" %}:</dt>
        <dd class="col-sm-8">{{ shipping_method.name }}</dd>
    {% endblock %}
    {% block action %}{% url 'lfs_manage_delete_shipping_method' shipping_method.id %}{% endblock %}

The details show:

* dates with ``SHORT_DATETIME_FORMAT``,
* money with the ``currency`` filter,
* percentages as ``19 %``,
* an empty value as ``–``,
* the active state as a badge "Active" or "Inactive".

To show something else instead, override the block ``dialog``, e.g. with a note when nothing is selected.
``{{ block.super }}`` renders the dialog.
