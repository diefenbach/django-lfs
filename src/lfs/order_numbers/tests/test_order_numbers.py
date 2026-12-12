"""The default order number generator: unique numbers under concurrent checkouts, and the startup check for the
generator path of the former package lfs-order-numbers."""

import logging
import threading

import pytest
from django.core.management import call_command
from django.core.management.base import SystemCheckError
from django.db import connection

from lfs.order_numbers.models import OrderNumberGenerator


def test_check_reports_the_generator_path_of_the_former_package(settings):
    settings.LFS_ORDER_NUMBER_GENERATOR = "lfs_order_numbers.models.OrderNumberGenerator"

    with pytest.raises(SystemCheckError) as error:
        call_command("check")

    assert "lfs_order_numbers.E001" in str(error.value)
    assert "lfs.order_numbers.models.OrderNumberGenerator" in str(error.value)


def test_check_accepts_the_default_generator(settings):
    if hasattr(settings, "LFS_ORDER_NUMBER_GENERATOR"):
        del settings.LFS_ORDER_NUMBER_GENERATOR

    call_command("check")


@pytest.mark.skipif(
    connection.vendor != "postgresql", reason="needs row locks; run with PGHOST set (tests/settings.py)"
)
@pytest.mark.django_db(transaction=True)
def test_concurrent_checkouts_get_distinct_numbers():
    """Each checkout loads the generator, then asks for a number, as lfs.order.utils.add_order does.

    The barrier lets all checkouts load the generator before any of them asks for a number, the moment two
    customers place their orders at once.
    """
    OrderNumberGenerator.objects.create(id="order_number", format="LFS-%05d")
    checkouts = 4
    barrier = threading.Barrier(checkouts)
    numbers: list[str] = []
    errors: list[BaseException] = []

    def checkout() -> None:
        try:
            generator = OrderNumberGenerator.objects.get(id="order_number")
            barrier.wait()
            numbers.append(generator.get_next())
        except BaseException as error:  # reported by the assertion below
            errors.append(error)
        finally:
            connection.close()

    threads = [threading.Thread(target=checkout) for _ in range(checkouts)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert errors == []
    assert sorted(numbers) == ["LFS-00001", "LFS-00002", "LFS-00003", "LFS-00004"]
    assert OrderNumberGenerator.objects.get(id="order_number").last == checkouts


@pytest.mark.django_db
def test_an_unusable_stored_format_falls_back_to_the_plain_number_and_logs_it(caplog):
    """A format stored before the form validated it must not make every checkout fail."""
    generator = OrderNumberGenerator.objects.create(id="order_number", last=7, format="Order {}")

    with caplog.at_level(logging.ERROR, logger="lfs.order_numbers.models"):
        number = generator.get_next()

    assert number == 8
    assert OrderNumberGenerator.objects.get(id="order_number").last == 8
    assert "Order {}" in caplog.text and caplog.records[0].exc_info
