.. index:: Product, Price Calculator

.. _products_management:

========
Products
========

Products are the goods the shop sells, for example a T-shirt or a table. Under "Catalog" > "Products" they are added
and edited with all their data: descriptions, prices, images, variants, stock data and more.

On the left is the list of all products. On the right is the selected product with its tabs.

Product List
============

Filter
    Shows only products that match the filter:

    * the entered name and SKU
    * the selected product type
    * the selected price calculator
    * the selected status

    With "Out of stock" or "Low stock" it shows only the products that are out of stock or running low, as in the
    :ref:`product overview <products_overview_management_interface>`. Click "Apply" to filter and "Reset" to show all
    products again.

    The list keeps its filter while moving from product to product. The filter is independent of the filter of the
    product overview ("Catalog" > "Product overview") and of the links of the dashboard.

Search
    Filters the list by name or SKU. The number at the end of the search field shows how many products the list holds
    for the search and the filter, including those not loaded yet. Variants are not counted.

Products
    The list shows 50 products at a time and loads the next ones on scrolling to its end. Filter and search apply to
    them as well. The list starts with the products up to the open product, which is highlighted. A product with
    variants shows how many it has. Click the arrow next to the number to show its variants.

.. _products_management_site_actions:

Site Actions
============

Add product
    Opens a dialog to add a product:

    #. Select its "Product type". This is the :ref:`type of the product <product_types_label>`: "Standard",
       "Product with variants" or "Configurable product".
    #. Enter its "Name" and "Slug".
    #. Click "Add product".

    The slug is filled in from the name while typing. Once the slug has been changed by hand, it stays as written.
    The type can be changed later on the :ref:`Data tab <products_management_data>`.

Delete product
    Deletes the selected product, after a confirmation. A product with variants is deleted with all its variants.
    The confirmation says how many.

View in shop
    Opens the product in the shop, in a new tab.

Base product
    Only on a variant: opens the product the variant belongs to.

.. _products_management_tabs:

Tabs
====

A product has these tabs, from left to right:

* :ref:`Data <products_management_data>`
* :ref:`Categories <products_management_categories>` (not for variants)
* :ref:`Images <products_management_images>`
* :ref:`Attachments <products_management_attachments>`
* :ref:`Variants <products_management_variants>` (only for products with variants)
* :ref:`Properties <products_management_properties>`
* :ref:`Accessories <products_management_accessories>`
* :ref:`Related products <products_management_related_products>`
* :ref:`Stock <products_management_stock>`
* :ref:`SEO <products_management_seo>`
* :ref:`Portlets <products_management_portlets>`

Add-ons can add tabs of their own after these.

.. _products_management_data:

.. rst-class:: lfs-tab

Data tab
--------

.. image:: /images/manage_product_data.png
   :alt: The Data tab of a product, with the product list on the left

Active
    Only active products are displayed to customers, can be found, and can be bought. A product with variants also
    needs at least one active variant. Without one, it is treated as inactive, and the product list marks it so.

Product type
    The :ref:`type of the product <product_types_label>`: "Standard", "Product with variants" or "Configurable
    product". Not shown for variants.

    Changing the type deletes nothing. When a product with variants becomes another type, its variants and their
    property values stay stored. But the shop no longer shows them, finds them or sells them. Switching back to
    "Product with variants" shows them again. If the product has variants, LFS names their number and asks for
    confirmation before it saves the new type.

Name
    The name of the product. It is displayed as the title of the product page, in overviews, and as part of the
    meta title.

Slug
    The last part of the product's URL. It must be unique.

SKU
    The shop's unique product ID.

Manufacturer
    The :doc:`manufacturer </user/management/shop/manufacturers>` of the product.

Manufacturer SKU
    The product ID of the manufacturer (external SKU).

Price
    The price of the product. Whether it is net or gross depends on the price calculator (see below).

