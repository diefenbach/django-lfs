.. index:: Dashboard

.. _dashboard_management:

=========
Dashboard
=========

The dashboard is the start page of the management interface (``/manage/``). It shows what there is to do and how
the shop is going. Days, months and years are those of the shop's time zone (``TIME_ZONE``).

The header
==========

The header is at the top of every page of the management interface. It stays visible while a page scrolls.

Shop name
    At the left edge, followed by an arrow icon. It is the "Name" in the :ref:`shop preferences
    <preferences_shop>` and shows which shop is managed. Click it to open the shop in a new tab. A long name is
    cut; point at it to see it in full.

Menus
    The "Dashboard" and the areas of the management interface, always in this order:

    * "Catalog"
    * "Sales"
    * "Marketing"
    * "Content"
    * "Shop"
    * "System"

    Within an area, the items are sorted alphabetically in the language of the management interface. Each item has
    the same name as the first item of the heading of the page it opens.

Help
    A question mark at the right edge. It opens the page of this documentation that describes the current page,
    in a new tab. In a German management interface it opens the German documentation.

User menu
    A person icon at the right edge. "Light", "Dark" and "Auto" choose the colours of the management interface
    (see :ref:`dashboard_colour_mode`). "Logout" logs out and leads to the shop.

In a window from 1400 pixels wide, the icons of the help and the user menu show their names. In a narrower window
they show only their icons, so the header fits. Point at an icon to see its name. In a narrow window the header
folds into a button that opens the menus and links, with their names. The shop name stays beside it.

.. _dashboard_page_header:

The head of a page
==================

Every page of the management interface starts the same way:

Title
    The browser tab and the history name the object and the area of the page, for example "Imprint – Pages –
    LFS". A list or a page of its own is named after its area, for example "Orders – LFS".

Heading
    The path to the page, from its area to the object, for example "Pages / Imprint". The area has the same name as
    its menu item. On the page of an order, customer, cart or review, the area leads back to its list. A list
    shows the number of its entries beside the heading.

Actions
    The buttons of the page, always in this order:

    - add (e.g. "Add page"),
    - further actions,
    - delete (e.g. "Delete page"),
    - "View in shop", which opens the object in the shop in a new tab.

    In a narrow window, such as on a phone, they fold into one "Actions" button that opens them.

An area without objects says so, for example "No pages" in a shop without pages. It offers a button to add the
first one ("Add page"). Carts, customers and reviews come from the shop, so their areas offer no such button.

After saving, adding or deleting, a message appears at the top right below the header for two seconds. On a phone
the footer stands below the end of the page, so it covers no buttons.

.. _dashboard_request_failed:

When a request fails
====================

Many clicks in the management interface load or store something without loading the whole page. Examples are
opening a dialog, adding a criterion or dragging an action. Such a request can fail because of an error on the
server or a lost connection. Then the message "The request failed. Please try again." appears at the top right.
Nothing on the page changes. After dragging an action, the list shows the stored order again.

.. _dashboard_colour_mode:

Light and dark mode
===================

The management interface follows the light or dark mode of the system. With a dark system it shows light text on a
dark background. To choose a mode, open the user menu at the right edge of the header and click one of these:

"Light"
    Always light.

"Dark"
    Always dark.

"Auto"
    Follows the system again, also when the system changes its mode while a page is open. This is the default.

The menu marks the chosen mode with a check. The choice applies at once. It is kept in this browser, for every page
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

Each user lays out their own dashboard: which tiles they see, where, how wide and how high. This changes only their
own dashboard.

On a wide screen (from 992 pixels, as on a laptop) the dashboard is a grid of four columns. All rows have the same
height. Every tile has its place and takes one to four columns and one to three rows. Cells may stay free, and the
tiles do not move up into them.

A chart fills the height of its tile. A list shows as many of its entries as fit into the tile. A long name is cut
to one line; point at it to see it in full. Other content that does not fit can be scrolled inside the tile.

On narrower screens the tiles follow each other in the order of the grid, row by row. Each tile is as high as its
content. On a medium screen a tile of one column takes half the width, a wider tile the whole width. On a small
screen every tile takes the whole width.

Until a user customizes it, the dashboard shows the tiles described below. Tiles marked "Off by default" stay off
until they are switched on. The daily work comes first, the revenue below it:

- Rows 1 and 2: the greeting, the latest orders (two columns wide) and the open orders.
- Rows 3 and 4: the reviews to moderate, the products out of stock (two columns wide), the due rating mails, the
  quick links and the revenue of today.
- Row 5: the revenue of this month and this year, and the average order value.
- Rows 6 and 7: the two charts side by side, each two columns wide.
- Row 8: the products customers wait for, over all four columns.

Tiles with a number take one row, the others two. No tile is stretched and no cell stays free.

