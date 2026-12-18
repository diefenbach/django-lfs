How to use localized addresses
==============================

Localized addresses show the address form with the fields and labels of the customer's country. Address
localization is turned on by default in LFS. To turn it off, set this in settings.py::

    POSTAL_ADDRESS_L10N = False

Customize address labels and required fields
--------------------------------------------

The address labels can be customized, and whether an address line is required. Add these variables to settings.py::

    POSTAL_ADDRESS_LINE1, POSTAL_ADDRESS_LINE2, POSTAL_ADDRESS_CITY,
    POSTAL_ADDRESS_STATE, POSTAL_ADDRESS_CODE

Each of these variables is set to a tuple in this format::

    ('label', True/False)

``label`` is the label of the field. The boolean value sets whether the field is required, e.g.::

    POSTAL_ADDRESS_LINE1 = ("Department", True)
