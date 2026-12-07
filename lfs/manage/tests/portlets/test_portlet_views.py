"""The portlet management, tested through real requests as a shop manager: the Portlets tab of a page, the add and
edit forms that only stage a portlet on the page, the confirmation of removals and the one save that stores
everything. The same views serve the portlets of the shop, categories, products and manufacturers."""

from urllib.parse import urlencode

import pytest
from django.contrib.contenttypes.models import ContentType
from django.contrib.messages import get_messages
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.http import QueryDict
from django.urls import reverse
from portlets.models import PortletAssignment, PortletBlocking, PortletRegistration, Slot
from portlets.utils import register_portlet

from lfs.catalog.models import Category, Product
from lfs.core.utils import get_default_shop
from lfs.manufacturer.models import Manufacturer
from lfs.page.models import Page
from lfs.portlet.models import CartPortlet, LatestPortlet, TextPortlet

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def text_portlets():
    """Text portlets are registered and there are a left and a right slot."""
    register_portlet(TextPortlet, "Text")
    register_portlet(LatestPortlet, "Latest")
    Slot.objects.get_or_create(name="Left")
    Slot.objects.get_or_create(name="Right")


@pytest.fixture
def page():
    Page.objects.get_or_create(pk=1, defaults={"title": "Root", "slug": "root"})
    return Page.objects.create(title="Imprint", slug="imprint", active=True)


def slot(name: str) -> Slot:
    return Slot.objects.get(name=name)


def assign(obj, title: str, slot_name: str = "Left", position: int = 10) -> PortletAssignment:
    """Put a text portlet with the given title into the slot of ``obj``."""
    return PortletAssignment.objects.create(
        slot=slot(slot_name), content=obj, portlet=TextPortlet.objects.create(title=title), position=position
    )


def titles(obj, slot_name: str = "Left") -> list[tuple[str, int]]:
    """Return the titles and positions of the portlets in the slot of ``obj``."""
    ct = ContentType.objects.get_for_model(obj)
    return [
        (pa.portlet.title, pa.position)
        for pa in PortletAssignment.objects.filter(content_type=ct, content_id=obj.id, slot=slot(slot_name)).order_by(
            "position"
        )
    ]


def object_kwargs(obj) -> dict:
    return {"object_type_id": ContentType.objects.get_for_model(obj).id, "object_id": obj.id}


def messages_of(response) -> list[str]:
    """Return the messages the request added for the manager."""
    return [str(m) for m in get_messages(response.wsgi_request)]


def entry(slot_name: str, key: str) -> str:
    """A portlet of the save: the slot it is in and its key (``pa-<id>`` stored, ``new-<token>`` added)."""
    return f"{slot(slot_name).id}:{key}"


def save(manager, obj, data: dict):
    return manager.post(reverse("lfs_save_portlets", kwargs=object_kwargs(obj)), data)


def test_the_portlets_tab_shows_the_slots_with_their_portlets(manager, page):
    assign(page, "Opening hours")

    content = manager.get(reverse("lfs_manage_page_portlets", kwargs={"id": page.id})).context["portlets"]

    assert "Opening hours" in content and "Left" in content and "Right" in content


def test_the_portlets_tab_offers_a_tile_for_each_active_portlet_type(manager, page):
    PortletRegistration.objects.filter(type="latestportlet").update(active=False)

    content = manager.get(reverse("lfs_manage_page_portlets", kwargs={"id": page.id})).context["portlets"]

    assert 'data-portlet-type="textportlet"' in content
    assert 'data-portlet-type="latestportlet"' not in content


