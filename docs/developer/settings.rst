.. index:: Settings

.. _settings:

========
Settings
========

These are the settings specific to LFS. Set them in your project's settings module. Every setting is optional;
LFS uses its default when the project does not set it. ``lfs.settings.DEFAULTS`` holds all defaults, and LFS reads
each setting with ``lfs.settings.lfs_setting()`` when it uses it, so ``override_settings`` and pytest-django's
``settings`` fixture take effect in tests. A few settings are read once at start, because Django builds model fields
and the URL configuration from them: ``CATEGORY_TEMPLATES``, ``PRODUCT_TEMPLATES``, ``LFS_THUMBNAIL_SIZES``,
``LFS_PRICE_CALCULATORS``, ``LFS_SHIPPING_METHOD_PRICE_CALCULATORS``, ``LFS_PAYMENT_METHOD_PROCESSORS``,
``LFS_EXTRA_ORDER_STATES``, ``LFS_HIDDEN_ORDER_STATES`` and the ``sitemap`` classes of ``LFS_SITEMAPS``. The Django
settings LFS needs are described in :doc:`/introduction/installation`; ``lfs.settings``
provides their values as named constants (``LFS_APPS``, ``LFS_AUTHENTICATION_BACKENDS``, ``LFS_CONTEXT_PROCESSORS``,
...) for a project to import. These constants are not settings of their own: LFS never reads them from your settings
module. For Django's settings in general, see
`Django settings <https://docs.djangoproject.com/en/5.2/ref/settings/>`_.


.. _settings_plugins:

Plug-ins
========

.. _settings_lfs_order_numbers_generators:

LFS_ORDER_NUMBER_GENERATOR
    The class that creates order numbers. LFS ships with
    ``lfs.order_numbers.models.OrderNumberGenerator``.

    .. seealso::

        :doc:`/developer/howtos/how_to_add_own_order_numbers/index`

.. _settings_lfs_payment_method_processors:

LFS_PAYMENT_METHOD_PROCESSORS
    A list of the available third-party payment method processors. Each entry
    is a list whose first item is the dotted name of a PaymentMethod and whose
    second item is the displayed name. They can be selected in the payment
    method management interface. The default value is ``[]``. An example::

        LFS_PAYMENT_METHOD_PROCESSORS = [
            ["acme.ACMEPaymentMethod", _("ACME payment")],
        ]

    .. seealso::

         :doc:`/developer/howtos/how_to_add_own_payment_methods`

.. _settings_lfs_price_calculators:

LFS_PRICE_CALCULATORS
    A list of the available price calculators. Each entry is a list whose first
    item is the dotted name of a PriceCalculator and whose second item is the
    displayed name. They can be selected in the shop preferences and in the
    product. LFS ships with the following entries::

        LFS_PRICE_CALCULATORS = [
            ["lfs.gross_price.calculator.GrossPriceCalculator", pgettext_lazy("manage", "Price includes tax")],
            ["lfs.net_price.calculator.NetPriceCalculator", pgettext_lazy("manage", "Price excludes tax")],
        ]

    The names are shown in the management only, so LFS translates them with the context ``manage`` like the
    management's other texts; give your own names the same context, so the theme's catalog does not change them.

    .. seealso::

         :doc:`/developer/howtos/how_to_add_product_pricing`

.. _settings_lfs_shipping_price_calculators:

LFS_SHIPPING_METHOD_PRICE_CALCULATORS
    A list of the available shipping method price calculators. Each entry is a
    list whose first item is the dotted name of a ShippingMethodPriceCalculator
    and whose second item is the displayed name. They can be selected in the
    shipping method. LFS ships with the following entries::

        LFS_SHIPPING_METHOD_PRICE_CALCULATORS = [
            ["lfs.shipping.calculator.GrossShippingMethodPriceCalculator", pgettext_lazy("manage", "Price includes tax")],
            ["lfs.shipping.calculator.NetShippingMethodPriceCalculator", pgettext_lazy("manage", "Price excludes tax")],
        ]

    .. seealso::

        :doc:`/developer/howtos/how_to_shipping_price`

.. _settings_miscellaneous:

Miscellaneous
=============

CATEGORY_TEMPLATES / PRODUCT_TEMPLATES
    The templates offered for categories (``View`` tab) and products (``Product template`` on the ``Data`` tab).
    Each setting replaces LFS's list in ``lfs.settings.DEFAULTS``, so start from a copy of it. The names are shown in
    the management only; LFS translates its own with the context ``manage``. See
    :doc:`/developer/howtos/how_to_add_own_templates`.

