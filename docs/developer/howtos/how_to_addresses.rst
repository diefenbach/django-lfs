How to use localized addresses
==============================

Address localization is turned on by default in LFS. To turn off address
localization, set in settings.py::

    POSTAL_ADDRESS_L10N = False

Customize address labels and required fields
--------------------------------------------

To customize the address labels and whether an address line is required,
add the following variables to settings.py::

    POSTAL_ADDRESS_LINE1, POSTAL_ADDRESS_LINE2, POSTAL_ADDRESS_CITY,
    POSTAL_ADDRESS_STATE, POSTAL_ADDRESS_CODE

Each of these variables is set to a tuple in this format::

    ('label', True/False)

``label`` is the label of the field, and the boolean value sets whether the
field is required, e.g.::

    POSTAL_ADDRESS_LINE1 = ("Department", True)