class TestAddForm:
    """The add form validates a new portlet and puts it on the page as a row; nothing is stored."""

    def url(self, page) -> str:
        return reverse("lfs_add_portlet", kwargs=object_kwargs(page))

    def test_shows_the_form_of_the_chosen_type(self, manager, page):
        response = manager.get(self.url(page), {"portlet_type": "textportlet"})

        assert response.context["portlet_type_name"] == "Text"
        assert "portlet-title" in response.content.decode()

    def test_keeps_the_slot_and_position_it_was_dropped_at_without_asking_for_a_slot(self, manager, page):
        response = manager.get(
            self.url(page), {"portlet_type": "textportlet", "slot": slot("Right").id, "position": "1"}
        )

        content = response.content.decode()
        assert "<select" not in content
        assert f'<input type="hidden" name="slot" value="{slot("Right").id}"' in content
        assert '<input type="hidden" name="position" value="1"' in content

    def test_shows_the_staged_values_of_a_new_portlet_again(self, manager, page):
        data = urlencode({"portlet_type": "textportlet", "portlet-title": "Opening hours"})

        response = manager.get(self.url(page), {"portlet_type": "textportlet", "key": "new-1", "data": data})

        assert response.context["form"]["title"].value() == "Opening hours"
        assert 'name="key" value="new-1"' in response.content.decode()

    def test_apply_puts_a_new_row_on_the_page_and_stores_nothing(self, manager, page):
        response = manager.post(
            self.url(page),
            {
                "portlet_type": "textportlet",
                "slot": slot("Right").id,
                "position": "0",
                "portlet-title": "Opening hours",
                "portlet-text": "9-5",
            },
        )

        content = response.content.decode()
        assert response["HX-Retarget"] == "#portlet-staging"
        assert "Opening hours" in content and "data-new" in content
        key = response.context["row"]["key"]
        assert f'name="portlets" value="{slot("Right").id}:{key}"' in content
        assert response.context["row"]["data"] == urlencode(
            {"portlet_type": "textportlet", "portlet-title": "Opening hours", "portlet-text": "9-5"}
        )
        assert not PortletAssignment.objects.exists()
        assert not TextPortlet.objects.exists()

    def test_apply_keeps_the_key_of_a_new_row_edited_again(self, manager, page):
        response = manager.post(
            self.url(page),
            {"portlet_type": "textportlet", "slot": slot("Left").id, "key": "new-7", "portlet-title": "Hours"},
        )

        assert response.context["row"]["key"] == "new-7"

    @pytest.mark.parametrize("slot_id", ["", "99999", "left"])
    def test_an_unknown_slot_is_refused(self, manager, page, slot_id: str):
        response = manager.post(self.url(page), {"portlet_type": "textportlet", "slot": slot_id, "portlet-title": "X"})

        assert response.context["slot_error"]
        assert "HX-Retarget" not in response

    def test_an_invalid_portlet_form_is_shown_again(self, manager, page):
        response = manager.post(
            self.url(page), {"portlet_type": "latestportlet", "slot": slot("Left").id, "portlet-limit": "many"}
        )

        assert response.context["form"].errors["limit"]
        assert "HX-Retarget" not in response
        assert not LatestPortlet.objects.exists()

    @pytest.mark.parametrize("portlet_type", ["user", "page", "nosuchportlet"])
    def test_only_registered_portlet_types_are_offered(self, manager, page, portlet_type: str):
        """The type comes from the request; other models must not be used as portlets."""
        shown = manager.get(self.url(page), {"portlet_type": portlet_type})
        posted = manager.post(
            self.url(page), {"portlet_type": portlet_type, "slot": slot("Left").id, "portlet-title": "X"}
        )

        assert "Invalid portlet type." in shown.content.decode()
        assert "Invalid portlet type." in posted.content.decode()

    def test_a_deactivated_portlet_type_is_not_offered(self, manager, page):
        PortletRegistration.objects.filter(type="textportlet").update(active=False)

        response = manager.get(self.url(page), {"portlet_type": "textportlet"})

        assert "Invalid portlet type." in response.content.decode()

    def test_without_a_type_asks_for_one(self, manager, page):
        response = manager.get(self.url(page))

        assert "Please select a portlet type." in response.content.decode()


