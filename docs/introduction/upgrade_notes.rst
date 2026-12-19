.. index:: Upgrade notes

=============
Upgrade notes
=============

This page describes the changes you should know about when upgrading LFS to a newer version. The full list of
changes is in the :doc:`release_notes`.

Upgrading from 1.19 to 2.0
==========================

#. LFS rounds amounts to cents when it calculates them, not only when it shows them (see :doc:`/developer/money`): the
   unit price, each line, shipping, payment, each discount and the voucher, half up; totals and the tax of an order are
   the sums of these rounded amounts. Amounts of new orders can therefore differ by a cent from what 1.19 calculated
   for the same cart, for example with net prices, percentage vouchers and discounts, fractional quantities or packing
   units. Orders placed before the upgrade keep their stored amounts and are shown as before.
#. Amounts are ``Decimal``, rounded to cents (see :doc:`/developer/money`): the prices of ``Product`` and of the
   price calculators, ``CartItem.get_price_gross``, ``get_price_net``, ``get_tax`` and ``get_product_price_gross``,
   the totals of ``Cart`` and ``Cart.get_order_data`` (with its dictionaries of shipping and payment costs, voucher
   and discounts), the results of ``lfs.shipping.utils.get_shipping_costs`` and
   ``lfs.payment.utils.get_payment_costs`` and the prices and taxes of ``Discount``, ``Voucher`` and
   ``ShippingMethod``. Tax rates (``Product.get_tax_rate``) are ``Decimal`` percentages. The net price of a line,
   shipping, payment, discount or voucher is always its gross price minus its tax. Code of your own that adds or
   multiplies these amounts with floats fails with ``TypeError``, and a comparison with a float such as ``price ==
   0.3`` is false: calculate with ``Decimal`` (``lfs.core.money.to_decimal``, ``round_money``). Tests that expect
   floats or unrounded amounts need the rounded ``Decimal`` ones.
#. Prices, tax rates and quantities are stored as ``Decimal`` (``DecimalField``, see :doc:`/developer/money`):
   amounts with two decimal places, tax rates with two, quantities with six. ``python manage.py migrate`` converts
   them; back up the database first, as before every upgrade.

   * **Orders** keep the cents they were shown and charged with: every amount of an order and its items is converted
     from the stored float as the shop showed it (``881.2849999999999`` was shown and paid as 881.28 and stays
     881.28). Old orders are not calculated again.
   * **Products, shipping, payment, vouchers, discounts, price criteria and tax rates** are converted by the database.
     Before, the migration checks that every value fits its new field without rounding. If one does not, for example
     a price with three decimal places, it stops and names the field and the IDs, such as ``catalog.Product.price:
     1 value has more decimal places than 2 ... (ids 7)``. Correct these values (with LFS 1.19 in the management
     interface, or in the database) and run ``migrate`` again; nothing has been changed until then.
   * Base price amounts with more than six decimal places (``0.4681647`` packages per m²) are rounded to six; the base
     price changes by less than a millionth.
   * Cart items with a quantity no field can hold (more than 999,999,999, as left by bots) are deleted.

   The conversion takes seconds: a copy of a shop with 20,289 orders, 59,747 order items, 179,327 cart items and 6,899
   products took about 10 seconds for these migrations (6 of them for the orders) on PostgreSQL 17.

   Code that assigns a float to one of these fields and calculates with the unsaved object fails with ``TypeError``;
   assign ``Decimal`` amounts. Aggregates such as ``Sum("price")`` return ``Decimal``. Weight, height, length and
   width stay floats.
#. The order items store the net price and the tax of one unit from the cart item (``CartItem.get_product_price_net``
   and ``get_product_tax``), rounded and including the prices of the chosen options of a configurable product.
   Before, they were the unrounded amounts of the product without its options.
#. Price calculators and shipping price calculators return ``Decimal`` amounts rounded to cents; the base class
   ``lfs.plugins.PriceCalculator`` calculates the net, gross, sale and base prices from ``get_price`` by the rounding
   rule, so ``GrossPriceCalculator`` and ``NetPriceCalculator`` only say whether the price includes tax. Product
   pages and lists show the rounded prices, the same unit price as the cart. A calculator of your own that returns
   floats keeps working in 2.0: LFS converts the value where it calls the calculator and emits a
   ``DeprecationWarning`` that names it. Change it to return ``Decimal`` before 2.1, which will refuse floats. This
   concerns lfs-bulk-prices and shipping calculators written for a shop.
#. The amounts of a cart item are calculated once per request and stored state of the item (its amount and
   modification date). Code that changes a product's price or tax within a request and then asks the same cart item
   again gets the amounts calculated first (see :doc:`/developer/money`).
#. ``Product.get_clean_quantity_value`` returns a ``Decimal`` with six decimal places (``Decimal("2.000000")``), not
   a float or int. Code that formats it with ``%d`` or compares its text needs the filter ``quantity`` or
   ``int(...)``.
#. The JSON-LD offer of the product page shows the gross price, also for products whose prices are net. A theme that
   overrides ``lfs/catalog/products/product_inline.html`` and takes the offer price from ``get_price`` or
   ``get_for_sale_price`` shows the net price for them: use ``{% offer_price product %}`` of ``lfs_seo_tags``.
#. The analytics snapshots (``cart_items_to_tracking_snapshot``, ``order_to_tracking_snapshot``) still contain
   numbers, now the floats of the rounded amounts; the value of a cart is the sum of its rounded lines.

Upgrading from 1.19.3 to 1.19.4
===============================

#. A new migration makes the title of a product attachment 100 characters long instead of 60: run ``python
   manage.py migrate``. Then run ``clean_file_titles`` again, first with ``--dry-run``, so that it completes the
   titles it cut at 60 characters before: ``python manage.py clean_file_titles --dry-run`` and ``python manage.py
   clean_file_titles``.
#. A variant for sale without a for sale price of its own costs the for sale price entered at its product. Before,
   it cost the for sale price of the product's default variant if that one had its own; check such variants if you
   relied on that.

Upgrading from 1.19.2 to 1.19.3
===============================

#. ``clean_file_titles`` also completes the titles of static block files and product attachments that were cut to 50
   characters when they were stored (``MW_Bauplan_20`` gives ``MW Bauplan 2021``). Run it again after upgrading,
   first with ``--dry-run`` to see what would change: ``python manage.py clean_file_titles --dry-run`` and ``python
   manage.py clean_file_titles``.

Upgrading from 1.19.1 to 1.19.2
===============================

#. The dashboard tile ``Out of stock`` lists the products and variants out of stock and is two columns wide and two
   rows high by default, ``Quick links`` two rows high. A dashboard a user has customized keeps its layout, with
   ``Out of stock`` in its old size of one cell; the user can make it larger in the customize mode (see
   :ref:`dashboard_management`), or restore the default layout with ``Default``.
#. Inactive products and variants no longer count as out of stock: in the tile ``Out of stock``, the greeting and the
   product list's filter ``Out of stock`` (as before for ``Low stock``). ``lfs.catalog.stock.get_low_stock`` names a
   variant with its options and returns 8 products by default instead of 10.

Upgrading from 1.18.5 to 1.19.0
===============================

#. The management has one width rule (see :ref:`api_manage_widths`). A theme or add-on that overrides a management
   page with a list on the left should use ``col-12 lfs-sidebar`` on its ``<aside>`` and ``col-12 col-md`` on its
   ``<main>`` instead of ``col-md-3`` and ``col-md-9``; with the old classes the page keeps the old widths. One that
   overrides the Data tab of a page, static block, category, manufacturer, property or product
   (``manage/pages/tabs/_data.html``, ``manage/static_blocks/tabs/_data.html``,
   ``manage/categories/tabs/_data.html``, ``manage/manufacturers/tabs/_data.html``,
   ``manage/properties/property.html``, ``manage/products/tabs/_data.html``), the vouchers
   (``manage/voucher/tabs/_vouchers.html``), a review (``manage/reviews/tabs/_data.html``) or the snippet
   ``manage/snippets/form_field.html`` should add the class ``lfs-form-width`` to its form, and show a variant's
   inherited value with ``manage/snippets/inherited_value.html`` under the field. Nothing changes in the shop.
#. Deleting a category with sub categories in the management interface moves them up one level by default, under
   the parent of the deleted category; before, they always moved to the top level. The delete dialog now asks
   whether to move them or to delete them as well. Nothing changes for categories without sub categories.
#. Deleting a product now deletes its variants as well (migration ``catalog.0024`` changes only what Django does on
   delete, not the database). Variants that deleting a product left behind before stay until you remove them: run
   ``python manage.py cleanup_orphaned_variants --dry-run`` to list them and ``python manage.py
   cleanup_orphaned_variants`` to delete them, with their images and attachments. Code that deletes a product to
   detach its variants should set ``parent`` of the variants to another product first.
#. The Prices tab of shipping and payment methods stores nothing before ``Save``: ``Add Price`` adds a row on the
   page, the trash button marks a price for removal, and the buttons ``Update Prices`` and ``Delete Selected`` are
   gone. Tell your shop managers. A theme or add-on that overrides ``manage/shipping_methods/tabs/_prices.html`` or
   ``manage/payment_methods/tabs/_prices.html`` must follow the new form, which both include from
   ``manage/method_prices/prices_tab.html``: the views no longer accept ``add_price`` and ``action``, but read
   ``price-<id>`` and ``priority-<id>`` of each stored price, ``remove_price`` (the ids of the prices to delete) and
   ``new_price`` and ``new_priority`` (in pairs) of the new ones. Their context has ``price_rows`` instead of
   ``prices``.
#. Deleting a shipping or payment method, one of their prices, a discount or a customer tax now deletes its criteria
   as well. Criteria that such deletions left behind before stay until you remove them: run ``python manage.py
   cleanup_orphaned_criteria --dry-run`` to count them and ``python manage.py cleanup_orphaned_criteria`` to delete
   them. They have no effect in the shop.
#. Saving the criteria of a price in its dialog on the Prices tab no longer loads the tab again: the answer replaces
   only the criteria beside the price, so price changes not saved yet stay. A theme or add-on that overrides
   ``manage/method_prices/price_row.html`` or ``manage/criteria/criteria_modal.html`` must follow: the row includes
   the criteria from ``manage/method_prices/price_criteria.html`` (its ``id`` ``price-criteria-<id>`` is the target),
   and the views ``lfs_manage_save_shipping_price_criteria`` and ``lfs_manage_save_payment_price_criteria`` answer an
   htmx request with ``manage/method_prices/price_criteria_saved.html`` instead of ``HX-Redirect``.
