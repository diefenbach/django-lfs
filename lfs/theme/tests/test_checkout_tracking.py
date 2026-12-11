"""GA4 checkout tracking on check-and-pay: with lfs_gtm installed, shipping and payment are pushed once.

lfs_gtm is not in the test settings' INSTALLED_APPS (other theme tests check the shop without it), so the test adds
it and, from lfs-gtm 1.3 on, migrates its tables as a shop does on upgrading: the migration copies the setting
``GTM_ID`` into the shop's container ID, which lfs-gtm 1.3 reads instead of the setting.
"""

import importlib.util

import pytest
from django.conf import settings
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse

pytestmark = pytest.mark.skipif(not importlib.util.find_spec("lfs_gtm"), reason="needs the lfs_gtm add-on")


@pytest.fixture
def gtm_installed(checkout_client):
    """lfs_gtm installed with the container ID GTM-TEST; its tables are created (lfs-gtm 1.3+) and dropped again.

    It needs the shop of ``checkout_client``: the migration copies ``GTM_ID`` into it.
    """
    has_migrations = importlib.util.find_spec("lfs_gtm.migrations") is not None
    with override_settings(INSTALLED_APPS=[*settings.INSTALLED_APPS, "lfs_gtm"], GTM_ID="GTM-TEST"):
        if has_migrations:
            call_command("migrate", "lfs_gtm", verbosity=0)
        yield
        if has_migrations:
            call_command("migrate", "lfs_gtm", "zero", verbosity=0)
    cache.clear()


def test_check_and_pay_pushes_shipping_and_payment_info_once(checkout_client, gtm_installed):
    first = checkout_client.get(reverse("lfs_checkout_check_and_pay")).content.decode()
    second = checkout_client.get(reverse("lfs_checkout_check_and_pay")).content.decode()

    assert 'id="add-shipping-info-event"' in first and '"shipping_tier": "Spedition"' in first
    assert 'id="add-payment-info-event"' in first and '"payment_type": "Vorkasse"' in first
    assert "add-payment-info-event" not in second
