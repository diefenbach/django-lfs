.. index:: Upgrade notes

=============
Upgrade notes
=============

When upgrading LFS to a newer version, note the following. Each version first lists what changes for shop owners and
shop managers. A paragraph **For themes and add-ons** follows for templates, code,
settings and tests. The full list of changes is in the :doc:`release_notes`.

Upgrading from 2.0 to the next version
======================================

#. The default theme has new colours, fonts and icons. A shop with its own ``_colors.scss`` has to adapt it, see below.
#. The header shows a logo instead of the shop's name. Upload it under "Shop / Shop settings", field "Image". Without
   an image, the header shows the LFS logo.
#. Product cards no longer show the short description. They show the manufacturer.
#. The display type "Select" of a product with variants shows buttons instead of select boxes.
#. Bootstrap Icons are no longer part of the shop. Icons in texts of the shop, such as ``<i class="bi bi-truck"></i>``
   in a static block, stay empty. Remove them, or load Bootstrap Icons in an own ``lfs/base.html``.

**For themes and add-ons:**

* **Icons:** templates use ``{% icon "cart" %}`` from ``lfs_theme_tags`` instead of ``<i class="bi bi-cart"></i>``.
  Scripts use ``createIcon`` and ``setIcon`` of ``main.js``. Style an icon with ``.icon`` or ``.icon-<name>`` instead
  of ``.bi``. Copied templates that still use Bootstrap Icons need the new tag or their own copy of the icon font.
* **Copied** ``lfs/base.html``: remove the links to ``lfs_theme/vendor/bootstrap-icons/``, as these files are gone. Add
  ``data-icons="{% static 'lfs_theme/img/icons.svg' %}"`` to ``<body>``.
* **Colours:** in ``_colors.scss``, ``$theme-tint`` replaces ``$theme-sand``, ``$theme-sand-dark`` and
  ``$portlet-band``. ``$theme-surface`` replaces ``$theme-light``. ``$theme-primary`` replaces
  ``$theme-primary-on-sand``. ``$theme-accent`` and ``$theme-image`` are new. In mail templates, ``colors.tint``
  replaces ``colors.sand``.
* **Header:** ``.shop-logo`` replaces ``.shop-name``. A theme replaces the LFS logo with its own
  ``static/lfs_theme/img/logo.svg``. The class ``swinging-tag`` lets the LFS logo swing under the pointer. A theme with
  its own logo switches this off with ``.swinging-tag { animation: none !important; }``.
* **Start page:** the cards moved from ``lfs/shop/shop.html`` to ``lfs_theme/product_card.html``. The carousel moved
  from the block ``content`` to the block ``top_image``.
* **Product page:** in ``product_inline.html``, ``.for-sale-price-tag`` around ``.for-sale-price-value`` draws the price
  tag. The displayed properties moved from ``.product-properties`` above the price to ``.buy-properties`` below it.
* **Variants:** the options of a property are radio buttons, ``input.property`` in ``.property-options``. A copied
  ``product_inline.html`` with ``select.property`` keeps working.
* **Stars:** the context variable ``stars`` of ``lfs_theme/star_rating.html`` holds the icon names ``star-fill``,
  ``star-half`` and ``star`` instead of ``fill``, ``half`` and ``empty``.

Upgrading from 1.20 to 2.0
==========================

#. LFS rounds amounts to cents when it calculates them, not only when it shows them (see :doc:`/developer/money`).
   This applies to the unit price, each line, shipping, payment, each discount and the voucher, half up. Totals and
   the tax of an order are the sums of these rounded amounts. So amounts of new orders can differ by a cent from what
   1.20 calculated for the same cart. This happens for example with net prices, percentage vouchers and discounts,
   fractional quantities or packing units. Orders placed before the upgrade keep their stored amounts and are shown
   as before.
#. Prices, tax rates and quantities are stored as ``Decimal`` (``DecimalField``, see :doc:`/developer/money`).
   Amounts and tax rates have two decimal places, quantities six. ``python manage.py migrate`` converts them. Back up
   the database first, as before every upgrade.

   * **Orders** keep the cents they were shown and charged with. Every amount of an order and its items is converted
     from the stored float as the shop showed it: ``881.2849999999999`` was shown and paid as 881.28 and stays 881.28.
     Old orders are not calculated again.
   * **Products, shipping, payment, vouchers, discounts, price criteria and tax rates** are converted by the database.
     First the migration checks that every value fits its new field without rounding. If one does not, for example a
     price with three decimal places, it stops. It names the field and the IDs, such as ``catalog.Product.price: 1
     value has more decimal places than 2 ... (ids 7)``. Correct these values (with LFS 1.20 in the management
     interface, or in the database) and run ``migrate`` again. Until then nothing has been changed.
   * Base price amounts with more than six decimal places (``0.4681647`` packages per m²) are rounded to six. The
     base price changes by less than a millionth.
   * Cart items with a quantity no field can hold (more than 999,999,999, as left by bots) are deleted.

   The conversion takes seconds. On a copy of a shop with 20,289 orders, 59,747 order items, 179,327 cart items and
   6,899 products, these migrations took about 10 seconds on PostgreSQL 17, 6 of them for the orders.
#. The order items store the net price and the tax of one unit from the cart item (``CartItem.get_product_price_net``
   and ``get_product_tax``). They are rounded and include the prices of the chosen options of a configurable product.
   Before, they were the unrounded amounts of the product without its options.

**For themes and add-ons:**

* **Decimal amounts:** amounts are ``Decimal``, rounded to cents (see :doc:`/developer/money`). This applies to the
  prices of ``Product`` and of the price calculators, and to ``CartItem.get_price_gross``, ``get_price_net``,
  ``get_tax`` and ``get_product_price_gross``. It also applies to the totals of ``Cart`` and to
  ``Cart.get_order_data`` with its dictionaries of shipping and payment costs, voucher and discounts. The results of
  ``lfs.shipping.utils.get_shipping_costs`` and ``lfs.payment.utils.get_payment_costs`` are ``Decimal``, and so are
  the prices and taxes of ``Discount``, ``Voucher`` and ``ShippingMethod``. Tax rates (``Product.get_tax_rate``) are
  ``Decimal`` percentages. The net price of a line, shipping, payment, discount or voucher is always its gross price
  minus its tax.
* **Calculating with floats:** own code that adds or multiplies these amounts with floats fails with ``TypeError``. A
  comparison with a float such as ``price == 0.3`` is false. Calculate with ``Decimal``
  (``lfs.core.money.to_decimal``, ``round_money``). Tests that expect floats or unrounded amounts need the rounded
  ``Decimal`` ones.
* **Model fields:** code that assigns a float to one of the converted fields and calculates with the unsaved object
  fails with ``TypeError``. Assign ``Decimal`` amounts. Aggregates such as ``Sum("price")`` return ``Decimal``.
  Weight, height, length and width stay floats.
* **Price calculators:** price calculators and shipping price calculators return ``Decimal`` amounts rounded to
  cents. The base class ``lfs.plugins.PriceCalculator`` calculates the net, gross, sale and base prices from
  ``get_price`` by the rounding rule. So ``GrossPriceCalculator`` and ``NetPriceCalculator`` only say whether the
  price includes tax. Product pages and lists show the rounded prices, the same unit price as the cart. An own
  calculator that returns floats keeps working in 2.0. LFS converts the value where it calls the calculator and emits
  a ``DeprecationWarning`` that names it. Change it to return ``Decimal`` before 2.1, which will refuse floats. This
  concerns lfs-bulk-prices and shipping calculators written for a shop.
* **Cart item cache:** the amounts of a cart item are calculated once per request and stored state of the item (its
  amount and modification date). Code that changes a product's price or tax within a request and then asks the same
  cart item again gets the amounts calculated first (see :doc:`/developer/money`).
* **Quantities:** ``Product.get_clean_quantity_value`` returns a ``Decimal`` with six decimal places
  (``Decimal("2.000000")``), not a float or int. Code that formats it with ``%d`` or compares its text needs the
  filter ``quantity`` or ``int(...)``.
* **JSON-LD:** the JSON-LD offer of the product page shows the gross price, also for products whose prices are net. A
  theme that overrides ``lfs/catalog/products/product_inline.html`` may take the offer price from ``get_price`` or
  ``get_for_sale_price``. For these products it then shows the net price. Use ``{% offer_price product %}`` of
  ``lfs_seo_tags`` instead.
* **Analytics:** the analytics snapshots (``cart_items_to_tracking_snapshot``, ``order_to_tracking_snapshot``) still
  contain numbers. They are now the floats of the rounded amounts. The value of a cart is the sum of its rounded
  lines.

Upgrading from 1.20.0 to 1.20.1
===============================

**For themes and add-ons:** the title of the product page moved from ``lfs/catalog/products/product_inline.html`` to
the block ``page_header`` of ``lfs/catalog/product_base.html``. It now stands above the portlet columns. A theme that
overrides only ``product_inline.html`` shows the title twice. Remove the ``<h1>`` there and give ``#product-form`` the
attribute ``data-product-title="{{ product.get_name }}"``. ``product.js`` takes the title from it after a variant is
chosen.

Upgrading from 1.19.3 to 1.19.4
===============================

#. A new migration makes the title of a product attachment 100 characters long instead of 60. Run
   ``python manage.py migrate``. Then run ``clean_file_titles`` again, first with ``--dry-run``. It then completes
   the titles it cut at 60 characters before:

   .. code-block:: console

       $ python manage.py clean_file_titles --dry-run
       $ python manage.py clean_file_titles

#. A variant for sale without a for sale price of its own now costs the for sale price entered at its product.
   Before, it cost the for sale price of the product's default variant, if that variant had its own. Check such
   variants if the shop relied on the old behaviour.

Upgrading from 1.19.2 to 1.19.3
===============================

``clean_file_titles`` also completes the titles of static block files and product attachments that were cut to 50
characters when they were stored (``MW_Bauplan_20`` gives ``MW Bauplan 2021``). Run it again after upgrading. Run it
with ``--dry-run`` first to see what would change:

.. code-block:: console

    $ python manage.py clean_file_titles --dry-run
    $ python manage.py clean_file_titles

Upgrading from 1.19.1 to 1.19.2
===============================

#. The dashboard tile "Out of stock" lists the products and variants that are out of stock. By default it is two
   columns wide and two rows high. "Quick links" is two rows high. A dashboard that a user has customized keeps its
   layout, and "Out of stock" keeps its old size of one cell there. The user can make it larger in the customize mode
   (see :ref:`dashboard_management`) or restore the default layout with "Default".
#. Inactive products and variants no longer count as out of stock. This applies to the tile "Out of stock", the
   greeting and the filter "Out of stock" of the product list. "Low stock" already worked this way.

**For themes and add-ons:** ``lfs.catalog.stock.get_low_stock`` names a variant with its options. It returns 8
products by default instead of 10.

Upgrading from 1.18.5 to 1.19.0
===============================

Changes for shop owners and shop managers:

#. Deleting a category with subcategories now moves them up one level by default, under the parent of the deleted
   category. Before, they always moved to the top level. The delete dialog now asks whether to move them or to delete
   them as well. Nothing changes for categories without subcategories.
#. Deleting a product now deletes its variants as well. Variants left behind by earlier deletions stay until they are
   removed. To list them, run ``python manage.py cleanup_orphaned_variants --dry-run``. To delete them with their
   images and attachments, run ``python manage.py cleanup_orphaned_variants``.