#. The meta title of categories and manufacturers is no longer required, and a product's meta title holds up to 100
   characters instead of 80 (migrations ``catalog.0026`` and ``manufacturer.0005`` change no stored values). When a
   meta title is empty, ``get_meta_title()`` of a product, category or manufacturer returns the name. The SEO tabs of
   the three include ``manage/snippets/seo_tab.html``; a theme or add-on that overrides
   ``manage/products/tabs/_seo.html``, ``manage/categories/tabs/_seo.html`` or
   ``manage/manufacturers/tabs/_seo.html`` should do the same. The product's ``SEOForm`` no longer has a crispy
   ``helper``.
#. The buttons that open the shop from the management are called ``View in shop`` and open a new tab; the static
   block's preview is called ``Preview``. Tell your shop managers. A theme or add-on that overrides the header of a
   management page (for example ``manage/static_blocks/static_block.html``) should write its htmx actions as
   ``<button type="button">`` instead of ``<a>``, so they can be reached with the keyboard, and open the shop with
   ``target="_blank" rel="noopener"``.
#. The texts of the management have the translation context ``manage`` (``{% translate "…" context "manage" %}``,
   ``pgettext("manage", …)``), so only django-lfs's catalog translates them and a theme can no longer change their
   wording. A theme or add-on that overrides a management template should give the texts it keeps from LFS the same
   context; without it, they are translated only where its own catalog or another app's catalog has them. A project
   that translates management texts in its own catalog must add ``msgctxt "manage"`` to those entries. Several
   English texts changed with the glossary (``Add Shipping Method`` is ``Add shipping method``, ``… has been
   created.`` is ``… has been added.``, ``Preferences`` is ``Shop settings``); update own translations and tests that
   look for them. The criteria types in ``LFS_CRITERIA`` use ``pgettext_lazy("manage", …)``; a project that sets
   ``LFS_CRITERIA`` itself keeps its own labels and should do the same. Tell your shop managers about the German
   terms: ``Versandart``, ``Zahlungsart``, ``Produktsteuer``, ``Kundensteuer``, ``Shop-Einstellungen``,
   ``Werkzeuge`` and ``Gutscheingruppen``.
#. Products whose category variant is ``Variant with the cheapest price`` (before ``Cheapest price``) or ``Variant
   with the cheapest base price`` (before ``Cheapest base price``) and that have no default variant checked
   (``Automatic``) now open with that variant on the product page, from everywhere: categories, the search, search
   engines and links to the product's own URL. Adding the product to the cart and sorting by price take that variant too. Check
   a variant in the column ``Default`` where the product page should keep opening with another one.
#. The Variants tab no longer offers single variants as category variant; migration ``catalog.0028`` sets
   ``Default variant`` on every product that had one, whether the variant is active, inactive or gone (an inactive
   one was shown on category pages before). Where a certain variant should be shown, check it in the column
   ``Default`` of the Variants tab. ``Product.get_variant_for_category`` takes any value other than the four
   settings as ``Default variant``. ``Product.get_cheapest_variant()`` and ``get_cheapest_variant_by_base_price()``
   no longer take a request: they compare the net prices without customer taxes, the same for every visitor, since
   the result is cached; code that passes a request must drop it.
#. The management pages have a common header, the tag ``page_header`` of ``lfs_manage_tags`` (see
   :ref:`api_page_header`), and their browser title comes from the block ``title``, which ends with ``" – "``;
   ``manage/base.html`` adds ``LFS``. A theme or add-on that overrides a management page (an object page, a list or
   a ``no_*.html`` empty page) should use the tag and the snippet ``manage/snippets/empty_state.html`` too, and end
   its block ``title`` with ``" – "``: a block ``title`` of its own without it now runs into ``LFS``. The header
   actions keep the ``id`` ``site-actions``; the breadcrumb is an ``<h1>`` with ``<span>`` or ``<a>`` items instead
   of a ``<nav>`` with an ``<ol>``, and the categories' ``Actions`` menu and the buttons ``All Orders``, ``All
   Customers``, ``All Carts`` and ``All Reviews`` are gone; update tests that look for them.
#. The main menu of ``manage/base.html`` is built from ``lfs.manage.menu`` and grouped anew: ``Catalog``, ``Sales``,
   ``Marketing``, ``Content``, ``Shop`` and ``System``, each sorted alphabetically. Tell your shop managers where
   manufacturers, images, properties, reviews and rating mails are now. A theme that overrides ``manage/base.html``
   should take over the menu loop, the block ``title`` with ``LFS`` after it and the messages of
   ``manage/snippets/messages.html``, which use the class ``lfs-message`` (below the header) instead of
   ``position-fixed top-0``.
#. The lists of the management show 50 entries a page and can be ordered by their column headers; rows no longer
   have a delete button (carts, reviews, products): tell your shop managers that they delete an entry on its page. A
   theme or add-on that overrides a list or row template of the management should take over the headers
   (``manage/snippets/sortable_header.html``), the formats of ``lfs_manage_tags`` (``short_datetime``,
   ``short_date``, ``currency``, ``percent``, ``quantity``, ``or_dash``, ``active_badge``) and the ``aria-label`` of
   its icon buttons, and give the column ``Total`` to the order list (``manage/orders/_order_rows.html`` has six
   columns now). The views ``SetCustomerOrderingView`` and ``SetReviewOrderingView`` keep their URLs; the functions
   ``get_customer_ordering`` and ``get_review_ordering`` and the methods ``get_ordering`` of the customer and review
   filter services are gone, use ``CUSTOMER_ORDERING`` and ``REVIEW_ORDERING`` (``lfs.manage.list_ordering``).
#. ``str()`` of a tax is the rate in the active language, ``19 %`` (with a no-break space), instead of ``19.0%``.
   Code that parses it should read ``rate`` instead.
#. The order filter (``lfs.order.filters.filter_orders``) finds an order by its number too: ``name`` matches the
   customer's names or the order number.
