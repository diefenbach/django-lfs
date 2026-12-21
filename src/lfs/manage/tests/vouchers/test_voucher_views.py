"""The voucher management, tested through real requests as a shop manager: voucher groups (start page, search, add,
save, delete), creating vouchers with generated numbers, filtering and deleting them, and the voucher number
options."""

import datetime
import re

import pytest
from django.contrib.messages import get_messages
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from lfs.cart.models import Cart
from lfs.voucher.models import RESERVATION_MINUTES, Voucher, VoucherGroup, VoucherOptions, VoucherReservation
from lfs.voucher.settings import ABSOLUTE, PERCENTAGE

pytestmark = pytest.mark.django_db


@pytest.fixture
def xmas(db) -> VoucherGroup:
    """A voucher group."""
    return VoucherGroup.objects.create(name="Xmas", position=10)


def tab(name: str, group: VoucherGroup) -> str:
    """Return the URL of the voucher group tab ``name``."""
    return reverse(name, kwargs={"id": group.id})


def messages_of(response) -> list[str]:
    """Return the messages the request added for the manager."""
    return [str(m) for m in get_messages(response.wsgi_request)]


def new_vouchers(**changes) -> dict[str, str]:
    """Return the POST data of the form that creates vouchers."""
    data = {
        "add_vouchers": "1",
        "amount": "3",
        "value": "10",
        "kind_of": str(ABSOLUTE),
        "start_date": "2026-12-01",
        "end_date": "2026-12-31",
        "effective_from": "50",
        "limit": "1",
        "sums_up": "on",
    }
    data.update(changes)
    return data


def voucher(group: VoucherGroup, number: str, **fields) -> Voucher:
    """Create a voucher in ``group``."""
    return Voucher.objects.create(group=group, number=number, kind_of=ABSOLUTE, value=10.0, **fields)


class TestVoucherGroups:
    def test_start_page_opens_a_group(self, manager, xmas):
        assert manager.get(reverse("lfs_manage_voucher_groups"))["Location"] == tab("lfs_manage_voucher_group", xmas)

    def test_start_page_without_groups_shows_the_empty_page(self, manager):
        response = manager.get(reverse("lfs_manage_voucher_groups"))

        assert response["Location"] == reverse("lfs_manage_no_voucher_groups")

    def test_search_filters_the_groups_case_insensitive(self, manager, xmas):
        VoucherGroup.objects.create(name="Easter")

        response = manager.get(tab("lfs_manage_voucher_group", xmas), {"q": "XM"})

        assert list(response.context["voucher_groups"]) == [xmas]

    def test_adds_a_group_with_its_creator(self, manager, admin_user):
        response = manager.post(reverse("lfs_manage_add_voucher_group"), {"name": "Easter"})

        easter = VoucherGroup.objects.get(name="Easter")
        assert easter.creator == admin_user
        assert response["Location"] == tab("lfs_manage_voucher_group", easter)
        assert messages_of(response) == ["Voucher group has been added."]

    def test_saves_the_name(self, manager, xmas):
        response = manager.post(tab("lfs_manage_voucher_group", xmas), {"name": "Christmas"})

        xmas.refresh_from_db()
        assert xmas.name == "Christmas"
        assert messages_of(response) == ["Voucher group has been saved."]

    def test_deleting_a_group_deletes_its_vouchers(self, manager, xmas):
        voucher(xmas, "AAAA")
        other = voucher(VoucherGroup.objects.create(name="Easter"), "BBBB")

        response = manager.post(reverse("lfs_delete_voucher_group", kwargs={"id": xmas.id}))

        assert not VoucherGroup.objects.filter(pk=xmas.pk).exists()
        assert list(Voucher.objects.all()) == [other]
        assert response["Location"] == reverse("lfs_manage_voucher_groups")