#. The "Prices" tab of shipping and payment methods stores nothing before "Save". "Add price" adds a row on the page.
   The trash button marks a price for removal. The buttons "Update Prices" and "Delete Selected" are gone. Tell the
   shop managers.
#. Deleting a shipping or payment method, one of their prices, a discount or a customer tax now deletes its criteria
   as well. Criteria left behind by earlier deletions stay until they are removed. They have no effect in the shop.
   To count them, run ``python manage.py cleanup_orphaned_criteria --dry-run``. To delete them, run
   ``python manage.py cleanup_orphaned_criteria``.
#. Saving the criteria of a price in its dialog on the "Prices" tab no longer reloads the tab. Only the criteria
   beside the price are replaced, so unsaved price changes stay.
#. The meta title of categories and manufacturers is no longer required. A product's meta title holds up to 100
   characters instead of 80. When a meta title is empty, the name is used.
#. The buttons that open the shop from the management are called "View in shop" and open a new tab. The preview of a
   static block is called "Preview". Tell the shop managers.
#. Tell the shop managers about the German terms of the management: „Versandart“, „Zahlungsart“, „Produktsteuer“,
   „Kundensteuer“, „Shop-Einstellungen“, „Werkzeuge“ and „Gutscheingruppen“.
#. Products whose category variant is "Variant with the cheapest price" (before "Cheapest price") or "Variant with the
   cheapest base price" (before "Cheapest base price") and that have no default variant checked ("Automatic") now
   open with that variant on the product page. This applies from everywhere: categories, the search, search engines
   and links to the product's own URL. Adding the product to the cart and sorting by price also take that variant.
   Where the product page should keep opening with another variant, check it in the column "Default".
#. The "Variants" tab no longer offers single variants as category variant. Migration ``catalog.0028`` sets "Default
   variant" on every product that had one, whether the variant is active, inactive or gone. Before, category pages
   showed an inactive one too. Where a certain variant should be shown, check it in the column "Default" of the
   "Variants" tab.
#. The management pages have a common header. The "Actions" menu of the categories and the buttons "All Orders", "All
   Customers", "All Carts" and "All Reviews" are gone.
#. The main menu is grouped anew: "Catalog", "Sales", "Marketing", "Content", "Shop" and "System". Each group is sorted
   alphabetically. Tell the shop managers where manufacturers, images, properties, reviews and rating mails are now.
#. The lists of the management show 50 entries per page and can be sorted by their column headers. Rows no longer have
   a delete button (carts, reviews, products). Tell the shop managers that they delete an entry on its own page.
#. The order filter also finds an order by its number.
#. All dialogs share the same buttons: "Cancel" on the left, the main action on the right, named after what it does.
   The images list now opens its delete dialog in the large modal like all others. Some button labels changed:

   * "Add voucher group" instead of "Save",
   * "Save criteria" in the criteria of a price,
   * "Save and move" when products change their manufacturer,
   * "Add portlet" and "Apply changes" in the portlet dialogs,
   * "Delete notification" and "Delete selected vouchers" instead of "Delete",
   * "Apply" instead of "Search" in the product filter.
#. Some other texts changed:

   * "Reset Filters" is "Reset filters".
   * The colour mode "System" is "Auto".
   * The label of the products' name filter is "Filter by name".
   * The title of adding a subcategory is "Add subcategory to “…”".
#. A default variant that is inactive is now passed over by the shop. The shop shows the first deliverable active
   variant instead, as without a default variant. Before, the product page preselected the inactive variant and
   showed its price, although it could not be put into the cart. The "Variants" tab no longer saves an inactive
   variant as default variant. It warns about one saved before. Choose "Automatic" (before "None (first deliverable
   variant)") or an active variant there.
#. New products start with the category variant "Cheapest prices". Category pages then show a product with variants
   "from" its cheapest price and base price. Migration ``catalog.0027`` changes only the model default, no stored
   values. Existing products keep their setting. For the same display, set "Cheapest prices" on the "Variants" tab of
   older products.
#. The global images moved in the menu from "Catalog" to "Content". They work like a product's images. The trash
   button of an image marks it, and "Select all" marks all. "Save" opens the delete dialog, which names the texts that
   still show the images. The upload is below the list, and the upload tab is gone. Tell the shop managers.
#. Where saving deletes the marked objects, the management now says "Delete" and "Will be deleted" instead of "Remove"
   and "Will be removed". This applies to:

   * the files of products and static blocks (their dialog says "Save and delete"),
   * portlets,
   * prices of shipping and payment methods,
   * units,
   * property options,
   * criteria ("Delete criterion").

   "Remove" stays where only a link or an assignment goes away. The criteria operators say "Less than or
   equal to" and "Greater than or equal to" (German „Kleiner oder gleich“, „Größer oder gleich“, „Gleich“,
   „Enthält“).
#. The English texts of the management are in sentence case ("Add product", "Delete static block", "Start date",
   "Topsellers"). The portlet types are called:

   * "Average rating",
   * "Delivery time",
   * "Recent products",
   * "Related products",
   * "Topsellers",
   * "For sale".
#. Some labels of the forms changed:

   * "Product type" (before "Subtype" and "Type"),
   * "Manufacturer SKU",
   * "Sender email",
   * "Notification emails",
   * "Confirm terms and conditions",
   * "Amount per packing unit",
   * "Active packing unit",
   * "Last order number".

   In German they are „Meta-Titel“, „Meta-Beschreibung“ and „Meta-Keywords“. Tell the shop managers.
   In the English management, "Payment Failed" and "Payment Flagged" are "Payment failed" and "Payment flagged".
#. The action group "Tabs" and its actions stay in an existing shop. New shops no longer get them from ``lfs_init``.
   Delete them in "Shop / Actions" and in the Django shell (``ActionGroup.objects.filter(name="Tabs").delete()``).
   Alternatively, keep the group for a menu of the theme.
#. A file uploaded to a static block or a product gets a readable title (``MW_Bauplan_2021.pdf`` gives
   ``MW Bauplan 2021``). Before, the title was the file name. Titles written by hand stay as they are. To give the
   files uploaded before the same titles, run ``clean_file_titles``. Use ``--dry-run`` first to see what would change:

   .. code-block:: console

       $ python manage.py clean_file_titles --dry-run
       $ python manage.py clean_file_titles

**For themes and add-ons:** many management templates and APIs changed. Update tests that look for the changed labels
and texts above, and own translations of them.

* **Widths:** the management has one width rule (see :ref:`api_manage_widths`). An override of a management page with
  a list on the left uses ``col-12 lfs-sidebar`` on its ``<aside>`` and ``col-12 col-md`` on its ``<main>`` instead of
  ``col-md-3`` and ``col-md-9``. With the old classes the page keeps the old widths. An override of one of the
  following templates adds the class ``lfs-form-width`` to its form. It shows a variant's inherited value with
  ``manage/snippets/inherited_value.html`` under the field. The templates are the Data tab of a page, static block,
  category, manufacturer, property or product (``manage/pages/tabs/_data.html``,
  ``manage/static_blocks/tabs/_data.html``, ``manage/categories/tabs/_data.html``,
  ``manage/manufacturers/tabs/_data.html``, ``manage/properties/property.html``,
  ``manage/products/tabs/_data.html``), the vouchers (``manage/voucher/tabs/_vouchers.html``), a review
  (``manage/reviews/tabs/_data.html``) and the snippet ``manage/snippets/form_field.html``. Nothing changes in the
  shop.
* **Deleting products:** Migration ``catalog.0024`` changes no tables and therefore runs quickly. Custom code that
  wants to keep the variants assigns them to another parent product before deleting.
* **Prices tab:** an override of ``manage/shipping_methods/tabs/_prices.html`` or
  ``manage/payment_methods/tabs/_prices.html`` must follow the new form. Both include it from
  ``manage/method_prices/prices_tab.html``. The views no longer accept ``add_price`` and ``action``. They read
  ``price-<id>`` and ``priority-<id>`` of each stored price and ``remove_price`` (the ids of the prices to delete).
  New prices come as ``new_price`` and ``new_priority``, in pairs. The context has ``price_rows`` instead of
  ``prices``.
* **Criteria of a price:** an override of ``manage/method_prices/price_row.html`` or
  ``manage/criteria/criteria_modal.html`` must follow. The row includes the criteria from
  ``manage/method_prices/price_criteria.html``; its ``id`` ``price-criteria-<id>`` is the target. The views
  ``lfs_manage_save_shipping_price_criteria`` and ``lfs_manage_save_payment_price_criteria`` answer an htmx request
  with ``manage/method_prices/price_criteria_saved.html`` instead of ``HX-Redirect``.
* **Meta title:** migrations ``catalog.0026`` and ``manufacturer.0005`` change no stored values. When a meta title is
  empty, ``get_meta_title()`` of a product, category or manufacturer returns the name. The SEO tabs of the three
  include ``manage/snippets/seo_tab.html``. An override of ``manage/products/tabs/_seo.html``,
  ``manage/categories/tabs/_seo.html`` or ``manage/manufacturers/tabs/_seo.html`` does the same. The product's
  ``SEOForm`` no longer has a crispy ``helper``.
* **Header actions:** an override of the header of a management page (for example
  ``manage/static_blocks/static_block.html``) writes its htmx actions as ``<button type="button">`` instead of
  ``<a>``, so they can be reached with the keyboard. It opens the shop with ``target="_blank" rel="noopener"``.
* **Translation context:** the texts of the management have the translation context ``manage``
  (``{% translate "…" context "manage" %}``, ``pgettext("manage", …)``). Only django-lfs's catalog translates them,
  and a theme can no longer change their wording. An override of a management template gives the texts it keeps from
  LFS the same context. Without it, they are translated only where its own catalog or another app's catalog has them.
  A project that translates management texts in its own catalog must add ``msgctxt "manage"`` to those entries.
  Several English texts changed with the glossary: ``Add Shipping Method`` is ``Add shipping method``,
  ``… has been created.`` is ``… has been added.``, ``Preferences`` is ``Shop settings``. The criteria types in
  ``LFS_CRITERIA`` use ``pgettext_lazy("manage", …)``. A project that sets ``LFS_CRITERIA`` itself keeps its own
  labels and should do the same.
* **Category variant:** ``Product.get_variant_for_category`` takes any value other than the four settings as
  ``Default variant``. ``Product.get_cheapest_variant()`` and ``get_cheapest_variant_by_base_price()`` no longer take
  a request. They compare the net prices without customer taxes, the same for every visitor, since the result is
  cached. Code that passes a request must drop it.
* **Page header:** the management pages use the tag ``page_header`` of ``lfs_manage_tags`` (see
  :ref:`api_page_header`). Their browser title comes from the block ``title``, which ends with ``" – "``.
  ``manage/base.html`` adds ``LFS``. An override of a management page (an object page, a list or a ``no_*.html``
  empty page) uses the tag and the snippet ``manage/snippets/empty_state.html`` too. It ends its block ``title`` with
  ``" – "``; without it, the title now runs into ``LFS``. The header actions keep the ``id`` ``site-actions``. The
  breadcrumb is an ``<h1>`` with ``<span>`` or ``<a>`` items instead of a ``<nav>`` with an ``<ol>``. Update tests
  that look for the removed menu and buttons.
* **Main menu:** the main menu of ``manage/base.html`` is built from ``lfs.manage.menu``. A theme that overrides
  ``manage/base.html`` takes over the menu loop, the block ``title`` with ``LFS`` after it and the messages of
  ``manage/snippets/messages.html``. They use the class ``lfs-message`` (below the header) instead of
  ``position-fixed top-0``.