"Customize"
    Switches into the customize mode. The button is at the top right of the dashboard and stays there while
    scrolling. A sidebar on the right lists every tile with a switch. In a low window the list scrolls on its own,
    so the sidebar stays in place. On a wide screen the free cells of the grid show as tinted, dashed boxes, and the
    edges of the tiles can be dragged.

Finding a tile
    Point at an entry in the sidebar, or move the keyboard focus to its switch. The entry gets a grey background.
    If the tile is switched on, a dashed frame marks it in the grid.

Switching tiles on and off
    In the sidebar. The dashboard changes at once. A tile that is switched on goes into the first free cells it fits
    into, row by row from the top left. If there are none, it goes into a new row at the bottom. The cells of a tile
    that is switched off stay free. The other tiles keep their place.

Moving
    Drag a tile by any place onto another tile or onto a free cell.

    - Dropped on another tile, the two tiles swap their places and their sizes. A large tile dropped on a small one
      becomes small, and the small one becomes large. Change the sizes afterwards if needed.
    - Dropped on a free cell, the tile keeps its size and stands there. Its old cells stay free. A tile dropped so
      far to the right that it would reach out of the grid moves to the left until it fits. A tile in its way moves
      into its old place if it fits there. Otherwise it moves to the next free cells behind its own place.

    Every change is saved at once.

Width
    Drag the right or left edge of a tile (on a wide screen). The pointer turns into a double arrow there. A tile one
    column wide at the left or right border of the grid has no edge to drag on that side, because it can neither grow
    nor shrink there.

    The dragged edge reaches the column the pointer is in, and the other edge stays where it is. A tile keeps at
    least one column. While dragging, a dashed frame shows the new width, and the tiles next to it show what happens
    to them:

    - A tile in the cells the dragged tile now takes gets narrower by the cells it loses.
    - A tile that loses all its cells moves on to the next free cells behind its place. If there are none, it moves
      into a new row at the bottom.
    - The cells a tile no longer takes stay free.

Height
    Drag the bottom or top edge of a tile (on a wide screen). The pointer turns into a vertical double arrow there. A
    tile one row high in the first row of the grid has no top edge, because it can neither grow nor shrink there.

    The dragged edge reaches the row the pointer is in, and the other edge stays where it is. Dragged up, the top
    edge makes the tile grow into the rows above. Dragged down, it makes the tile shorter from the top. A tile takes
    one to three rows. While dragging, a dashed frame shows the new height. The tiles above or below show what
    happens to them, as for the width:

    - A tile in the cells the dragged tile now takes gets lower by the rows it loses. If only some of its columns
      are covered, it gets narrower instead.
    - A tile that loses all its cells, or would fall apart, moves on to the next free cells behind its place.

"Default"
    At the bottom of the sidebar. Restores the default tiles in their default places and sizes, and the threshold
    of "Low stock". It asks first; confirm with "Restore default".

"Done"
    Leaves the customize mode, as does the Escape key. Everything is saved already.

The tiles
=========

.. image:: /images/manage_dashboard.png
   :alt: The dashboard with its default tiles

A tile whose figures come from a list of the management interface has a button at its bottom. It leads to that
list.

Greeting
    Greets the user by the time of day: good morning from 5:00, good afternoon from 11:00, good evening from 18:00.
    It uses the user's first name, or the user name when the first name is empty.

    Below it is the weather at the shop's "City" (see :ref:`Shop settings <preferences>`): the temperature and the
    sky. The weather comes from the free service `Open-Meteo <https://open-meteo.com>`_, which gets the name of the
    city. It is fetched at most every half hour. Without a city, or when the service does not answer, the tile shows
    no weather.

    Under "To check today" there is one line for each kind of task. Click a line to see what it counts:

    - orders to process: the order list filtered by "Open orders",
    - reviews to moderate: the inactive reviews,
    - rating mails due: the rating mails,
    - products out of stock: the product list filtered by "Out of stock".

    These are the same figures as in the tiles below.

    This replaces the filter set there before.

Open orders
    The number of orders in each state that still needs work:

    * "Submitted"
    * "Paid"
    * "Prepared"
    * "Payment failed"
    * "Payment flagged"

    Sent, closed and canceled orders are done and not counted. Custom order states are not
    counted either. Click a state to see the order list filtered by that state, or "Show open orders" for all of
    them. This replaces the filter set there before.

Reviews to moderate
    The number of reviews that are not active yet. "Show inactive reviews" leads to the review list filtered by
    inactive reviews.

Out of stock
    The active products and variants that manage their stock amount and have a stock amount of zero or less. A
    product manages its stock amount with "Manage stock amount" on its stock tab. The tile lists them least stock
    first, up to 8 rows. Each variant has its own row with its options (``Shirt – Size M``). The header shows the
    number of all of them. Click a row to open the product or variant.

    When there are more than 8, the footer says how many are shown (``8 of 33``). "Show all" leads to the product
    list filtered by "Out of stock", which shows the variants under their products. This replaces the filter set
    there before. When no product manages its stock, the tile says so instead.

