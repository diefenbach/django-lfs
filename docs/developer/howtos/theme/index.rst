=====================
How to create a theme
=====================

A theme changes the look of a shop: its templates and its CSS.

The storefront of LFS comes from its default theme, the app ``lfs.theme``. It is part of ``LFS_APPS``. Its templates
are under ``templates/lfs/``, its static files under ``static/lfs_theme/``.

Django uses the first template it finds with a given path. So a template with the same path in the project or in an
own theme replaces the one in the default theme. Everything not replaced stays as it is.

Find the templates
==================

Look up where the default theme is installed::

    $ python -c "import lfs.theme, os; print(os.path.dirname(lfs.theme.__file__))"

Its ``templates/lfs/`` folder holds all storefront templates. Examples are ``base.html`` (the frame of every page) and
``portlets/cart.html`` (the cart portlet).

The top seller page
===================

The page with the top sellers has the URL ``/topseller/`` and the URL name ``lfs_topseller``, so a template links to
it with ``{% url 'lfs_topseller' %}``. It is rendered with ``lfs/marketing/topseller.html``.

* It lists the top sellers chosen in the management, in their order, at most 24. It gets them through
  ``lfs.marketing.utils.get_topseller``.
* Its context variable ``products`` holds one row of product cards in the form of the product grid of a category.
  The template includes this grid (``lfs/catalog/categories/product/default.html``).
* Each card has the product (``obj``), ``slug``, ``name``, ``image`` and ``price_includes_tax``. For a product with
  variants, ``obj`` is the default variant.
* Without top sellers, ``products`` is empty. The template then shows a hint instead of the grid.

The top seller portlet (``lfs/portlets/topseller.html``) links to the page.

Category tiles
==============

``{% top_categories as categories %}`` (from ``lfs_tags``) gives a template the top-level categories of the shop's
menu, in their order. Use it for instance to show category tiles on a page that has nothing else to show: a search
without hits, an empty cart, the 404 page.

* It leaves out what the menu leaves out: categories excluded from the navigation.
* It takes the categories from the cached category tree of the navigation. So it adds no queries.
* Each entry has ``id``, ``name``, ``url``, ``image`` and ``children``. ``image`` is the URL of the 60x60 thumbnail
  of the category's image, or ``None``.

The template renders the tiles itself::

    {% load lfs_tags %}
    {% top_categories as categories %}
    {% for category in categories %}
        <a href="{{ category.url }}">{% if category.image %}<img src="{{ category.image }}" alt="">{% endif %}
            {{ category.name }}</a>
    {% endfor %}

Start page
==========

``lfs/shop/shop.html`` shows up to four product cards under a heading. They stand below the carousel (if
``lfs_carousel`` is installed) and above the sale band and the shop's static block and description.

``{% sale_products 3 as sale %}`` (from ``lfs_theme_tags``) gives the sale band. ``sale.products`` holds the active
products with the highest discounts, ``sale.discount`` the highest discount in percent. Without sale products, the band
is left out. All cards of the page come from ``lfs_theme/product_card.html``.

``{% home_products 4 as home %}`` gives the product cards:

* ``home.products`` holds the active featured products in their order, at most the number given. ``home.title`` is
  "Featured products".
* Without active featured products, it holds the top sellers (``lfs.marketing.utils.get_topseller``) and the title
  "Top sellers".
* Without either, the page shows no heading.

Product cards and the product grid
==================================

The cards of categories, manufacturers, the search and the start page share their markup:

* the image,
* the name, an ``h3`` below the list's ``h1``,
* the rating stars of the product, with ``lfs.reviews`` installed: ``{% card_ratings as ratings %}`` once per list,
  then ``{% card_rating product ratings %}`` per card,
* the short description, only when it says more than the name (``description|differs_from:name``),
* the prices,
* flags for "Not deliverable" (``{% shown_not_deliverable product %}``) and for a sale with its discount in percent
  (``{% sale_discount product %}``).