class TestDrop:
    """A portlet type dropped into a slot (or clicked) is added at once, as a row marked "New" with the portlet's
    defaults and its translated type name as title; nothing is stored, no form is shown."""

    @pytest.fixture(autouse=True)
    def german(self, settings):
        settings.LANGUAGE_CODE = "de"

    def drop(self, manager, page, **data):
        return manager.post(
            reverse("lfs_add_portlet", kwargs=object_kwargs(page)),
            {"portlet_type": "latestportlet", "defaults": "1", **data},
        )

    def test_adds_a_new_row_with_the_defaults_and_the_translated_name_as_title(self, manager, page):
        response = self.drop(manager, page, slot=slot("Right").id, position="1")

        content = response.content.decode()
        assert response["HX-Retarget"] == "#portlet-staging"
        assert "data-new" in content and 'data-position="1"' in content
        assert response.context["row"]["title"] == "Neueste Produkte"
        data = QueryDict(response.context["row"]["data"])
        assert data["portlet-title"] == "Neueste Produkte"
        assert data["portlet-limit"] == "5"
        assert f'name="portlets" value="{slot("Right").id}:{response.context["row"]["key"]}"' in content
        assert not LatestPortlet.objects.exists()

    def test_a_click_adds_at_the_end_of_the_first_slot(self, manager, page):
        response = self.drop(manager, page)

        assert response.context["row"]["slot_id"] == Slot.objects.first().id
        assert 'data-position=""' in response.content.decode()

    def test_save_stores_the_added_portlet_with_its_defaults(self, manager, page):
        row = self.drop(manager, page, slot=slot("Left").id).context["row"]

        save(manager, page, {"portlets": [entry("Left", row["key"])], f"data-{row['key']}": row["data"]})

        portlet = PortletAssignment.objects.get().portlet
        assert (portlet.title, portlet.limit, portlet.current_category) == ("Neueste Produkte", 5, False)

    def test_a_type_that_cannot_be_added_with_its_defaults_opens_its_form(self, manager, page, mocker):
        mocker.patch.object(LatestPortlet._meta.get_field("limit"), "default", None)

        response = self.drop(manager, page, slot=slot("Left").id)

        assert "HX-Retarget" not in response
        assert response.context["form"].errors["limit"]
        assert "Portlet „Neueste Produkte“ hinzufügen" in response.content.decode()


class TestEditForm:
    """The edit form validates a changed portlet and puts its row on the page again, marked; nothing is stored."""

    def test_shows_the_stored_or_the_staged_values(self, manager, page):
        pa = assign(page, "Opening hours")
        url = reverse("lfs_edit_portlet", kwargs={"portletassignment_id": pa.id})

        stored = manager.get(url)
        staged = manager.get(url, {"data": urlencode({"portlet-title": "Hours"})})

        assert stored.context["form"]["title"].value() == "Opening hours"
        assert staged.context["form"]["title"].value() == "Hours"

    def test_keeps_the_slot_of_the_row_without_asking_for_a_slot(self, manager, page):
        pa = assign(page, "Opening hours", "Left")
        url = reverse("lfs_edit_portlet", kwargs={"portletassignment_id": pa.id})

        stored = manager.get(url).content.decode()
        moved = manager.get(url, {"slot": slot("Right").id}).content.decode()

        assert "<select" not in stored
        assert f'<input type="hidden" name="slot" value="{slot("Left").id}"' in stored
        assert f'<input type="hidden" name="slot" value="{slot("Right").id}"' in moved

    def test_apply_marks_the_row_as_changed_and_stores_nothing(self, manager, page):
        pa = assign(page, "Opening hours")

        response = manager.post(
            reverse("lfs_edit_portlet", kwargs={"portletassignment_id": pa.id}),
            {"slot": slot("Right").id, "portlet-title": "Hours", "portlet-text": "9-5"},
        )

        content = response.content.decode()
        assert response["HX-Retarget"] == "#portlet-staging"
        assert "data-changed" in content and "Hours" in content
        assert f'name="portlets" value="{slot("Right").id}:pa-{pa.id}"' in content
        assert response.context["row"]["data"] == urlencode({"portlet-title": "Hours", "portlet-text": "9-5"})
        pa.refresh_from_db()
        assert (pa.slot.name, pa.portlet.title) == ("Left", "Opening hours")

    def test_an_invalid_edit_is_shown_again(self, manager, page):
        pa = PortletAssignment.objects.create(
            slot=slot("Left"), content=page, portlet=LatestPortlet.objects.create(title="New", limit=5), position=10
        )

        response = manager.post(
            reverse("lfs_edit_portlet", kwargs={"portletassignment_id": pa.id}),
            {"slot": slot("Left").id, "portlet-title": "New", "portlet-limit": "many"},
        )

        assert response.context["form"].errors["limit"]
        assert "HX-Retarget" not in response

    def test_editing_an_unknown_portlet_shows_an_error(self, manager):
        url = reverse("lfs_edit_portlet", kwargs={"portletassignment_id": 99999})

        assert "Portlet not found." in manager.get(url).content.decode()