#. The delete dialogs of the management extend ``manage/snippets/delete_dialog.html``, and the other dialogs render
   their buttons with ``manage/snippets/dialog_buttons.html`` (see :ref:`api_dialogs`): ``Cancel`` stands on the
   left, the primary button on the right and says what it does. A theme or add-on that overrides a delete dialog
   (``manage/*/delete_*.html``, ``manage/images/delete_images_confirm.html``) should extend the snippet; its form
   now has the id ``delete-dialog-form``, so inputs outside it (such as the choice for the sub categories of a
   category) need ``form="delete-dialog-form"``. The images list opens its delete dialog in the large modal like all
   others. Several button texts changed: the dialogs say ``Add Voucher Group`` instead of ``Save``, ``Save criteria``
   in the criteria of a price, ``Save and move`` when products change their manufacturer, ``Add portlet`` and
   ``Apply changes`` in the portlet dialogs, and ``Delete notification`` and ``Delete selected vouchers`` instead of
   ``Delete``; the product filter says ``Apply`` instead of ``Search``. Update tests that look for them.
#. The small modal ``manage/snippets/modals/modal-sm.html`` (``#lfs-modal-sm`` with ``#modal-body-sm``) is gone. A
   template of a theme or add-on that includes it fails with ``TemplateDoesNotExist``: remove the include, and load
   its dialogs into the large modal (``hx-target="#modal-body-lg"``).
#. A list whose filter matches nothing shows ``manage/snippets/empty_state.html`` with ``reset_url``; a theme or
   add-on that overrides a list template of orders, customers, carts, reviews or products should do the same. Some
   texts changed: ``Reset Filters`` is ``Reset filters``, the colour mode ``System`` is ``Auto``, the label of the
   products' name filter is ``Filter by name``, and the title of adding a sub category is ``Add subcategory to
   “…”``. Update own translations and tests that look for them.
#. A default variant that is inactive is passed over by the shop, which shows the first deliverable active variant
   instead, as without a default variant; before, the product page preselected the inactive variant and showed its
   price, though it could not be put into the cart. The Variants tab of a product no longer saves an inactive variant
   as default variant and warns about one saved before; choose ``Automatic`` (before ``None (first deliverable
   variant)``) or an active variant there. Code that reads ``Product.default_variant`` directly instead of
   ``get_default_variant()`` should check ``active`` itself.
#. New products start with the category variant ``Cheapest prices`` (migration ``catalog.0027`` changes only the
   model default, no stored values), so category pages show a product with variants "from" its cheapest price and
   base price. Existing products keep their setting; set ``Cheapest prices`` on the Variants tab of older products
   where you want the same. Code and tests that create a product and expect the default variant on category pages
   should set ``category_variant`` explicitly.
#. The global images moved in the menu from ``Catalog`` to ``Content`` and work like a product's images: the trash
   button of an image marks it, ``Select all`` marks all, and ``Save`` opens the delete dialog, which names the texts
   that still show them. The upload sits below the list; the upload tab and its URL ``manage/images/upload/``
   (``lfs_manage_images_upload``) are gone, and the view ``lfs_manage_images_add`` answers with a redirect to the list
   and messages instead of JSON. Tell your shop managers. A theme or add-on that overrides
   ``manage/images/tabs/_list.html``, ``_image_cards.html`` or ``_upload.html`` must move to
   ``manage/images/_list.html`` and ``manage/images/_image_cards.html``; the upload form of the list and of a
   product's Images tab is ``manage/snippets/upload_images.html``.
#. Where saving deletes the marked objects, the management says ``Delete`` and ``Will be deleted`` instead of
   ``Remove`` and ``Will be removed``: the files of products and static blocks (their dialog says ``Save and delete``),
   portlets, prices of shipping and payment methods, units, property options and criteria (``Delete criterion``).
   ``Remove`` stays where only a link or an assignment goes away. The criteria operators say ``Less than or equal
   to`` and ``Greater than or equal to`` and have the context ``manage`` (German ``Kleiner oder gleich``, ``Größer
   oder gleich``, ``Gleich``, ``Enthält``). The English texts of the management are in sentence case (``Add
   product``, ``Delete static block``, ``Start date``, ``Topsellers``), and the portlet types are called ``Average
   rating``, ``Delivery time``, ``Recent products``, ``Related products``, ``Topsellers`` and ``For sale``. Update
   own translations and tests that look for them.
#. The forms of the management set their labels, help texts and the error for a slug that is already taken
   themselves, with the context ``manage``, instead of taking them from the models; the models are unchanged. A
   project that translates a model's field in its own catalog (``verbose_name``) no longer changes the management
   that way; translate the management's text with ``msgctxt "manage"`` instead. An add-on whose management forms
   should not follow the theme should do the same (``Meta.labels`` with ``pgettext_lazy("manage", …)``). Some labels
   changed: ``Product type`` (before ``Subtype`` and ``Type``), ``Manufacturer SKU``, ``Sender email``,
   ``Notification emails``, ``Confirm terms and conditions``, ``Amount per packing unit``, ``Active packing unit``,
   ``Last order number``, and in German ``Meta-Titel``, ``Meta-Beschreibung`` and ``Meta-Keywords``; update tests
   that look for them and tell your shop managers.
#. The choices of the management's forms (product types, price calculators, templates, order states, ...) have the
   context ``manage`` as well. LFS's defaults of ``LFS_PRICE_CALCULATORS``, ``LFS_SHIPPING_METHOD_PRICE_CALCULATORS``,
   ``CATEGORY_TEMPLATES`` and ``PRODUCT_TEMPLATES`` name their entries with ``pgettext_lazy("manage", …)``; a project
   that sets these settings itself keeps its own names and should give them the same context. A project that
   translates such a choice in its own catalog without context no longer changes the management; translate it with
   ``msgctxt "manage"`` instead. The management names the order states itself: use the template filter
   ``order_state`` of ``lfs_manage_tags`` instead of ``get_state_display`` in management templates of an add-on.
   ``Payment Failed`` and ``Payment Flagged`` are ``Payment failed`` and ``Payment flagged`` in the English
   management; update tests that look for them.
#. The template tag ``{% tabs %}`` and its template ``lfs/shop/tabs.html`` are gone. A theme that calls ``{% tabs %}``
   shows the same links with ``{% actions Tabs %}`` and a loop over ``actions`` (see
   :ref:`how_to_add_own_action_groups`); mark the link of the current page in the theme itself. The action group
   ``Tabs`` and its actions stay in an existing shop: delete them in ``Shop / Actions`` and in the Django shell
   (``ActionGroup.objects.filter(name="Tabs").delete()``), or keep the group for a menu of your theme. New shops no
   longer get it from ``lfs_init``.
#. A file uploaded to a static block or a product gets a readable title (``MW_Bauplan_2021.pdf`` gives ``MW Bauplan
   2021``) instead of its file name; before, the title was the file name. To give the files uploaded before the same
   title, run ``python manage.py clean_file_titles --dry-run`` to see what would change and ``python manage.py
   clean_file_titles`` to save it. Titles written by hand stay as they are. A theme or add-on that overrides
   ``manage/static_blocks/tabs/_files.html`` or ``manage/products/tabs/_attachments.html`` should include
   ``manage/snippets/sortable_files.html``: both tabs post ``action=update`` (the Files tab before ``update``) and
   save the ``description-<id>`` of each file too.

Upgrading from 1.18.4 to 1.18.5
===============================

#. A shop with its own ``lfs/shop/robots.txt`` that disallows everything but a few paths, as the default theme's
   does, should add ``Allow: /reviews/add/``: search engines then fetch the review form, see its ``noindex`` and drop
   the review form's URLs from their index. A theme with its own ``reviews/review_form.html`` or
   ``reviews/review_preview.html`` should add ``{% block head %}<meta name="robots" content="noindex">{% endblock %}``
   to them.

Upgrading from 1.18.3 to 1.18.4
===============================

#. The cookie ``cookie-consent`` stores a decision only for the categories the shop offered when the visitor chose:
   in a shop that offers only analytics, a new choice has no key ``advertising``. Code that reads the cookie itself
   should treat a missing category as declined, or read ``window.lfsConsent`` or the event ``lfs:consent-changed``,
   which still carry both categories. Templates, ids, the classes ``lcc-*`` and the tag ``{% cookie_banner %}`` are
   unchanged.
#. A theme that overrides ``lfs/base.html`` but keeps the default theme's scripts should add
   ``data-request-error="{% trans 'The request failed. Please try again.' %}"`` to its ``<body>``: the scripts show
   this text when a request fails. Without it they show nothing, as before.
#. Own scripts that call ``postJson`` of the default theme's ``main.js`` get an exception for an error answer of the
   server (status 4xx or 5xx) instead of the answer read as JSON, which failed for an HTML error page anyway.
#. Two new system checks stop a shop at start that still uses the former package lfs-contact: ``lfs.contact.E001``
   when ``"lfs_contact"`` is in ``INSTALLED_APPS``, and ``lfs.contact.E002`` when ``LFS_CONTACT_FORM`` cannot be
   imported or is no subclass of ``lfs.contact.forms.ContactForm`` (such a form has no protection against bots).
   Remove ``"lfs_contact"`` from ``INSTALLED_APPS`` and lfs-contact from your requirements, and let your own form
   subclass ``lfs.contact.forms.ContactForm``.
#. A ``sitemap`` class in ``LFS_SITEMAPS`` that cannot be imported stops the shop at start with
   ``ImproperlyConfigured``, which names the setting; before, LFS used its default sitemap instead. Correct the path
   or remove the entry.
#. The root page of the pages, whose portlets all pages inherit, is the page with the empty slug, no longer the page
   with the id 1. ``lfs_init`` creates it so, and the management cannot change its slug. If the root page of your
   shop has another slug, give it the empty one, e.g. in ``python manage.py shell``:
   ``Page.objects.filter(pk=1).update(slug="")`` (``from lfs.page.models import Page``); otherwise it shows as an
   ordinary page. Tests that create a page with the id 1 only to avoid a server error of the pages no longer need
   it.

Upgrading from 1.18.2 to 1.18.3
===============================

#. Check that the shop has ``Notification email addresses`` (shop preferences): without one the contact form now
   sends no message, logs an error and asks the visitor to contact the shop another way, instead of showing "sent"
   and dropping the message. A theme that overrides ``lfs/contact/contact_form.html`` shows this as an error of the
   form, as the refusal of bots.
#. Own code that calls ``RatingMailService.send_rating_mails_batch`` gets a ``RatingMailBatchResult`` with ``sent``
   (the orders mailed) and ``failed`` (the number of mails that failed) instead of the list of mailed orders;
   ``send_rating_mail`` returns ``False`` for an order another run is mailing or has mailed.
#. "Accept all" of the cookie banner accepts every category the shop offers, read from the list the tag
   ``{% cookie_banner %}`` renders after the banner (``<script id="lcc-categories">``), no longer from the switches
   of the settings dialog. A shop that renders the banner with ``{% cookie_banner %}`` needs no change, also when it
   overrides ``cookie_banner.html`` or ``cookie_modal.html``. A shop that includes the banner template directly
   instead should use the tag; without the list, "Accept all" still reads the dialog's switches as before.

Upgrading from 1.18.1 to 1.18.2
===============================

#. The contact mail to the shop now comes from the shop's sender address (``From e-mail address`` in the shop's
   settings, as the other mails of LFS); the visitor's address is its ``Reply-To``, so answering still goes to the
   visitor. A mailbox rule or filter that sorts contact mails by the visitor's ``From`` address must use the
   ``Reply-To`` header or the subject (``[<shop> contact form] …``) instead.
#. The switches of the cookie settings dialog (``lfs_cookie_consent/cookie_categories.html``) are now
   ``<button type="button" role="switch" aria-checked="…">`` elements instead of ``<div>``, so they can be used with
   the keyboard. A theme that overrides ``lfs_cookie_consent/cookie_modal.html`` and includes
   ``cookie_categories.html`` gets them without changes. A theme that writes the switches into its own
   ``cookie_modal.html`` should include ``lfs_cookie_consent/cookie_categories.html`` instead, or change each switch
   to such a button, labelled by its category (``aria-labelledby``), with the necessary switch ``disabled``. The ids
   (``lcc-analytics-toggle``, ``lcc-advertising-toggle``), the classes ``lcc-*``, the cookie and the event
   ``lfs:consent-changed`` are unchanged; CSS that styles ``.lcc-toggle`` should reset the button's ``border`` and
   ``padding``.

Upgrading from 1.18.0 to 1.18.1
===============================

Nothing to do but upgrade. 1.18.1 adds the templates and static files of the cookie consent banner, which the
package of 1.18.0 was missing.

Upgrading from 1.17 to 1.18.0
=============================

#. ``lfs.settings`` provides the Django settings every LFS project needs as named constants:
   ``LFS_AUTHENTICATION_BACKENDS``, ``LFS_CONTEXT_PROCESSORS``, ``LFS_STATICFILES_FINDERS``,
   ``LFS_DEFAULT_AUTO_FIELD``, ``LFS_CRISPY_ALLOWED_TEMPLATE_PACKS``, ``LFS_CRISPY_TEMPLATE_PACK``,
   ``LFS_REVIEWS_MODELS`` and ``LFS_REVIEWS_IS_REVIEWABLE``. A project may import them instead of keeping its own
   copies, for example ``AUTHENTICATION_BACKENDS = LFS_AUTHENTICATION_BACKENDS``, as :doc:`installation` shows. This
   is optional: settings with the values written out keep working.
#. lfs-starter, the template project for a new shop, is no longer maintained; :doc:`installation` now describes the
   Django project a shop needs, built from these constants. A shop that started from lfs-starter is not affected: its
   project is its own, nothing in LFS depends on lfs-starter, and you update django-lfs in it as before. If you like,
   switch its settings to the constants: in ``project/settings.py``, set ``AUTHENTICATION_BACKENDS``,
   ``STATICFILES_FINDERS``, ``DEFAULT_AUTO_FIELD``, ``CRISPY_ALLOWED_TEMPLATE_PACKS``, ``CRISPY_TEMPLATE_PACK``,
   ``REVIEWS_MODELS`` and ``REVIEWS_IS_REVIEWABLE`` to the constant with ``LFS_`` in front of its name (e.g.
   ``AUTHENTICATION_BACKENDS = LFS_AUTHENTICATION_BACKENDS``), and the context processors in ``TEMPLATES`` to
   ``[*LFS_CONTEXT_PROCESSORS, "django.template.context_processors.debug"]`` (lfs-starter also lists the debug
   processor). The values are the same, so nothing changes in the shop.
#. The setting ``SOLR_ENABLED`` is gone; remove it from your settings if it is there. LFS no longer supports Solr.
#. LFS reads its own settings when it uses them, with the defaults in ``lfs.settings.DEFAULTS``. Shops need not
   change anything: the setting names stay, and so do the names in the apps' settings modules that add-ons and
   themes import (``lfs.addresses.settings.INVOICE_ADDRESS_FORM``, ``lfs.checkout.settings.ONE_PAGE_CHECKOUT_FORM``,
   ``lfs.catalog.settings.THUMBNAIL_SIZES``, ...). New code reads a setting with ``lfs.settings.lfs_setting()``.
#. LFS no longer installs django-compressor and no longer lists it in ``LFS_APPS`` and ``LFS_STATICFILES_FINDERS``;
   the management templates no longer load its template tags. If your settings list ``"compressor"`` in
   ``INSTALLED_APPS`` or ``"compressor.finders.CompressorFinder"`` in ``STATICFILES_FINDERS``, remove both, and any
   ``COMPRESS_*`` settings; otherwise Django fails at start with ``ModuleNotFoundError: No module named
   'compressor'``. A shop whose own templates use ``{% compress %}`` keeps both and installs django-compressor itself.
#. The contact form is part of LFS now: the app ``lfs.contact``, which ``LFS_APPS`` lists, replaces the package
   lfs-contact, and django-lfs no longer installs it. If your settings list ``"lfs_contact"`` in ``INSTALLED_APPS``,
   remove it; otherwise Django fails at start with ``ModuleNotFoundError: No module named 'lfs_contact'``. Remove
   ``lfs-contact`` from your requirements too. If you set ``LFS_CONTACT_FORM`` to a form of your own that subclasses
   ``lfs_contact.forms.ContactForm``, import ``ContactForm`` from ``lfs.contact.forms`` instead. URLs, URL names and
   templates stay the same. A shop that used lfs-contact 2.0 also gets the changes of 2.1: the protection against
   bots (a hidden honeypot field ``lfs-check`` and a signed start time ``started``, which a theme that renders the
   form's fields one by one must render too) and the URLs ``/contact/`` and ``/contact-form-sent/`` with a slash
   (the old ones redirect, but a form posted to ``/contact`` is not sent, so use ``{% url 'lfs_contact_form' %}``).
#. The cookie consent banner is part of LFS now (``lfs.cookie_consent``, in ``LFS_APPS``); see
   :doc:`/developer/cookie_consent`. Remove ``"lfs_cookie_consent"`` from ``INSTALLED_APPS`` and lfs-cookie-consent
   from your requirements. Until you do, Django refuses to start with the error ``lfs.cookie_consent.E002``: the
   add-on's tag library would replace LFS's, and every shop page would fail. With the default theme, remove the
   lines for the banner from your templates if you added any: the theme includes the banner, its stylesheet and
   script itself. A theme with its own ``lfs/base.html`` keeps them; the tag library,
   tag names, templates and static paths are the same as in the add-on.
#. The banner now appears only when something needs consent: an installed app that declares it, or the new setting
   ``LFS_COOKIE_CONSENT = True``. lfs-gtm declares its need from its next release on; update it together with LFS.
   Until then, or for tracking scripts of your own, set ``LFS_COOKIE_CONSENT = True``, or the banner disappears and
   your tracking gets no consent.
#. The order number generator moved from the package lfs-order-numbers into LFS, as the app ``lfs.order_numbers``.
   It keeps the app label ``lfs_order_numbers``, its table and its migration: ``migrate`` applies nothing, and the
   last order number stays. Remove ``lfs-order-numbers`` from your requirements and uninstall it. If your
   ``INSTALLED_APPS`` lists ``"lfs_order_numbers"`` instead of using ``*LFS_APPS``, replace it with
   ``"lfs.order_numbers"``. If your settings set ``LFS_ORDER_NUMBER_GENERATOR`` to
   ``"lfs_order_numbers.models.OrderNumberGenerator"``, delete the setting: the default is now
   ``lfs.order_numbers.models.OrderNumberGenerator``. Until you do, Django refuses to start with the error
   ``lfs_order_numbers.E001``. Your own order number generators are not affected.
#. lfs-postal, which provides the localized address forms, was renamed to django-address-formats; django-lfs now
   depends on ``django-address-formats>=2.0,<3``. The code is the same and the app is still called ``postal``, so
   nothing in your settings changes. If your requirements list ``lfs-postal``, replace it with
   ``django-address-formats``. Both packages contain the same ``postal`` files: with pip, run ``pip uninstall
   lfs-postal`` before you install the new django-lfs, otherwise removing lfs-postal later deletes the app (if that
   happened, ``pip install --force-reinstall --no-deps django-address-formats`` restores it). uv removes lfs-postal
   and installs django-address-formats without this step.

Upgrading from 1.16.0 to 1.17.0
===============================

#. The note ``*inc. VAT`` below the prices on category pages, in the search results and on the product page linked
   to the fixed address ``/page/versandkosten``; it now links to the ``Shipping costs page`` of the shop preferences
   (tab ``Default values``, :ref:`preferences_default_values`) and is plain text without one. ``migrate`` adds the
   field and chooses the page with the slug ``versandkosten`` if the shop has one, so its link stays; otherwise
   choose the page yourself. A theme that overrides ``lfs/catalog/categories/product/default.html``,
   ``lfs/search/search_results.html`` or ``lfs/catalog/products/product_inline.html`` keeps its own link: include
   ``lfs/catalog/price_disclaimer.html`` in the product lists, or link to
   ``SHOP.shipping_costs_page.get_absolute_url`` when ``SHOP.shipping_costs_page`` is set.
#. On PostgreSQL ``migrate`` creates the extension ``unaccent``, which the search uses when ``django.contrib.postgres``
   is installed (migration ``search.0001_unaccent_extension``); a database that has it already is left as it is, and
   other databases need nothing. If the database user may not create extensions, the migration fails: let a database
   administrator run ``CREATE EXTENSION unaccent;`` in the shop's database, then run ``migrate`` again.
#. Reviews of a product with variants belong to the product with variants (the parent), which rating mails link to:
   ``migrate`` moves the reviews stored on variants to their parent (migration
   ``catalog.0023_move_variant_reviews_to_parent``); reviews of deleted products and of variants without a parent
   stay where they are. The move is not undone when the migration is reversed. A theme that overrides
   ``lfs/catalog/products/product_inline.html`` passes the parent to the review tags, as the default theme does:
   ``{% average_for_instance product.get_parent %}`` and ``{% reviews_for_instance product.get_parent %}``;
   otherwise the page of a variant shows no reviews and stores new reviews on the variant.
#. Parameters named like Python builtins were renamed. Code of an add-on or a shop that passes them by keyword uses
   the new names: ``Address.as_html(address_type=...)`` (was ``type``), ``AddressManagement(address_type=...)``
   (was ``type``), ``lfs.core.utils.get_current_categories(request, current_object=...)`` (was ``object``),
   ``lfs.core.fields.thumbs.generate_thumb(image_format=...)`` (was ``format``),
   ``lfs.catalog.views.calculate_price(request, product_id=...)`` and ``calculate_packing(request, product_id=...)``
   (was ``id``), and ``lfs.customer.views.order(request, order_id=...)`` (was ``id``). The URLs
   ``lfs_calculate_price`` and ``lfs_calculate_packing`` take ``product_id``, ``lfs_my_order`` takes ``order_id``:
   ``reverse(..., kwargs={"id": ...})`` raises ``NoReverseMatch`` and uses the new name instead; positional reverses,
   such as ``{% url 'lfs_my_order' order.id %}`` in templates, keep working. ``lfs.catalog.views.set_filter`` lost
   its unused parameters ``min`` and ``max``. A subclass of ``DeliveryTimeBase`` that overrides ``_get_instance``
   names its parameters ``min_value``, ``max_value`` and ``unit``.
#. The default theme was rebuilt (see the :doc:`release_notes`). A shop that uses it unchanged needs to do nothing
   but check these points:

   * Product lists place two cards in a row on phones and at most two between a left and a right portlet column;
     before, one card filled a row on phones.
   * The start page shows the first four featured products under "Featured products", or the top sellers under "Top
     sellers" when there are none; before, it showed up to five top sellers without a heading.
   * The header shows the shop's name as text instead of the shop's image, and the footer no longer lists the
     categories.

   A theme that overrides templates of the default theme keeps its own templates, but they meet new markup and CSS
   around them. Compare every overridden template with the new version, above all ``lfs/base.html``,
   ``lfs/shop/shop.html``, ``lfs/catalog/categories/product/default.html``,
   ``lfs/catalog/products/product_inline.html``, ``lfs/cart/cart_inline.html``,
   ``lfs/checkout/checkout_cart_inline.html``, the checkout steps and ``lfs/search/search_results.html``. The
   template tag ``categories_footer`` and the template ``lfs_theme/categories_footer.html`` are gone; a template that
   still loads the tag raises ``TemplateSyntaxError``. ``lfs/catalog/products/_product_properties.html`` (checkout cart,
   order page of the account, order mail, live search) shows a product's properties without the name of their
   property group in brackets (``.property-group-label``), and the cart shows them as a list (``<dl>``, template ``lfs_theme/cart_item_properties.html``).
#. If reviews are moderated, the mail about a new review links the review's page in the management (``manage_url``
   in the template context). A theme with its own ``lfs/mail/review_added_mail.html`` or ``review_added_mail.txt``
   shows the link only if it adds it, for example ``{% if not review.active %}<a href="{{ manage_url }}">{% trans
   "Approve review" %}</a>{% endif %}``.
#. A product with variants but no chosen default variant now shows its first deliverable active variant (by
   position, then name, then id), and its first active variant only if none is deliverable. Where the first variant
   is sold out, the product and category pages now show another variant and its price. Choose the default variant in
   the management where a particular one should be shown anyway. Likewise the category variant settings ``Cheapest
   price``, ``Cheapest base price`` and ``Cheapest prices`` skip sold-out variants, so the price shown on category
   pages can rise where the cheapest variant is sold out.

Upgrading from 1.14.0 to 1.15.0
===============================

#. Back-in-stock notifications are on after the upgrade: a product that is not deliverable shows a form in which
   customers leave their e-mail address, and they get one mail when the product is deliverable again (see
   :ref:`back_in_stock_management`). The shop stores these addresses, so before you go live with the upgrade either
   describe this in your privacy policy, and enter its page as ``Privacy policy page`` in the shop preferences so the
   form links to it, or uncheck ``Back-in-stock notifications`` there (:ref:`preferences_shop`). Run ``migrate`` for
   the new table and the two new fields of the shop; the shop does not need to change ``INSTALLED_APPS`` or its URLs.
   Add ``cleanup_back_in_stock`` to your cron jobs, or run ``lfs_cleanup``, which includes it, to delete the
   notifications that were never confirmed within 7 days and those notified more than 30 days ago
   (:ref:`management_commands`); state these periods in your privacy policy. A theme that overrides
   ``lfs/catalog/products/product_inline.html`` shows the form only if it includes
   ``lfs/catalog/back_in_stock/form.html`` where the product shows no cart button, inside the product form, and
   loads the default theme's ``product.js`` or its own script for it; without a script the form still works through
   a page load. The dashboard's new tile ``Waiting for products`` is on by default; a user who customized the
   dashboard before switches it on under ``Customize``.
#. Rating mails go only to orders closed at most 60 days ago (``Rating mail maximum age`` in the shop preferences,
   :ref:`preferences_shop`); older closed orders without a rating mail no longer get one and leave the list of the
   rating mails page. Raise the maximum age before you send if you still want to mail them. The delay stays 14
   days. ``migrate`` adds both fields to the shop. To send the due mails every day, add ``lfs_send_rating_mails`` to
   your cron jobs (:ref:`management_commands`). Code that calls ``lfs.marketing.utils.get_orders(days=...)`` passes
   the shop instead (or nothing for the default shop): the days come from the shop now.
#. ``lfs_send_rating_mails`` no longer sends a copy of each rating mail to the shop's notification addresses. If your
   cron job relied on the copy, add ``--bcc`` to it.
#. A theme that overrides templates of the default theme: ``#content`` now has a top padding of 24 pixels, and the
   default templates of the category, login, thank-you, review and PayPal pages lost their own top margin; a theme
   whose templates still add one gets a larger gap. ``lfs/shipping/shipping_tag.html`` shows the delivery flags with
   icons (``bi-clock``, ``bi-x-circle``). The back-in-stock confirm page loads ``lfs_theme/js/back_in_stock.js`` and
   keeps its form in a ``<noscript>``; a theme that overrides ``confirm.html`` keeps its button page as before.
#. Templates of add-ons that include ``manage/snippets/load_more.html`` in an htmx answer of another URL than the
   list's pass ``list_path`` (the list's path), so the next rows load from the list.

#. The management's CSS classes ``lfs-form`` and ``lfs-form-with-border`` are gone. A template of an add-on or a shop
   that used them for its form sections marks each ``<fieldset>`` (or crispy ``Fieldset``) with
   ``lfs-form-section`` instead, and can make its form narrower with ``lfs-form-width`` (see
   :ref:`how_to_add_a_shop_tab`). The pages with a list on the left use ``col-12 col-md-3`` and ``col-12 col-md-9``;
   an override that still uses ``col-3`` and ``col-9`` keeps the list beside the content on a phone.

#. Who writes a review now gets a thank-you mail from the shop's sender address, with a link to the product and, if
   reviews are moderated, the note that the review appears after a check; it goes only to reviewers who entered an
   e-mail address or are logged in. A shop with its own mail templates can adapt the new
   ``lfs/mail/review_thanks_mail.html`` and ``review_thanks_mail.txt``; the subject is "Thank you for your review of
   <product>".

#. The management has a dark mode (``data-bs-theme="dark"`` on ``<html>``, see :ref:`colour_modes`). A template of
   an add-on or a shop that sets light colours itself (``bg-white``, ``bg-light``, ``text-dark``, ``table-light``,
   ``#fff``, ``#f8f9fa`` ...) shows a light box on the dark page. LFS keeps ``bg-white``, ``bg-light``,
   ``text-dark`` and ``table-light`` readable in dark mode for the time being, but such templates should use
   ``bg-body``, ``bg-body-tertiary``, ``text-body`` and Bootstrap's CSS variables (``var(--bs-body-bg)``,
   ``var(--bs-border-color)``, ``var(--bs-secondary-color)`` ...) instead, which suit both modes. Text editors
   (TinyMCE) of add-ons get the dark skin without a change.

#. Which property of a variant is its size, colour or material in the structured data of a product page (schema.org
   ``variesBy``) is no longer guessed from the property's title but set in its new field ``Google attribute`` (see
   :ref:`properties_management_data`). The migration ``catalog.0022_prefill_property_google_aspect`` sets it once
   from the title by the keywords LFS used so far, and also makes titles with "Abmessung" a size, so the structured
   data stay as they were. Check the field of your variant properties after the upgrade. ``VARIANT_ASPECTS`` and
   ``variant_aspect`` of ``lfs.core.templatetags.lfs_seo_tags`` are gone; ``Product.get_variant_properties()`` gives
   each property's ``google_aspect``.

Upgrading from 1.13.0 to 1.14.0
===============================

#. The template ``manage/shop/shop.html`` gets the tabs of the Shop settings page as ``(key, label, url)`` instead
   of ``(key, url)``, so that tabs of add-ons show their own label. An override of the template has to loop over
   ``{% for key, label, url in tabs %}``, show ``{{ label }}`` instead of ``{{ key|tab_label }}``, and include
   ``addon_tab.template`` when ``addon_tab`` is set (see :ref:`how_to_add_a_shop_tab`).

#. The units of the products are stored in the database and managed on the new Units tab of the shop preferences
   (:ref:`preferences_units`). The settings ``LFS_UNITS``, ``LFS_PRICE_UNITS``, ``LFS_BASE_PRICE_UNITS`` and
   ``LFS_PACKING_UNITS`` are no longer read. The migration ``catalog.0018_seed_units`` takes over their values once,
   in this order and without duplicates (LFS's former default ``l``, ``m``, ``qm``, ``cm``, ``lfm``, ``kg``,
   ``pcs.`` for a setting the shop did not set), followed by every other unit the products use in one of their four
   unit fields, sorted by name; so run ``migrate`` while the settings are still in place, then remove them. The product forms offer one list for all four unit fields; a product keeps a unit that is not in the
   list. Code that imported ``LFS_UNITS``, ``LFS_PRICE_UNITS``, ``LFS_BASE_PRICE_UNITS`` or ``LFS_PACKING_UNITS``
   from ``lfs.catalog.models`` reads the units with ``lfs.catalog.units.unit_names()`` instead. Products are not
   changed by the upgrade.

#. The search orders its results by relevance until the customer chooses a sorting: products whose name contains the
   search term first, deliverable before not deliverable products, then ``LFS_PRODUCTS_SORTING``. A theme that
   overrides ``lfs/search/search_results.html`` or ``lfs/catalog/sorting.html`` gets the "Relevance" entry of the
   sorting select only with ``{% sorting relevance=True %}`` and the ``relevance`` option of the new
   ``sorting.html``.

#. The figures of the dashboard moved out of ``lfs.manage.dashboard.services``: ``NOT_REVENUE_STATES``,
   ``revenue_orders``, ``get_top_products`` and the ``TypedDict`` classes ``PeriodRevenue``, ``AverageOrderValue``
   and ``TopProduct`` to ``lfs.order.figures``; ``get_products_out_of_stock``, ``get_low_stock``,
   ``get_shelf_warmers``, ``ShelfWarmer`` and ``LowStockProduct`` to ``lfs.catalog.stock``, together with
   ``OUT_OF_STOCK`` and ``listed_out_of_stock`` from ``lfs.manage.products.services``. ``get_period_revenue`` and
   ``get_average_order_value`` now take the first and last day of the period and an optional ``until`` instead of
   ``"today"``, ``"month"`` or ``"year"``, and ``get_top_products`` takes the first and last day (see
   :ref:`api_shop_figures`). The order filter is ``lfs.order.filters.filter_orders`` with keyword arguments;
   ``OrderFilterService.filter_orders`` of the management still takes the session filters. ``day_range`` moved from
   ``lfs.manage.utils`` to ``lfs.core.utils``. Code that imports the old paths has to be changed.

#. The theme's carousel template ``lfs_carousel/carousel.html`` puts the arrows and bullets into a new
   ``<div class="carousel-controls">`` below the slides, the slide text into ``<div class="slide-body">`` instead of
   a ``<p>``, runs it through the new filter ``tidy_editor_html`` and passes Swiper's screen reader labels as
   ``data-*`` attributes; ``lfs_theme/js/addons/carousel.js`` reads them. A theme that overrides the template, the
   script or ``_swiper.scss`` should take over these changes.

Upgrading from 1.11.0 to 1.12.0
===============================

#. The Topseller and Featured pages of the management interface save their list as a whole with the save pill. The URL names
   ``lfs_manage_add_topseller``, ``lfs_manage_delete_topseller`` and ``lfs_manage_sort_topseller`` (and the same for
   ``featured``) are gone, and so are the scripts ``lfs/manage/js/topseller.js`` and ``featured.js``; use
   ``lfs_manage_save_topseller`` and ``lfs_manage_save_featured``, which take the ids of all products of the list in
   their order as ``products``. The products on the left load more entries while scrolling instead of paging. Templates that
   override ``manage/topsellers/*`` or ``manage/featured/*`` have to be brought in line with the new ones.

#. The Variants tab of a product saves as a whole with the save pill: a POST to the tab's URL with ``action`` ``save``
   and, in the order of the rows, ``local_property`` (ids, or ``new-<n>`` with ``new_property_name-<key>`` for a
   property added on the page), ``local_property_option`` (ids, or ``new-<n>`` with ``new_option_name-<key>`` and
   ``new_option_property-<property key>``) and ``variant`` (ids, or ``new-<token>`` with
   ``new_variant_options-<key>``, the ``<group id>|<property id>|<option id>`` of the new variant, comma separated),
   the fields ``variant-<key>``, ``name-<key>``, ``sku-<key>``, ``price-<key>``, ``slug-<key>``, ``active*-<key>``
   and ``property-<key>|<group id>|<property id>`` of each variant, ``default_variant``, ``category_variant`` and
   ``variants_display_type``. ``remove_local_property``, ``remove_local_property_option`` and ``remove_variant``
   delete what they name, but only together with ``confirmed``; without it nothing is saved. ``action``
   ``preview_variants`` renders the rows of the variants that the fields ``property_<group id>_<property id>`` would
   add (``manage/products/tabs/_variant_rows.html``) without creating them. The former actions
   ``add_local_property``, ``add_local_property_option``, ``delete_local_property``,
   ``delete_local_property_option``, ``move_local_property``, ``add_variants``, ``update``, ``delete``,
   ``edit_sub_type`` and ``update_category_variant`` and the form ``DefaultVariantForm`` are gone. The rows of
   ``manage/products/tabs/_variants.html`` moved to the new templates ``_variant_row.html``,
   ``_variants_local_property.html`` and ``_variants_local_property_option.html``; overrides of ``_variants.html``
   need to be brought in line with the new ones.

#. The Accessories and Related products tabs of a product save their list as a whole with the save pill: a POST to
   the tab's URL with the ids of all its products as ``products``, for accessories in their order and with
   ``quantity-<id>`` each, and for a variant ``active_accessories`` or ``active_related_products``. The former
   ``action`` values ``add``, ``remove``, ``save`` and ``toggle_active`` are gone. The templates
   ``manage/products/tabs/_accessories.html``, ``_available_accessories.html``, ``_assigned_accessories.html``,
   ``_related.html``, ``_available_related.html`` and ``_assigned_related.html`` are replaced by
   ``manage/products/tabs/_product_list.html``; ``manage/topsellers/_products_list.html``,
   ``_topseller_list.html``, ``manage/featured/_products_list.html`` and ``_featured_list.html`` by the snippets
   ``manage/snippets/product_list_filters.html``, ``product_list_offered.html`` and ``product_list_picked.html``.
   Overrides of these templates need to be brought in line with the new ones.

#. The Portlets tab is saved as a whole with the save pill: a POST to ``lfs_save_portlets`` with ``portlets``
   (``<slot id>:<key>`` per portlet in the order of the slots, the key ``pa-<id>`` for a stored portlet assignment
   and ``new-<token>`` for an added portlet), ``data-<key>`` (the urlencoded form data of an added or changed
   portlet, for an added one with ``portlet_type``) and ``block_slot``; portlets of the object left out are deleted.
   ``lfs_add_portlet`` and ``lfs_edit_portlet`` only check the form and send back the portlet's row
   (``manage/portlets/portlet_row.html``) without storing anything; a dropped portlet type posts ``defaults`` to
   ``lfs_add_portlet``, which fills its form with the form's initial values and the type's name as title, so a
   portlet's form must be valid with its initial values to be added without a dialog. The URLs ``lfs_update_portlets``,
   ``lfs_sort_portlets`` and ``lfs_delete_portlet``, the template ``manage/portlets/delete_portlet.html`` and the
   global ``window.LFS_SORT_PORTLETS_URL`` are gone. ``manage/portlets/portlets_inline.html`` lists the portlet types
   as tiles (context ``portlet_tiles`` instead of ``portlet_types``), and ``lfs/manage/js/portlets.js`` is loaded by
   ``manage/base.html`` instead of the Portlets tabs of the shop and the pages. Overrides of ``manage/base.html`` or
   of the templates in ``manage/portlets/`` need to be brought in line with the new ones.

#. The Products tab of a category saves with the save pill: a POST to the tab's URL with the ids of the products added
   as ``add`` and of those removed as ``remove``; the products not sent stay in the category. The former fields
   ``assign_products``, ``remove_products`` and ``product-<id>`` are gone. The templates
   ``manage/categories/tabs/_available_products.html`` and ``_assigned_products.html`` are removed;
   ``manage/categories/tabs/_products.html`` uses the snippets ``manage/snippets/product_list_*.html``. Overrides of
   these templates need to be brought in line with the new ones.

#. The Products tab of a manufacturer saves with the save pill like that of a category: ``add`` gives the products the
   manufacturer (moving them from the one they had, which needs ``confirmed``, sent after the manager confirmed it
   in a dialog; without it the save is refused with 400), ``remove`` leaves them without one. The former fields
   ``assign_products``, ``remove_products`` and ``product-<id>``, the templates
   ``manage/manufacturers/tabs/_available_products.html`` and ``_assigned_products.html`` and the script
   ``lfs/manage/js/manufacturers.js`` are removed. ``manage/manufacturers/tabs/_products.html`` and
   ``manage/categories/tabs/_products.html`` include the new snippet ``manage/snippets/product_list_changes.html``.
   Overrides of these templates need to be brought in line with the new ones.

#. The Products tab of a discount saves with the save pill like that of a category (``add`` and ``remove``). The
   former fields ``assign_products``, ``remove_products`` and ``product-<id>``, the templates
   ``manage/discounts/tabs/_available_products.html`` and ``_assigned_products.html`` and the script
   ``lfs/manage/js/discounts.js`` are removed; ``manage/discounts/tabs/_products.html`` includes
   ``manage/snippets/product_list_changes.html``. Overrides of these templates need to be brought in line with the new
   ones.

#. Criteria are ordered by drag and drop instead of a position field. The criteria form sends the ids of its rows in
   their order as ``criterion``; ``position-<id>`` is no longer read, and a form whose ``criterion`` does not name
   each of its rows exactly once is refused with status 400 and nothing is saved. A template that overrides
   ``manage/criteria/base.html`` as a whole has to keep the hidden input ``criterion`` (templates that extend it and
   fill its blocks need no change). ``Criterion.render(request, position)`` is now ``render(request, row_id=None)``.
   The URL name ``lfs_manage_delete_criterion`` is gone: removing a criterion only marks its row until the form is
   saved. The criteria tabs and the criteria dialogs of payment and shipping prices share
   ``manage/criteria/criteria_tab.html``, ``criteria_table.html`` and ``criteria_modal.html``; overrides of
   ``manage/*/tabs/_criteria.html``, ``manage/shipping_methods/shipping_price_criteria_modal.html`` or
   ``manage/payment_methods/payment_price_criteria_modal.html`` need to be brought in line with them. The page
   ``manage/payment_methods/payment_price_criteria.html`` is removed: without htmx, the criteria URLs of payment and
   shipping prices redirect to the method's Prices tab.

#. The Products and Properties tabs of a property group and the Property Groups tab of a property save with the save
   pill. The Products tab of a group posts ``add`` and ``remove`` like that of a category, the Properties tab the ids
   of all the group's properties in their order as ``properties``, and the Property Groups tab of a property the ids
   of all its groups as ``groups``. Removing products, properties or groups needs ``confirmed`` (sent after the
   manager confirmed it in a dialog, ``lfs_manage_property_group_remove_confirm`` and
   ``lfs_manage_property_groups_remove_confirm``); without it the save is refused with 400. The former fields
   ``assign_products``, ``remove_products``, ``assign_properties``, ``update_properties``, ``remove_properties``,
   ``product-<id>``, ``property-<id>`` and ``position-<id>`` are gone, and so are the URL
   ``lfs_manage_sort_property_group_properties``, the script ``lfs/manage/js/property_groups.js`` and the templates
   ``manage/property_groups/tabs/_available_products.html``, ``_assigned_products.html``,
   ``_available_product_rows.html``, ``_available_properties.html``, ``_assigned_properties.html`` and
   ``_available_property_rows.html``. ``manage/property_groups/tabs/_products.html`` includes
   ``manage/snippets/product_list_changes.html``, whose form posts to ``form_action`` when the view sets it. Overrides
   of these templates need to be brought in line with the new ones.

#. The options of a select field are saved with the property's Data tab: its form sends ``option-<id>-name`` and
   ``option-<id>-price`` for each option, ``remove_option`` for the options to delete (which needs ``confirmed``, see
   ``lfs_manage_property_options_remove_confirm``) and ``new_option_name`` and ``new_option_price`` for new ones.
   The URLs ``lfs_add_property_option``, ``lfs_update_property_option`` and ``lfs_delete_property_option`` are gone.
   The options are in the new template ``manage/properties/_options.html``, included by
   ``manage/properties/property.html``; overrides of it need to be brought in line with the new one.

#. The Save buttons of the management translate ``Save`` with the context ``button``
   (``{% translate "Save" context "button" %}``), so that Django's admin translation does not win. A project that
   overrides one of these templates or translates ``Save`` for them in its own catalog uses that context too.

#. The lists of the management that were split into pages load more entries while scrolling instead (reviews, orders,
   customers, carts, products, images, the image browser, the products and properties of a property group, the
   products of a property, and the lists beside a review, order, customer or cart). Their rows moved into templates of
   their own, which a view returns alone for the request of the next page: ``manage/reviews/_review_rows.html``,
   ``manage/orders/_order_rows.html``, ``manage/customers/_customer_rows.html``, ``manage/carts/_cart_rows.html``,
   ``manage/products/_product_rows.html``, ``manage/images/tabs/_image_cards.html``,
   ``manage/image_browser/_image_cards.html``, ``manage/property_groups/tabs/_available_product_rows.html``,
   ``_available_property_rows.html``, ``manage/properties/tabs/_product_rows.html`` and, for the lists beside a detail
   page, ``_sidebar_rows.html`` in ``manage/reviews/``, ``manage/orders/``, ``manage/customers/`` and
   ``manage/carts/``. The rows end with the new snippet ``manage/snippets/load_more.html``. Overrides of the list and
   detail templates of these pages need to be brought in line with the new ones. The image list has its page as
   ``images_page`` instead of ``pagination`` and ``pagination_data``, the image browser as ``images_page`` instead of
   ``pagination``, and the products and properties tabs of a property group no longer have ``amount``. LFS itself no
   longer uses the snippet ``manage/snippets/pagination.html``; it stays for add-ons that include it.