For a product with variants, these take the default variant, as the card and the product page show it.

``{% product_grid_class as grid_class %}`` gives the Bootstrap column classes of a card. They decide how many cards
stand in a row:

* Two cards stand in a row on phones.
* With no portlet column beside the list, there are up to three from ``lg`` and four from ``xl``.
* Beside one portlet column (``SlotLeft`` or ``SlotRight``), there are up to three from ``xl``.
* Between both portlet columns, there are two.

The format of the category, manufacturer or shop ("Product cols") does not change it. The search shows no portlet
columns and passes ``beside_portlets=False``. The start page passes its number of cards
(``count=home.products|length``). A row gets no more columns than there are cards, but always two. So three featured
products fill a row of three instead of leaving a quarter of it empty.

The heading of a list (``.list-heading``) shows the number of products as a pill beside the ``h1``
(``.lfs-list-total``, from ``pagination.total_text``). ``lfs_theme/js/portlets.js`` updates it when a filter changes
the list.

Optional add-ons
================

Some parts of the default theme need an add-on, such as bulk prices, samples, the carousel, cookie consent, the
support chat or Google Tag Manager. They live in templates of their own under ``lfs_theme/addons/``.

``{% addon_include "lfs_bulk_prices" "lfs_theme/addons/bulk_prices.html" %}`` renders such a template with the current
context, only when the add-on's app is installed. So the theme works without the add-on. It loads the add-on's
template tags only where they exist.

``{% addon_installed "lfs_bulk_prices" as has_bulk_prices %}`` tells a template whether an app is installed.

Footer
======

The footer of ``lfs/base.html`` shows:

* the first three static blocks in columns (``{% footer %}``),
* the links of the action group ``Footer``,
* "Powered by LFS".

The settings :ref:`LFS_SHOW_GITHUB_STAR and LFS_SHOW_BUG_REPORT_LINK <settings_miscellaneous>` add links to the
repository and the issues of django-lfs, for a demo shop. Both are off by default. The footer lists no categories. The
menu in the header has them.

Product lists that load page by page
====================================

The product lists of categories, manufacturers and the search load their pages one after another. They show no page
numbers. Three parts work together.

``lfs/catalog/categories/product/load_more.html``
    It ends a list while there is a next page. It shows the text "You have seen X of Y products", a bar, and the link
    "Load more products" to the next page's address (``rel="next"``). It is a real link, so crawlers and visitors
    without JavaScript page through it. Its context is ``pagination`` (``lfs.core.utils.lfs_pagination``, typed as
    ``lfs.core.utils.Pagination``). On the last page it renders nothing.

``lfs_theme/js/product_list.js``
    ``lfs/base.html`` loads it. It works on the element marked ``data-product-list``. Each product in it carries
    ``data-list-page`` (the number of its page) and ``data-product-id``.

    It loads the next page on a click on the link, or when the end of the list comes near. The second way works
    twice by itself, then only on a click. It fetches the link's address with the request header
    ``X-LFS-Product-List: 1``. It appends the ``[data-list-page]`` elements of the answer. Then it replaces the
    ``[data-load-more]`` block with the answer's one.

    With ``data-follow-address`` (categories and manufacturers), it does more:

    * It keeps the address at the page in view (``history.replaceState``).
    * When the list is opened at a later page, it scrolls to the page in ``data-scroll-to-page``.
    * It scrolls back to the product the visitor comes back from.

    The search has no ``data-follow-address``. Its address stays the search.

The views
    They read the page from the parameter ``start`` (GET or POST).

    * A category or manufacturer page opened by its address with ``?start=N`` also shows the products of the pages
      before N, at most ``lfs.core.utils.MAX_LIST_PAGES`` (5) pages. ``pagination.range_start`` is the first of
      them. Above 1, the list shows a link "To the start of the list".
    * A request with the header ``X-LFS-Product-List`` gets the products of page N only. The category view then
      answers with the product list alone, without the rest of the page.
    * Both answers send ``Vary: X-LFS-Product-List``.
    * A ``start`` that is no number shows the first page. Any other page that does not exist shows the last.
    * Changing the sorting (``lfs_catalog_set_sorting``) goes back to the referring address without ``start``.

