from django.utils.translation import gettext_lazy as _

from lfs.settings import lfs_setting

SUBMITTED = 0
PAID = 1
SENT = 2
CLOSED = 3
CANCELED = 4
PAYMENT_FAILED = 5
PAYMENT_FLAGGED = 6
PREPARED = 7

ORDER_STATES = [
    (SUBMITTED, _("Submitted")),
    (PAID, _("Paid")),
    (PREPARED, _("Prepared")),
    (SENT, _("Sent")),
    (CLOSED, _("Closed")),
    (CANCELED, _("Canceled")),
    (PAYMENT_FAILED, _("Payment Failed")),
    (PAYMENT_FLAGGED, _("Payment Flagged")),
]

# Built-in states the shop does not use, e.g. [PREPARED] when it has a custom state of its own for it. They are
# neither offered nor counted as open; an order that still has one shows the state's number.
# LFS_HIDDEN_ORDER_STATES and LFS_EXTRA_ORDER_STATES are read once, when this module is imported: ORDER_STATES is
# the choices of Order.state, which Django builds when the model is defined, and add-ons import it.
LFS_HIDDEN_ORDER_STATES = lfs_setting("LFS_HIDDEN_ORDER_STATES")
ORDER_STATES = [state for state in ORDER_STATES if state[0] not in LFS_HIDDEN_ORDER_STATES]

# Orders the shop manager still has to act on: waiting for payment or for shipping, or with a payment problem.
# Sent, closed and canceled orders are done; custom states (LFS_EXTRA_ORDER_STATES) are not counted, as their
# meaning is unknown here.
OPEN_ORDER_STATES = tuple(
    state
    for state in (SUBMITTED, PAID, PREPARED, PAYMENT_FAILED, PAYMENT_FLAGGED)
    if state not in LFS_HIDDEN_ORDER_STATES
)

# use numbers above 20 for custom order states to avoid conflicts if new base states are added to LFS core!
LFS_EXTRA_ORDER_STATES = lfs_setting("LFS_EXTRA_ORDER_STATES")
if LFS_EXTRA_ORDER_STATES:
    ORDER_STATES.extend(LFS_EXTRA_ORDER_STATES)