#. The product portlets of the default theme render their rows with the new template
   ``lfs/portlets/product_rows.html``: ``forsale.html``, ``latest.html`` and ``featured.html`` (without slideshow),
   ``topseller.html``, ``recent_products.html`` and ``related_products.html`` in ``lfs/portlets/`` include it instead
   of their own list. Outer classes (``forsale-products-portlet portlet`` and so on, ``portlet-header``,
   ``portlet-body``, ``portlet-item``) stay. ``related_products.html`` lists the new context variable ``products``
   (the related products with their images) and no longer calls ``product.get_related_products`` itself. A shop that
   overrides one of these templates keeps its own look; check that it still shows the right prices (the old
   templates showed the plain price field of latest and featured products) and, for the related products, that
   ``product`` is still what the override uses. To take the new rows, replace the list in the override with
   ``{% include "lfs/portlets/product_rows.html" %}`` (for the topseller with ``with products=topseller``). The
   template tag ``category_product_prices_gross`` also takes a product instead of its id.

#. The shop has a new page with the top sellers at ``/topseller/`` (URL name ``lfs_topseller``, template
   ``lfs/marketing/topseller.html``). The link ``All topseller`` below the top seller portlet leads there instead of
   to the information pages (``lfs_pages``). If your theme or project overrides ``lfs/portlets/topseller.html``,
   change the link in the override to ``{% url 'lfs_topseller' %}``. If your project has its own URL ``/topseller/``,
   it keeps it as long as its URL patterns come before those of LFS.