The search shows as many products on a page as the shop's format sets for categories (``Shop.product_rows`` ×
``Shop.product_cols``). It shows only the products of page ``start``. Until the customer chooses a sorting, it orders
them by relevance (``lfs.search.views.order_by_relevance``). ``{% sorting relevance=True %}`` offers "Relevance" in
the sorting select. Choosing it removes the customer's sorting again.

A theme may override ``lfs/catalog/categories/product/default.html`` or ``lfs/search/search_results.html``. It keeps
loading page by page under these conditions:

* its list has ``data-product-list``,
* its products have ``data-list-page`` and ``data-product-id``,
* it includes ``load_more.html`` at the end of the list.

The number of products shows as a pill (``.lfs-list-total``):

* On a category, it comes from ``lfs_theme/list_total.html`` (context ``pagination_data``). It stands in the row
  ``.list-intro`` beside the description, level with its last line on the right. On phones, it stands below the text,
  on the left.
* A category without description (or with only empty markup) shows it beside the heading in ``.list-heading``. The
  search and the manufacturers do the same.
* When the filter changes the list, ``lfs_theme/js/portlets.js`` writes the new number into the first
  ``.lfs-list-total`` of the page. It hides the pill while the list is empty.

Both lists and the start page show the VAT note below each card's price with ``lfs/catalog/price_disclaimer.html``.
It expects the card's product as ``product``. It shows ``*inc. VAT`` or ``*exc. VAT`` by the product's
``price_includes_tax``. When the shop's ``shipping_costs_page`` is set (``SHOP`` in the context), the note links to
it. Otherwise it is plain text. The product page (``lfs/catalog/products/product_inline.html``) links its note below
the price the same way.

Downloads on the product page
=============================

The product page lists these downloads with the same row, ``lfs/catalog/products/_download_row.html``:

* the attachments of the product (tab "Attachments"),
* the files of its static block, below the block's HTML, if the block's ``display_files`` is on.

The row expects the attachment or file as ``download``, the address to link to as ``url``, and ``new_tab``.
Attachments link to their file and open in a new tab. Static block files link to ``lfs_file``, which sends them as a
download.

The row shows ``display_title`` (see below), never the file name. Below it, it shows the description, if there is
one, and the type and size of the file, for instance ``PDF · 1.2 MB``.

Both ``lfs.catalog.models.ProductAttachment`` and ``lfs.catalog.models.File`` have these properties. So a theme can
show them without Python of its own:

``display_title``
    The title made readable, without changing the stored title:

    * A trailing extension is removed when it is the extension of the stored file.
    * Underscores become spaces, and repeated spaces collapse.

    ``MW_Bauplan_2021.pdf`` gives ``MW Bauplan 2021``. If nothing is left, it is the file name made readable the same
    way. The rule is the function ``lfs.catalog.models.readable_file_title(name, extension=None)``. Without
    ``extension``, it removes the name's own extension.

``file_name``
    The name of the stored file without its folder, or ``""`` if there is no file.

``file_type``
    The upper-case extension of the file name without the dot (``"PDF"``, ``"JPG"``), or ``""`` if the name has
    none.

``file_size``
    The size of the file in bytes. It is ``None`` if there is no file or the storage cannot read it, for instance
    because the file is missing. A missing file is logged as a warning instead of raising, so the page still renders.
    Use it with ``filesizeformat``: ``{% if file.file_size is not None %}{{ file.file_size|filesizeformat
    }}{% endif %}``. ``file.file.size`` raises for a missing file and breaks the page.

Back-in-stock form
==================

A product that is not deliverable shows no cart button. There, ``lfs/catalog/products/product_inline.html`` includes
``lfs/catalog/back_in_stock/form.html``, if the shop's ``back_in_stock_notifications`` is on (``SHOP`` in the
context).