* **Lists:** an override of a list or row template of the management takes over the headers
  (``manage/snippets/sortable_header.html``), the formats of ``lfs_manage_tags`` (``short_datetime``, ``short_date``,
  ``currency``, ``percent``, ``quantity``, ``or_dash``, ``active_badge``) and the ``aria-label`` of its icon buttons.
  The order list gets the column ``Total``; ``manage/orders/_order_rows.html`` has six columns now. The views
  ``SetCustomerOrderingView`` and ``SetReviewOrderingView`` keep their URLs. The functions ``get_customer_ordering``
  and ``get_review_ordering`` and the methods ``get_ordering`` of the customer and review filter services are gone.
  Use ``CUSTOMER_ORDERING`` and ``REVIEW_ORDERING`` (``lfs.manage.list_ordering``) instead.
* **Taxes:** ``str()`` of a tax is the rate in the active language, ``19 %`` (with a no-break space), instead of
  ``19.0%``. Code that parses it reads ``rate`` instead.
* **Order filter:** in ``lfs.order.filters.filter_orders``, ``name`` matches the customer's names or the order number.
* **Dialogs:** the delete dialogs extend ``manage/snippets/delete_dialog.html``. The other dialogs render their
  buttons with ``manage/snippets/dialog_buttons.html`` (see :ref:`api_dialogs`). An override of a delete dialog
  (``manage/*/delete_*.html``, ``manage/images/delete_images_confirm.html``) extends the snippet. Its form now has
  the id ``delete-dialog-form``. Inputs outside the form (such as the choice for the subcategories of a category)
  need ``form="delete-dialog-form"``.
* **Small modal:** ``manage/snippets/modals/modal-sm.html`` (``#lfs-modal-sm`` with ``#modal-body-sm``) is gone. A
  template that includes it fails with ``TemplateDoesNotExist``. Remove the include and load its dialogs into the
  large modal (``hx-target="#modal-body-lg"``).
* **Empty lists:** a list whose filter matches nothing shows ``manage/snippets/empty_state.html`` with ``reset_url``.
  An override of a list template of orders, customers, carts, reviews or products does the same.
* **Inactive default variant:** code that reads ``Product.default_variant`` directly instead of
  ``get_default_variant()`` checks ``active`` itself.
* **New products:** code and tests that create a product and expect the default variant on category pages set
  ``category_variant`` explicitly.
* **Images:** the upload URL ``manage/images/upload/`` (``lfs_manage_images_upload``) is gone. The view
  ``lfs_manage_images_add`` answers with a redirect to the list and messages instead of JSON. An override of
  ``manage/images/tabs/_list.html``, ``_image_cards.html`` or ``_upload.html`` must move to
  ``manage/images/_list.html`` and ``manage/images/_image_cards.html``. The upload form of the list and of a product's
  Images tab is ``manage/snippets/upload_images.html``.
* **Criteria operators:** they have the context ``manage``.
* **Form labels:** the forms of the management set their labels, help texts and the error for a slug that is already
  taken themselves, with the context ``manage``. They no longer take them from the models; the models are unchanged.
  A project that translates a model's field (``verbose_name``) in its own catalog no longer changes the management
  that way. Translate the management's text with ``msgctxt "manage"`` instead. An add-on whose management forms
  should not follow the theme does the same (``Meta.labels`` with ``pgettext_lazy("manage", …)``).
* **Choices:** the choices of the management's forms (product types, price calculators, templates, order states, ...)
  have the context ``manage`` as well. LFS's defaults of ``LFS_PRICE_CALCULATORS``,
  ``LFS_SHIPPING_METHOD_PRICE_CALCULATORS``, ``CATEGORY_TEMPLATES`` and ``PRODUCT_TEMPLATES`` name their entries with
  ``pgettext_lazy("manage", …)``. A project that sets these settings itself keeps its own names and should give them
  the same context. A project that translates such a choice in its own catalog without context no longer changes the
  management. Translate it with ``msgctxt "manage"`` instead. The management names the order states itself. Use the
  template filter ``order_state`` of ``lfs_manage_tags`` instead of ``get_state_display`` in management templates of
  an add-on.
* **Tabs tag:** the template tag ``{% tabs %}`` and its template ``lfs/shop/tabs.html`` are gone. A theme that calls
  ``{% tabs %}`` shows the same links with ``{% actions Tabs %}`` and a loop over ``actions`` (see
  :ref:`how_to_add_own_action_groups`). It marks the link of the current page itself.
* **File titles:** an override of ``manage/static_blocks/tabs/_files.html`` or
  ``manage/products/tabs/_attachments.html`` includes ``manage/snippets/sortable_files.html``. Both tabs post
  ``action=update`` (the Files tab before ``update``). They also save the ``description-<id>`` of each file.

Upgrading from 1.18.4 to 1.18.5
===============================

**For themes and add-ons:** a shop with its own ``lfs/shop/robots.txt`` that disallows everything but a few paths, as
the default theme's does, should add ``Allow: /reviews/add/``. Search engines then fetch the review form, see its
``noindex`` and drop the review form's URLs from their index. A theme with its own ``reviews/review_form.html`` or
``reviews/review_preview.html`` should add ``{% block head %}<meta name="robots" content="noindex">{% endblock %}``
to them.

Upgrading from 1.18.3 to 1.18.4
===============================

The root page of the pages is now the page with the empty slug, no longer the page with the id 1. All pages inherit
its portlets. ``lfs_init`` creates it this way, and the management cannot change its slug. If the root page of the
shop has another slug, give it the empty one. Otherwise it shows as an ordinary page. For example, in
``python manage.py shell``: ``Page.objects.filter(pk=1).update(slug="")`` (``from lfs.page.models import Page``).

**For themes and add-ons:**

* **Cookie consent:** the cookie ``cookie-consent`` stores a decision only for the categories the shop offered when
  the visitor chose. In a shop that offers only analytics, a new choice has no key ``advertising``. Code that reads
  the cookie itself should treat a missing category as declined. Alternatively, it reads ``window.lfsConsent`` or the
  event ``lfs:consent-changed``, which still carry both categories. Templates, ids, the classes ``lcc-*`` and the tag
  ``{% cookie_banner %}`` are unchanged.
* **Request errors:** a theme that overrides ``lfs/base.html`` but keeps the default theme's scripts should add
  ``data-request-error="{% trans 'The request failed. Please try again.' %}"`` to its ``<body>``. The scripts show
  this text when a request fails. Without it they show nothing, as before.
* **postJson:** own scripts that call ``postJson`` of the default theme's ``main.js`` get an exception for an error
  answer of the server (status 4xx or 5xx). Before, they got the answer read as JSON, which failed for an HTML error
  page anyway.
* **lfs-contact:** two new system checks stop a shop at start that still uses the former package lfs-contact.
  ``lfs.contact.E001`` fires when ``"lfs_contact"`` is in ``INSTALLED_APPS``. ``lfs.contact.E002`` fires when
  ``LFS_CONTACT_FORM`` cannot be imported or is no subclass of ``lfs.contact.forms.ContactForm``; such a form has no
  protection against bots. Remove ``"lfs_contact"`` from ``INSTALLED_APPS`` and lfs-contact from the requirements. Let
  an own form subclass ``lfs.contact.forms.ContactForm``.
* **Sitemaps:** a ``sitemap`` class in ``LFS_SITEMAPS`` that cannot be imported stops the shop at start with
  ``ImproperlyConfigured``, which names the setting. Before, LFS used its default sitemap instead. Correct the path or
  remove the entry.
* **Root page:** tests that create a page with the id 1 only to avoid a server error of the pages no longer need it.

Upgrading from 1.18.2 to 1.18.3
===============================

#. Check that the shop has "Notification emails" in the shop settings. Without one, the contact form now sends no
   message. It logs an error and asks the visitor to contact the shop another way. Before, it showed "sent" and
   dropped the message.
#. "Accept all" in the cookie banner accepts every category the shop offers.

**For themes and add-ons:**

* A theme that overrides ``lfs/contact/contact_form.html`` shows this message as an error of the form, like the
  refusal of bots.
* Own code that calls ``RatingMailService.send_rating_mails_batch`` gets a ``RatingMailBatchResult`` instead of the
  list of mailed orders. It has ``sent`` (the orders mailed) and ``failed`` (the number of mails that failed).
  ``send_rating_mail`` returns ``False`` for an order that another run is mailing or has mailed.
* "Accept all" reads the categories from the list that the tag ``{% cookie_banner %}`` renders after the banner
  (``<script id="lcc-categories">``). It no longer reads the switches of the settings dialog. A shop that renders the
  banner with ``{% cookie_banner %}`` needs no change, also when it overrides ``cookie_banner.html`` or
  ``cookie_modal.html``. A shop that includes the banner template directly should use the tag instead. Without the
  list, "Accept all" still reads the dialog's switches as before.

Upgrading from 1.18.1 to 1.18.2
===============================

The contact mail to the shop now comes from the shop's sender address ("Sender email" in the shop settings), like
the other mails of LFS. The visitor's address is its ``Reply-To``, so replies still go to the visitor. A mailbox rule
or filter that sorts contact mails by the visitor's ``From`` address must use the ``Reply-To`` header or the subject
(``[<shop> contact form] …``) instead.

**For themes and add-ons:** the switches of the cookie settings dialog (``lfs_cookie_consent/cookie_categories.html``)
are now ``<button type="button" role="switch" aria-checked="…">`` elements instead of ``<div>``. They can now be used
with the keyboard.

* A theme that overrides ``lfs_cookie_consent/cookie_modal.html`` and includes ``cookie_categories.html`` gets them
  without changes.
* A theme that writes the switches into its own ``cookie_modal.html`` should include
  ``lfs_cookie_consent/cookie_categories.html`` instead. Alternatively, it changes each switch to such a button,
  labelled by its category (``aria-labelledby``), with the necessary switch ``disabled``.
* The ids (``lcc-analytics-toggle``, ``lcc-advertising-toggle``), the classes ``lcc-*``, the cookie and the event
  ``lfs:consent-changed`` are unchanged. CSS that styles ``.lcc-toggle`` should reset the button's ``border`` and
  ``padding``.

Upgrading from 1.18.0 to 1.18.1
===============================

Nothing to do but upgrade. 1.18.1 adds the templates and static files of the cookie consent banner, which the
package of 1.18.0 was missing.

Upgrading from 1.17 to 1.18.0
=============================

The cookie consent banner now appears only when something needs consent: an installed app that declares it, or the
new setting ``LFS_COOKIE_CONSENT = True``. lfs-gtm declares its need from its next release on, so update it together
with LFS. Until then, or for own tracking scripts, set ``LFS_COOKIE_CONSENT = True``. Otherwise the banner disappears
and the tracking gets no consent.

**For themes and add-ons:**

* **Settings constants:** ``lfs.settings`` provides the Django settings every LFS project needs as named constants:
  ``LFS_AUTHENTICATION_BACKENDS``, ``LFS_CONTEXT_PROCESSORS``, ``LFS_STATICFILES_FINDERS``,
  ``LFS_DEFAULT_AUTO_FIELD``, ``LFS_CRISPY_ALLOWED_TEMPLATE_PACKS``, ``LFS_CRISPY_TEMPLATE_PACK``,
  ``LFS_REVIEWS_MODELS`` and ``LFS_REVIEWS_IS_REVIEWABLE``. A project may import them instead of keeping its own
  copies, for example ``AUTHENTICATION_BACKENDS = LFS_AUTHENTICATION_BACKENDS``, as :doc:`installation` shows. This
  is optional. Settings with the values written out keep working.
* **lfs-starter:** lfs-starter, the template project for a new shop, is no longer maintained. :doc:`installation` now
  describes the Django project a shop needs, built from these constants. A shop that started from lfs-starter is not
  affected. Its project is its own, nothing in LFS depends on lfs-starter, and django-lfs is updated in it as before.
  Optionally, switch its settings to the constants. In ``project/settings.py``, set ``AUTHENTICATION_BACKENDS``,
  ``STATICFILES_FINDERS``, ``DEFAULT_AUTO_FIELD``, ``CRISPY_ALLOWED_TEMPLATE_PACKS``, ``CRISPY_TEMPLATE_PACK``,
  ``REVIEWS_MODELS`` and ``REVIEWS_IS_REVIEWABLE`` to the constant with ``LFS_`` in front of its name (e.g.
  ``AUTHENTICATION_BACKENDS = LFS_AUTHENTICATION_BACKENDS``). Set the context processors in ``TEMPLATES`` to
  ``[*LFS_CONTEXT_PROCESSORS, "django.template.context_processors.debug"]``; lfs-starter also lists the debug
  processor. The values are the same, so nothing changes in the shop.
* **Solr:** the setting ``SOLR_ENABLED`` is gone. Remove it from the settings if it is there. LFS no longer supports
  Solr.
* **Reading settings:** LFS reads its own settings when it uses them, with the defaults in ``lfs.settings.DEFAULTS``.
  Shops need not change anything. The setting names stay, and so do the names in the apps' settings modules that
  add-ons and themes import (``lfs.addresses.settings.INVOICE_ADDRESS_FORM``,
  ``lfs.checkout.settings.ONE_PAGE_CHECKOUT_FORM``, ``lfs.catalog.settings.THUMBNAIL_SIZES``, ...). New code reads a
  setting with ``lfs.settings.lfs_setting()``.
* **django-compressor:** LFS no longer installs django-compressor and no longer lists it in ``LFS_APPS`` and
  ``LFS_STATICFILES_FINDERS``. The management templates no longer load its template tags. If the settings list
  ``"compressor"`` in ``INSTALLED_APPS`` or ``"compressor.finders.CompressorFinder"`` in ``STATICFILES_FINDERS``,
  remove both, and any ``COMPRESS_*`` settings. Otherwise Django fails at start with
  ``ModuleNotFoundError: No module named 'compressor'``. A shop whose own templates use ``{% compress %}`` keeps both
  and installs django-compressor itself.
* **Contact form:** the contact form is part of LFS now. The app ``lfs.contact``, which ``LFS_APPS`` lists, replaces
  the package lfs-contact, and django-lfs no longer installs it. If the settings list ``"lfs_contact"`` in
  ``INSTALLED_APPS``, remove it. Otherwise Django fails at start with
  ``ModuleNotFoundError: No module named 'lfs_contact'``. Remove ``lfs-contact`` from the requirements too. If
  ``LFS_CONTACT_FORM`` points to an own form that subclasses ``lfs_contact.forms.ContactForm``, import
  ``ContactForm`` from ``lfs.contact.forms`` instead. URLs, URL names and templates stay the same.
* **lfs-contact 2.1:** a shop that used lfs-contact 2.0 also gets the changes of 2.1. The first is the protection
  against bots: a hidden honeypot field ``lfs-check`` and a signed start time ``started``. A theme that renders the
  form's fields one by one must render these too. The second is the URLs ``/contact/`` and ``/contact-form-sent/``
  with a slash. The old ones redirect, but a form posted to ``/contact`` is not sent. Use
  ``{% url 'lfs_contact_form' %}``.
* **Cookie consent:** the cookie consent banner is part of LFS now (``lfs.cookie_consent``, in ``LFS_APPS``); see
  :doc:`/developer/cookie_consent`. Remove ``"lfs_cookie_consent"`` from ``INSTALLED_APPS`` and lfs-cookie-consent
  from the requirements. Until then, Django refuses to start with the error ``lfs.cookie_consent.E002``. The add-on's
  tag library would replace LFS's, and every shop page would fail. With the default theme, remove the lines for the
  banner from the templates, if there are any. The theme includes the banner, its stylesheet and script itself. A
  theme with its own ``lfs/base.html`` keeps them. The tag library, tag names, templates and static paths are the same
  as in the add-on.
* **Order numbers:** the order number generator moved from the package lfs-order-numbers into LFS, as the app
  ``lfs.order_numbers``. It keeps the app label ``lfs_order_numbers``, its table and its migration. ``migrate``
  applies nothing, and the last order number stays. Remove ``lfs-order-numbers`` from the requirements and uninstall
  it. If ``INSTALLED_APPS`` lists ``"lfs_order_numbers"`` instead of using ``*LFS_APPS``, replace it with
  ``"lfs.order_numbers"``. If the settings set ``LFS_ORDER_NUMBER_GENERATOR`` to
  ``"lfs_order_numbers.models.OrderNumberGenerator"``, delete the setting. The default is now
  ``lfs.order_numbers.models.OrderNumberGenerator``. Until then, Django refuses to start with the error
  ``lfs_order_numbers.E001``. Own order number generators are not affected.
* **django-address-formats:** lfs-postal, which provides the localized address forms, was renamed to
  django-address-formats. django-lfs now depends on ``django-address-formats>=2.0,<3``. The code is the same and the
  app is still called ``postal``, so nothing in the settings changes. If the requirements list ``lfs-postal``, replace
  it with ``django-address-formats``. Both packages contain the same ``postal`` files. With pip, run
  ``pip uninstall lfs-postal`` before installing the new django-lfs. Otherwise removing lfs-postal later deletes the
  app. If that happened, ``pip install --force-reinstall --no-deps django-address-formats`` restores it. uv removes
  lfs-postal and installs django-address-formats without this step.

Upgrading from 1.16.0 to 1.17.0
===============================

#. The note ``*inc. VAT`` below the prices links to the page chosen in the field "Shipping costs page" on the
   :ref:`"Default values" tab <preferences_default_values>` of the shop settings. Without such a page it is plain
   text. The note appears on category
   pages, in the search results and on the product page. Before, it linked to the fixed address
   ``/page/versandkosten``. ``migrate`` adds the field and chooses the page with the slug ``versandkosten`` if the shop
   has one, so its link stays. Otherwise choose the page in this field.
#. On PostgreSQL ``migrate`` creates the extension ``unaccent`` (migration ``search.0001_unaccent_extension``). The
   search uses it when ``django.contrib.postgres`` is installed. A database that already has the extension is left as
   it is. Other databases need nothing. If the database user may not create extensions, the migration fails. Then a
   database administrator runs ``CREATE EXTENSION unaccent;`` in the shop's database, and ``migrate`` runs again.
#. Reviews of a product with variants belong to the product with variants (the parent). Rating mails link to it.
   ``migrate`` moves the reviews stored on variants to their parent (migration
   ``catalog.0023_move_variant_reviews_to_parent``). Reviews of deleted products and of variants without a parent stay
   where they are. Reversing the migration does not undo the move.
#. The default theme was rebuilt (see the :doc:`release_notes`). A shop that uses it unchanged needs to do nothing
   but check these points:

   * Product lists place two cards in a row on phones, and at most two between a left and a right portlet column.
     Before, one card filled a row on phones.
   * The start page shows the first four featured products under "Featured products". When there are none, it shows
     the top sellers under "Top sellers". Before, it showed up to five top sellers without a heading.
   * The header shows the shop's name as text instead of the shop's image. The footer no longer lists the categories.
#. If reviews are moderated, the mail about a new review links to the review's page in the management.
#. A product with variants but no chosen default variant now shows its first deliverable active variant (by
   position, then name, then id). Only if no variant is deliverable, it shows its first active variant. Where the
   first variant is sold out, the product and category pages now show another variant and its price. Choose the
   default variant in the management where a particular one should be shown anyway. The category variant settings
   "Cheapest price", "Cheapest base price" and "Cheapest prices" skip sold-out variants too. The price on category
   pages can therefore rise where the cheapest variant is sold out.

**For themes and add-ons:**

* **Price note:** a theme that overrides ``lfs/catalog/categories/product/default.html``,
  ``lfs/search/search_results.html`` or ``lfs/catalog/products/product_inline.html`` keeps its own link. Include
  ``lfs/catalog/price_disclaimer.html`` in the product lists, or link to
  ``SHOP.shipping_costs_page.get_absolute_url`` when ``SHOP.shipping_costs_page`` is set.
* **Reviews:** a theme that overrides ``lfs/catalog/products/product_inline.html`` passes the parent to the review
  tags, as the default theme does: ``{% average_for_instance product.get_parent %}`` and
  ``{% reviews_for_instance product.get_parent %}``. Otherwise the page of a variant shows no reviews and stores new
  reviews on the variant.
* **Renamed parameters:** parameters named like Python builtins were renamed. Code that passes them by keyword uses
  the new names:

  * ``Address.as_html(address_type=...)`` (was ``type``),
  * ``AddressManagement(address_type=...)`` (was ``type``),
  * ``lfs.core.utils.get_current_categories(request, current_object=...)`` (was ``object``),
  * ``lfs.core.fields.thumbs.generate_thumb(image_format=...)`` (was ``format``),
  * ``lfs.catalog.views.calculate_price(request, product_id=...)`` and ``calculate_packing(request, product_id=...)``
    (was ``id``),
  * ``lfs.customer.views.order(request, order_id=...)`` (was ``id``).

  The URLs ``lfs_calculate_price`` and ``lfs_calculate_packing`` take ``product_id``, ``lfs_my_order`` takes
  ``order_id``. ``reverse(..., kwargs={"id": ...})`` raises ``NoReverseMatch``; use the new name instead. Positional
  reverses, such as ``{% url 'lfs_my_order' order.id %}`` in templates, keep working.
  ``lfs.catalog.views.set_filter`` lost its unused parameters ``min`` and ``max``. A subclass of
  ``DeliveryTimeBase`` that overrides ``_get_instance`` names its parameters ``min_value``, ``max_value`` and
  ``unit``.
* **Rebuilt default theme:** a theme that overrides templates of the default theme keeps its own templates. They meet
  new markup and CSS around them, though. Compare every overridden template with the new version, above all
  ``lfs/base.html``, ``lfs/shop/shop.html``, ``lfs/catalog/categories/product/default.html``,
  ``lfs/catalog/products/product_inline.html``, ``lfs/cart/cart_inline.html``,
  ``lfs/checkout/checkout_cart_inline.html``, the checkout steps and ``lfs/search/search_results.html``. The template
  tag ``categories_footer`` and the template ``lfs_theme/categories_footer.html`` are gone. A template that still
  loads the tag raises ``TemplateSyntaxError``. ``lfs/catalog/products/_product_properties.html`` (checkout cart,
  order page of the account, order mail, live search) shows a product's properties without the name of their
  property group in brackets (``.property-group-label``). The cart shows them as a list (``<dl>``, template
  ``lfs_theme/cart_item_properties.html``).
* **Review mail:** the link to the review's page is ``manage_url`` in the template context. A theme with its own
  ``lfs/mail/review_added_mail.html`` or ``review_added_mail.txt`` shows the link only if it adds it, for example
  ``{% if not review.active %}<a href="{{ manage_url }}">{% trans "Approve review" %}</a>{% endif %}``.

Upgrading from 1.14.0 to 1.15.0
===============================

#. Back-in-stock notifications are on after the upgrade. A product that is not deliverable shows a form. There,
   customers leave their e-mail address, and they get one mail when the product is deliverable again (see
   :ref:`back_in_stock_management`). The shop stores these addresses. Before going live with the upgrade, do one of
   the following on the :ref:`"Data" tab of the shop settings <preferences_shop>`:

   * Describe the notifications in the privacy policy, and enter its page as "Privacy policy page", so the form links
     to it.
   * Uncheck "Back-in-stock notifications".

   Run ``migrate`` for the new table and the two new fields of the shop. ``INSTALLED_APPS`` and the URLs need no
   change. Add ``cleanup_back_in_stock`` to the cron jobs, or run ``lfs_cleanup``, which includes it
   (:ref:`management_commands`). It deletes the notifications that were never confirmed within 7 days and those
   notified more than 30 days ago. State these periods in the privacy policy. The dashboard's new tile "Waiting for
   products" is on by default. A user who customized the dashboard before switches it on under "Customize".
#. Rating mails go only to orders closed at most 60 days ago. The limit is set in the field "Rating mail maximum age
   (days)" on the :ref:`"Data" tab of the shop settings <preferences_shop>`. Older closed orders without a rating mail no longer get one and leave the list of the
   rating mails page. To mail them anyway, raise the maximum age before sending. The delay stays 14 days. ``migrate``
   adds both fields to the shop. To send the due mails every day, add ``lfs_send_rating_mails`` to the cron jobs
   (:ref:`management_commands`).
#. ``lfs_send_rating_mails`` no longer sends a copy of each rating mail to the shop's notification addresses. If the
   cron job relied on the copy, add ``--bcc`` to it.
#. Who writes a review now gets a thank-you mail from the shop's sender address. It links to the product. If reviews
   are moderated, it says that the review appears after a check. It goes only to reviewers who entered an e-mail
   address or are logged in. The subject is "Thank you for your review of <product>".
#. The management has a dark mode (see :ref:`colour_modes`).
#. Which property of a variant is its size, colour or material in the structured data of a product page (schema.org
   ``variesBy``) is no longer guessed from the property's title. It is set in the property's new field "Google
   attribute" (see :ref:`properties_management_data`). Migration ``catalog.0022_prefill_property_google_aspect`` sets
   it once from the title, by the keywords LFS used so far. It also makes titles with "Abmessung" a size. The
   structured data therefore stay as they were. Check the field of the variant properties after the upgrade.

**For themes and add-ons:**

* **Back-in-stock form:** a theme that overrides ``lfs/catalog/products/product_inline.html`` shows the form only if
  it includes ``lfs/catalog/back_in_stock/form.html``. It goes where the product shows no cart button, inside the
  product form. The theme also loads the default theme's ``product.js`` or its own script for it. Without a script the
  form still works through a page load.
* **Rating mails:** code that calls ``lfs.marketing.utils.get_orders(days=...)`` passes the shop instead, or nothing
  for the default shop. The days now come from the shop.
* **Spacing and icons:** ``#content`` now has a top padding of 24 pixels. The default templates of the category,
  login, thank-you, review and PayPal pages lost their own top margin. A theme whose templates still add one gets a
  larger gap. ``lfs/shipping/shipping_tag.html`` shows the delivery flags with icons (``bi-clock``,
  ``bi-x-circle``). The back-in-stock confirm page loads ``lfs_theme/js/back_in_stock.js`` and keeps its form in a
  ``<noscript>``. A theme that overrides ``confirm.html`` keeps its button page as before.
* **Load more:** templates of add-ons that include ``manage/snippets/load_more.html`` in an htmx answer of another URL
  than the list's pass ``list_path`` (the list's path). The next rows then load from the list.
* **Form classes:** the management's CSS classes ``lfs-form`` and ``lfs-form-with-border`` are gone. A template that
  used them for its form sections marks each ``<fieldset>`` (or crispy ``Fieldset``) with ``lfs-form-section``
  instead. It can make its form narrower with ``lfs-form-width`` (see :ref:`how_to_add_a_shop_tab`). The pages with a
  list on the left use ``col-12 col-md-3`` and ``col-12 col-md-9``. An override that still uses ``col-3`` and
  ``col-9`` keeps the list beside the content on a phone.
* **Thank-you mail:** a shop with its own mail templates can adapt the new ``lfs/mail/review_thanks_mail.html`` and
  ``review_thanks_mail.txt``.
* **Dark mode:** the dark mode sets ``data-bs-theme="dark"`` on ``<html>``. A template that sets light colours itself
  (``bg-white``, ``bg-light``, ``text-dark``, ``table-light``, ``#fff``, ``#f8f9fa`` ...) shows a light box on the
  dark page. LFS keeps ``bg-white``, ``bg-light``, ``text-dark`` and ``table-light`` readable in dark mode for the time
  being. Such templates should use ``bg-body``, ``bg-body-tertiary``, ``text-body`` and Bootstrap's CSS variables
  instead (``var(--bs-body-bg)``, ``var(--bs-border-color)``, ``var(--bs-secondary-color)`` ...), which suit both
  modes. Text editors (TinyMCE) of add-ons get the dark skin without a change.
* **Google attribute:** ``VARIANT_ASPECTS`` and ``variant_aspect`` of ``lfs.core.templatetags.lfs_seo_tags`` are
  gone. ``Product.get_variant_properties()`` gives each property's ``google_aspect``.

Upgrading from 1.13.0 to 1.14.0
===============================

#. The units of the products are stored in the database. Shop managers add and change them on the new
   :ref:`"Units" tab <preferences_units>` of the shop settings. The settings ``LFS_UNITS``, ``LFS_PRICE_UNITS``, ``LFS_BASE_PRICE_UNITS`` and
   ``LFS_PACKING_UNITS`` are no longer read. Migration ``catalog.0018_seed_units`` takes over their values once, in
   this order and without duplicates. For a setting the shop did not set, it takes LFS's former default (``l``, ``m``,
   ``qm``, ``cm``, ``lfm``, ``kg``, ``pcs.``). Every other unit the products use in one of their four unit fields
   follows, sorted by name. So run ``migrate`` while the settings are still in place, then remove them. The product
   forms offer one list for all four unit fields. A product keeps a unit that is not in the list. The upgrade does not
   change products.
#. The search orders its results by relevance until the customer chooses a sorting. Products whose name contains the
   search term come first, deliverable before not deliverable products, then the order of ``LFS_PRODUCTS_SORTING``.

**For themes and add-ons:**

* **Shop settings tabs:** the template ``manage/shop/shop.html`` gets the tabs of the shop settings page as
  ``(key, label, url)`` instead of ``(key, url)``. Tabs of add-ons then show their own label. An override of the
  template loops over ``{% for key, label, url in tabs %}`` and shows ``{{ label }}`` instead of
  ``{{ key|tab_label }}``. It includes ``addon_tab.template`` when ``addon_tab`` is set (see
  :ref:`how_to_add_a_shop_tab`).
* **Units:** code that imported ``LFS_UNITS``, ``LFS_PRICE_UNITS``, ``LFS_BASE_PRICE_UNITS`` or
  ``LFS_PACKING_UNITS`` from ``lfs.catalog.models`` reads the units with ``lfs.catalog.units.unit_names()`` instead.
* **Sorting:** a theme that overrides ``lfs/search/search_results.html`` or ``lfs/catalog/sorting.html`` gets the
  "Relevance" entry of the sorting select only with ``{% sorting relevance=True %}`` and the ``relevance`` option of
  the new ``sorting.html``.
* **Dashboard figures:** the figures of the dashboard moved out of ``lfs.manage.dashboard.services``:

  * ``NOT_REVENUE_STATES``, ``revenue_orders``, ``get_top_products`` and the ``TypedDict`` classes
    ``PeriodRevenue``, ``AverageOrderValue`` and ``TopProduct`` to ``lfs.order.figures``,
  * ``get_products_out_of_stock``, ``get_low_stock``, ``get_shelf_warmers``, ``ShelfWarmer`` and
    ``LowStockProduct`` to ``lfs.catalog.stock``, together with ``OUT_OF_STOCK`` and ``listed_out_of_stock`` from
    ``lfs.manage.products.services``.

  ``get_period_revenue`` and ``get_average_order_value`` now take the first and last day of the period and an
  optional ``until``, instead of ``"today"``, ``"month"`` or ``"year"``. ``get_top_products`` takes the first and
  last day (see :ref:`api_shop_figures`). The order filter is ``lfs.order.filters.filter_orders`` with keyword
  arguments. ``OrderFilterService.filter_orders`` of the management still takes the session filters. ``day_range``
  moved from ``lfs.manage.utils`` to ``lfs.core.utils``. Code that imports the old paths has to be changed.
* **Carousel:** the theme's carousel template ``lfs_carousel/carousel.html`` changed. It puts the arrows and bullets
  into a new ``<div class="carousel-controls">`` below the slides. The slide text is in ``<div class="slide-body">``
  instead of a ``<p>`` and runs through the new filter ``tidy_editor_html``. Swiper's screen reader labels are passed
  as ``data-*`` attributes, which ``lfs_theme/js/addons/carousel.js`` reads. A theme that overrides the template, the
  script or ``_swiper.scss`` should take over these changes.

Upgrading from 1.11.0 to 1.12.0
===============================

#. Many pages of the management now save as a whole with the save pill:

   * the "Topsellers" and "Featured products" pages,
   * the "Variants", "Accessories" and "Related products" tabs of a product,
   * the "Portlets" tab,
   * the "Products" tab of a category, a manufacturer and a discount,
   * the "Products" and "Properties" tabs of a property group and the "Property groups" tab of a property,
   * the options of a select field, with the "Data" tab of the property,
   * the "Images" and "Attachments" tabs of a product and the "Files" tab of a static block.

   Moving products from one manufacturer to another, and removing products, properties or groups from a property
   group, need a confirmation in a dialog. The same holds for deleting options of a select field, images,
   attachments and files.
#. On the "Topsellers" and "Featured products" pages, the products on the left load more entries while scrolling
   instead of paging.
#. Criteria are ordered by drag and drop instead of a position field. Removing a criterion only marks its row until
   the form is saved.
#. Images and attachments of a product and the files of a static block are sorted by drag and drop.
#. The lists of the management that were split into pages now load more entries while scrolling:

   * reviews, orders, customers, carts, products and images,
   * the image browser,
   * the products and properties of a property group,
   * the products of a property,
   * the lists beside a review, order, customer or cart.
#. The shop has a new page with the top sellers at ``/topseller/``. The link "All topseller" below the top seller
   portlet leads there instead of to the information pages.
#. The product lists of categories, manufacturers and the search load page by page instead of showing page numbers.
#. The search shows as many products per page as the shop's format sets for categories (``Shop.product_rows`` ×
   ``Shop.product_cols``, 10 × 1 by default). Before, it always showed ten. A shop with another format shows another
   number of results per page.
#. Deleting vouchers and sending an order again are confirmed in a dialog of the management instead of the browser's
   confirmation dialog.

**For themes and add-ons:** overrides of the templates named below need to be brought in line with the new ones.

* **Topsellers and featured products:** the URL names ``lfs_manage_add_topseller``, ``lfs_manage_delete_topseller``
  and ``lfs_manage_sort_topseller`` (and the same for ``featured``) are gone. So are the scripts
  ``lfs/manage/js/topseller.js`` and ``featured.js``. Use ``lfs_manage_save_topseller`` and
  ``lfs_manage_save_featured``. They take the ids of all products of the list in their order as ``products``.
  Templates that override ``manage/topsellers/*`` or ``manage/featured/*`` are affected.
* **Variants tab:** the tab saves with a POST to its URL with ``action`` ``save``. In the order of the rows it sends:

  * ``local_property``: ids, or ``new-<n>`` with ``new_property_name-<key>`` for a property added on the page,
  * ``local_property_option``: ids, or ``new-<n>`` with ``new_option_name-<key>`` and
    ``new_option_property-<property key>``,
  * ``variant``: ids, or ``new-<token>`` with ``new_variant_options-<key>``, the
    ``<group id>|<property id>|<option id>`` of the new variant, comma separated.

  It also sends the fields ``variant-<key>``, ``name-<key>``, ``sku-<key>``, ``price-<key>``, ``slug-<key>``,
  ``active*-<key>`` and ``property-<key>|<group id>|<property id>`` of each variant, ``default_variant``,
  ``category_variant`` and ``variants_display_type``. ``remove_local_property``, ``remove_local_property_option``
  and ``remove_variant`` delete what they name, but only together with ``confirmed``. Without it nothing is saved.
  ``action`` ``preview_variants`` renders the rows of the variants that the fields
  ``property_<group id>_<property id>`` would add (``manage/products/tabs/_variant_rows.html``), without creating
  them. The former actions ``add_local_property``, ``add_local_property_option``, ``delete_local_property``,
  ``delete_local_property_option``, ``move_local_property``, ``add_variants``, ``update``, ``delete``,
  ``edit_sub_type`` and ``update_category_variant`` and the form ``DefaultVariantForm`` are gone. The rows of
  ``manage/products/tabs/_variants.html`` moved to the new templates ``_variant_row.html``,
  ``_variants_local_property.html`` and ``_variants_local_property_option.html``. Overrides of ``_variants.html`` are
  affected.
* **Accessories and related products:** the tabs save with a POST to their URL with the ids of all their products as
  ``products``. For accessories they come in their order, each with ``quantity-<id>``. For a variant, the tabs also
  send ``active_accessories`` or ``active_related_products``. The former ``action`` values ``add``, ``remove``,
  ``save`` and ``toggle_active`` are gone. ``manage/products/tabs/_product_list.html`` replaces the templates
  ``manage/products/tabs/_accessories.html``, ``_available_accessories.html``, ``_assigned_accessories.html``,
  ``_related.html``, ``_available_related.html`` and ``_assigned_related.html``. The snippets
  ``manage/snippets/product_list_filters.html``, ``product_list_offered.html`` and ``product_list_picked.html``
  replace ``manage/topsellers/_products_list.html``, ``_topseller_list.html``, ``manage/featured/_products_list.html``
  and ``_featured_list.html``.
* **Portlets tab:** the tab saves with a POST to ``lfs_save_portlets``. It sends ``portlets`` (``<slot id>:<key>`` per
  portlet in the order of the slots), ``data-<key>`` and ``block_slot``. The key is ``pa-<id>`` for a stored portlet
  assignment and ``new-<token>`` for an added portlet. ``data-<key>`` holds the urlencoded form data of an added or
  changed portlet, for an added one with ``portlet_type``. Portlets of the object that are left out are deleted.
  ``lfs_add_portlet`` and ``lfs_edit_portlet`` only check the form and send back the portlet's row
  (``manage/portlets/portlet_row.html``) without storing anything. A dropped portlet type posts ``defaults`` to
  ``lfs_add_portlet``. It fills the form with the form's initial values and the type's name as title. A portlet's form
  must therefore be valid with its initial values to be added without a dialog. The URLs ``lfs_update_portlets``,
  ``lfs_sort_portlets`` and ``lfs_delete_portlet``, the template ``manage/portlets/delete_portlet.html`` and the
  global ``window.LFS_SORT_PORTLETS_URL`` are gone. ``manage/portlets/portlets_inline.html`` lists the portlet types
  as tiles (context ``portlet_tiles`` instead of ``portlet_types``). ``manage/base.html`` loads
  ``lfs/manage/js/portlets.js`` instead of the Portlets tabs of the shop and the pages. Overrides of
  ``manage/base.html`` or of the templates in ``manage/portlets/`` are affected.
* **Products of a category:** the tab saves with a POST to its URL with the ids of the added products as ``add`` and
  of the removed ones as ``remove``. The products not sent stay in the category. The former fields
  ``assign_products``, ``remove_products`` and ``product-<id>`` are gone. The templates
  ``manage/categories/tabs/_available_products.html`` and ``_assigned_products.html`` are removed.
  ``manage/categories/tabs/_products.html`` uses the snippets ``manage/snippets/product_list_*.html``.
* **Products of a manufacturer:** the tab saves like that of a category. ``add`` gives the products the manufacturer.
  Moving them from the manufacturer they had needs ``confirmed``, which is sent after the manager confirmed it in a
  dialog. Without it the save is refused with 400. ``remove`` leaves the products without a manufacturer. The former
  fields ``assign_products``, ``remove_products`` and ``product-<id>``, the templates
  ``manage/manufacturers/tabs/_available_products.html`` and ``_assigned_products.html`` and the script
  ``lfs/manage/js/manufacturers.js`` are removed. ``manage/manufacturers/tabs/_products.html`` and
  ``manage/categories/tabs/_products.html`` include the new snippet ``manage/snippets/product_list_changes.html``.
* **Products of a discount:** the tab saves like that of a category (``add`` and ``remove``). The former fields
  ``assign_products``, ``remove_products`` and ``product-<id>``, the templates
  ``manage/discounts/tabs/_available_products.html`` and ``_assigned_products.html`` and the script
  ``lfs/manage/js/discounts.js`` are removed. ``manage/discounts/tabs/_products.html`` includes
  ``manage/snippets/product_list_changes.html``.
* **Criteria:** the criteria form sends the ids of its rows in their order as ``criterion``. ``position-<id>`` is no
  longer read. A form whose ``criterion`` does not name each of its rows exactly once is refused with status 400, and
  nothing is saved. A template that overrides ``manage/criteria/base.html`` as a whole has to keep the hidden input
  ``criterion``. Templates that extend it and fill its blocks need no change.
  ``Criterion.render(request, position)`` is now ``render(request, row_id=None)``. The URL name
  ``lfs_manage_delete_criterion`` is gone. The criteria tabs and the criteria dialogs of payment and shipping prices
  share ``manage/criteria/criteria_tab.html``, ``criteria_table.html`` and ``criteria_modal.html``. Overrides of
  ``manage/*/tabs/_criteria.html``, ``manage/shipping_methods/shipping_price_criteria_modal.html`` or
  ``manage/payment_methods/payment_price_criteria_modal.html`` are affected. The page
  ``manage/payment_methods/payment_price_criteria.html`` is removed. Without htmx, the criteria URLs of payment and
  shipping prices redirect to the method's Prices tab.
* **Property groups:** the Products tab of a group posts ``add`` and ``remove`` like that of a category. The
  Properties tab posts the ids of all the group's properties in their order as ``properties``. The Property Groups tab
  of a property posts the ids of all its groups as ``groups``. Removing products, properties or groups needs
  ``confirmed``, sent after the manager confirmed it in a dialog (``lfs_manage_property_group_remove_confirm`` and
  ``lfs_manage_property_groups_remove_confirm``). Without it the save is refused with 400. The former fields
  ``assign_products``, ``remove_products``, ``assign_properties``, ``update_properties``, ``remove_properties``,
  ``product-<id>``, ``property-<id>`` and ``position-<id>`` are gone. So are the URL
  ``lfs_manage_sort_property_group_properties``, the script ``lfs/manage/js/property_groups.js`` and the templates
  ``manage/property_groups/tabs/_available_products.html``, ``_assigned_products.html``,
  ``_available_product_rows.html``, ``_available_properties.html``, ``_assigned_properties.html`` and
  ``_available_property_rows.html``. ``manage/property_groups/tabs/_products.html`` includes
  ``manage/snippets/product_list_changes.html``. Its form posts to ``form_action`` when the view sets it.
* **Options of a select field:** the form of the property's Data tab sends ``option-<id>-name`` and
  ``option-<id>-price`` for each option. It sends ``remove_option`` for the options to delete, which needs
  ``confirmed`` (see ``lfs_manage_property_options_remove_confirm``). New options come as ``new_option_name`` and
  ``new_option_price``. The URLs ``lfs_add_property_option``, ``lfs_update_property_option`` and
  ``lfs_delete_property_option`` are gone. The options are in the new template ``manage/properties/_options.html``,
  which ``manage/properties/property.html`` includes. Overrides of it are affected.
* **Save buttons:** the Save buttons of the management translate ``Save`` with the context ``button``
  (``{% translate "Save" context "button" %}``), so that Django's admin translation does not win. A project that
  overrides one of these templates or translates ``Save`` for them in its own catalog uses that context too.
* **Lists that load while scrolling:** the rows of these lists moved into templates of their own. A view returns them
  alone for the request of the next page: ``manage/reviews/_review_rows.html``, ``manage/orders/_order_rows.html``,
  ``manage/customers/_customer_rows.html``, ``manage/carts/_cart_rows.html``,
  ``manage/products/_product_rows.html``, ``manage/images/tabs/_image_cards.html``,
  ``manage/image_browser/_image_cards.html``, ``manage/property_groups/tabs/_available_product_rows.html``,
  ``_available_property_rows.html`` and ``manage/properties/tabs/_product_rows.html``. For the lists beside a detail
  page, the template is ``_sidebar_rows.html`` in ``manage/reviews/``, ``manage/orders/``, ``manage/customers/`` and
  ``manage/carts/``. The rows end with the new snippet ``manage/snippets/load_more.html``. Overrides of the list and
  detail templates of these pages are affected. The image list has its page as ``images_page`` instead of
  ``pagination`` and ``pagination_data``. The image browser has it as ``images_page`` instead of ``pagination``. The
  products and properties tabs of a property group no longer have ``amount``. LFS itself no longer uses the snippet
  ``manage/snippets/pagination.html``. It stays for add-ons that include it.
* **Product portlets:** the product portlets of the default theme render their rows with the new template
  ``lfs/portlets/product_rows.html``. ``forsale.html``, ``latest.html`` and ``featured.html`` (without slideshow),
  ``topseller.html``, ``recent_products.html`` and ``related_products.html`` in ``lfs/portlets/`` include it instead
  of their own list. The outer classes (``forsale-products-portlet portlet`` and so on, ``portlet-header``,
  ``portlet-body``, ``portlet-item``) stay. ``related_products.html`` lists the new context variable ``products``
  (the related products with their images). It no longer calls ``product.get_related_products`` itself. A shop that
  overrides one of these templates keeps its own look. Check that it still shows the right prices; the old templates
  showed the plain price field of latest and featured products. For the related products, check that ``product`` is
  still what the override uses. To take the new rows, replace the list in the override with
  ``{% include "lfs/portlets/product_rows.html" %}`` (for the topseller with ``with products=topseller``). The
  template tag ``category_product_prices_gross`` also takes a product instead of its id.
* **Top seller page:** the page has the URL name ``lfs_topseller`` and the template
  ``lfs/marketing/topseller.html``. The link "All topseller" used to lead to ``lfs_pages``. If a theme or project
  overrides ``lfs/portlets/topseller.html``, change the link in the override to ``{% url 'lfs_topseller' %}``. A
  project with its own URL ``/topseller/`` keeps it as long as its URL patterns come before those of LFS.
* **Product lists that load page by page:** see "Product lists that load page by page" in
  :doc:`/developer/howtos/theme/index`. The new template ``lfs/catalog/categories/product/load_more.html`` ends the
  list. ``lfs/base.html`` loads the new script ``lfs_theme/js/product_list.js``. A theme keeps its page numbers if it
  overrides ``lfs/base.html``, ``lfs/catalog/categories/product/default.html``, ``lfs/manufacturers/products.html`` or
  ``lfs/search/search_results.html``, or if it includes ``lfs/catalog/categories/product/products_navigation.html``
  in a product list. To load page by page, it loads ``product_list.js`` in its ``base.html``. It marks the list and
  its products as in the new templates (``data-product-list``, ``data-follow-address``, ``data-list-page``,
  ``data-product-id``). It includes ``load_more.html`` at the end of the list instead of
  ``products_navigation.html``. ``products_navigation.html`` no longer takes ``swap_product_list`` and
  ``scroll_to_list``; the list of manufacturers still uses it. A category or manufacturer page opened at
  ``?start=N`` now also shows the products of the pages before N (at most five pages). Code that reads the
  ``products`` of such a page therefore gets more of them. Pages of a category or manufacturer answer with
  ``Vary: X-LFS-Product-List``.
* **Images, attachments and files:** the form posts ``item`` (the ids in their order), the fields ``<field>-<id>`` and
  ``delete-<id>`` for each entry marked for removal. The product tabs post ``action=update``, the Files tab
  ``update``. Deleting needs ``confirmed`` as well, otherwise nothing is saved. ``position-<id>`` is no longer read.
  The separate delete actions (``action=delete`` on the product tabs, ``delete`` on the Files tab) are gone. Overrides
  of ``manage/products/tabs/_images.html``, ``_attachments.html`` or ``manage/static_blocks/tabs/_files.html`` are
  affected. The script ``lfs/manage/js/static-blocks.js`` is removed.
* **Vouchers and resending orders:** the vouchers tab of a voucher group no longer deletes vouchers. A POST to it
  with ``delete_vouchers`` deletes nothing. The dialog comes from ``lfs_manage_delete_vouchers_confirm`` (template
  ``manage/voucher/delete_vouchers.html``, the selected ``voucher-ids`` as GET parameters). It posts the
  ``voucher-ids`` to the new ``lfs_manage_delete_vouchers``. The button "Resend Order" loads the dialog from
  ``lfs_manage_send_order_confirm`` (template ``manage/orders/send_order.html``). Its form posts to
  ``lfs_manage_send_order`` as before. Overrides of ``manage/voucher/tabs/_vouchers.html`` or
  ``manage/orders/order.html`` keep the old buttons. Vouchers deleted from an override's own form are no longer
  deleted, so bring it in line with the new template.

Upgrading from 1.10.0 to 1.11.0
===============================

#. The quick links to orders, products and categories moved from the header of the management interface into the new
   dashboard tile "Quick links". Users who never customized their dashboard see it right away. The others switch it
   on under "Customize". The shop name in the header now opens the shop in a new tab; it replaces "Go to shop".
#. Dashboard tiles have a height in rows. A dashboard layout that a user customized before gets the default heights:
   lists and charts two rows, the other tiles one. Each of its rows becomes as high as its highest tile, and the rows
   below move down. Tiles that were stretched next to a list or chart therefore leave free cells below them. Nothing
   has to be migrated. The next change in the customize mode stores the heights. Users who never customized their
   dashboard see the new default layout.

**For themes and add-ons:** if a project overrides ``manage/base.html``, move its changes to the new header. The
chart templates (``manage/dashboard/tiles/revenue_per_day.html``, ``revenue_per_month.html``,
``orders_per_day.html``) mark their chart with the class ``dashboard-chart``, so it fills its tile. Keep the class in
an override.

Upgrading from 1.9.0 to 1.10.0
==============================

#. Run ``python manage.py migrate``. LFS 1.10.0 adds a table for the dashboard settings of each user (``manage.0001``
   and ``manage.0002``) and the field "City" to the shop (``core.0008``).