LFS_AFTER_ADD_TO_CART
    The URL name LFS redirects to after the customer has put a product into
    the cart. LFS ships with ``lfs_added_to_cart``, which displays the product
    that was added last. A reasonable alternative is
    ``lfs_checkout_dispatcher``, which redirects directly to the checkout view.

.. _settings_lfs_criteria:

LFS_COOKIE_CONSENT
    If True, the shop shows the cookie banner although no installed app declares a consent need, for scripts of its
    own that need consent; the settings dialog then offers analytics and advertising. See :doc:`cookie_consent`.
    The default value is ``False``.

LFS_CURRENCY
    The currency used in the shop. The default value is ``EUR``.
    Prices show it after the amount, in the format of the active language with grouped thousands:
    ``1.021,96 EUR`` in German, ``1,021.96 EUR`` in English.
    
LFS_CRITERIA
    A list of the available criteria. Each entry is a list whose first item is
    the dotted name of a criterion and whose second item is the name of the
    criterion displayed to the users. A :term:`shop manager` can select these
    criteria in several places. LFS ships with the following criteria::

        LFS_CRITERIA = [
            ["lfs.criteria.models.CartPriceCriterion", _("Cart Price")],
            ["lfs.criteria.models.CombinedLengthAndGirthCriterion", _("Combined Length and Girth")],
            ["lfs.criteria.models.CountryCriterion", _("Country")],
            ["lfs.criteria.models.HeightCriterion", _("Height")],
            ["lfs.criteria.models.LengthCriterion", _("Length")],
            ["lfs.criteria.models.WidthCriterion", _("Width")],
            ["lfs.criteria.models.WeightCriterion", _("Weight")],
            ["lfs.criteria.models.ShippingMethodCriterion", _("Shipping Method")],
            ["lfs.criteria.models.PaymentMethodCriterion", _("Payment Method")],
        ]

    .. seealso::

        :doc:`Concept of criteria </user/concepts/criteria>`, :doc:`How to add own criteria </developer/howtos/how_to_add_own_criteria/index>`

LFS_DELETE_IMAGES
    If True, image files are deleted from the file system when an image is
    deleted in the management interface; otherwise they are left untouched.
    This setting is optional; the default value is ``True``.

LFS_DELETE_FILES
    If True, files are deleted from the file system when a file or attachment
    is deleted in the management interface; otherwise they are left untouched.
    This setting is optional; the default value is ``True``.