#. The product lists of categories, manufacturers and the search load page by page instead of showing page numbers
   (see "Product lists that load page by page" in :doc:`/developer/howtos/theme/index`). The new template
   ``lfs/catalog/categories/product/load_more.html`` ends the list and the new script ``lfs_theme/js/product_list.js``
   is loaded by ``lfs/base.html``. A theme that overrides ``lfs/base.html``,
   ``lfs/catalog/categories/product/default.html``, ``lfs/manufacturers/products.html`` or
   ``lfs/search/search_results.html``, or includes ``lfs/catalog/categories/product/products_navigation.html`` in a
   product list, keeps its page numbers; to load page by page, load ``product_list.js`` in its ``base.html``, mark
   the list and its products as in the new templates (``data-product-list``, ``data-follow-address``,
   ``data-list-page``, ``data-product-id``) and include ``load_more.html`` at its end instead of
   ``products_navigation.html``. ``products_navigation.html`` no longer takes ``swap_product_list`` and
   ``scroll_to_list``; the list of manufacturers still uses it. A category or manufacturer page opened at
   ``?start=N`` now shows the products of the pages before N too (at most five pages), so code that reads the
   ``products`` of such a page gets more of them. Pages of a category or manufacturer answer with
   ``Vary: X-LFS-Product-List``.

