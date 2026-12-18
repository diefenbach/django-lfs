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

Shop name
    At the left edge: the name of the shop (``Name`` in the :ref:`shop preferences <preferences_shop>`), so you see
    which shop you manage, with an arrow icon after it. Click it to open the shop in a new tab. A long name is cut;
    point at it to see it in full.

Menus
    The ``Dashboard`` and the areas of the management interface, always in this order: ``Catalog``, ``Sales``,
    ``Marketing``, ``Content``, ``Shop`` and ``System``. Within an area the items are sorted alphabetically in the
    language of the management interface. Each item is named like the first item of the heading of the page it opens.

Help
    At the right edge, a question mark: opens the page of this documentation that describes the current page, in a
    new tab. In a German management interface it opens the German documentation.

User menu
    At the right edge, a person icon: ``Light``, ``Dark`` and ``System`` choose the colours of the management
    interface (see :ref:`dashboard_colour_mode`); ``Logout`` logs you out and leads to the shop.

On a window from 1400 pixels wide the icons of the help and the user menu show their names. On a narrower one they
show only their icons, so the header fits; point at an icon to see its name. On a narrow window the header folds
into a button that opens the menus and links, with their names; the shop name stays beside it.

.. _dashboard_page_header:

The head of a page
==================

Every page of the management interface starts the same way:

Title
    The browser tab and the history name the object and the area of the page, for example "Imprint – Pages – LFS";
    a list or a page of its own is called after its area, for example "Orders – LFS".

Heading
    The path to the page, from its area (named like its menu item) to the object, for example "Pages / Imprint". On
    the page of an order, customer, cart or review, the area leads back to its list. A list shows the number of its
    entries beside it.

Actions
    The buttons of the page, always in this order: add (``Add page``), further actions, delete (``Delete page``),
    and ``View in shop``, which opens the object in the shop in a new tab. On a narrow window, such as a phone, they
    fold into one ``Actions`` button that opens them.

An area without objects, for example a shop without pages, says so ("No pages") and offers a button to add the
first one (``Add page``). Carts, customers and reviews come from the shop, so their areas offer no button.

A message after saving, adding or deleting appears at the top right below the header for two seconds. On a phone
the footer stands below the end of the page, so it covers no buttons.

.. _dashboard_request_failed:

When a request fails
====================

Many clicks in the management interface load or store something without loading the whole page: opening a dialog,
adding a criterion, dragging an action. When such a request fails, because of an error on the server or a lost
connection, the message "The request failed. Please try again." appears at the top right. Nothing on the page
changes; after dragging an action, the list shows the stored order again.

.. _dashboard_colour_mode:

Light and dark mode
===================

The management interface follows the light or dark mode of your system: with a dark system it shows light text on
a dark background. To choose a mode yourself, open the user menu at the right edge of the header and click

``Light``
    Always light.

``Dark``
    Always dark.

``Auto``
    Follows the system again, also when the system changes its mode while a page is open. This is the default.

The menu marks the chosen mode with a check. The choice applies at once and is kept in this browser, for every page
and the next visits; another browser or computer has its own. The text editors change their colours on the next
page.

.. image:: /images/manage_dashboard_dark.png
   :alt: The dashboard in dark mode

Customizing the dashboard
=========================

.. The video of customizing the dashboard, in the language of the build (see setup() in docs/conf.py); it is
   recorded by bin/screenshots dashboard_video.

.. only:: not language_de

   .. raw:: html

      <video autoplay muted loop playsinline controls width="100%"
             poster="../../_static/videos/dashboard_customize.png">
        <source src="../../_static/videos/dashboard_customize.webm" type="video/webm">
      </video>

.. only:: language_de

   .. raw:: html

      <video autoplay muted loop playsinline controls width="100%"
             poster="../../_static/videos/dashboard_customize.de.png">
        <source src="../../_static/videos/dashboard_customize.de.webm" type="video/webm">
      </video>

Each user lays out their own dashboard: which tiles they see, where, how wide and how high; this changes only their
own dashboard. On a wide screen (from 992 pixels, as on a laptop) the dashboard is a grid of four columns and rows of
the same height, in which every tile has its place and takes one to four columns and one to three rows. Cells may
stay free, and the tiles do not move up into them. A chart fills the height of its tile, and a list shows as many of
its entries as fit into it, a long name cut to one line (point at it to see it in full); other content that does not
fit can be scrolled inside the tile. On narrower screens the
tiles follow each other in the order of the grid, row by row, each as high as its content: on a medium screen a tile
of one column takes half the width and a wider one the whole width; on a small screen every tile takes the whole
width.

Until a user customizes it, the dashboard shows the tiles described below, except those marked "Off by default",
which are off until you switch them on. The daily work comes first, the revenue below it. In the first two rows the
greeting, the latest orders (two columns wide) and the open orders; in the third and fourth row the reviews to
moderate, the products out of stock (two columns wide), the due rating mails, the quick links and the revenue of
today; in the fifth row the revenue of this month and this year and the average order value; in the sixth and
seventh row the two charts side by side, each two columns wide; in the eighth row the products customers wait for,
over all four columns. Tiles with a number take one row, the others two. No tile is stretched and no cell stays
free.