LFS_DOCS
    The base URL of the LFS docs, ending with a slash. It is used for the
    context-aware help link in the management interface. Default:
    ``"https://docs.django-lfs.com/"``; ``""`` hides the help link. With the default and German as the active
    language, the link leads to the German docs (``https://docs.django-lfs.com/de/``).

    The link opens the page of the docs that describes the open management page, and on a page with tabs the
    section of the open tab. A management template names its page in ``{% block help_link %}`` (for instance
    ``user/management/catalog/products.html``); a tab view names the section in its attribute ``help_anchor``, the
    id Sphinx gives the section's label (``.. _products_management_stock:`` becomes ``products-management-stock``).
    ``help_anchor = None`` leads to the top of the page.

LFS_FORCE_INTEGER_QUANTITY
    If True, quantities in the cart are always whole numbers, also for products whose quantity field allows
    decimals. The default value is ``False``.

LFS_IS_LOCAL
    If True, the template tag ``{% if_local %} ... {% endif_local %}`` renders its content, for instance to show a
    hint on a local or staging installation. The default value is ``False``.

LFS_PRODUCTS_SORTING
    The default sorting of products in categories and manufacturers until the customer chooses another one:
    ``effective_price``, ``-effective_price``, ``name`` or ``-name``. The search orders by relevance instead and
    uses it only to order products of equal relevance. The default value is ``effective_price``.

LFS_RECENT_PRODUCTS_LIMIT
    The number of recent products displayed in the recent products portlet,
    e.g. 3. The default value is ``5``.

LFS_SHOW_BUG_REPORT_LINK
    If True, the footer of the default theme says "Found a bug? Report it on GitHub" after "Powered by LFS", with a
    link to the issues of django-lfs on GitHub. Meant for a demo shop; the default value is ``False``.

LFS_SHOW_GITHUB_STAR
    If True, the footer of the default theme links "Star on GitHub" to the repository of django-lfs after "Powered by
    LFS". Meant for a demo shop; the default value is ``False``.

LFS_THUMBNAIL_SIZES
    The sizes (width, height) of the thumbnails LFS creates for every uploaded image. The default value is
    ``((60, 60), (100, 100), (200, 200), (300, 300), (400, 400), (600, 600))``. After a change, create the missing
    thumbnails with ``python manage.py lfs_regenerate_thumbs``.


.. _settings_orders:

Orders
======

LFS_EXTRA_ORDER_STATES
    Extra states for orders, e.g. if you need to mark an order as Delivered. A list of tuples, each containing an id
    and a label. The ids should start at a high number (20 or higher) to avoid conflicts when new ORDER_STATES are
    added to the LFS core. The default value is ``[]``. An example value: ``[(20, _("Delivered"))]``

    The signal ``order_state_changed`` is sent when the state of an order has changed and can be used for special
    processing; see :ref:`signals` for its arguments and how to connect a receiver.

LFS_HIDDEN_ORDER_STATES
    Built-in order states the shop does not use, as a list of their ids. They are not offered in the management
    (order state, order filter) and not counted as open orders (dashboard, "Open orders" filter). An order that
    still has a hidden state keeps it and shows the state's number. The extra states of LFS_EXTRA_ORDER_STATES are
    not affected. Default: ``[]``. An example value that hides the built-in state Prepared, e.g. because the shop
    has a custom state of its own for it:

    .. code-block:: python

        LFS_HIDDEN_ORDER_STATES = [7]


LFS_ONE_PAGE_CHECKOUT_FORM
    The form used on the checkout page. This setting is optional; the
    default value is ``lfs.checkout.forms.OnePageCheckoutForm``.


.. _settings_registration:

Registration
============

LFS_REGISTER_FORM
    The form used for user registration. This setting is optional.
    The default value is ``lfs.customer.forms.RegisterForm``. It keeps bots out without a captcha, with a hidden
    honeypot field and a signed start time: a form sent back within three seconds of being shown, or more than a day
    later, is refused with "Please try again", so that a bot cannot reuse a start time it fetched once. Every refusal
    is logged with its reason and the e-mail address.


.. _settings_contact:

Contact form
============

LFS_CONTACT_FORM
    The form of the contact page. This setting is optional; the default value is ``lfs.contact.forms.ContactForm``.
    A shop's own form subclasses it, so it keeps the protection against bots (a hidden honeypot field and a signed
    start time); its ``clean`` must call ``super().clean()``. A form that cannot be imported or is no subclass of it
    stops the shop at start (system check ``lfs.contact.E002``). A form sent back more than a day after it was shown
    is refused with "Please try again", so that a bot cannot reuse a start time it fetched once. The mail to the shop
    lists every field of the form under its label, or under its name made readable (``phone_number`` as "Phone
    number") when it has none. It comes from the shop's ``from_email``, with the visitor's e-mail address as
    ``Reply-To``, and goes to the shop's notification e-mail addresses; without one the message is not sent, an
    error is logged, and the visitor is asked to contact the shop another way.


.. _settings_addresses:

Addresses
=========

LFS_AUTO_UPDATE_DEFAULT_ADDRESSES
    If True, the default shipping and invoice addresses (set by the customer
    in their account settings) are automatically updated to the values of the
    last order. Otherwise the default addresses are left untouched and are used
    as defaults in every new order. This setting is optional; the default value
    is ``True``.

LFS_CHECKOUT_NOT_REQUIRED_ADDRESS
    During checkout, the customer may leave out one of the addresses; it is then copied from the other one.
    By default the shipping address is the same as the invoice address, but this setting can change that.
    Possible values are ``shipping`` and ``invoice``. The default is ``shipping``.
    Note that you have to change the checkout page template and lfs.js manually if you change it to ``invoice``.

    The default checkout_form (used in the check and pay step) has the method ``no_address_field``, which returns
    either the ``no_shipping`` or the ``no_invoice`` field, depending on this setting.

Plugins
-------

LFS_ADDRESS_MODEL
    The model used to store addresses. This setting is optional; the
    default value is ``lfs.addresses.models.Address``.

LFS_INVOICE_ADDRESS_FORM
    The form used for shipping addresses. This setting is optional; the
    default value is ``lfs.addresses.forms.InvoiceAddressForm``.

LFS_SHIPPING_ADDRESS_FORM
    The form used for shipping addresses. This setting is optional; the
    default value is ``lfs.addresses.forms.ShippingAddressForm``.

.. seealso::

    :ref:`how_to_add_own_addresses`

Required fields
---------------

LFS_INVOICE_COMPANY_NAME_REQUIRED
    If True, the company name of the invoice address is required. This setting is
    optional; the default value is ``False``.

LFS_INVOICE_EMAIL_REQUIRED
    If True, the e-mail of the shipping address is required. This setting is
    optional; the default value is ``True``.

LFS_INVOICE_PHONE_REQUIRED
    If True, the phone number of the invoice address is required. This setting is
    optional; the default value is ``True``.

LFS_SHIPPING_COMPANY_NAME_REQUIRED
    If True, the company name of the shipping address is required. This setting is
    optional; the default value is ``False``.

LFS_SHIPPING_PHONE_REQUIRED
    If True, the phone number of the shipping address is required. This setting is
    optional; the default value is ``False``.

LFS_SHIPPING_EMAIL_REQUIRED
    If True, the e-mail of the shipping address is required. This setting is
    optional; the default value is ``False``.

.. _settings_email:

E-Mails
=======

LFS_SEND_ORDER_MAIL_ON_CHECKOUT
    If True, an e-mail with the order details is sent to the customer after
    the customer has completed the checkout. The default value is ``True``.

LFS_SEND_ORDER_MAIL_ON_PAYMENT
    If True, an e-mail is sent to the customer after the customer has
    successfully paid for an order.


.. _settings_sitemaps:

Sitemaps
========

LFS_SITEMAPS
    A dictionary that defines several settings for sitemaps. The default value is ``{}``. There are six sitemaps:
    ``category``, ``page``, ``product``, ``shop``, ``manufacturer`` and ``view``. Each of them can have four
    different settings: ``sitemap``, ``changefreq``, ``priority`` and ``protocol``. All sitemaps and settings are
    optional. If they are not given, the following defaults are used (``manufacturer`` and ``view`` likewise, with
    ``changefreq`` ``monthly`` for ``view``; without ``protocol`` the URLs use the protocol of the request)::

     LFS_SITEMAPS = {
         "product": {
             "sitemap": "lfs.core.sitemaps.ProductSitemap",
             "changefreq": "weekly",
             "priority": 0.5,
         },
         "category": {
             "sitemap": "lfs.core.sitemaps.CategorySitemap",
             "changefreq": "weekly",
             "priority": 0.5,
         },
         "page": {
             "sitemap": "lfs.core.sitemaps.PageSitemap",
             "changefreq": "weekly",
             "priority": 0.5,
         },
         "shop": {
             "sitemap": "lfs.core.sitemaps.ShopSitemap",
             "changefreq": "weekly",
             "priority": 0.5,
         },
     }

    In the following example you implement your own ``ProductSitemap``
    in ``myapp.sitemap`` and set the protocol of the default ones to
    ``https``::

     LFS_SITEMAPS = {
         "product": {
             "sitemap": "myapp.sitemap.ProductSitemap",
         },
         "category": {
             "protocol": "https",
         },
         "page": {
             "protocol": "https",
         },
         "shop": {
             "protocol": "https",
         },
     }

    A ``sitemap`` class that cannot be imported stops the shop at start with ``ImproperlyConfigured``, which names
    the setting.

.. _settings_reviews:

Reviews
=======

REVIEWS_MODELS
    Required. The models visitors may review, as ``"app_label.model"``. LFS
    needs ``["catalog.product"]``; without it, every review page returns 404.

REVIEWS_IS_REVIEWABLE
    Required (django-reviews 3.1 or later). The function that decides whether a visitor may review an object. Set
    it to ``"lfs.catalog.utils.is_reviewable"``: only active products can be reviewed, and the review pages of an
    inactive product (or of a variant of an inactive product) return 404 like its product page. Without it, the
    review pages show and accept reviews of inactive products.

REVIEWS_SHOW_PREVIEW
    True or False. If True, the user sees a preview of their review.

REVIEWS_IS_NAME_REQUIRED
    True or False. If True, the reviewer's name is required.

REVIEWS_IS_EMAIL_REQUIRED
    True or False. If True, the reviewer's e-mail address is required. Reviewers with an address (or an account)
    get a thank-you mail (templates ``lfs/mail/review_thanks_mail.html`` and ``.txt``).

REVIEWS_IS_MODERATED
    True or False. If True, a review must be moderated and published before it
    becomes public; the thank-you mail to the reviewer then says so.

.. _settings_paypal:

PayPal
======

These settings belong to the add-on lfs-paypal; its README describes them.

PAYPAL_MODE
    ``sandbox`` for tests or ``live`` for real payments. Required when lfs-paypal is installed.

PAYPAL_CLIENT_ID
    The client ID of your PayPal REST app.

PAYPAL_CLIENT_SECRET
    The secret of your PayPal REST app.

