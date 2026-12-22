import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from django.contrib.auth.models import User
from django.db import models
from django.db.models import F, Q
from django.http import HttpRequest
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from lfs.core.money import round_money, to_decimal
from lfs.tax.models import Tax
from lfs.voucher.settings import KIND_OF_CHOICES
from lfs.voucher.settings import ABSOLUTE
from lfs.voucher.settings import PERCENTAGE
from lfs.voucher.settings import MESSAGES

if TYPE_CHECKING:
    from lfs.cart.models import Cart

# How long a voucher reserved for a cart stays reserved for the customer.
RESERVATION_MINUTES = 30


def active_reservations_since() -> datetime.datetime:
    """Return the time after which a voucher reservation must have been created to be active."""
    return timezone.now() - datetime.timedelta(minutes=RESERVATION_MINUTES)


class VoucherStatus(models.TextChoices):
    """The state of a voucher as the voucher list in the management shows it, see ``Voucher.get_status``."""

    INACTIVE = "inactive", _("Inactive")
    NOT_VALID_YET = "not_valid_yet", _("Not valid yet")
    EXPIRED = "expired", _("Expired")
    USED_UP = "used_up", _("Used up")
    RESERVED = "reserved", _("Reserved")
    VALID = "valid", _("Valid")


class VoucherOptions(models.Model):
    """Stores misc voucher options"""

    number_prefix = models.CharField(max_length=20, blank=True, default="")
    number_suffix = models.CharField(max_length=20, blank=True, default="")
    number_length = models.IntegerField(blank=True, null=True, default=10)
    number_letters = models.CharField(max_length=100, blank=True, default="ABCDEFGHIJKLMNOPQRSTUVWXYZ")


class VoucherGroup(models.Model):
    """Groups vouchers together."""

    name = models.CharField(max_length=100)
    creator = models.ForeignKey(User, models.SET_NULL, blank=True, null=True)
    creation_date = models.DateTimeField(auto_now_add=True)
    position = models.PositiveSmallIntegerField(default=10)

    class Meta:
        ordering = ("position",)