class TestCreatingVouchers:
    def test_creates_the_amount_with_the_entered_values(self, manager, xmas, admin_user):
        response = manager.post(tab("lfs_manage_voucher_group_vouchers", xmas), new_vouchers(kind_of=str(PERCENTAGE)))

        vouchers = list(xmas.vouchers.all())
        assert len(vouchers) == 3
        assert len({v.number for v in vouchers}) == 3
        v = vouchers[0]
        assert (v.kind_of, v.value, v.effective_from, v.limit, v.sums_up, v.creator) == (
            PERCENTAGE,
            10.0,
            50.0,
            1,
            True,
            admin_user,
        )
        assert (v.start_date, v.end_date) == (datetime.date(2026, 12, 1), datetime.date(2026, 12, 31))
        assert messages_of(response) == ["Vouchers have been created."]

    def test_takes_the_dates_in_the_managers_language(self, manager, xmas, settings):
        """The date picker of a German shop sends 04.12.2026; it used to crash the creation."""
        settings.LANGUAGE_CODE = "de"

        response = manager.post(
            tab("lfs_manage_voucher_group_vouchers", xmas),
            new_vouchers(amount="1", start_date="04.12.2026", end_date="31.12.2026"),
        )

        v = xmas.vouchers.get()
        assert (v.start_date, v.end_date) == (datetime.date(2026, 12, 4), datetime.date(2026, 12, 31))
        assert response.status_code == 302

    def test_the_form_says_how_to_create_unlimited_vouchers(self, manager, xmas, settings):
        """The limit starts at 1; without the hint a manager cannot tell that 0 makes a voucher unlimited."""
        settings.LANGUAGE_CODE = "de"

        response = manager.get(tab("lfs_manage_voucher_group_vouchers", xmas))

        assert "Wie oft der Gutschein eingelöst werden kann; 0 für unbegrenzt." in response.content.decode()

    def test_numbers_follow_the_options(self, manager, xmas):
        VoucherOptions.objects.create(number_prefix="X-", number_length=6, number_letters="AB")

        manager.post(tab("lfs_manage_voucher_group_vouchers", xmas), new_vouchers(amount="1"))

        number = xmas.vouchers.get().number
        assert number.startswith("X-") and len(number) == 8 and set(number[2:]) <= {"A", "B"}

    def test_refuses_an_incomplete_form(self, manager, xmas):
        manager.post(tab("lfs_manage_voucher_group_vouchers", xmas), new_vouchers(value=""))

        assert not xmas.vouchers.exists()

    @pytest.mark.parametrize("field", ["value", "effective_from"])
    @pytest.mark.parametrize("amount", ["1e20", "12.345"])
    def test_refuses_an_amount_that_does_not_fit_in_cents(self, manager, xmas, field, amount):
        """Both are stored with two places and at most 12 digits; a float form field let 1e20 through to the
        database, where PostgreSQL refuses it."""
        response = manager.post(tab("lfs_manage_voucher_group_vouchers", xmas), new_vouchers(**{field: amount}))

        assert response.status_code == 302
        assert not xmas.vouchers.exists()

    def test_stops_when_the_options_allow_no_more_unique_numbers(self, manager, xmas):
        """One letter and a length of one allow a single number."""
        VoucherOptions.objects.create(number_length=1, number_letters="A")

        response = manager.post(tab("lfs_manage_voucher_group_vouchers", xmas), new_vouchers(amount="3"))

        assert xmas.vouchers.count() == 1
        assert "Unable to create unique vouchers for the options specified." in messages_of(response)


class TestListingAndDeletingVouchers:
    def listed(self, manager, group, **params) -> list[str]:
        """Return the numbers of the vouchers listed on the group's vouchers tab."""
        return sorted(
            v.number for v in manager.get(tab("lfs_manage_voucher_group_vouchers", group), params).context["vouchers"]
        )

    def test_filters_by_number_and_usage(self, manager, xmas):
        voucher(xmas, "SUMMER1", used_amount=1)
        voucher(xmas, "SUMMER2")
        voucher(xmas, "WINTER")

        assert self.listed(manager, xmas, voucher_search="summer") == ["SUMMER1", "SUMMER2"]
        assert self.listed(manager, xmas, usage_filter="used") == ["SUMMER1"]
        assert self.listed(manager, xmas, usage_filter="unused") == ["SUMMER2", "WINTER"]


