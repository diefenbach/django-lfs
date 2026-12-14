"""The price calculators of shipping methods: the entered price includes or excludes tax."""

from decimal import Decimal

from lfs.core.money import MoneyAmounts, to_decimal
from lfs.plugins import ShippingMethodPriceCalculator


class GrossShippingMethodPriceCalculator(ShippingMethodPriceCalculator):
    """
    ShippingMethodPriceCalculator which considers the entered price as gross
    price; the tax is its rounded share.

    See lfs.plugins.ShippingMethodPriceCalculator
    """

    def _amounts(self) -> MoneyAmounts:
        return MoneyAmounts.from_gross(self._stored_price(), to_decimal(self.get_tax_rate()))

    def get_price_net(self) -> Decimal:
        """See lfs.plugins.ShippingMethodPriceCalculator."""
        return self._amounts().net

    def get_price_gross(self) -> Decimal:
        """See lfs.plugins.ShippingMethodPriceCalculator."""
        return self._amounts().gross


class NetShippingMethodPriceCalculator(ShippingMethodPriceCalculator):
    """
    ShippingMethodPriceCalculator which considers the entered price as net
    price; the rounded tax is added to it.
    """

    def _amounts(self) -> MoneyAmounts:
        return MoneyAmounts.from_net(self._stored_price(), to_decimal(self.get_tax_rate()))

    def get_price_net(self) -> Decimal:
        """See lfs.plugins.ShippingMethodPriceCalculator."""
        return self._amounts().net

    def get_price_gross(self) -> Decimal:
        """See lfs.plugins.ShippingMethodPriceCalculator."""
        return self._amounts().gross