class Voucher(models.Model):
    """A voucher.

    Parameters:

        - number
            The unique number of the voucher. This number has to be provided
            by the shop customer within the checkout in order to get the
            credit.

        - group
            The group the voucher belongs to.

        - creator
            The creator of the voucher

        - creation_date
            The date the voucher has been created

        - start_date
            The date the voucher is going be valid. Before that date the
            voucher can't be used.

        - end_date
            The date the voucher is going to expire. After that date the
            voucher can't be used.

        - effective_from
            The cart price the voucher is from that the voucher is valid.

        - kind_of
            The kind of the voucher. Absolute or percentage.

        - value
            The value of the the voucher, which is interpreted either as an
            absolute value in the current currency or a percentage quotation.

        - tax
            The tax of the voucher. This is only taken, when the voucher is
            ABSOLUTE. If the voucher is PERCENTAGE the total tax of the
            discount is taken from every single product.

        - active
            Only active vouchers can be redeemed.

        - sums_up
            Whether this voucher can be summed up with other discounts/vouchers

        - used
            Indicates whether a voucher has already be used. Every voucher can
            only used one time.

        - used_date
            The date the voucher has been redeemed.

        - The quantity of how often the voucher can be used. Let it empty
          the voucher can be used unlimited.
    """

    number = models.CharField(max_length=100, unique=True)
    group = models.ForeignKey(VoucherGroup, models.SET_NULL, related_name="vouchers", blank=True, null=True)
    creator = models.ForeignKey(User, models.SET_NULL, blank=True, null=True)
    creation_date = models.DateTimeField(auto_now_add=True)
    start_date = models.DateField(blank=True, null=True)
    effective_from = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    end_date = models.DateField(blank=True, null=True)
    kind_of = models.PositiveSmallIntegerField(choices=KIND_OF_CHOICES)
    value = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax = models.ForeignKey(Tax, models.SET_NULL, verbose_name=_("Tax"), blank=True, null=True)
    active = models.BooleanField(default=True)
    used_amount = models.PositiveSmallIntegerField(default=0)
    last_used_date = models.DateTimeField(blank=True, null=True)
    limit = models.PositiveSmallIntegerField(blank=True, null=True, default=1)
    sums_up = models.BooleanField(_("Sums up"), default=True, help_text=_("Sums up with other discounts/vouchers"))

    class Meta:
        ordering = ("creation_date", "number")

    def __str__(self):
        return self.number

    def get_price_net(self, request: HttpRequest, cart: "Cart | None" = None) -> Decimal:
        """Returns the net price of the voucher: the rounded gross price minus the rounded tax."""
        return self.get_price_gross(request, cart) - self.get_tax(request, cart)

    def get_price_gross(self, request: HttpRequest, cart: "Cart | None" = None) -> Decimal:
        """Returns the gross price of the voucher, rounded to cents: its value, or its percentage of the cart's gross
        price."""
        if self.kind_of == ABSOLUTE:
            return round_money(self.value)
        else:
            return round_money(cart.get_price_gross(request) * to_decimal(self.value) / 100)

    def get_tax(self, request: HttpRequest, cart: "Cart | None" = None) -> Decimal:
        """Returns the absolute tax of the voucher, rounded to cents: the share of its tax rate of its value, or its
        percentage of the cart's tax."""
        if self.kind_of == ABSOLUTE:
            if self.tax:
                rate = to_decimal(self.tax.rate)
                return round_money(round_money(self.value) * rate / (100 + rate))
            else:
                return Decimal("0.00")
        else:
            return round_money(cart.get_tax(request) * to_decimal(self.value) / 100)

    def redeem(self) -> bool:
        """Counts one use of the voucher and returns True, or returns False and counts nothing when its limit is
        reached in the database.

        The check and the count are one conditional UPDATE, so of two orders redeeming the last use at the same time
        only one gets it, even if both checked the voucher before. A limit of 0 or none means unlimited. Updates
        ``used_amount`` and ``last_used_date`` of this instance from the database.
        """
        redeemed = (
            Voucher.objects.filter(pk=self.pk)
            .filter(Q(limit=0) | Q(limit__isnull=True) | Q(used_amount__lt=F("limit")))
            .update(used_amount=F("used_amount") + 1, last_used_date=timezone.now())
        )
        self.refresh_from_db(fields=["used_amount", "last_used_date"])
        return redeemed == 1

    def is_effective(self, request: HttpRequest, cart: "Cart") -> tuple[bool, str]:
        """Return whether the voucher is effective for ``cart``, with the message for the customer.

        Uses of the limit are the counted ones plus the active reservations of other carts; when the counted ones alone
        reach it the voucher is refused as used, otherwise as reserved at the moment. The limit is not checked
        while ``cart`` holds a reservation of the voucher: the customer may have paid with it at a provider already,
        see ``VoucherReservation``.
        """
        if self.active is False:
            return (False, MESSAGES[1])
        reserved = VoucherReservation.objects.filter(voucher=self, cart=cart).exists()
        if self.limit and not reserved:
            if self.is_used_up():
                return (False, MESSAGES[2])
            if self.is_used_up(self.reserved_by_other_carts(cart)):
                return (False, MESSAGES[7])
        today = datetime.date.today()
        if self.is_not_valid_yet(today):
            return (False, MESSAGES[3])
        if self.is_expired(today):
            return (False, MESSAGES[4])
        if to_decimal(self.effective_from) > cart.get_price_gross(request):
            return (False, MESSAGES[5])

        return (True, MESSAGES[0])

    def is_not_valid_yet(self, today: datetime.date) -> bool:
        """Return whether the voucher's start date is after ``today``."""
        return self.start_date is not None and self.start_date > today

    def is_expired(self, today: datetime.date) -> bool:
        """Return whether the voucher's end date is before ``today``."""
        return self.end_date is not None and self.end_date < today

    def is_used_up(self, reserved: int = 0) -> bool:
        """Return whether the voucher's counted uses and ``reserved`` uses held by reservations reach its limit.
        A voucher without limit (0 or none) is never used up."""
        return bool(self.limit) and self.used_amount + reserved >= self.limit

    def reserved_by_other_carts(self, cart: "Cart | None") -> int:
        """Return the number of uses of the voucher that carts other than ``cart`` hold by an active reservation,
        one created within the last ``RESERVATION_MINUTES``."""
        return self.reservations.filter(created__gt=active_reservations_since()).exclude(cart=cart).count()

    def get_status(self, reserved: int) -> VoucherStatus:
        """Return the voucher's status for the management, given the number of its ``reserved`` uses (active
        reservations); the first that applies of inactive, not valid yet, expired, used up (by counted uses), reserved
        (the active reservations hold the uses left) and valid."""
        today = datetime.date.today()
        if not self.active:
            return VoucherStatus.INACTIVE
        if self.is_not_valid_yet(today):
            return VoucherStatus.NOT_VALID_YET
        if self.is_expired(today):
            return VoucherStatus.EXPIRED
        if self.is_used_up():
            return VoucherStatus.USED_UP
        if self.is_used_up(reserved):
            return VoucherStatus.RESERVED
        return VoucherStatus.VALID

    def is_absolute(self):
        """Returns True if voucher is absolute."""
        return self.kind_of == ABSOLUTE

    def is_percentage(self):
        """Returns True if voucher is percentage."""
        return self.kind_of == PERCENTAGE


class VoucherReservation(models.Model):
    """A use of a voucher held for a cart while its customer pays at a provider before the order is created.

    Created when the payment starts (``lfs.voucher.utils.reserve_voucher``). For ``RESERVATION_MINUTES`` after
    ``created`` the use counts as taken for every other cart. The order created after the payment counts the use and
    deletes the reservation, even after it expired, because the customer has paid with the voucher. A cart holds at
    most one reservation; it is deleted with the cart or the voucher.
    """

    voucher = models.ForeignKey(Voucher, models.CASCADE, related_name="reservations")
    cart = models.OneToOneField("cart.Cart", models.CASCADE, related_name="voucher_reservation")
    created = models.DateTimeField(default=timezone.now)

    def __str__(self) -> str:
        return f"{self.voucher} for cart {self.cart_id}"
