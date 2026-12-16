"""The names of the order states in the management.

``lfs.order.settings.ORDER_STATES`` names the states for the shop (order history, mails) without a translation
context, so the theme may word them for customers. The management names LFS's own states with the context
"manage"; states a project adds (``LFS_EXTRA_ORDER_STATES``) keep the name the project gives them.
"""

from django.utils.functional import Promise
from django.utils.translation import pgettext_lazy

import lfs.order.settings
from lfs.order.settings import (
    CANCELED,
    CLOSED,
    PAID,
    PAYMENT_FAILED,
    PAYMENT_FLAGGED,
    PREPARED,
    SENT,
    SUBMITTED,
)

ORDER_STATE_NAMES = {
    SUBMITTED: pgettext_lazy("manage", "Submitted"),
    PAID: pgettext_lazy("manage", "Paid"),
    PREPARED: pgettext_lazy("manage", "Prepared"),
    SENT: pgettext_lazy("manage", "Sent"),
    CLOSED: pgettext_lazy("manage", "Closed"),
    CANCELED: pgettext_lazy("manage", "Canceled"),
    PAYMENT_FAILED: pgettext_lazy("manage", "Payment failed"),
    PAYMENT_FLAGGED: pgettext_lazy("manage", "Payment flagged"),
}


def order_states() -> list[tuple[int, str | Promise]]:
    """Return the shop's order states (hidden ones left out, extra ones included) with their management names."""
    return [(state, ORDER_STATE_NAMES.get(state, name)) for state, name in lfs.order.settings.ORDER_STATES]


def order_state_name(state: int) -> str:
    """Return the management name of an order state, or the number of a state the shop does not offer."""
    return str(dict(order_states()).get(state, state))