#. The dashboard has a new tile "Greeting" at the top left. Users who never customized their dashboard see it right
   away. The others switch it on under "Customize". To see the weather, enter the shop's "City" in the shop settings.
   The dashboard then sends the name of the city to Open-Meteo (``open-meteo.com``).

**For themes and add-ons:** each dashboard tile has its own template in ``manage/dashboard/tiles/``.
``manage/dashboard/dashboard.html`` only includes ``manage/dashboard/tiles.html``.
``manage/dashboard/revenue_tile.html`` is now ``manage/dashboard/tiles/revenue.html``. The tiles sit on a grid
(``manage/dashboard/grid.html``) that decides their position and width. A tile template therefore no longer has a
column (``col-*``) of its own. If a project overrides one of these templates, move its changes to the new templates.

Upgrading from 1.8 to 1.9
=========================

#. LFS 1.9 has no new migrations.
#. The management interface shows its help link without a setting.
#. The dashboard counts the orders in the states of LFS as open (submitted, paid, prepared, payment failed, payment
   flagged).

**For themes and add-ons:** ``LFS_DOCS`` defaults to ``"https://docs.django-lfs.com/"``. Set ``LFS_DOCS = ""`` to
hide the help link, or point it to an own copy of the documentation. If ``LFS_EXTRA_ORDER_STATES`` reuses a number of
the open states, the dashboard counts its orders under the state of LFS. Give own states numbers of 20 or higher, as
recommended for the setting.

