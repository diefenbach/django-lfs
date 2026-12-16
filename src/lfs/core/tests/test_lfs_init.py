"""lfs_init sets up a new shop: slots for portlets but no portlets, since the theme navigates with menus, only the
action group the theme shows, and PayPal only when lfs_paypal is installed."""

import pytest
from django.core.management import call_command
from portlets.models import PortletAssignment, Slot

from lfs.core.models import Action, ActionGroup
from lfs.core.utils import import_symbol
from lfs.payment.models import PaymentMethod
from lfs.tests.utils import requires_addon


@pytest.mark.django_db
def test_lfs_init_creates_the_slots_but_assigns_no_portlets():
    call_command("lfs_init")

    assert sorted(Slot.objects.values_list("name", flat=True)) == ["Left", "Right"]
    assert PortletAssignment.objects.count() == 0


@pytest.mark.django_db
def test_lfs_init_creates_only_the_footer_actions_the_theme_shows():
    """The theme shows no "Tabs" group: a new shop got one with a "Contact" action that appeared nowhere."""
    call_command("lfs_init")

    assert list(ActionGroup.objects.values_list("name", flat=True)) == ["Footer"]
    actions = Action.objects.order_by("group__name", "position").values_list("group__name", "title")
    assert list(actions) == [("Footer", "Terms and Conditions"), ("Footer", "Imprint")]


@requires_addon("lfs_paypal")
@pytest.mark.django_db
def test_lfs_init_offers_paypal_when_lfs_paypal_is_installed(settings):
    if "lfs_paypal" not in settings.INSTALLED_APPS:
        settings.INSTALLED_APPS = [*settings.INSTALLED_APPS, "lfs_paypal"]
    call_command("lfs_init")

    paypal = PaymentMethod.objects.get(name="PayPal")
    assert import_symbol(paypal.module).__name__ == "PayPalProcessor"


@pytest.mark.django_db
def test_lfs_init_offers_no_paypal_without_lfs_paypal(settings):
    settings.INSTALLED_APPS = [app for app in settings.INSTALLED_APPS if app != "lfs_paypal"]
    call_command("lfs_init")

    assert not PaymentMethod.objects.filter(name="PayPal").exists()
    assert PaymentMethod.objects.filter(name="Prepayment").exists()


@pytest.mark.django_db
def test_lfs_init_creates_each_payment_method_once_without_lfs_paypal(settings):
    """Prepayment used to be created twice: once with the next free id, once more with the id 4 forced on it."""
    settings.INSTALLED_APPS = [app for app in settings.INSTALLED_APPS if app != "lfs_paypal"]
    call_command("lfs_init")

    assert list(PaymentMethod.objects.order_by("priority").values_list("name", flat=True)) == [
        "Direct debit",
        "Cash on delivery",
        "Prepayment",
    ]
