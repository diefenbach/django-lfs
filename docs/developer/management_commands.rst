.. index:: Management commands

.. _management_commands:

===================
Management commands
===================

LFS provides these management commands. Run them with ``python manage.py <command>``.

Setup
=====

lfs_init
    Fills an empty database with a working shop: the shop with its preferences, a delivery time, a shipping method,
    payment methods, the pages for terms and imprint, and the country USA. Run it once after the first ``migrate``.

lfs_seed
    Fills a shop that ``lfs_init`` has just set up with demo data, a small clothing shop for trying out LFS: five
    categories with filters for size, colour, material, price and manufacturer, 35 products from five invented
    manufacturers (62 variants among them, with a drawn picture for each product and variant), a configurable
    product, a base price, accessories and related products, featured products and topsellers, the voucher
    ``WELCOME10``, reviews, pages for imprint, terms, privacy and shipping, and 40 orders of invented customers
    (at example.com) over the last five months, dated relative to the run, for the dashboard. It creates no user;
    create the login with ``createsuperuser``. It refuses to run when ``lfs_init`` has not run yet or the catalog
    already has products, so demo data never mixes with a real shop::

        $ python manage.py migrate
        $ python manage.py lfs_init
        $ python manage.py lfs_seed

lfs_regenerate_thumbs
    Creates the missing thumbnails of the images of the shop, the categories and the products, for instance after
    :ref:`LFS_THUMBNAIL_SIZES <settings_miscellaneous>` has been changed.

lfs_generate_products
    Deletes all products, categories, images and properties and creates sample data for development and tests:
    seven clothing categories, four of which contain 19 products with images each. Do not run it in a shop in
    production.

Rating mails
============

lfs_send_rating_mails
    Sends the due :ref:`rating mails <rating_mails_management>`, as the button ``Send rating mails`` does without
    ``Test``: to the customers, and marks the orders, so each gets one mail. It sends no copy to the shop unless
    ``--bcc`` is given, which sends a copy of each mail to the shop's notification addresses. A mail that cannot be
    sent is logged with its traceback, and its order stays due for the next run. It prints how many mails it sent
    (and how many failed); ``--dry-run`` only prints how many are due. Runs that overlap, such as a second cron job or
    a click on the button while the command runs, never mail the same order twice: each order is claimed before its
    mail is sent, and an order another run is mailing is skipped. A crontab entry that sends them every morning at 9 o'clock::

        0 9 * * * cd /path/to/shop && python manage.py lfs_send_rating_mails

Cleanup
=======

These commands keep the database small. Run ``lfs_cleanup`` regularly, for instance daily with cron.

lfs_cleanup
    Runs all cleanup commands below at once.

cleanup_customers
    LFS creates a customer for every visitor who puts something into the cart. This command removes the customers
    who did not register and have neither a cart nor an order.

cleanup_addresses
    Removes addresses that belong neither to a customer nor to an order, for instance those of customers removed by
    ``cleanup_customers``.

cleanup_carts
    Removes carts that have not been changed for 7 days; ``--days`` sets a different number of days::

        $ python manage.py cleanup_carts --days 30

cleanup_back_in_stock
    Removes :ref:`back-in-stock notifications <back_in_stock_management>` that the customer did not confirm within 7
    days, and notified ones 30 days after their back-in-stock mail. Confirmed notifications stay until their product
    is deliverable again or they are deleted. A crontab entry
    that runs all cleanup commands every night at 3 o'clock::

        0 3 * * * cd /path/to/shop && python manage.py lfs_cleanup

cleanup_orphaned_variants
    Not run by ``lfs_cleanup``. Deletes the variants whose product has been deleted: before LFS 1.19.0, deleting a
    product left its variants behind without a parent; now they are deleted with it. The variants are deleted like
    any product, with their images, attachments and cart items; orders keep their items. The command lists each
    variant (id, SKU, name); ``--dry-run`` only lists them::

        $ python manage.py cleanup_orphaned_variants --dry-run
        $ python manage.py cleanup_orphaned_variants

clean_file_titles
    Not run by ``lfs_cleanup``. Gives the files of static blocks and the attachments of products uploaded before LFS
    1.19.0 the readable title a new upload gets (``MW_Bauplan_2021.pdf`` gives ``MW Bauplan 2021``, see
    ``display_title``). It changes only titles that are still the file name: empty, the name of the stored file, or
    ending with its extension. It also completes titles that were cut to 50 characters when they were stored
    (``MW_Bauplan_20``, ``MW Bauplan 20`` or ``MW_Bauplan_2021.pd`` give ``MW Bauplan 2021``): a title that is the
    start, but not the whole, of the file name, compared in any case and with underscores as spaces. The suffix
    Django adds to a name already taken (``_aB3xY9z`` or ``_2`` before the extension) does not count as part of the
    name. Titles written by hand stay as they are. New titles are cut to 100 characters, the length of the field. The
    command lists each change (id, old and new title) and prints the counts; ``--dry-run`` only lists them::

        $ python manage.py clean_file_titles --dry-run
        $ python manage.py clean_file_titles

cleanup_orphaned_criteria
    Not run by ``lfs_cleanup``. Deletes the criteria whose owner has been deleted: before LFS 1.19.0, deleting a
    shipping or payment method, one of their prices, a discount or a customer tax left its criteria behind; now they
    are deleted with it. Criteria of living owners are left alone, and so are the criteria of a model that is not
    installed (an add-on removed from ``INSTALLED_APPS``), as their owners cannot be checked. The command prints the
    number of orphaned criteria per kind of owner and the total; ``--dry-run`` only counts them::

        $ python manage.py cleanup_orphaned_criteria --dry-run
        $ python manage.py cleanup_orphaned_criteria