Upgrading from 1.7 to 1.8
=========================

#. Run ``python manage.py migrate``. LFS 1.8 adds a table for voucher reservations (``voucher.0005``).
#. A voucher with a usage limit is now reserved for the cart for 30 minutes when the customer enters it.

**For themes and add-ons:** a payment module may start the payment in a view of its own instead of through
``process_payment``. It then calls ``lfs.voucher.utils.reserve_voucher(request)`` there before asking the provider.
It does not start the payment when the call returns ``False``. See
:doc:`/developer/howtos/how_to_add_own_payment_methods`. Do not release the reservation when the customer cancels the
payment. lfs-stripe 1.1.1 does this; update it together with LFS.

Upgrading from 1.6 to 1.7
=========================

Shop behaviour
--------------

#. A discount with a fixed amount for specific products is taken off each piece instead of once per cart line: value
   × quantity per line, at most the line's price. Check such discounts. For quantities above 1, cart and order totals
   become lower than before.
#. The cart no longer shows the block "Payment and shipping" (country, shipping and payment method). The customer
   chooses them in the checkout. The cart's total and VAT cover the goods only, with "plus shipping costs" below.
#. The checkout steps redirect to the cart when the customer has no cart or an empty one. "Check and pay" sends a
   customer with missing or incomplete addresses back to the addresses step. Existing customers whose saved address
   lacks a field required by the address form complete it once before they order.