Price unit
    The unit the price refers to, displayed after the price, e.g. ``12.00 € / qm``. Variants use the price unit of
    their product. The units come from the :ref:`Units tab <preferences_units>` of the preferences.

Tax
    The tax rate of the product. Whether it is included in the price or added to it depends on the price
    calculator.

Price calculator
    Determines how the price is calculated from the entered price and tax. If it is left empty, the product uses the
    :ref:`default price calculator of the shop <preferences_default_values>`.

    LFS ships with two price calculators: "Price includes tax" (the entered price includes tax) and "Price excludes
    tax" (the entered price excludes tax). Add-ons can add more, for instance lfs-bulk-prices.

For sale / For sale price
    If "For sale" is checked, the "For sale price" applies. The shop displays the standard price struck through and
    the for sale price emphasized.

Quantity field unit
    Displayed before the quantity field on the product page, and after the amount in the cart and in orders. The
    units come from the :ref:`Units tab <preferences_units>` of the preferences.

Type of quantity field
    - "Integer": the quantity is a whole number. Decimal places are ignored.
    - "Decimal 0.1": the quantity has one decimal place.
    - "Decimal 0.01": the quantity has two decimal places.

Active base price
    If checked, the base price of the product is displayed on the product page and in category overviews.

Base price unit
    The unit displayed after the base price. The units come from the :ref:`Units tab <preferences_units>` of the
    preferences.

Base price amount
    The amount used to calculate the base price::

        base price = price / base price amount

Short description
    A short description of the product, displayed in overviews like categories or the search result.

Description
    The detailed description of the product, displayed on the product page.

.. index:: Static Block

Static block
    An optional :ref:`static block <static_blocks_concepts>` displayed on the product page.

.. index:: Template

Product template
    Decides how the content of the product page is structured.

As soon as a field changes, "Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes,
"Cancel" discards them.

Configurable products
    Have two more fields:

    Active price calculation
        If checked, the price is calculated with the formula in "Price calculation".

    Price calculation
        A formula that calculates the price from the values the customer selects for the properties. If the
        formula fails, the product's price is taken.

        .. warning::

            This is an experimental feature. It could be replaced with something different in future.

        The formula may hold numbers, ``+``, ``-``, ``*``, ``/`` and parentheses. Separate every part with a space.
        Use these tokens for values::

            product(<attribute>)
                Refers to the attribute of the current product

            property(<id>)
                Refers to the value of the property with the given <id>

        Example: ``property(15) * product(price)`` multiplies the value of the property with the ID 15 with the
        product's price.