#. The search shows as many products on a page as the shop's format sets for categories (``Shop.product_rows`` ×
   ``Shop.product_cols``, 10 × 1 by default) instead of always ten. A shop with another format shows another number
   of results per page.

#. The Images and Attachments tabs of a product and the Files tab of a static block are sorted by drag and drop and
   saved with the save pill. Their form posts ``item`` (the ids in their order), the fields ``<field>-<id>`` and
   ``delete-<id>`` for each entry marked for removal, with ``action=update`` on the product tabs and ``update`` on
   the Files tab; deleting needs ``confirmed`` as well, otherwise nothing is saved. ``position-<id>`` is no longer
   read, and the separate delete actions (``action=delete`` on the product tabs, ``delete`` on the Files tab) are
   gone. Overrides of ``manage/products/tabs/_images.html``, ``_attachments.html`` or
   ``manage/static_blocks/tabs/_files.html`` need to be brought in line with the new ones. The script
   ``lfs/manage/js/static-blocks.js`` is removed.

#. Deleting vouchers and sending an order again are confirmed in a modal of the management instead of the
   browser's confirmation dialog. The vouchers tab of a voucher group no longer deletes vouchers: a POST to it with
   ``delete_vouchers`` deletes nothing. The modal comes from ``lfs_manage_delete_vouchers_confirm`` (template
   ``manage/voucher/delete_vouchers.html``, the selected ``voucher-ids`` as GET parameters) and posts the
   ``voucher-ids`` to the new ``lfs_manage_delete_vouchers``. The button "Resend Order" loads the modal from
   ``lfs_manage_send_order_confirm`` (template ``manage/orders/send_order.html``), whose form posts to
   ``lfs_manage_send_order`` as before. Overrides of ``manage/voucher/tabs/_vouchers.html`` or
   ``manage/orders/order.html`` keep the old buttons; vouchers deleted from an override's own form are not deleted any
   more, so bring it in line with the new template.

