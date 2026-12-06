.. index:: Dashboard

.. _dashboard_management:

=========
Dashboard
=========

The dashboard is the start page of the management interface (``/manage/``). It shows what you have to do and how
the shop is going. Days, months and years are those of the shop's time zone (``TIME_ZONE``).

The header
==========

The header at the top of every page of the management interface stays visible while a page scrolls.

Menus
    The areas of the management interface (``Shop``, ``Catalog``, ``Properties``, ...), the ``Dashboard`` and ``Go to
    shop``, which opens the shop in a new tab.

Quick links
    Links to ``Orders``, ``Products`` and ``Categories``. On a medium-wide window they show only their icons; the
    name appears when you point at an icon.

Help
    At the right edge: opens the page of this documentation that describes the current page, in a new tab. In a
    German management interface it opens the German documentation.

User menu
    At the right edge, with your user name: ``Logout`` logs you out and leads to the shop.

On a narrow window the header folds into a button that opens the menus and links.

Customizing the dashboard
=========================

Each user chooses which tiles they see and in which order; this changes only their own dashboard. Until a user
customizes it, the dashboard shows the tiles described below in this order, except ``New customers of the last 30
days``, which is off until you switch it on.

``Customize``
    At the top right of the dashboard: switches into the customize mode. A sidebar on the right lists every tile by
    section with a switch, and each tile on the dashboard gets a handle at the right of its header.

Switching tiles on and off
    In the sidebar. The dashboard changes at once; a tile you switch on is added at the end of its section, the
    others keep their place.

Sorting
    Drag a tile by its handle to another place within its section (``To do`` or ``How it is going``). The new order
    is saved at once.

``Reset``
    At the bottom of the sidebar: restores the default tiles in their default order.

``Done``
    Leaves the customize mode. Everything is saved already.

A tile with a condition, such as ``Out of stock``, stays hidden while its condition is not met, even when it is
switched on.

To do
=====

Open orders
    The number of orders in each state that still needs you: ``Submitted``, ``Paid``, ``Prepared``,
    ``Payment Failed`` and ``Payment Flagged``. Sent, closed and canceled orders are done and not counted, nor are
    custom order states. Click a state to see the order list filtered by that state (this replaces the filter you
    set there before).

Reviews to moderate
    The number of reviews that are not active yet. ``Show inactive reviews`` leads to the review list filtered by
    inactive reviews.

Out of stock
    The number of products that manage their stock amount (``Manage stock amount`` on the product's stock tab) and
    have a stock amount of zero or less. The tile is only shown when at least one product manages its stock.
    ``Show products`` leads to the product list, which has no filter for the stock.

Due rating mails
    The number of orders that would get a rating mail now: closed for at least 14 days and without a rating mail.
    ``Show rating mails`` leads to :ref:`Rating Mails <rating_mails_management>`.

How it is going
===============

Which orders count as revenue
    All orders except canceled ones and those whose payment failed or was flagged. Submitted orders count, as orders
    paid by prepayment or invoice stay submitted until the money arrives or the goods are sent. The revenue of an
    order is its total (gross, with shipping and payment costs). All figures below use this rule.

Revenue today, this month, this year
    The revenue so far, and below it the revenue of the same period of the previous year up to the same moment
    (``Previous year``): at 14:00 on 6 December the figure for today is compared with 6 December of the previous
    year until 14:00. The badge shows the difference in percent; it is missing when the previous year had no
    revenue in that period.

Average order value this year
    The revenue of this year divided by the number of orders that count as revenue, compared with the same period
    of the previous year like the revenue. ``–`` without such orders.

Revenue per day of the last 30 days
    A column for each of the last 30 days, today on the right. The left axis shows the best day's revenue, half of it
    and zero; the bottom axis shows every fifth day counted back from today. Hover over a column to see its day and
    revenue, or open ``Show values`` for a table of all days.

Revenue per month against the previous year
    A pair of columns for each of the last 12 months including this one: the blue column is the month's revenue, the
    grey one next to it the same month a year earlier. This month runs up to now and is compared with the same month
    a year earlier up to the same moment. Hover over a month or open ``Show values`` for a table of all months.

Latest orders
    The 10 newest orders of any state with number, date, total and state. Click a number to open the order. The list
    shows no customer data.

Top products of the last 30 days
    The 5 products sold most often in the last 30 days, by quantity, among orders that count as revenue. Products
    with the same quantity are ordered by name. Click a product to open it.

New customers of the last 30 days
    The number of customers who registered in the shop in the last 30 days including today. Customers who order
    without an account are not counted. ``Show customers`` leads to :doc:`Customers <customer/customers>`. Off
    by default.