Variants
    Have no tax and no quantity fields. They take them from their product. A variant also takes its name, SKU,
    price, descriptions and static block from its product. To give it its own value, check the box beside the
    field and enter the value. The product's value shows as a grey line under the field, such as ``Base product:
    Bench``.

    "For sale" and "Active base price" have three values. "Standard" takes the setting of the product. "Yes" and
    "No" set it for the variant; with "Active base price" the variant then also uses its own base price unit and
    amount. The for sale price follows the rule above: check the box beside "For sale price" ("Active for sale
    price") to give the variant its own. A variant for sale without a for sale price of its own costs the for sale
    price entered at the product.

.. _products_management_categories:

.. rst-class:: lfs-tab

Categories tab
--------------

.. image:: /images/manage_product_categories.png
   :alt: The Categories tab of a product

The categories of the product are shown as chips under "Assigned categories". The cross of a chip unchecks the
category. Below, "All categories" shows the category tree. Check the categories the product belongs to; "Filter
categories" finds a category by name. Then click "Save" at the bottom of the screen. "Cancel" discards the changes.

.. Note::

    Products can also be :doc:`assigned to a category </user/management/catalog/categories>`.

.. _products_management_images:

.. rst-class:: lfs-tab

Images tab
----------

.. image:: /images/manage_product_images.png
   :alt: The Images tab of a product

The images are displayed on the product page. The first image is the default image of the product. It is also
displayed in overviews like categories or the search result. The tab shows the images as cards in their order.

Upload images
    Below the images, drop one or more image files on the upload area, or click the area to choose them. Then click
    "Upload images".

Sort images
    Drag a card to its new place. With the keyboard, move the focus to the handle at the top left of a card. Then
    press Alt+Arrow keys to move the image one place.

Change images
    Change the "Title" or the "Alt text" (the text for screen readers and search engines).

Delete images
    Click the trash button of an image. It is marked "Will be deleted". To keep it, click the button again, now
    "Undo". "Select all" marks all images. While all are marked, the button says "Deselect all" and takes the marks back.

Nothing is stored before clicking "Save" at the bottom of the screen. "Cancel" brings back the stored images. If
images are marked for deletion, LFS asks before deleting them. "Save and delete" saves and deletes them for good.

Variants
    Show the images of their product. To give a variant images of its own, check "Activate images" at the top of the
    tab and click "Save".

.. _products_management_attachments:

.. rst-class:: lfs-tab

Attachments tab
---------------

.. image:: /images/manage_product_attachments.png
   :alt: The Attachments tab of a product with a PDF file

Attachments are files the customer can download on the product page, for instance data sheets. In the default
theme they are listed on the product page in the tab "Attachments". Each shows its title, its description, and the
type and size of the file (``PDF · 1.2 MB``). The title is shown without a file extension at its end, and
underscores are shown as spaces. A click opens the file in a new tab.

Each attachment has a card with:

- the name of its file, which opens the file in a new tab,
- its type and size (``PDF · 156.5 KB``),
- the fields "Title" and "Description".

Upload attachments
    Under "Upload files", drop one or more files on the upload area, or click the area to choose them. They are
    uploaded at once and appear at the end of the list. Each gets a title made from its file name, without the
    extension and with underscores as spaces (``MW_Bauplan_2021.pdf`` gives ``MW Bauplan 2021``). The title can be
    changed as needed.

Sort attachments
    Drag a card to its new place, or move the focus to its handle and press Alt+Arrow up or down.

Change attachments
    Change the "Title" or the "Description".

Delete attachments
    Click the trash button of an attachment. It is marked "Will be deleted". To keep it, click the button again, now
    "Undo".

As on the Images tab, "Save" stores the changes, and "Cancel" brings back the stored attachments. Deleting
attachments is confirmed with "Save and delete".

.. _products_management_variants:

.. rst-class:: lfs-tab

Variants tab
------------

.. image:: /images/manage_product_variants.png
   :alt: The Variants tab of a product with variants

This tab manages the variants of a "Product with variants" and is only displayed for those. Everything on it is
saved together. Changes take effect only after clicking "Save" in the bar at the bottom of the screen. "Cancel"
there discards all of them, including properties, options and variants added on the page.

Local properties
    Properties that belong only to this product. Enter a name and click "Add property". The new property appears
    marked "New", and its name can be changed.

    Add its options with "Add option" (or Enter). Several options can be added at once, separated by semicolons
    (``S; M; L``). A name may contain a comma, such as ``1,2 m``. The properties of the product's property groups
    (see "Properties") are offered as well.

    .. note::

        Local properties cannot be used for filtering.

Order
    Drag a property, an option or a variant by its handle (the dotted bar on the left) to another place. Or focus the
    handle and press ``Alt`` + arrow up or down. The order is stored with "Save". The order of the properties is the
    order of their columns in the list of variants. The order of the variants is the order on the product page.

Remove
    The trash button marks a property, an option or a variant "Will be removed". Clicking it again, now "Undo", takes
    the mark back. "Save" then lists what it deletes and asks for confirmation with "Save and remove".

    A property is deleted with its options. Its variants stay, but lose their value for it. Something added on the
    page and not saved yet is taken out at once.

Add Variants
    For each property, select an option, "All" for every option, or ``---`` to leave the property out. Then click
    "Add variants".

    The list of variants gets a new row for every combination that neither a variant nor a new row has yet. Each row
    is marked "New" and gets a slug from the option names, the price of the product and the product's SKU with a
    number. Change them like the other rows. "Save" creates the variants. They are inactive unless "Active" is
    checked. A property added on the page is offered here once it is saved.

Variants list
    Shows all variants with "Active", "Slug", "SKU", "Name", their property values, "Price" and "Default". "Default"
    is the variant the product page opens with. A property column shows the property's name. Hover over it to see
    its property group.

    The checkbox before "SKU", "Name" and "Price" of a variant uses the variant's own value. Unchecked, the variant
    shows the parent product's value. The checkbox in a column heading checks or unchecks the column for all
    variants. Every other field of a variant is changed on its own page (the pencil). The arrow opens the variant in
    the shop.

Default
    Leave "Default" on "Automatic" (above the variants). The product page then opens with the variant that "Category
    variant" chooses. This is the one category pages show, whether a customer comes from a category, the search or a
    search engine.

    With "Default variant" and "From prices", that is the first active variant in the list that is deliverable. If
    none is deliverable, it is the first active one. So a sold-out first variant does not make the product look not
    deliverable.

    Check a variant only for a reason, such as the most popular size. This works best together with "Default
    variant" or "From prices" (see the table under "Category variant"). A checked default variant is shown even when
    it is sold out.

    Only an active variant can be the default variant. The radio of an inactive one is disabled. Unchecking "Active"
    of the default variant moves the choice back to "Automatic". A default variant can still become inactive, for
    example if it was saved before or changed by an import. The shop then passes over it as with "Automatic", and a
    warning below the variants says so.

Category variant
    Decides which variant category pages show. With "Automatic" in the column "Default", it also decides which one
    the product page opens with. The help text below the field says so.

    "Default variant"
        The default variant, with its name, image and price.
    "Variant with the cheapest price"
        The variant with the lowest price, with its name, image and price.
    "Variant with the cheapest base price"
        The variant with the lowest base price (for example per metre), with its name, image and price.
    "From prices"
        The name and image of the default variant, and "from" the lowest price and the lowest base price of the
        variants. The two prices can come from different variants.

    The select decides what category pages show. The column "Default" decides which variant the product page opens
    with. With "Automatic", the normal case, the product page follows the select, so both pages show the same
    variant.

    A variant checked in the column "Default" wins on the product page with every setting. With "Variant with the
    cheapest price" or "Variant with the cheapest base price", category pages still show (and link to) the cheapest
    variant. But the product page reached any other way (the search, a search engine, a direct link) opens with the
    checked variant. If both pages should agree, check a default variant only together with "Default variant" or
    "From prices".

    .. list-table::
       :header-rows: 1

       * - Category variant
         - Category page shows
         - Product page opens with, "Automatic"
         - Product page opens with, a checked default variant
       * - "Default variant"
         - the default variant
         - the first deliverable variant (the same)
         - the checked variant (the same)
       * - "Variant with the cheapest price"
         - the cheapest variant
         - the cheapest variant (the same)
         - the checked variant
       * - "Variant with the cheapest base price"
         - the variant with the cheapest base price
         - the variant with the cheapest base price (the same)
         - the checked variant
       * - "From prices"
         - name and image of the default variant, "from" prices
         - the first deliverable variant (the same)
         - the checked variant (the same)

    With "Default variant" and "From prices", a warning below the field says when the checked default variant is not
    deliverable. The shop then shows the product as not deliverable. Choose "Automatic" or another variant in the
    column "Default". The warning follows the saved settings.

    A new product starts with "From prices", so category pages show it "from" the cheapest price and base price of
    its variants. Products added before keep their setting. To show a certain variant, check it in the column
    "Default".

    All settings look only at the deliverable variants. A sold-out variant is neither shown nor counted for the
    cheapest price or base price while another variant can be bought. If no variant is deliverable, all active
    variants count.

Display type
    How the product page offers the variants. "List" shows all variants in a list. "Select" shows a select box per
    property. If the customer selects a combination that does not exist, the shop says so.

    In the list, each variant shows its price and the values of the properties that tell the variants apart. A
    variant with a name of its own that differs from the product's name shows it in a small line below the values.

.. _products_management_properties:

.. rst-class:: lfs-tab

Properties tab
--------------

.. image:: /images/manage_product_properties.png
   :alt: The Properties tab of a product with the property group Textiles

This tab assigns properties to the product (through property groups) and sets their values. Everything on it is
saved together. Changes to the groups and to the values take effect only after clicking "Save" in the bar at the
bottom of the screen. "Cancel" there discards all of them.

Add a property group
    Type a part of its name into "Add property group" at the top. Then click the group in the list below the field.
    The list offers only the groups the product does not have yet. The group appears under "Property groups",
    marked "New", with the number of its properties. Its properties appear below for their values.

Remove a property group
    Click "Remove" beside the group. It is marked "Will be removed", and its values are greyed out. "Undo" takes it
    back. On saving, a dialog names each group to remove and how many stored values of this product it deletes.
    "Save and remove" saves and removes them. "Cancel" returns to the tab without saving.

Enter the values
    Each group has its own heading. Below it are up to three cards side by side, one for each kind of value. Each
    card holds the properties of the group used for that kind, in the order of the group. A property is at the same
    height in all cards. Where it is not used for a kind of value, its place stays empty.

    Default values
        Preselected for the customer of a configurable product (properties with "Configurable"). One option of a
        select field.

    Filter values
        Used by the filters of the shop (properties with "Filterable"). Select fields offer their options as
        checkboxes, and several may be checked.

    Displayed values
        Shown on the product page (properties with "Display on product"). Select fields offer their options as
        checkboxes, and several may be checked. The shop shows them in one line, separated by commas.

    Number and text fields take their value in a text field. A number field stores only a number. When a select
    field has more options than fit, the list fades out at the bottom. "Show all … options" shows all of them.

    The titles of the groups and properties link to their own pages. These pages then show "Back to <product>"
    above their tabs to return to this tab.

For a product with variants, this tab only assigns the property groups. The values are set on its variants, which
the tab links to.

.. _products_management_accessories:

.. rst-class:: lfs-tab

Accessories tab
---------------

.. image:: /images/manage_product_accessories.png
   :alt: The Accessories tab of a product with two accessories

:ref:`Accessories <marketing_concepts_accessories>` are products that can be bought together with this product.

Select products
    Click a row to select it. Ctrl+click (Cmd+click on a Mac) adds a row to the selection or removes it.
    Shift+click selects all rows from the row clicked last to this one. A double click on a row opens the product.

Add accessories
    The section "Products" on the left offers the products:

    - The search finds them by name or SKU.
    - A category filter limits them to one category. The categories can be searched by name.
    - "Only active products" limits them to active products. It is on at first.
    - More products load on scrolling down.

    Select products there and drag them into the accessories on the right, to the position where they belong. Drop
    them below the last row to add them at the end. They are marked "New" and start with the quantity 1.

    The products are sorted by name. Variants follow their product, indented under it, and show their options, e.g.
    ``Colour: Red``. The product itself is not offered.

Change accessories
    Drag accessories to their new position. The shop shows them in this order. Change the "Quantity", the amount the
    customer adds to the cart with the accessory. It must be above 0.

Remove accessories
    Select the accessories and drag them to the products on the left, which are marked as the place to drop them.
    They go to the top of the products, marked "Will be removed".

Variants
    Offer the accessories of their product. To give a variant accessories of its own, switch on "Active
    accessories".

Save
    Changes take effect only with "Save", which appears at the bottom as soon as something has changed. "Cancel"
    brings back the stored accessories. Searching and scrolling the products keeps unsaved changes.

.. _products_management_related_products:

.. rst-class:: lfs-tab

Related products tab
--------------------

.. image:: /images/manage_product_related.png
   :alt: The Related products tab of a product

:ref:`Related products <marketing_concepts_related_products>` are shown to customers who view this product.

Select products, search and filter them
    As on the :ref:`Accessories tab <products_management_accessories>`.

Add related products
    Select the products and drag them into the related products on the right, which are marked as the place to drop
    them. They go to the top of the related products, marked "New". Related products have no order of their own.
    The tab shows them by name.

Remove related products
    Select the related products and drag them to the products on the left. They go to the top of the products,
    marked "Will be removed".

Variants
    Show the related products of their product. To give a variant related products of its own, switch on "Active
    related products".

Save
    Changes take effect only with "Save". "Cancel" brings back the stored related products.

.. _products_management_stock:

.. rst-class:: lfs-tab

Stock tab
---------

.. image:: /images/manage_product_stock.png
   :alt: The Stock tab of a product

This tab holds the dimensions, the stock amount and the delivery data of the product. As soon as a field changes,
"Save" and "Cancel" appear at the bottom of the screen. "Save" saves the changes, "Cancel" discards them.

Dimensions & weight
^^^^^^^^^^^^^^^^^^^

The values relevant for shipping, that is of the product in its package: "Weight", "Width", "Height" and "Length".

Stock management
^^^^^^^^^^^^^^^^

Manage stock amount
    If checked, the stock amount decreases when the product is bought. Without an "Order time", customers can buy at
    most the "Stock amount"; with one, they can order more.

Stock amount
    The amount of the product in stock.

Delivery
^^^^^^^^

Deliverable
    If unchecked, customers see the product but cannot put it into the cart.

Manual delivery time / Delivery time
    By default the delivery time comes from the shipping method that applies to the product. To set it for this
    product, check "Manual delivery time" and select a "Delivery time".

Order time
    The time from ordering the product to having it in stock again, when it is out of stock.

Ordered at
    The date when the **shop owner** ordered the product.

.. note::

    If "Order time" and "Ordered at" are given, the delivery time is calculated from these two fields and the
    delivery time of the product.

Packing
^^^^^^^

Active packing unit
    If checked, the product is sold only in packings. For variants, "Standard" takes the setting of the product.
    "Yes" and "No" set it for the variant.

Amount per packing unit
    The amount of products per packing.

Packing unit
    The unit of the packing, displayed after the amount. The units come from the :ref:`Units tab <preferences_units>`
    of the preferences.

.. index:: SEO

.. _products_management_seo:

.. rst-class:: lfs-tab

SEO tab
-------

.. image:: /images/manage_product_seo.png
   :alt: The SEO tab of a product

This tab optimizes the product page for search engines. As soon as a field changes, "Save" and "Cancel" appear at
the bottom of the screen. "Save" saves the changes, "Cancel" discards them.

Meta title
    Displayed in the title tag of the product page, up to 100 characters. The default is ``<name>``, the name of the
    product. The field is optional. When it is empty, the shop shows the name of the product.

Meta description
    Displayed in the meta description tag of the product page.

Meta keywords
    Displayed in the meta keywords tag of the product page.

.. note::

    These placeholders can be used in the fields:

    <name>
        The name of the product.

    <short-description>
        The short description of the product (only in meta keywords and meta description).

.. index:: Portlets

.. _products_management_portlets:

.. rst-class:: lfs-tab

Portlets tab
------------

.. image:: /images/manage_product_portlets.png
   :alt: The Portlets tab of a product

This tab assigns :term:`portlets` to the product.

Blocked parent slots
    By default the product inherits the portlets of its category. To block them, check the slots and click "Save".

To add, edit, delete and sort portlets, see :ref:`Managing portlets <portlets_concepts_manage>`.

See Also
========

* :ref:`Products in general <products_concepts>`
* :ref:`Portlets in general <portlets_concepts>`
* :ref:`Properties in general <properties_concepts>`
