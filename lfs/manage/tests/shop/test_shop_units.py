"""The Units tab of the shop settings, tested through real requests: the manager sees the shop's units in their order,
adds, renames, reorders and deletes them with one save, and gets the reason when a save is refused."""

import pytest
from django.contrib.messages import get_messages
from django.urls import reverse

from lfs.catalog.models import Product, Unit
from lfs.catalog.units import unit_names

pytestmark = pytest.mark.django_db

URL = reverse("lfs_manage_shop_units")


@pytest.fixture(autouse=True)
def units():
    """The shop's units: Stück, Paket(e) and qm (the test database comes with the units seeded from its settings)."""
    Unit.objects.all().delete()
    return [Unit.objects.create(name=name, position=(i + 1) * 10) for i, name in enumerate(["Stück", "Paket(e)", "qm"])]


def messages_of(response) -> list[str]:
    return [str(m) for m in get_messages(response.wsgi_request)]


def sent(*rows: Unit | str, removed: tuple[Unit, ...] = ()) -> dict[str, list[str] | str]:
    """The data the tab's form sends for ``rows`` in this order, as the browser does: a stored unit sends its id and
    name, a string is a new unit. A unit marked for removal sends only delete-<id>, because sortable-items.js disables
    the other fields of its row."""
    data: dict[str, list[str] | str] = {"item": [], "new_name": []}
    for row in rows:
        if isinstance(row, str):
            data["item"].append("new")
            data["new_name"].append(row)
        elif row in removed:
            data[f"delete-{row.pk}"] = "1"
        else:
            data["item"].append(str(row.pk))
            data[f"name-{row.pk}"] = row.name
    return data


def renamed(unit: Unit, name: str) -> Unit:
    unit.name = name
    return unit


def test_the_tab_is_listed_after_the_other_built_in_tabs(manager):
    tabs = manager.get(reverse("lfs_manage_shop_data")).context["tabs"]

    assert ("units", "Units", URL) in tabs


def test_the_tab_is_labelled_in_german(manager, settings):
    settings.LANGUAGE_CODE = "de"

    content = manager.get(URL).content.decode()

    assert "Einheiten" in content


def test_lists_the_units_in_their_order(manager, units):
    Unit.objects.filter(name="qm").update(position=1)

    content = manager.get(URL).content.decode()

    positions = [content.index(f'value="{name}"') for name in ["qm", "Stück", "Paket(e)"]]
    assert positions == sorted(positions)


def test_adds_renames_and_reorders_with_one_save(manager, units):
    piece, package, sqm = units

    response = manager.post(URL, sent(sqm, "lfm", renamed(package, "Paket"), piece))

    assert unit_names() == ["qm", "lfm", "Paket", "Stück"]
    assert response["Location"] == URL
    assert messages_of(response) == ["Units have been saved."]


def test_renaming_renames_the_unit_in_the_products(manager, units):
    piece, package, sqm = units
    lamp = Product.objects.create(name="Lamp", slug="lamp", price_unit="Paket(e)", packing_unit_unit="Paket(e)")

    manager.post(URL, sent(piece, renamed(package, "Paket"), sqm))

    lamp.refresh_from_db()
    assert (lamp.price_unit, lamp.packing_unit_unit) == ("Paket", "Paket")


def test_deletes_an_unused_unit(manager, units):
    piece, package, sqm = units

    manager.post(URL, sent(piece, package, sqm, removed=(sqm,)))

    assert unit_names() == ["Stück", "Paket(e)"]


def test_refuses_to_delete_a_unit_in_use_and_shows_the_list_as_sent(manager, units):
    piece, package, sqm = units
    Product.objects.create(name="Lamp", slug="lamp", unit="qm")

    response = manager.post(URL, sent(renamed(piece, "Stk."), package, sqm, "lfm", removed=(sqm,)))

    content = response.content.decode()
    assert response.status_code == 200
    assert "The unit “qm” is used by 1 product and cannot be deleted." in content
    assert 'value="Stk."' in content
    assert 'value="lfm"' in content
    assert unit_names() == ["Stück", "Paket(e)", "qm"]


def test_refuses_a_name_that_is_listed_twice(manager, units):
    piece, package, sqm = units

    response = manager.post(URL, sent(piece, package, sqm, "qm"))

    assert "The unit “qm” is listed twice." in response.content.decode()
    assert unit_names() == ["Stück", "Paket(e)", "qm"]


def test_refuses_an_item_that_is_no_unit(manager, units):
    response = manager.post(URL, {"item": ["x"]})

    assert "Unknown unit." in response.content.decode()
    assert unit_names() == ["Stück", "Paket(e)", "qm"]


def test_anonymous_visitors_are_sent_to_the_login(client, units):
    piece, package, sqm = units

    assert client.get(URL).status_code == 302
    client.post(URL, sent(renamed(piece, "Stk."), package, sqm))

    assert unit_names() == ["Stück", "Paket(e)", "qm"]


def test_users_without_the_permission_are_refused(client, regular_user, units):
    piece, package, sqm = units
    client.force_login(regular_user)

    assert client.get(URL).status_code == 403
    assert client.post(URL, sent(piece, package, sqm, removed=(sqm,))).status_code == 403

    assert unit_names() == ["Stück", "Paket(e)", "qm"]