class TestDeletingVouchers:
    """Deleting vouchers is confirmed in a modal; only the modal's form posts to the delete endpoint."""

    def confirm(self, client, group: VoucherGroup, *ids) -> str:
        """Return the content of the confirmation modal for the vouchers ``ids`` of ``group``."""
        response = client.get(
            reverse("lfs_manage_delete_vouchers_confirm", kwargs={"id": group.id}), {"voucher-ids": ids}
        )
        assert response.status_code == 200
        return response.content.decode()

    def delete(self, client, group: VoucherGroup, *ids):
        """Post the confirmation of deleting the vouchers ``ids`` of ``group``."""
        return client.post(reverse("lfs_manage_delete_vouchers", kwargs={"id": group.id}), {"voucher-ids": ids})

    def test_confirmation_says_how_many_are_deleted_and_how_many_were_used(self, manager, xmas):
        new, used = voucher(xmas, "NEW"), voucher(xmas, "USED", used_amount=1)
        voucher(xmas, "UNSELECTED")

        content = self.confirm(manager, xmas, new.id, used.id)

        assert "2 vouchers will be deleted." in content
        assert "1 of them has already been used." in content
        assert xmas.vouchers.count() == 3

    def test_confirmation_without_used_vouchers_does_not_mention_uses(self, manager, xmas):
        content = self.confirm(manager, xmas, voucher(xmas, "NEW").id)

        assert "1 voucher will be deleted." in content
        assert "already been used" not in content

    def test_confirmation_without_selection_asks_to_select(self, manager, xmas):
        voucher(xmas, "NEW")

        content = self.confirm(manager, xmas)

        assert "Please select the vouchers you want to delete first." in content
        assert "will be deleted" not in content

    def test_confirmation_ignores_vouchers_of_another_group_and_malformed_ids(self, manager, xmas):
        other = voucher(VoucherGroup.objects.create(name="Easter"), "EASTER")

        content = self.confirm(manager, xmas, other.id, "abc")

        assert "Please select the vouchers you want to delete first." in content

    def test_deletes_the_confirmed_vouchers(self, manager, xmas):
        keep, delete = voucher(xmas, "KEEP"), voucher(xmas, "DELETE")

        response = self.delete(manager, xmas, delete.id)

        assert list(xmas.vouchers.all()) == [keep]
        assert response["Location"] == tab("lfs_manage_voucher_group_vouchers", xmas)
        assert messages_of(response) == ["1 vouchers have been deleted."]

    def test_the_tab_form_without_confirmation_deletes_nothing(self, manager, xmas):
        v = voucher(xmas, "KEEP")

        manager.post(tab("lfs_manage_voucher_group_vouchers", xmas), {"delete_vouchers": "1", "voucher-ids": [v.id]})

        assert list(xmas.vouchers.all()) == [v]

    def test_deleting_needs_a_post(self, manager, xmas):
        v = voucher(xmas, "KEEP")

        response = manager.get(reverse("lfs_manage_delete_vouchers", kwargs={"id": xmas.id}), {"voucher-ids": v.id})

        assert response.status_code == 405
        assert list(xmas.vouchers.all()) == [v]

    def test_does_not_delete_vouchers_of_another_group(self, manager, xmas):
        other = voucher(VoucherGroup.objects.create(name="Easter"), "EASTER")

        response = self.delete(manager, xmas, other.id)

        assert Voucher.objects.filter(pk=other.pk).exists()
        assert messages_of(response) == []

    def test_no_selection_or_malformed_ids_delete_nothing(self, manager, xmas):
        v = voucher(xmas, "KEEP")

        for ids in [(), ("abc",)]:
            response = self.delete(manager, xmas, *ids)
            assert response["Location"] == tab("lfs_manage_voucher_group_vouchers", xmas)

        assert list(xmas.vouchers.all()) == [v]

    def test_unknown_group_gives_404(self, manager, xmas):
        v = voucher(xmas, "KEEP")
        unknown = VoucherGroup(id=xmas.id + 1)

        assert self.delete(manager, unknown, v.id).status_code == 404
        assert manager.get(reverse("lfs_manage_delete_vouchers_confirm", kwargs={"id": xmas.id + 1})).status_code == 404
        assert list(xmas.vouchers.all()) == [v]

    def test_users_without_the_manage_permission_delete_nothing(self, client, regular_user, xmas):
        v = voucher(xmas, "KEEP")
        client.force_login(regular_user)

        self.delete(client, xmas, v.id)
        confirmation = client.get(
            reverse("lfs_manage_delete_vouchers_confirm", kwargs={"id": xmas.id}), {"voucher-ids": v.id}
        )

        assert list(xmas.vouchers.all()) == [v]
        assert "will be deleted" not in confirmation.content.decode()


TODAY = datetime.date.today()
DAY = datetime.timedelta(days=1)