def test_saving_asks_first_which_portlets_will_be_deleted(manager, page):
    pa = assign(page, "Opening hours")
    other = assign(get_default_shop(), "Not of this page")

    response = manager.get(
        reverse("lfs_remove_portlets_confirm", kwargs=object_kwargs(page)), {"portlet": [pa.id, other.id]}
    )

    content = response.content.decode()
    assert "Opening hours" in content
    assert "Not of this page" not in content
    assert 'form="portlets-form"' in content


class TestSave:
    """One save stores everything staged on the tab, in one transaction."""

    def test_adds_edits_moves_and_deletes_portlets_and_blocks_slots_at_once(self, manager, page):
        a = assign(page, "A", position=10)
        b = assign(page, "B", position=20)
        c = assign(page, "C", position=30)
        x = assign(page, "X", "Right", position=10)

        response = save(
            manager,
            page,
            {
                # C moves to the top of Left, B gets a new title, the new portlet goes between them, A moves to the
                # end of Right, X is deleted.
                "portlets": [entry("Left", f"pa-{c.id}"), entry("Left", "new-1"), entry("Left", f"pa-{b.id}")]
                + [entry("Right", f"pa-{a.id}")],
                f"data-pa-{b.id}": urlencode({"portlet-title": "B2", "portlet-text": "changed"}),
                "data-new-1": urlencode({"portlet_type": "textportlet", "portlet-title": "New"}),
                "block_slot": [slot("Right").id],
            },
        )

        assert titles(page) == [("C", 10), ("New", 20), ("B2", 30)]
        assert titles(page, "Right") == [("A", 10)]
        assert TextPortlet.objects.get(pk=b.portlet_id).text == "changed"
        assert not PortletAssignment.objects.filter(pk=x.pk).exists()
        assert list(PortletBlocking.objects.values_list("slot__name", flat=True)) == ["Right"]
        assert response["Location"] == reverse("lfs_manage_page_portlets", kwargs={"id": page.id})
        assert messages_of(response) == ["Portlets have been saved."]

    def test_unchecked_slots_are_unblocked(self, manager, page):
        PortletBlocking.objects.create(slot=slot("Left"), content=page)

        save(manager, page, {})

        assert not PortletBlocking.objects.exists()

    @pytest.mark.parametrize(
        "bad",
        [
            {"data-new-1": urlencode({"portlet_type": "latestportlet", "portlet-limit": "many"})},  # invalid form
            {"data-new-1": urlencode({"portlet_type": "user", "portlet-title": "X"})},  # no portlet type
            {"data-new-1": ""},  # no type at all
            {"portlets_extra": "99999:new-1"},  # unknown slot
            {"portlets_extra": "LEFT:new-1"},  # no slot id
            {"portlets_extra": "{left}:pa-99999"},  # not a portlet of this page
            {"portlets_extra": "{left}:new-2"},  # a new portlet without data
            {"portlets_extra": "{left}:pa-{a}"},  # a portlet twice
            {"portlets_extra": "{left}:other"},  # no key at all
        ],
    )
    def test_refuses_the_whole_save_when_a_part_is_invalid(self, manager, page, bad: dict):
        a = assign(page, "A", position=10)
        b = assign(page, "B", position=20)
        foreign = assign(get_default_shop(), "Shop")
        extra = bad.pop("portlets_extra", None)
        entries = [entry("Left", f"pa-{b.id}"), entry("Left", f"pa-{a.id}"), entry("Left", "new-1")]
        if extra:
            entries.append(extra.format(left=slot("Left").id, a=a.id))
        data = {
            "portlets": entries,
            f"data-pa-{b.id}": urlencode({"portlet-title": "B2"}),
            "data-new-1": urlencode({"portlet_type": "textportlet", "portlet-title": "New"}),
            "block_slot": [slot("Left").id],
        }
        data.update(bad)

        response = save(manager, page, data)

        assert response.status_code == 400
        assert titles(page) == [("A", 10), ("B", 20)]
        assert PortletAssignment.objects.count() == 3 and foreign.portlet.title == "Shop"
        assert TextPortlet.objects.count() == 3 and not LatestPortlet.objects.exists()
        assert not PortletBlocking.objects.exists()

    def test_a_portlet_of_another_object_is_not_touched(self, manager, page):
        foreign = assign(get_default_shop(), "Shop")

        response = save(manager, page, {"portlets": [entry("Left", f"pa-{foreign.id}")]})

        assert response.status_code == 400
        assert titles(get_default_shop()) == [("Shop", 10)]

    def test_the_shop_shows_the_change_after_save_and_not_before(self, manager, page, client):
        url = reverse("lfs_page_view", kwargs={"slug": page.slug})
        manager.post(
            reverse("lfs_add_portlet", kwargs=object_kwargs(page)),
            {"portlet_type": "textportlet", "slot": slot("Left").id, "portlet-title": "Opening hours"},
        )
        assert "Opening hours" not in manager.get(url).content.decode()

        save(
            manager,
            page,
            {
                "portlets": [entry("Left", "new-1")],
                "data-new-1": urlencode({"portlet_type": "textportlet", "portlet-title": "Opening hours"}),
            },
        )

        assert "Opening hours" in manager.get(url).content.decode()

    @pytest.mark.parametrize("owner", ["category", "manufacturer", "shop", "product"])
    def test_returns_to_the_owners_own_portlets_tab(self, manager, owner: str):
        if owner == "category":
            obj = Category.objects.create(name="Lights", slug="lights")
            tab = reverse("lfs_manage_category_portlets", kwargs={"id": obj.id})
        elif owner == "manufacturer":
            obj = Manufacturer.objects.create(name="Acme", slug="acme")
            tab = reverse("lfs_manage_manufacturer_portlets", kwargs={"id": obj.id})
        elif owner == "product":
            obj = Product.objects.create(name="Lamp", slug="lamp")
            tab = reverse("lfs_manage_product_portlets", kwargs={"id": obj.id})
        else:
            obj, tab = get_default_shop(), reverse("lfs_manage_shop_portlets")

        response = save(
            manager,
            obj,
            {
                "portlets": [entry("Right", "new-1")],
                "data-new-1": urlencode({"portlet_type": "textportlet", "portlet-title": "Tip"}),
            },
        )

        assert titles(obj, "Right") == [("Tip", 10)]
        assert response["Location"] == tab