``Customize``
    At the top right of the dashboard, where it stays while you scroll: switches into the customize mode. A sidebar on the right lists every tile
    with a switch; in a low window the list scrolls on its own, so the sidebar stays in place. On a wide screen the free cells of the grid are shown as tinted, dashed boxes, and the edges of
    the tiles can be dragged.

Finding a tile
    Point at an entry in the sidebar, or move the keyboard focus to its switch: the entry gets a grey background, and
    when the tile is switched on, a dashed frame marks it in the grid.

Switching tiles on and off
    In the sidebar. The dashboard changes at once: a tile you switch on goes into the first free cells it fits
    into, row by row from the top left (into a new row at the bottom when there are none); the cells of a tile you
    switch off stay free. The other tiles keep their place.

Moving
    Drag a tile by any place onto another tile or onto a free cell. Dropped on another tile, the two swap their
    places and their sizes: a large tile dropped on a small one becomes small, and the small one large. Change the
    sizes afterwards if you like. Dropped on a free cell, the tile keeps its size and stands there, and its old
    cells stay free; a tile dropped so far to the right that it would reach out of the grid moves to the left until
    it fits. A tile in its way moves into its old place if it fits there, or else to the next free cells behind its
    own place. Every change is saved at once.

Width
    Drag the right or left edge of a tile (on a wide screen); the pointer turns into a double arrow there. A tile
    one column wide at the left or right border of the grid has no edge to drag on that side, as it can neither
    grow nor shrink there. The dragged edge reaches the column the pointer is in, and the other edge stays where it is;
    a tile keeps at least one column. While you drag, a dashed frame shows the new width, and the tiles next to it
    show what happens to them. A tile standing in the cells the dragged tile now takes gets narrower by the cells
    it loses, and one that loses all its cells moves on to the next free cells behind its place, into a new row at
    the bottom when there are none. The cells a tile no longer takes stay free.

Height
    Drag the bottom or top edge of a tile (on a wide screen); the pointer turns into a vertical double arrow there. A
    tile one row high in the first row of the grid has no top edge, as it can neither grow nor shrink there. The
    dragged edge reaches the row the pointer is in, and the other edge stays where it is: dragged up, the top edge
    makes the tile grow into the rows above, dragged down it makes the tile shorter from the top. A tile takes one to
    three rows. While you drag, a dashed frame shows the new height, and the tiles above or below it show what happens
    to them, as for the width: a tile standing in the cells the dragged tile now takes gets lower by the rows it loses
    (or narrower, when only some of its columns are covered), and one that loses all its cells, or would fall apart,
    moves on to the next free cells behind its place.

``Default``
    At the bottom of the sidebar: restores the default tiles in their default places and sizes, and the threshold
    of ``Low stock``, after you confirm it with ``Restore default``.

``Done``
    Leaves the customize mode, as does the Escape key. Everything is saved already.

The tiles
=========

.. image:: /images/manage_dashboard.png
   :alt: The dashboard with its default tiles

A tile whose figures come from a list of the management interface has a button at its bottom that leads to that
list.

Greeting
    Greets you by the time of day (good morning from 5:00, good afternoon from 11:00, good evening from 18:00) and
    by your first name, or your user name when it is empty. Below it the weather at the shop's ``City`` (see
    :ref:`Shop settings <preferences>`): the temperature and the sky, from the free service
    `Open-Meteo <https://open-meteo.com>`_, which gets the name of the city. The weather is fetched at most every
    half hour; without a city, or when the service does not answer, the tile shows no weather. Under
    ``To check today`` one line for each kind of task there is: orders to process, reviews to moderate, rating mails
    due and products out of stock (the same figures as the tiles below). Click a line to see what it counts: the order list filtered by
    ``Open orders``, the inactive reviews, the rating mails or the product list filtered by ``Out of stock`` (this
    replaces the filter you set there before).

Open orders
    The number of orders in each state that still needs you: ``Submitted``, ``Paid``, ``Prepared``,
    ``Payment failed`` and ``Payment flagged``. Sent, closed and canceled orders are done and not counted, nor are
    custom order states. Click a state to see the order list filtered by that state, or ``Show open orders`` for all
    of them (this replaces the filter you set there before).

Reviews to moderate
    The number of reviews that are not active yet. ``Show inactive reviews`` leads to the review list filtered by
    inactive reviews.

Out of stock
    The active products and variants that manage their stock amount (``Manage stock amount`` on the product's stock
    tab) and have a stock amount of zero or less, least stock first: up to 8 rows, each variant on its own with its
    options (``Shirt – Size M``), and in the header the number of all of them. Click a row to open the product or
    variant. When there are more than 8, the footer says how many are shown (``8 of 33``). ``Show all`` leads to the
    product list filtered by ``Out of stock``, which shows the variants under their products (this replaces the
    filter you set there before). When no product manages its stock, the tile says so instead.