def reserve(v: Voucher, minutes_ago: int = 0) -> None:
    """Reserve a use of ``v`` for a new cart, ``minutes_ago`` minutes ago."""
    VoucherReservation.objects.create(
        voucher=v,
        cart=Cart.objects.create(session=f"s{VoucherReservation.objects.count()}"),
        created=timezone.now() - datetime.timedelta(minutes=minutes_ago),
    )


class TestStatusAndUsesInTheList:
    def cells(self, html: str, number: str) -> dict[str, str]:
        """Return the texts of the status, uses and reserved columns in the list row of the voucher ``number``."""
        rows = [r for r in html.split("<tr") if f">{number}<" in r]
        assert len(rows) == 1
        tds = re.findall(r"<td[^>]*>(.*?)</td>", rows[0].split("</tr>")[0], re.S)
        texts = [" ".join(re.sub(r"<[^>]+>", " ", td).split()) for td in tds]
        return dict(zip(["status", "uses", "reserved"], texts[6:9]))

    def list_page(self, manager, group: VoucherGroup) -> str:
        return manager.get(tab("lfs_manage_voucher_group_vouchers", group)).content.decode()

    @pytest.mark.parametrize(
        "fields, reservations, status",
        [
            ({"active": False, "start_date": TODAY + DAY, "used_amount": 1}, 0, "Inactive"),
            ({"start_date": TODAY + DAY, "end_date": TODAY + 2 * DAY}, 0, "Not valid yet"),
            ({"end_date": TODAY - DAY, "used_amount": 1}, 0, "Expired"),
            ({"used_amount": 1}, 0, "Used up"),
            ({"limit": 2, "used_amount": 1}, 1, "Reserved"),
            ({"limit": 2, "used_amount": 1}, 0, "Valid"),
            ({"limit": 0, "used_amount": 5}, 3, "Valid"),
        ],
        ids=["inactive", "not valid yet", "expired", "used up", "reserved", "valid", "unlimited"],
    )
    def test_shows_the_status(self, manager, xmas, fields, reservations, status):
        values = {"start_date": TODAY - DAY, "end_date": TODAY + DAY}
        values.update(fields)
        v = voucher(xmas, "V1", **values)
        for _ in range(reservations):
            reserve(v)

        assert self.cells(self.list_page(manager, xmas), "V1")["status"] == status

    def test_an_expired_reservation_does_not_count(self, manager, xmas):
        v = voucher(xmas, "V1", start_date=TODAY - DAY, end_date=TODAY + DAY)
        reserve(v, minutes_ago=RESERVATION_MINUTES + 1)

        assert self.cells(self.list_page(manager, xmas), "V1") == {
            "status": "Valid",
            "uses": "0 / 1",
            "reserved": "\u2013",
        }

    def test_shows_the_uses_and_the_reservations_in_their_own_columns(self, manager, xmas):
        reserved = voucher(xmas, "RESERVED", limit=3, used_amount=1)
        reserve(reserved)
        reserve(reserved)
        unlimited = voucher(xmas, "UNLIMITED", limit=0, used_amount=4)
        reserve(unlimited)
        voucher(xmas, "NONE", limit=2)

        page = self.list_page(manager, xmas)

        uses_and_reserved = {
            n: (c["uses"], c["reserved"]) for n in ("RESERVED", "UNLIMITED", "NONE") if (c := self.cells(page, n))
        }
        assert uses_and_reserved == {
            "RESERVED": ("1 / 3", "2"),
            "UNLIMITED": ("4 / \u221e", "1"),
            "NONE": ("0 / 2", "\u2013"),
        }

    def test_the_list_takes_the_same_number_of_queries_for_more_vouchers(self, manager, xmas):
        def queries() -> int:
            with CaptureQueriesContext(connection) as captured:
                self.list_page(manager, xmas)
            return len(captured)

        reserve(voucher(xmas, "V0"))
        few = queries()
        for i in range(1, 6):
            reserve(voucher(xmas, f"V{i}", limit=3))

        assert queries() == few


class TestOptions:
    def test_saves_the_number_options(self, manager, xmas):
        response = manager.post(
            tab("lfs_manage_voucher_group_options", xmas),
            {"number_prefix": "LFS-", "number_suffix": "", "number_length": "7", "number_letters": "XYZ"},
        )

        options = VoucherOptions.objects.get()
        assert (options.number_prefix, options.number_length, options.number_letters) == ("LFS-", 7, "XYZ")
        assert response["Location"] == tab("lfs_manage_voucher_group_options", xmas)
        assert messages_of(response) == ["Voucher options have been saved."]