class TestPortletTypeNames:
    """A portlet type shows the translated name of its class where it has one (LatestPortlet.name), otherwise the name
    it was registered with, translated where the catalogs know it: the registered names of add-ons and of LFS's own
    types ("Latest Products") are not all in the catalogs."""

    @pytest.fixture(autouse=True)
    def german(self, settings):
        settings.LANGUAGE_CODE = "de"

    def test_a_tile_shows_the_translated_name_of_the_portlet_class(self, manager, page):
        content = manager.get(reverse("lfs_manage_page_portlets", kwargs={"id": page.id})).context["portlets"]

        assert "<span>Neueste Produkte</span>" in content

    def test_a_tile_of_a_class_without_a_name_shows_the_registered_name_translated(self, manager, page):
        register_portlet(CartPortlet, "Cart")

        content = manager.get(reverse("lfs_manage_page_portlets", kwargs={"id": page.id})).context["portlets"]

        assert "<span>Warenkorb</span>" in content

    def test_a_stored_portlet_shows_the_translated_name_of_its_type(self, manager, page):
        PortletAssignment.objects.create(
            slot=slot("Left"), content=page, portlet=LatestPortlet.objects.create(title="New in"), position=10
        )

        content = manager.get(reverse("lfs_manage_page_portlets", kwargs={"id": page.id})).context["portlets"]

        assert 'title="Neueste Produkte" aria-label="Neueste Produkte"' in content.split('class="portlet-palette"')[0]

    def test_the_edit_dialogs_of_new_and_stored_portlets_name_the_portlet_type_in_their_heading(self, manager, page):
        pa = PortletAssignment.objects.create(
            slot=slot("Left"), content=page, portlet=LatestPortlet.objects.create(title="New in"), position=10
        )

        new = manager.get(
            reverse("lfs_add_portlet", kwargs=object_kwargs(page)), {"portlet_type": "latestportlet", "key": "new-1"}
        )
        edit = manager.get(reverse("lfs_edit_portlet", kwargs={"portletassignment_id": pa.id}))

        assert "Portlet „Neueste Produkte“ bearbeiten" in new.content.decode().split("</h5>")[0]
        assert "Portlet „Neueste Produkte“ bearbeiten" in edit.content.decode().split("</h5>")[0]