* The form has no ``<form>`` element of its own, as it sits inside the product form. Its fields are
  ``back_in_stock_product_id`` and ``back_in_stock_email``.
* Its button posts the product form to ``{% url 'lfs_back_in_stock_subscribe' %}``. The view answers with a redirect
  to the product and a message.
* With the header ``Accept: application/json``, the view answers ``{"ok": ..., "message": ...}`` instead. The status
  is 400 when ``ok`` is false. The default theme's ``product.js`` sends the form this way. It shows the message in the
  form's ``.back-in-stock-answer``, with a green check or a red exclamation mark.
* The form links to the shop's ``privacy_policy_url`` when it is set.

The links of the mails open ``lfs/catalog/back_in_stock/confirm.html`` and ``unsubscribe.html``. Each has a form whose
button posts to the same URL. Only that POST confirms or deletes the subscription. So a link checker that opens the
links changes nothing. The pages after the button are ``confirmed.html`` and ``unsubscribed.html``.

In the default theme, the confirm page confirms by itself:

* Its ``back_in_stock.js`` sends the POST with ``fetch`` when the page has loaded.
* Then it shows the texts of the page's ``data-done-heading`` and ``data-done-text`` attributes and the links below.
* On an error, it shows ``data-error-heading``, ``data-error-text`` and a button to try again.
* The page has the layout of the confirmed page from the start, so nothing moves.
* Without JavaScript, it shows the form with its button in a ``<noscript>`` instead.

``unsubscribe.html`` gets only the ``token``. It looks the same for an unknown token.

The mails all get ``product_name``, the product's name as the shop shows it (a variant with its properties):

* ``lfs/mail/back_in_stock_confirm_mail.html`` and ``.txt``, with ``confirm_url`` and ``unsubscribe_url``,
* ``lfs/mail/back_in_stock_already_subscribed_mail.html`` and ``.txt``, with ``unsubscribe_url``. This mail goes to
  a confirmed address that subscribes again.
* ``lfs/mail/back_in_stock_mail.html`` and ``.txt``, with ``product_url``.

Requests of the scripts
=======================

The default theme's scripts change parts of a page without loading it:

* the live search,
* the variants and the price of chosen options on the product page,
* the cart,
* shipping, payment and voucher in the checkout.

Only the answer to the visitor's last change is shown. A new request aborts the one before (``abortPrevious()`` in
``lfs_theme/js/main.js``, whose signal goes to ``fetch`` or ``postJson``).

