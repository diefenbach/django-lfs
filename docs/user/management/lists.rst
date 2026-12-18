.. index:: List, Sorting, Filter, Formats

================
Lists and values
================

The lists of the management interface work the same way, and every value has one format, wherever it is shown.

Lists
=====

Order
    Every list shows the newest entries first. The main lists (orders, customers, carts, reviews, products,
    back-in-stock notifications and the sent rating mails) can be ordered by a click on a column header; a second
    click reverses the order, and an arrow beside the header shows it. The order is kept while you work: in the list
    beside an entry's page and when you come back to the list. The orders waiting for a rating mail keep their own
    order: the first due comes first.

Loading
    A list shows 50 entries and loads the next 50 while you scroll down. The list beside an entry's page shows 50
    entries around the open one too.

Filter
    The filter of a list is on the left. A select that does not filter shows ``All``; the name field says what it
    filters by, for instance ``Filter by name...``. When the filter matches nothing, the list says so and offers
    ``Reset filters``; a list without entries and without a filter says that there are none yet.

Rows
    A click on a row opens the entry in the management, as does the eye button. A button with an arrow out of a box
    opens the entry in the shop, in a new tab. Entries are deleted on their own page, with ``Delete`` in its header;
    only the back-in-stock notifications, which have no page of their own, are deleted in the list.

Values
======

Date and time
    In the short format of the language, without weekday, e.g. ``14.12.2026 08:50`` in German and
    ``12/14/2026 8:50 a.m.`` in English. A value that is a day without time shows the date only.

Money
    With the shop's currency, e.g. ``1.021,96 EUR``.

Percent
    Without trailing zeros and with a space before the sign, e.g. ``19 %`` or ``5,5 %``; also in the selects of a
    tax.

Quantities
    Whole quantities without decimals, e.g. ``2`` instead of ``2,0``.

Empty value
    A field or cell without a value shows ``–``, and so does the empty option of a select.

Active
    A badge ``Active`` or ``Inactive``.

Number fields
    Number fields show the number in the language of your browser and accept it as you type it there.