Due rating mails
    The number of orders that would get a rating mail now (see :ref:`Rating Mails <rating_mails_management>`).
    Below it, once a rating mail was sent, how many went out today (click it for the sent mails) and when the last
    one went out. ``Show rating mails`` leads to :ref:`Rating Mails <rating_mails_management>`.

Which orders count as revenue
    All orders except canceled ones and those whose payment failed or was flagged. Submitted orders count, as orders
    paid by prepayment or invoice stay submitted until the money arrives or the goods are sent. The revenue of an
    order is its total (gross, with shipping and payment costs). All figures below use this rule.

Revenue today, this month, this year
    The revenue so far, and below it the revenue of the same period of the previous year up to the same moment
    (``Previous year``): at 14:00 on 6 December the figure for today is compared with 6 December of the previous
    year until 14:00. The badge shows the difference in percent; it is missing when the previous year had no
    revenue in that period. ``Show orders`` leads to the order list, as on every tile of revenue and orders.

Average order value this year
    The revenue of this year divided by the number of orders that count as revenue, compared with the same period
    of the previous year like the revenue. ``–`` without such orders.

Revenue per day against the previous year
    Two columns for each of the last 30 days, today on the right: the colored one is the day's revenue, the grey one
    next to it the same date a year earlier. Today is compared with the same date a year earlier up to the same moment. The left axis shows
    the best day of both years, half of it and zero; the bottom axis shows every fifth day counted back from today.
    Hover over a day to see its date, its revenue and the previous year's, or open ``Show values`` for a table of
    all days with the difference to the previous year in percent (``–`` when the previous year had no revenue that
    day).

Revenue per month against the previous year
    A pair of columns for each of the last 12 months including this one: the colored column is the month's revenue,
    the grey one next to it the same month a year earlier. This month runs up to now and is compared with the same
    month a year earlier up to the same moment. Hover over a month or open ``Show values`` for a table of all
    months with the difference to the previous year in percent (``–`` when the previous year had no revenue in that
    month).

Low stock
    The 8 products and variants with the least stock among those with a stock amount from 1 up to the threshold,
    least first, each variant on its own with its options, and in the header the number of all of them. Set the
    threshold below the list (``Stock amount up to``, 5 until you change it); it belongs to your dashboard. Only
    active products and variants that manage their stock amount; products out of stock are in ``Out of stock``, and
    a product with variants counts through its variants. Click a row to open the product or variant. ``Show all``
    leads to the product list filtered by ``Low stock`` with your threshold. Off by default.

Waiting for products
    In one row over the whole width: on the left the number of confirmed :doc:`back-in-stock notifications
    <marketing/back_in_stock>` that wait for their mail, on the right the 5 products the most customers wait for,
    one line each with its number, as many as fit; products with the same number are ordered by name. Click a
    product to open it, ``Show notifications`` for the list of all notifications.

Orders per day against the previous year
    Two columns for each of the last 30 days, today on the right: the colored one is the number of orders of the
    day that count as revenue, the grey one next to it the same date a year earlier. Today is compared with the same
    date a year earlier up to the same moment. The left axis shows the best day of both years, half of it and zero.
    Hover over a day or open ``Show values`` for a table of all days with the difference to the previous year in
    percent (``–`` when the previous year had no orders that day). Off by default.

Latest orders
    The 10 newest orders of any state with number, date, total and state. Click a row to open the order, ``Show
    orders`` for the order list. The list shows no customer data.

Quick links
    Links to :doc:`Orders <customer/orders>`, :doc:`Products <catalog/products>` and :doc:`Categories
    <catalog/categories>`, the most used areas of the management interface.

Top products of the last 30 days
    The 5 products sold most often in the last 30 days, by quantity, among orders that count as revenue. Products
    with the same quantity are ordered by name. Click a row to open the product. Off by default.

Latest reviews
    The 5 newest reviews, active or not, with date, product, score (as stars) and state: ``Active`` or ``To
    moderate``. Click a row to open the review, ``Show reviews`` for the review list. The list shows no customer data:
    neither the reviewer's name nor the comment. Off by default.

Shelf warmers: not sold for 90 days
    The 5 products with the most stock that no order of the last 90 days contains (among orders that count as
    revenue), most stock first, with their stock amount and when they sold last (``Never`` when they never sold).
    Only active products and variants that manage their stock amount, have some, and exist for 90 days at least;
    a product with variants counts through its variants. Click a row to open the product. Off by default.

New customers of the last 30 days
    The number of customers who registered in the shop in the last 30 days including today. Customers who order
    without an account are not counted. ``Show customers`` leads to :doc:`Customers <customer/customers>`. Off by default.
