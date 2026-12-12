"""App configuration of the order number generator."""

from django.apps import AppConfig


class LfsOrderNumbersAppConfig(AppConfig):
    """Keeps the label of the former package lfs-order-numbers, so its table and migration history stay valid."""

    name = "lfs.order_numbers"
    label = "lfs_order_numbers"