#. Voucher numbers: after ten rejected numbers within an hour, the checkout rejects further numbers for that session.
   New voucher numbers have 10 letters by default (before 5). A shop with stored voucher options keeps its length;
   raise it under "Vouchers" > "Options".
#. Sessions stored before the upgrade can no longer be read. Logged-in customers have to log in again, and the filters
   and sorting they chose are reset. Carts are kept, as they are tied to the session key.
#. Registration checks passwords with ``AUTH_PASSWORD_VALIDATORS``. With Django's default validators (as
   ``startproject`` and lfs-starter set them up), new customers need a password that:

   * has at least 8 characters,
   * is not common,
   * is not only numeric,
   * is not similar to their e-mail address.

   Existing customers are not affected. Without validators, nothing changes.

**For themes and add-ons:** the settings, code and templates below need changes.

Settings
--------

#. LFS requires django-reviews 3.1. It lets visitors review only the models listed in the setting ``REVIEWS_MODELS``,
   and it asks the project whether an object may be reviewed. Add to the settings::

       REVIEWS_MODELS = ["catalog.product"]
       REVIEWS_IS_REVIEWABLE = "lfs.catalog.utils.is_reviewable"

   Without ``REVIEWS_MODELS``, every review page returns 404, and customers cannot review products. Without
   ``REVIEWS_IS_REVIEWABLE``, inactive products can be reviewed, and their review pages show them.