Upgrading from 1.10.0 to 1.11.0
===============================

#. The quick links to orders, products and categories moved from the header of the management interface into the new
   dashboard tile ``Quick links``. Users who never customized their dashboard see it right away; the others switch it on under
   ``Customize``. The shop name in the header now opens the shop in a new tab instead of ``Go to shop``. If your
   project overrides ``manage/base.html``, move your changes to the new header.

#. Dashboard tiles have a height in rows. A dashboard layout that a user customized before gets the default heights
   (lists and charts two rows, the other tiles one): each of its rows becomes as high as its highest tile, and the
   rows below move down accordingly, so tiles that were stretched next to a list or chart now leave free cells below
   them. Nothing has to be migrated; the next change in the customize mode stores the heights. Users who never
   customized their dashboard see the new default layout. The chart templates
   (``manage/dashboard/tiles/revenue_per_day.html``, ``revenue_per_month.html``, ``orders_per_day.html``) mark their
   chart with the class ``dashboard-chart`` so it fills its tile; keep it if your project overrides them.

Upgrading from 1.9.0 to 1.10.0
==============================

#. Run ``python manage.py migrate``: LFS 1.10.0 adds a table for the dashboard settings of each user (``manage.0001``
   and ``manage.0002``) and the field ``City`` to the shop (``core.0008``).

#. The dashboard has a new tile ``Greeting`` at the top left. Users who never customized their dashboard see it
   right away; the others switch it on under ``Customize``. Enter the shop's ``City`` under Shop › Preferences to see the
   weather there; the dashboard then sends the name of the city to Open-Meteo (``open-meteo.com``).

#. Each dashboard tile has its own template in ``manage/dashboard/tiles/``; ``manage/dashboard/dashboard.html`` only
   includes ``manage/dashboard/tiles.html``, and ``manage/dashboard/revenue_tile.html`` is now
   ``manage/dashboard/tiles/revenue.html``. The tiles sit on a grid (``manage/dashboard/grid.html``) that decides
   their position and width, so a tile template no longer has a column (``col-*``) of its own. If your project
   overrides one of them, move your changes to the new templates.

Upgrading from 1.8 to 1.9
=========================

#. LFS 1.9 has no new migrations.

#. ``LFS_DOCS`` defaults to ``"https://docs.django-lfs.com/"``, so the management interface shows its help link without a
   setting. Set ``LFS_DOCS = ""`` to hide it, or point it to your own copy of the documentation.

#. The dashboard counts the orders in the states of LFS as open (submitted, paid, prepared, payment failed, payment
   flagged). If ``LFS_EXTRA_ORDER_STATES`` reuses one of their numbers, the dashboard counts its orders under the
   state of LFS. Give your own states numbers of 20 or higher, as recommended for the setting.

Upgrading from 1.7 to 1.8
=========================

#. Run ``python manage.py migrate``: LFS 1.8 adds a table for voucher reservations (``voucher.0005``).

#. A voucher with a usage limit is now reserved for the cart for 30 minutes when the customer enters it. If you
   have written a payment module that starts the payment in a view of its own instead of through ``process_payment``, call
   ``lfs.voucher.utils.reserve_voucher(request)`` there before asking the provider and do not start the payment when
   it returns ``False``; see :doc:`/developer/howtos/how_to_add_own_payment_methods`. Do not release the reservation
   when the customer cancels the payment. lfs-stripe 1.1.1 does this; update it together with LFS.

Upgrading from 1.6 to 1.7
=========================

Settings
--------

#. LFS requires django-reviews 3.1, which lets visitors review only the models listed in the setting
   ``REVIEWS_MODELS`` and asks the project whether an object may be reviewed. Add to your settings::

       REVIEWS_MODELS = ["catalog.product"]
       REVIEWS_IS_REVIEWABLE = "lfs.catalog.utils.is_reviewable"

   Without ``REVIEWS_MODELS``, every review page returns 404 and customers cannot review products; without
   ``REVIEWS_IS_REVIEWABLE``, inactive products can be reviewed and their review pages show them.

#. Remove ``SESSION_SERIALIZER = "lfs.core.pickle_serializer.PickleSerializer"`` from your settings; LFS now stores
   its sessions with Django's default JSON serializer, and ``lfs.core.pickle_serializer`` is gone. A pickled
   session could run code on the server if the ``SECRET_KEY`` became known.

   Sessions stored before the upgrade can no longer be read: logged-in customers have to log in again, and the
   filters and sorting they chose are reset. Carts are kept, as they are tied to the session key. Code that read
   ``request.session["order"]`` as an order (e.g. a payment add-on) now gets the order's id.

#. Keep ``django.contrib.messages.middleware.MessageMiddleware`` in ``MIDDLEWARE`` and
   ``django.contrib.messages.context_processors.messages`` in the template context processors (see
   :doc:`installation`): the shop now shows its notices ("You have been logged in.", ...) with Django's messages
   framework.

#. Registration checks passwords with ``AUTH_PASSWORD_VALIDATORS``. With Django's default validators (as
   ``startproject`` and lfs-starter set them up), new customers need a password with at least 8 characters that is not
   common, not only numeric, and not similar to their e-mail address. Existing customers are not affected. Without
   validators, nothing changes.

Shop behaviour
--------------

#. A discount with a fixed amount for specific products is taken off each piece (value × quantity per line, at most
   the line's price) instead of once per cart line. Check such discounts: for quantities above 1, cart and order
   totals become lower than before.

#. The cart no longer shows the "Payment and shipping" block (country, shipping and payment method); the customer
   chooses them in the checkout. The cart's total and VAT cover the goods only, with "plus shipping costs" below.

#. The checkout steps redirect to the cart when the customer has no cart or an empty one. "Check and pay" sends a
   customer with missing or incomplete addresses back to the addresses step: existing customers whose saved
   address lacks a field required by the address form complete it once before they order.

#. The sorting (``set_sorting``) needs a CSRF token and keeps only values of ``SORTING_MAP``; other values are
   ignored. The forms of the default theme already send both.

#. Voucher numbers: after ten rejected numbers within an hour, the checkout rejects further numbers for
   that session. New voucher numbers have 10 letters by default (previously 5); a shop with stored voucher options
   keeps its length; raise it under Vouchers > Options.

Your own code
-------------

#. Code that used ``lfs.core.utils.set_message_cookie``, ``MessageHttpResponseRedirect``, ``set_message_to``,
   ``render_to_message_response`` or ``lfs_quote`` now calls ``messages.success(request, ...)`` (or ``error``,
   ``warning``) and returns a redirect instead.

#. Links or scripts that open ``/logout/``, ``/add-to-cart/``, ``/delete-cart-item/<id>/``, ``/refresh-cart/``,
   ``/add-accessory-to-cart/<id>/`` or ``/checkout/delete-voucher`` with GET must use POST with a CSRF token; GET
   returns 405.

#. Add-ons that register a ``ProductTab`` pass the tab's view, ``view=MyTabView.as_view()``, instead of
   ``url_name=``. LFS serves the view under ``/manage/product/<id>/tabs/<key>/`` and checks the ``manage_shop``
   permission, so the shop no longer includes the add-on's URLs for the tab. ``url_name=`` still works with a
   ``DeprecationWarning`` and will be removed in LFS 2.0. ``ProductTab`` takes keyword arguments only. Releases of
   lfs-bulk-prices and lfs-samples that use ``view=`` require LFS 1.7.

Themes
------

A theme that overrides templates or scripts of the default theme (``lfs.theme``) has to compare them with the new
versions. The steps:

#. ``lfs/base.html``: render the messages instead of ``{% cookie_message %}`` (the tag is gone), each as an alert
   with the class ``shop-message`` so ``main.js`` fades it out::

    {% for message in messages %}
      <div class="shop-message alert alert-{% if message.level == DEFAULT_MESSAGE_LEVELS.ERROR %}danger{% else %}{{ message.level_tag }}{% endif %} alert-dismissible fade show" role="alert">
        {{ message }}
        <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="{% trans 'Close' %}"></button>
      </div>
    {% endfor %}

   Replace the logout link with a POST form with ``{% csrf_token %}``. ``lfs/catalog/product_base.html`` no longer
   shows the message itself; remove it there, or it shows twice.