A request may fail, with an error answer of the server or none at all. Then ``showRequestFailed()`` shows the text of
``data-request-error`` on ``<body>`` of ``lfs/base.html`` in the top right corner ("The request failed. Please try
again."). The page stays as it was. A variant field shows the variant on the page again. A theme that overrides
``lfs/base.html`` but uses these scripts adds the attribute to its ``<body>``. Without it, nothing is shown.

The cart's views answer with the whole ``lfs/cart/cart_inline.html``. ``cart.js`` puts the content of its
``#cart-inline`` into the page's ``#cart-inline``, or the whole answer if it has none.

Icons
=====

``{% icon "cart" %}`` (from ``lfs_theme_tags``) draws an icon of the default theme. A second argument adds CSS classes:
``{% icon "cart" "me-1" %}``.

* The icons are the symbols of ``static/lfs_theme/img/icons.svg``. The ``id`` of a symbol is the name of its icon.
* An icon is as large as the text around it. Its outline has the colour of the text, its filled part the colour
  ``$theme-accent``. The CSS variable ``--icon-accent`` changes the filled part, ``none`` leaves it out.
* Screen readers skip the icon. So a link or button without a text needs an ``aria-label``.
* In a script, ``createIcon('check')`` returns the same markup, and ``setIcon(icon, 'star')`` exchanges the symbol
  of an icon. Both are part of ``main.js``.

A theme with its own icons copies the file to ``static/lfs_theme/img/icons.svg`` in an app listed before
``LFS_APPS`` and changes the symbols there.

Page spacing and delivery time
==============================

In the default theme, every page starts its content at the same distance below the header. ``#content`` has a top
padding of 24 pixels. The breadcrumbs stand 10 pixels below the header. A template does not add a top margin of its
own to its first heading.

``lfs/shipping/shipping_tag.html`` shows the delivery time as a short text with an icon:

* green with a clock for a deliverable product (``.deliverable``),
* red with a cross for one that is not (``.not-deliverable``).

The colours are ``$theme-success`` and ``$theme-danger`` of ``_colors.scss``.

Small changes: templates in the project
=======================================

For a few changes, put the templates into the project's template folder, ``templates/`` next to ``manage.py``. The
settings of :doc:`/introduction/installation` list it in ``DIRS`` of ``TEMPLATES``. Copy the template to change
there, keep its path below ``templates/``, and adapt it::

    templates
        lfs
            portlets
                cart.html

Your own theme
==============

For a larger redesign, or to use the same design in several shops, create an own theme. It is a Django app with
templates and static files.

#. Create the app with this structure::

    mytheme
        __init__.py
        templates
            lfs
        static
            mytheme

#. Register it in ``INSTALLED_APPS`` **before** ``*LFS_APPS``, so its templates take precedence. The default theme in
   ``LFS_APPS`` provides every template the own theme does not replace::

    INSTALLED_APPS = [
        "mytheme",
        *LFS_APPS,
        ...
    ]

#. Copy the templates to change into ``mytheme/templates/lfs/``. Keep their paths, and adapt them::

    mytheme
        templates
            lfs
                base.html
                portlets
                    cart.html

Use your own CSS
================

#. Create a CSS file in the theme, e.g. ``mytheme/static/mytheme/mytheme.css``:

   .. code-block:: css

     .breadcrumb {
         color: red;
     }

#. Copy ``lfs/base.html`` into the theme, if not done already. Include the own CSS after the CSS of the default theme,
   so its rules take precedence:

   .. code-block:: html+django

     <link rel="stylesheet" href="{% static 'lfs_theme/css/lfs_theme.css' %}">
     <link rel="stylesheet" href="{% static 'mytheme/mytheme.css' %}">

   The default theme is built with `Bootstrap 5 <https://getbootstrap.com/>`_. So its classes and CSS variables are
   available in the theme's templates and CSS.

#. In production, run ``python manage.py collectstatic`` after every change to a static file.

Change the colours
==================

The colours of the default theme live in one file, ``src/lfs/theme/static/lfs_theme/scss/_colors.scss``. Two builds
read it:

* the shop's Bootstrap and theme CSS (``src/lfs/theme/static/lfs_theme/vendor/bootstrap/bootstrap.min.css`` and
  ``css/lfs_theme.css``),
* the colours of the HTML e-mails (``src/lfs/theme/templates/lfs/mail/mail_colors.css``).

After changing ``_colors.scss`` in a checkout of django-lfs, rebuild them. Node.js must be installed::

    $ cd src/lfs/theme && npm install && npm run build:css

Keep ``$theme-primary`` dark enough for white text. Bootstrap uses white text on a button only when the contrast is
at least 4.5:1. Otherwise it uses black text. ``$theme-accent`` carries dark text, so it has to be light. The button
into the cart, the icons and the active menu item use it.

The fonts are set in ``_fonts.scss`` in the same folder. Their files are in ``static/lfs_theme/vendor/fonts/``, so
the shop loads nothing from other servers.

.. note::

    The colours are applied when the CSS is built, not while the shop is running. They only change the shop. The
    management interface has its own colours (``src/lfs/manage/static/lfs/manage/scss/_palette.scss``), the same in
    every shop.

.. note::

    Copied templates do not get the improvements of later LFS releases. Copy only the templates that really change.
    Compare them with the new version of LFS when upgrading.
