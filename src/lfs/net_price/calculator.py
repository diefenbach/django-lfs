"""The price calculator for prices that exclude tax."""

from lfs.plugins import PriceCalculator


class NetPriceCalculator(PriceCalculator):
    """
    The value of product.price stored in the database excludes tax, in other
    words, the stored price is the net price of the product.

    The net price is rounded to cents and the rounded tax is added to it; see lfs.plugins.PriceCalculator for more
    information.
    """

    def price_includes_tax(self) -> bool:
        """Returns False: the stored price is the net price."""
        return False