class TestInheritedPortlets:
    """Each slot lists the portlets the object inherits, as the shop collects them (``inherited_portlets``), above its
    own: read-only, with the object they come from, and marked while the object blocks the slot."""

    @pytest.fixture
    def tools(self):
        """Tools with a text portlet in its left slot, and Garden below it."""
        tools = Category.objects.create(name="Tools", slug="tools")
        assign(tools, "Tools news")
        return tools

    def tab(self, manager, category) -> str:
        return manager.get(reverse("lfs_manage_category_portlets", kwargs={"id": category.id})).context["portlets"]

    def inherited(self, content: str, slot_name: str = "Left") -> str:
        """The inherited portlets of the slot as rendered on the tab."""
        start = content.index(f'data-inherited-slot="{slot(slot_name).id}"')
        return content[start : content.index("</ul>", start)]

    def test_a_category_shows_the_portlets_of_its_parent_as_inherited(self, manager, tools):
        garden = Category.objects.create(name="Garden", slug="garden", parent=tools)
        assign(garden, "Garden news")

        inherited = self.inherited(self.tab(manager, garden))

        assert "Tools news" in inherited
        assert "Garden news" not in inherited
        assert reverse("lfs_manage_category_portlets", kwargs={"id": tools.id}) in inherited
        assert ">Tools</a>" in inherited
        assert "data-key" not in inherited  # not part of the save: nothing to drag, edit or remove

    def test_portlets_show_the_icon_of_their_type_instead_of_its_name(self, manager, tools):
        garden = Category.objects.create(name="Garden", slug="garden", parent=tools)
        assign(garden, "Garden news")

        content = self.tab(manager, garden)

        icon = '<i class="bi bi-text-paragraph" title="Text" aria-label="Text" role="img"></i>'
        assert self.inherited(content).count(icon) == 1
        slots = content.split('class="portlet-palette"')[0]
        own = slots[slots.index('data-key="pa-') :]
        assert own.count(icon) == 1
        assert "<span>Text</span>" not in slots

    def test_a_blocked_slot_marks_its_inherited_portlets(self, manager, tools):
        assign(tools, "Tools offers", "Right")
        garden = Category.objects.create(name="Garden", slug="garden", parent=tools)
        PortletBlocking.objects.create(
            slot=slot("Left"), content_type=ContentType.objects.get_for_model(garden), content_id=garden.id
        )

        content = self.tab(manager, garden)

        assert "is-blocked" in self.inherited(content, "Left")
        assert "is-blocked" not in self.inherited(content, "Right")

    def test_shows_only_what_the_shop_inherits_up_to_a_parent_that_blocks_the_slot(self, manager, tools):
        assign(get_default_shop(), "Opening hours")
        garden = Category.objects.create(name="Garden", slug="garden", parent=tools)
        PortletBlocking.objects.create(
            slot=slot("Left"), content_type=ContentType.objects.get_for_model(tools), content_id=tools.id
        )

        inherited = self.inherited(self.tab(manager, garden))

        assert "Tools news" in inherited
        assert "Opening hours" not in inherited

    def test_the_shop_inherits_nothing(self, manager):
        assign(get_default_shop(), "Opening hours")

        content = manager.get(reverse("lfs_manage_shop_portlets")).context["portlets"]

        assert "data-inherited-slot" not in content

    def test_takes_the_same_number_of_queries_however_many_portlets_are_inherited(self, manager, tools):
        garden = Category.objects.create(name="Garden", slug="garden", parent=tools)
        self.tab(manager, garden)

        with CaptureQueriesContext(connection) as one:
            self.tab(manager, garden)
        for title in ["Opening hours", "Contact", "Hours"]:
            assign(tools, title)
        with CaptureQueriesContext(connection) as four:
            self.tab(manager, garden)

        assert len(four) == len(one)