#. Remove ``SESSION_SERIALIZER = "lfs.core.pickle_serializer.PickleSerializer"`` from the settings. LFS now stores
   its sessions with Django's default JSON serializer, and ``lfs.core.pickle_serializer`` is gone. A pickled session
   could run code on the server if the ``SECRET_KEY`` became known. Code that read ``request.session["order"]`` as an
   order (e.g. a payment add-on) now gets the order's id.

#. Keep ``django.contrib.messages.middleware.MessageMiddleware`` in ``MIDDLEWARE`` and
   ``django.contrib.messages.context_processors.messages`` in the template context processors (see
   :doc:`installation`). The shop now shows its notices ("You have been logged in.", ...) with Django's messages
   framework.

Own code
--------

#. Code that used ``lfs.core.utils.set_message_cookie``, ``MessageHttpResponseRedirect``, ``set_message_to``,
   ``render_to_message_response`` or ``lfs_quote`` now calls ``messages.success(request, ...)`` (or ``error``,
   ``warning``) and returns a redirect instead.
#. Links or scripts that open ``/logout/``, ``/add-to-cart/``, ``/delete-cart-item/<id>/``, ``/refresh-cart/``,
   ``/add-accessory-to-cart/<id>/`` or ``/checkout/delete-voucher`` with GET must use POST with a CSRF token. GET
   returns 405.
#. The sorting (``set_sorting``) needs a CSRF token and keeps only values of ``SORTING_MAP``. Other values are
   ignored. The forms of the default theme already send both.
#. Add-ons that register a ``ProductTab`` pass the tab's view, ``view=MyTabView.as_view()``, instead of
   ``url_name=``. LFS serves the view under ``/manage/product/<id>/tabs/<key>/`` and checks the ``manage_shop``
   permission. The shop therefore no longer includes the add-on's URLs for the tab. ``url_name=`` still works with a
   ``DeprecationWarning`` and will be removed in LFS 2.0. ``ProductTab`` takes keyword arguments only. Releases of
   lfs-bulk-prices and lfs-samples that use ``view=`` require LFS 1.7.

Themes
------

A theme that overrides templates or scripts of the default theme (``lfs.theme``) has to compare them with the new
versions. The steps:

#. ``lfs/base.html``: render the messages instead of ``{% cookie_message %}``; the tag is gone. Render each message as
   an alert with the class ``shop-message``, so that ``main.js`` fades it out::

    {% for message in messages %}
      <div class="shop-message alert alert-{% if message.level == DEFAULT_MESSAGE_LEVELS.ERROR %}danger{% else %}{{ message.level_tag }}{% endif %} alert-dismissible fade show" role="alert">
        {{ message }}
        <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="{% trans 'Close' %}"></button>
      </div>
    {% endfor %}

   Replace the logout link with a POST form with ``{% csrf_token %}``. ``lfs/catalog/product_base.html`` no longer
   shows the message itself. Remove it there, or it shows twice.