#. ``lfs/cart/cart_inline.html``: remove the "Payment and shipping" block; the context no longer has its
   countries, methods and costs, so a copy shows empty selects and zero costs. Replace the delete link of a cart
   line with a button with ``data-url`` that ``cart.js`` posts (a form inside ``#cart-form`` would be nested).

#. Product pages and your own scripts: add to cart and add accessory to cart must use POST. A theme with its own
   ``product.js`` reads the URL of the added-to-cart page from the JSON response of add to cart (``{"url": ...}``,
   sent for ``Accept: application/json``) instead of ``response.url``.

#. ``lfs/cart/added_to_cart.html``: a configurable accessory gets a "Configure" link to its product page instead of
   the Add button (the view sends it there anyway). ``lfs/cart/added_to_cart_items.html`` shows an optional
   ``message`` (the stock limit).

#. ``reviews/review_preview.html``: add ``{% csrf_token %}`` to its form; without it, submitting after a preview
   fails with 403.

#. Plain-text mail templates (``lfs/mail/*.txt``, including the subjects, and ``lfs/reviews/rating_mail.txt``):
   wrap them in ``{% autoescape off %}`` … ``{% endautoescape %}``, or names with ``&`` or quotes arrive as HTML
   entities.

#. ``lfs/reviews/rating_mail.html`` and ``.txt``: loop over ``order_items`` instead of ``order.items.all`` (which
   lists deleted products) and put ``{{ site }}`` in front of the review links instead of
   ``http://{{ site.domain }}``.

#. HTML mails extend the new ``lfs/mail/base.html``, with the colours from ``lfs/mail/mail_colors.css`` (generated
   by ``npm run build:css`` from ``_colors.scss``). Overridden mail templates keep their old look until they are moved
   to it. Changed: ``contact_mail.html``, ``new_user_mail.html``, ``order_details.html``, ``order_paid_mail.html``,
   ``order_received_mail.html``, ``order_sent_mail.html``, ``review_added_mail.html``,
   ``lfs/reviews/rating_mail.html``, ``mail_html_footer.html`` (gets ``colors``), ``mail.css``; new: ``base.html``,
   ``mail_html_header.html``, ``mail_colors.css``. ``order_details.html``/``.txt`` render the addresses through
   the new ``lfs/mail/_address.html``/``.txt``, which leave out empty fields.

#. ``lfs/checkout/thank_you_page.html`` shows the whole order; the items come from the new partial
   ``lfs/order/_order_items.html``, which ``lfs/customer/order.html`` uses too.

#. ``lfs/checkout/empty_page_checkout.html`` is no longer used; delete your copy.

#. The carousel uses swiper 12, whose arrows are SVG icons; a theme with its own carousel styles should check them
   (the default theme sets ``--swiper-navigation-size`` and the offsets in ``_swiper.scss``).

#. ``lfs/checkout/voucher_inline.html``: the link that removes the voucher is a
   ``<button type="button" data-url="{% url 'lfs_delete_voucher' %}" class="delete-voucher ...">`` now, which the
   current ``checkout.js`` posts with the CSRF token.

Upgrading from 1.5 to 1.6
=========================

#. The default theme is part of LFS now, as the app ``lfs.theme`` at the start of ``LFS_APPS``, and its URLs are
   part of ``lfs.core.urls``. Remove ``"lfs_theme"`` from ``INSTALLED_APPS`` and ``include("lfs_theme.urls")``
   from your URLs, and uninstall the package lfs-theme. With both, Django stops at startup because the app label
   ``lfs_theme`` is taken twice.

#. Template and static paths stay the same (``lfs/...``, ``lfs_theme/...``), as do the template tag library
   ``lfs_theme_tags`` and the URL name ``lfs_theme_mobile_menu``; your own theme's templates keep overriding them.
   A project that lists its apps itself instead of using ``*LFS_APPS`` adds ``"lfs.theme"`` if it wants the
   default theme.

Upgrading from 1.1 to 1.2
=========================

#. Remove ``"lfs.export"`` from ``INSTALLED_APPS`` if your settings list it; LFS 1.2 no longer has a product
   export, and the shop does not start with it. A project that uses ``*LFS_APPS`` has nothing to do. The tables
   ``export_*`` stay in the database; drop them when you no longer need them.

#. If your theme uses one of the template tags or filters that 1.2 removes (see ``HISTORY.txt``, for instance
   ``product_navigation`` or ``get_price_net``), copy it into your theme's own template tags.

#. A product with variants but no chosen default variant now shows its first active variant by position, then by
   name, then by id. Where the variants have no name of their own, the shown variant (and so the price on the
   product and category pages) may change once with the upgrade, and then stays. Choose the default variant in the
   management where a particular one should be shown.

#. Manufacturer pages and the search sort by ``LFS_PRODUCTS_SORTING`` (by default ``effective_price``) until the
   customer chooses a sorting. Set ``LFS_PRODUCTS_SORTING = "name"`` for the old order.

#. Clear the cache after the upgrade: the keys of cached objects changed, and the old entries are no longer read.

#. Recommended: let customers log in with their e-mail address in any case by listing
   ``"lfs.customer.auth.EmailBackend"`` before ``"django.contrib.auth.backends.ModelBackend"`` in
   ``AUTHENTICATION_BACKENDS``, as the installation describes. Without it, customers log in with their username,
   exactly as typed.

Upgrading from 0.x to 1.0
=========================

LFS 1.0 needs Python 3.12 or newer and Django 5.2. It is an installable package with declared dependencies; the
theme and several add-ons are packages of their own.

#. Back up the database and try the upgrade on a copy first.

#. Install the new packages: ``django-lfs``, a theme (``lfs-theme`` or your own), and the add-ons the shop uses,
   for example ``lfs-paypal`` or ``lfs-bulk-prices`` (see :ref:`the list of add-ons <installation_addons>`).
   Portlets, reviews, postal addresses, the contact form, and order numbers now come from django-portlets 2,
   django-reviews 2, lfs-postal 1, lfs-contact 2, and lfs-order-numbers 2; django-lfs installs them.

#. Replace the list of LFS apps in ``INSTALLED_APPS`` with ``*LFS_APPS`` from ``lfs.settings``, with the theme
   before it and the add-ons after it. Compare the result with your old list: apps you added yourself stay.

#. Remove the LFS settings that match the defaults (price calculators, units, criteria, order number generator);
   ``lfs.settings.DEFAULTS`` lists them. Keep only those you changed.

#. Update the Django settings that changed with Django 5.2 and LFS 1.0:

   * ``SESSION_SERIALIZER = "lfs.core.pickle_serializer.PickleSerializer"`` (Django no longer ships a pickle
     serializer).
   * ``CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"`` and ``CRISPY_TEMPLATE_PACK = "bootstrap5"``.
   * URLs with ``path()`` instead of ``url()``; the theme needs ``path("theme/", include("lfs_theme.urls"))`` and
     the captcha ``path("captcha/", include("captcha.urls"))``.

   :doc:`installation` shows the complete settings and URLs.

#. Set the settings that your add-ons need in their new versions; each add-on's README lists them.

#. Run ``python manage.py migrate``. Migrations no longer depend on the shop's settings.

#. Review the templates that override LFS templates, above all those of the management interface: it has been
   rewritten with Bootstrap 5 and htmx.

#. The URL name ``lfs_manage_product`` no longer exists. A template that still uses ``{% url 'lfs_manage_product'
   product.id %}`` (for example a theme's ``lfs/customer/order.html`` with links to the management for superusers)
   raises ``NoReverseMatch``. Link to a product in the management with ``{% url 'lfs_manage_product_data' product.id
   %}``, the product's Data tab (``product/<id>/data/`` in the management).

#. Check the shop on the copy before you switch: prices, shipping costs, the checkout with every payment method,
   the order mails, and the management interface.


Upgrading from 0.7.x to 0.8.x
=============================

This is not a full list of changes, but it describes the most important ones:

* The currency template tag now always returns HTML, e.g. <span class="money">Fr. 999</span>; previously it returned
  HTML only for negative values.
* In text e-mail templates (lfs_theme/templates/lfs/mail/order_details.txt), the currency template tag was replaced by
  the currency_text template tag, which never returns HTML.
* lfs/base.html has a slightly different structure for the footer and colophon sections, because these elements had
  an incorrect width in the previous layout. The HTML elements div.colophon-inner and div.footer-inner were added,
  both with padding: 10px set in main.css. padding: 10px was removed from '#footer .container' and
  '#colophon .container' in main.css.
* The update_editor method in lfs_tinymce.js has been modified and requires TinyMCE 3.5.8, which is now used.
  References to TinyMCE were changed in base.html and lfs_tinymce.js.
* The filter portlet now allows filtering by manufacturer, so its template
  lfs_theme/templates/lfs/portlets/filter.html was modified: a section for the manufacturer filter has been added.
* Small change in lfs/templates/manage/product/product.html: removed onkeypress from the filter input element in
  favour of the CSS class 'disable-enter-key'. Changed lfs.manage.js to add an event handler for 'disable-enter-key'.
* Added the new order state PREPARED, which can be used to mark orders as ready to be shipped.
* Added a new signal and setting that allow defining extra order states. The signal is order_state_changed and the
  setting is LFS_EXTRA_ORDER_STATES. New states should start with id 20 or higher to avoid conflicts with the
  built-in states.
* Use 'SHOP' instead of 'shop' in lfs/shop/shop.html.
* Added a position column to PropertyGroups and the ability to sort them with drag & drop in the management
  interface; modified lfs.manage.js and the management template for property groups.
* Added the LFS_CHECKOUT_NOT_REQUIRED_ADDRESS setting. It allows changing which address is not required on the
  checkout page. Changed the one_page_checkout.html template, lfs.js and the OnePageCheckout form.
* Refactored lfs.manage.js: it no longer uses ``live``. Updated manage/export/export.html,
  manage/export/export_inline.html, manage/manufacturers/manufacturer.html and
  manage/manufacturers/manufacturer_inline.html to use data-url instead of just 'data', and to use
  elem.data('something') in JavaScript.
* Added <div id="portlets-dialog" title="{% trans "Portlets dialog" %}"></div> to base.html to properly handle
  inserting images into TinyMCE within the portlets dialog (changes to lfs.manage.js for the portlets dialog).
* Added some SEO-related attributes to templates and canonical tags for variants.
* Changed the return values of catalog/views.py -> category_products and catalog/views.py -> category_categories, so
  that they now contain pagination data for use in the main template (SEO optimization with rel="next/prev";
  template: lfs/catalog/category_base.html).
* Changed the mimetype returned by Ajax calls to application/json. This requires changes in JavaScript Ajax calls:
  lfs.js, lfs.manage.js, lfs_tinymce.js, manage/product/attachments.html (!)
* Moved JavaScript code from manage/product/images.html to lfs.manage.product.js and updated it to use proper
  mimetypes in responses.

Older versions
==============

* From 0.9 to 0.10 and higher: LFS uses Django's migrations; back up the database, install the new version, and
  run ``migrate``.
* From 0.5–0.8: upgrade to 0.9 first with its command ``lfs_migrate``, then continue as above.
