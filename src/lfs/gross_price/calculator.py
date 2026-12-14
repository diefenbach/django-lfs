"""The price calculator for prices that include tax."""

from lfs.plugins import PriceCalculator


class GrossPriceCalculator(PriceCalculator):
    """
    The value of product.price stored in the database includes tax, in other
    words, the stored price is the gross price of the product.

    The gross price is rounded to cents and the tax is its rounded share; see lfs.plugins.PriceCalculator for more
    information.
    """

    def price_includes_tax(self) -> bool:
        """Returns True: the stored price is the gross price."""
        return True