#. ``lfs/cart/cart_inline.html``: remove the block "Payment and shipping". The context no longer has its countries,
   methods and costs, so a copy shows empty selects and zero costs. Replace the delete link of a cart line with a
   button with ``data-url``, which ``cart.js`` posts. A form inside ``#cart-form`` would be nested.

#. Product pages and own scripts: add to cart and add accessory to cart must use POST. A theme with its own
   ``product.js`` reads the URL of the added-to-cart page from the JSON response of add to cart (``{"url": ...}``,
   sent for ``Accept: application/json``) instead of ``response.url``.

#. ``lfs/cart/added_to_cart.html``: a configurable accessory gets a "Configure" link to its product page instead of
   the Add button. The view sends it there anyway. ``lfs/cart/added_to_cart_items.html`` shows an optional
   ``message`` (the stock limit).

#. ``reviews/review_preview.html``: add ``{% csrf_token %}`` to its form. Without it, submitting after a preview fails
   with 403.

#. Plain-text mail templates (``lfs/mail/*.txt``, including the subjects, and ``lfs/reviews/rating_mail.txt``): wrap
   them in ``{% autoescape off %}`` … ``{% endautoescape %}``. Otherwise names with ``&`` or quotes arrive as HTML
   entities.

#. ``lfs/reviews/rating_mail.html`` and ``.txt``: loop over ``order_items`` instead of ``order.items.all``, which lists
   deleted products. Put ``{{ site }}`` in front of the review links instead of ``http://{{ site.domain }}``.

#. HTML mails extend the new ``lfs/mail/base.html``, with the colours from ``lfs/mail/mail_colors.css``.
   ``npm run build:css`` generates it from ``_colors.scss``. Overridden mail templates keep their old look until they
   are moved to it.

   * Changed: ``contact_mail.html``, ``new_user_mail.html``, ``order_details.html``, ``order_paid_mail.html``,
     ``order_received_mail.html``, ``order_sent_mail.html``, ``review_added_mail.html``,
     ``lfs/reviews/rating_mail.html``, ``mail_html_footer.html`` (gets ``colors``), ``mail.css``.
   * New: ``base.html``, ``mail_html_header.html``, ``mail_colors.css``.

   ``order_details.html`` and ``.txt`` render the addresses through the new ``lfs/mail/_address.html`` and ``.txt``,
   which leave out empty fields.

#. ``lfs/checkout/thank_you_page.html`` shows the whole order. The items come from the new partial
   ``lfs/order/_order_items.html``, which ``lfs/customer/order.html`` uses too.

#. ``lfs/checkout/empty_page_checkout.html`` is no longer used. Delete the copy.

#. The carousel uses swiper 12, whose arrows are SVG icons. A theme with its own carousel styles should check them.
   The default theme sets ``--swiper-navigation-size`` and the offsets in ``_swiper.scss``.

#. ``lfs/checkout/voucher_inline.html``: the link that removes the voucher is now a
   ``<button type="button" data-url="{% url 'lfs_delete_voucher' %}" class="delete-voucher ...">``. The current
   ``checkout.js`` posts it with the CSRF token.

Upgrading from 1.5 to 1.6
=========================

**For themes and add-ons:** the default theme is part of LFS now, as the app ``lfs.theme`` at the start of
``LFS_APPS``. Its URLs are part of ``lfs.core.urls``.

#. Remove ``"lfs_theme"`` from ``INSTALLED_APPS`` and ``include("lfs_theme.urls")`` from the URLs, and uninstall the
   package lfs-theme. With both, Django stops at startup because the app label ``lfs_theme`` is taken twice.
#. Template and static paths stay the same (``lfs/...``, ``lfs_theme/...``). So do the template tag library
   ``lfs_theme_tags`` and the URL name ``lfs_theme_mobile_menu``. The templates of an own theme keep overriding them.
   A project that lists its apps itself instead of using ``*LFS_APPS`` adds ``"lfs.theme"`` if it wants the default
   theme.

Upgrading from 1.1 to 1.2
=========================

#. A product with variants but no chosen default variant now shows its first active variant by position, then by
   name, then by id. Where the variants have no name of their own, the shown variant may change once with the
   upgrade, and then stays. This also applies to the price on the product and category pages. Choose the default
   variant in the management where a particular one should be shown.
#. Manufacturer pages and the search sort by ``LFS_PRODUCTS_SORTING`` (by default ``effective_price``) until the
   customer chooses a sorting. Set ``LFS_PRODUCTS_SORTING = "name"`` for the old order.
#. Clear the cache after the upgrade. The keys of cached objects changed, and the old entries are no longer read.

**For themes and add-ons:**

* Remove ``"lfs.export"`` from ``INSTALLED_APPS`` if the settings list it. LFS 1.2 no longer has a product export,
  and the shop does not start with it. A project that uses ``*LFS_APPS`` has nothing to do. The tables ``export_*``
  stay in the database. Drop them when they are no longer needed.
* A theme may use one of the template tags or filters that 1.2 removes (see ``HISTORY.txt``, for instance
  ``product_navigation`` or ``get_price_net``). Copy it into the theme's own template tags.
* Recommended: let customers log in with their e-mail address in any case. List
  ``"lfs.customer.auth.EmailBackend"`` before ``"django.contrib.auth.backends.ModelBackend"`` in
  ``AUTHENTICATION_BACKENDS``, as the installation describes. Without it, customers log in with their username,
  exactly as typed.

Upgrading from 0.x to 1.0
=========================

LFS 1.0 needs Python 3.12 or newer and Django 5.2. It is an installable package with declared dependencies. The theme
and several add-ons are packages of their own.

#. Back up the database and try the upgrade on a copy first.

#. Install the new packages: ``django-lfs``, a theme (``lfs-theme`` or an own one), and the add-ons the shop uses,
   for example ``lfs-paypal`` or ``lfs-bulk-prices`` (see :ref:`the list of add-ons <installation_addons>`).
   Portlets, reviews, postal addresses, the contact form and order numbers now come from django-portlets 2,
   django-reviews 2, lfs-postal 1, lfs-contact 2 and lfs-order-numbers 2. django-lfs installs them.

#. Replace the list of LFS apps in ``INSTALLED_APPS`` with ``*LFS_APPS`` from ``lfs.settings``. Put the theme before
   it and the add-ons after it. Compare the result with the old list. Apps added by the project stay.

#. Remove the LFS settings that match the defaults (price calculators, units, criteria, order number generator).
   ``lfs.settings.DEFAULTS`` lists them. Keep only those that were changed.

#. Update the Django settings that changed with Django 5.2 and LFS 1.0:

   * ``SESSION_SERIALIZER = "lfs.core.pickle_serializer.PickleSerializer"`` (Django no longer ships a pickle
     serializer).
   * ``CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"`` and ``CRISPY_TEMPLATE_PACK = "bootstrap5"``.
   * URLs with ``path()`` instead of ``url()``. The theme needs ``path("theme/", include("lfs_theme.urls"))``, the
     captcha ``path("captcha/", include("captcha.urls"))``.

   :doc:`installation` shows the complete settings and URLs.

#. Set the settings that the add-ons need in their new versions. Each add-on's README lists them.

#. Run ``python manage.py migrate``. Migrations no longer depend on the shop's settings.

#. Check the shop on the copy before switching: prices, shipping costs, the checkout with every payment method, the
   order mails and the management interface.

**For themes and add-ons:**

* Review the templates that override LFS templates, above all those of the management interface. It has been
  rewritten with Bootstrap 5 and htmx.
* The URL name ``lfs_manage_product`` no longer exists. A template that still uses
  ``{% url 'lfs_manage_product' product.id %}`` raises ``NoReverseMatch``. An example is a theme's
  ``lfs/customer/order.html`` with links to the management for superusers. Link to a product in the management with
  ``{% url 'lfs_manage_product_data' product.id %}``, the product's Data tab (``product/<id>/data/`` in the
  management).

Upgrading from 0.7.x to 0.8.x
=============================

**For themes and add-ons:** this is not a full list of changes, but it describes the most important ones.

* The currency template tag now always returns HTML, e.g. ``<span class="money">Fr. 999</span>``. Before, it
  returned HTML only for negative values.
* In text e-mail templates (``lfs_theme/templates/lfs/mail/order_details.txt``), the template tag ``currency_text``
  replaces the currency template tag. It never returns HTML.
* ``lfs/base.html`` has a slightly different structure for the footer and colophon sections. These elements had an
  incorrect width in the previous layout. The HTML elements ``div.colophon-inner`` and ``div.footer-inner`` were
  added, both with ``padding: 10px`` set in ``main.css``. ``padding: 10px`` was removed from ``#footer .container``
  and ``#colophon .container`` in ``main.css``.
* The method ``update_editor`` in ``lfs_tinymce.js`` was changed and requires TinyMCE 3.5.8, which is now used. The
  references to TinyMCE were changed in ``base.html`` and ``lfs_tinymce.js``.
* The filter portlet now allows filtering by manufacturer. Its template
  ``lfs_theme/templates/lfs/portlets/filter.html`` therefore got a section for the manufacturer filter.
* Small change in ``lfs/templates/manage/product/product.html``: the filter input element lost ``onkeypress`` in
  favour of the CSS class ``disable-enter-key``. ``lfs.manage.js`` got an event handler for ``disable-enter-key``.
* The new order state ``PREPARED`` marks orders as ready to be shipped.
* A new signal and setting allow extra order states. The signal is ``order_state_changed``, the setting
  ``LFS_EXTRA_ORDER_STATES``. New states should start with id 20 or higher to avoid conflicts with the built-in
  states.
* Use ``SHOP`` instead of ``shop`` in ``lfs/shop/shop.html``.
* Property groups got a position column and can be sorted with drag & drop in the management interface. This changed
  ``lfs.manage.js`` and the management template for property groups.
* The new setting ``LFS_CHECKOUT_NOT_REQUIRED_ADDRESS`` sets which address is not required on the checkout page. This
  changed the template ``one_page_checkout.html``, ``lfs.js`` and the form ``OnePageCheckout``.
* ``lfs.manage.js`` was refactored and no longer uses ``live``. ``manage/export/export.html``,
  ``manage/export/export_inline.html``, ``manage/manufacturers/manufacturer.html`` and
  ``manage/manufacturers/manufacturer_inline.html`` now use ``data-url`` instead of just ``data``, and
  ``elem.data('something')`` in JavaScript.
* ``<div id="portlets-dialog" title="{% trans "Portlets dialog" %}"></div>`` was added to ``base.html``. It allows
  inserting images into TinyMCE within the portlets dialog (with changes to ``lfs.manage.js`` for the portlets
  dialog).
* Templates got some SEO-related attributes, and variants got canonical tags.
* The return values of ``category_products`` and ``category_categories`` in ``catalog/views.py`` changed. They now
  contain pagination data for the main template (SEO optimization with ``rel="next/prev"``; template
  ``lfs/catalog/category_base.html``).
* Ajax calls now return the mimetype ``application/json``. This requires changes in the JavaScript Ajax calls:
  ``lfs.js``, ``lfs.manage.js``, ``lfs_tinymce.js``, ``manage/product/attachments.html`` (!)
* The JavaScript code moved from ``manage/product/images.html`` to ``lfs.manage.product.js``. It now uses proper
  mimetypes in responses.

Older versions
==============

* From 0.9 to 0.10 and higher: LFS uses Django's migrations. Back up the database, install the new version and run
  ``migrate``.
* From 0.5–0.8: upgrade to 0.9 first with its command ``lfs_migrate``, then continue as above.