Due rating mails
    The number of orders that would get a rating mail now (see :ref:`Rating Mails <rating_mails_management>`). Once
    a rating mail was sent, it also shows how many went out today and when the last one went out. Click the number
    of today for the sent mails. "Show rating mails" leads to :ref:`Rating Mails <rating_mails_management>`.

Which orders count as revenue
    All orders except these:

    * canceled orders
    * orders whose payment failed
    * orders whose payment was flagged

    Submitted orders count, because orders paid by prepayment or invoice stay submitted until the money arrives or
    the goods are sent. The revenue of an order is its total: gross, with shipping and payment costs. All figures
    below use this rule.

Revenue today, this month, this year
    The revenue so far. Below it is the revenue of the same period of the previous year, up to the same moment
    ("Previous year"). At 14:00 on 6 December, for example, the figure for today is compared with 6 December of the
    previous year until 14:00. The badge shows the difference in percent. It is missing when the previous year had
    no revenue in that period. "Show orders" leads to the order list, as on every tile of revenue and orders.

Average order value this year
    The revenue of this year divided by the number of orders that count as revenue. It is compared with the same
    period of the previous year, like the revenue. Without such orders it shows ``–``.

Revenue per day against the previous year
    Two columns for each of the last 30 days, today on the right. The coloured column is the day's revenue, the grey
    one next to it the same date a year earlier. Today is compared with the same date a year earlier up to the same
    moment. The left axis shows the best day of both years, half of it and zero. The bottom axis shows every fifth
    day, counted back from today.

    Hover over a day to see its date, its revenue and the previous year's. "Show values" opens a table of all days
    with the difference to the previous year in percent. The table shows ``–`` when the previous year had no
    revenue that day.

Revenue per month against the previous year
    A pair of columns for each of the last 12 months, including this one. The coloured column is the month's
    revenue, the grey one next to it the same month a year earlier. This month runs up to now. It is compared with
    the same month a year earlier up to the same moment.

    Hover over a month, or open "Show values" for a table of all months with the difference to the previous year in
    percent. The table shows ``–`` when the previous year had no revenue in that month.

Low stock
    The 8 products and variants with the least stock among those with a stock amount from 1 up to the threshold,
    least first. Each variant has its own row with its options. The header shows the number of all of them.

    Set the threshold below the list ("Stock amount up to"). It is 5 until changed and belongs to the user's
    dashboard. Only active products and variants that manage their stock amount count. Products out of stock are in
    "Out of stock". A product with variants counts through its variants.

    Click a row to open the product or variant. "Show all" leads to the product list filtered by "Low stock" with
    the user's threshold. Off by default.

Waiting for products
    One row over the whole width. On the left is the number of confirmed :doc:`back-in-stock notifications
    <marketing/back_in_stock>` that wait for their mail. On the right are the 5 products the most customers wait
    for, one line each with its number, as many as fit. Products with the same number are ordered by name. Click a
    product to open it, or "Show notifications" for the list of all notifications.

Orders per day against the previous year
    Two columns for each of the last 30 days, today on the right. The coloured column is the number of orders of the
    day that count as revenue. The grey one next to it is the same date a year earlier. Today is compared with the
    same date a year earlier up to the same moment. The left axis shows the best day of both years, half of it and
    zero.

    Hover over a day, or open "Show values" for a table of all days with the difference to the previous year in
    percent. The table shows ``–`` when the previous year had no orders that day. Off by default.

Latest orders
    The 10 newest orders of any state, with number, date, total and state. Click a row to open the order, or "Show
    orders" for the order list. The list shows no customer data.

Quick links
    Links to :doc:`Orders <customer/orders>`, :doc:`Products <catalog/products>` and :doc:`Categories
    <catalog/categories>`, the most used areas of the management interface.

Top products of the last 30 days
    The 5 products sold most often in the last 30 days, by quantity. Only orders that count as revenue are used.
    Products with the same quantity are ordered by name. Click a row to open the product. Off by default.

Latest reviews
    The 5 newest reviews, active or not, with date, product, score (as stars) and state. The state is "Active" or
    "To moderate". Click a row to open the review, or "Show reviews" for the review list. The list shows no customer
    data: neither the reviewer's name nor the comment. Off by default.

Shelf warmers: not sold for 90 days
    The 5 products with the most stock that no order of the last 90 days contains, among orders that count as
    revenue. They are listed most stock first, with their stock amount and when they sold last ("Never" when they
    never sold). Only active products and variants count that manage their stock amount, have some stock, and
    exist for at least 90 days. A product with variants counts through its variants. Click a row to open the
    product. Off by default.

New customers of the last 30 days
    The number of customers who registered in the shop in the last 30 days, including today. Customers who order
    without an account are not counted. "Show customers" leads to :doc:`Customers <customer/customers>`. Off by
    default.
