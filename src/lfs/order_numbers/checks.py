"""System check for LFS_ORDER_NUMBER_GENERATOR pointing at the former package lfs-order-numbers."""

from typing import Any

from django.core import checks

from lfs.settings import lfs_setting

OLD_GENERATOR = "lfs_order_numbers.models.OrderNumberGenerator"
NEW_GENERATOR = "lfs.order_numbers.models.OrderNumberGenerator"


@checks.register()
def check_order_number_generator(app_configs: Any, **kwargs: Any) -> list[checks.CheckMessage]:
    """Report the old generator path as an error at startup instead of a failing first checkout.

    The path of the former package still imports while the package is installed, but its model is no longer in
    INSTALLED_APPS, so creating an order would fail.
    """
    if lfs_setting("LFS_ORDER_NUMBER_GENERATOR") != OLD_GENERATOR:
        return []
    return [
        checks.Error(
            f"LFS_ORDER_NUMBER_GENERATOR points to {OLD_GENERATOR}, which moved into LFS.",
            hint=f"Delete the setting to use LFS's default, or set it to {NEW_GENERATOR}.",
            id="lfs_order_numbers.E001",
        )
    ]
