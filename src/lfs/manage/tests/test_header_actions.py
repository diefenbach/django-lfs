"""The actions in the management's page headers work with the keyboard and say where they lead: htmx actions are
real buttons, icon-only controls carry an accessible name, and "View in shop" always opens a new tab with the same
label and icon."""

from collections.abc import Callable
from html.parser import HTMLParser

import pytest
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from reviews.models import Review

from lfs.catalog.models import Category, DeliveryTime, Product, StaticBlock
from lfs.core.models import Action, ActionGroup
from lfs.customer_tax.models import CustomerTax
from lfs.discounts.models import Discount
from lfs.manufacturer.models import Manufacturer
from lfs.page.models import Page
from lfs.payment.models import PaymentMethod
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax
from lfs.voucher.models import VoucherGroup

VIEW_IN_SHOP_ICON = "bi-box-arrow-up-right"


class _Control:
    """A link or button of a page: its tag, attributes, visible text and the classes of its icons."""

    def __init__(self, tag: str, attrs: dict[str, str | None], in_header: bool) -> None:
        self.tag = tag
        self.attrs = attrs
        self.in_header = in_header
        self.text = ""
        self.icons: list[str] = []

    @property
    def is_htmx(self) -> bool:
        return any(name in self.attrs for name in ("hx-get", "hx-post"))

    def has_icon(self, icon: str) -> bool:
        return any(icon in classes.split() for classes in self.icons)


class _Controls(HTMLParser):
    """Collects the links and buttons of a page and notes which of them are in the header (``#site-actions``)."""

    def __init__(self) -> None:
        super().__init__()
        self.controls: list[_Control] = []
        self._current: _Control | None = None
        self._header_depth = 0
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag in ("a", "button"):
            self._current = _Control(tag, attributes, in_header=self._header_depth > 0)
            self.controls.append(self._current)
        elif tag == "i" and self._current is not None:
            self._current.icons.append(attributes.get("class") or "")
        if tag == "div":
            self._depth += 1
            if attributes.get("id") == "site-actions":
                self._header_depth = self._depth

    def handle_endtag(self, tag: str) -> None:
        if tag in ("a", "button"):
            self._current = None
        if tag == "div":
            if self._depth == self._header_depth:
                self._header_depth = 0
            self._depth -= 1

    def handle_data(self, data: str) -> None:
        if self._current is not None:
            self._current.text += data


def _controls(manager, url: str) -> list[_Control]:
    response = manager.get(url)
    assert response.status_code == 200, url
    parser = _Controls()
    parser.feed(response.content.decode())
    return parser.controls


def _page_url() -> str:
    # The first page is the root page, which has no delete or view action.
    Page.objects.create(title="Root", slug="root")
    return reverse("lfs_manage_page", args=[Page.objects.create(title="Imprint", slug="imprint").id])


def _action_url() -> str:
    group = ActionGroup.objects.create(name="Header")
    return reverse("lfs_manage_action", args=[Action.objects.create(title="Sale", link="/sale", group=group).id])


def _voucher_group_url() -> str:
    creator = User.objects.get(username="admin")
    return reverse("lfs_manage_voucher_group", args=[VoucherGroup.objects.create(name="Spring", creator=creator).id])


def _delivery_time_url() -> str:
    return reverse("lfs_manage_delivery_time", args=[DeliveryTime.objects.create(min=1, max=2).id])


# The object pages whose headers offer htmx actions (add, delete, preview).
HEADER_PAGES: list[tuple[str, Callable[[], str]]] = [
    ("static block", lambda: reverse("lfs_manage_static_block", args=[StaticBlock.objects.create(name="Info").id])),
    ("delivery time", _delivery_time_url),
    ("action", _action_url),
    ("customer tax", lambda: reverse("lfs_manage_customer_tax", args=[CustomerTax.objects.create(rate=19).id])),
    ("discount", lambda: reverse("lfs_manage_discount", args=[Discount.objects.create(name="Sale", value=10).id])),
    (
        "payment method",
        lambda: reverse("lfs_manage_payment_method", args=[PaymentMethod.objects.create(name="Bill").id]),
    ),
    (
        "shipping method",
        lambda: reverse("lfs_manage_shipping_method", args=[ShippingMethod.objects.create(name="DHL").id]),
    ),
    ("product tax", lambda: reverse("lfs_manage_tax", args=[Tax.objects.create(rate=19).id])),
    ("voucher group", _voucher_group_url),
    ("page", _page_url),
]

# The pages that offer a way to the shop.
VIEW_IN_SHOP_PAGES: list[tuple[str, Callable[[], str]]] = [
    ("page", _page_url),
    ("action", _action_url),
    ("delivery time", _delivery_time_url),
    ("product tax", lambda: reverse("lfs_manage_tax", args=[Tax.objects.create(rate=19).id])),
    ("tools", lambda: reverse("lfs_manage_tools")),
    ("environment", lambda: reverse("lfs_manage_environment")),
    ("category", lambda: reverse("lfs_manage_category", args=[Category.objects.create(name="A", slug="a").id])),
    (
        "manufacturer",
        lambda: reverse("lfs_manage_manufacturer", args=[Manufacturer.objects.create(name="M", slug="m").id]),
    ),
    ("product", lambda: reverse("lfs_manage_product_data", args=[Product.objects.create(name="P", slug="p").id])),
]


def _reviews_url() -> str:
    product = Product.objects.create(name="Apron", slug="apron")
    Review.objects.create(
        content=product,
        content_type=ContentType.objects.get_for_model(Product),
        content_id=product.id,
        user_name="Anna",
        score=5,
        comment="Nice",
    )
    return reverse("lfs_manage_reviews")


# Pages in this area with icon-only controls: header actions, list rows, the category tree and the pagination.
ICON_PAGES: list[tuple[str, Callable[[], str]]] = [
    *HEADER_PAGES,
    ("reviews", _reviews_url),
    ("category", lambda: reverse("lfs_manage_category", args=[Category.objects.create(name="A", slug="a").id])),
    ("image browser", lambda: reverse("tinymce_image_browser_modal")),
]


@pytest.mark.django_db
@pytest.mark.parametrize("name,url", HEADER_PAGES, ids=[name for name, _ in HEADER_PAGES])
def test_htmx_header_actions_are_buttons(manager, name: str, url: Callable[[], str]):
    """A link with hx-get but no href cannot be reached with Tab, and one with href="#" is announced as a link that
    goes nowhere; a button without type would submit a form it ends up in."""
    actions = [c for c in _controls(manager, url()) if c.in_header and c.is_htmx]

    assert actions, f"the {name} header shows no htmx action; the test would pass without checking anything"
    assert [(c.tag, c.attrs.get("type")) for c in actions] == [("button", "button")] * len(actions)


@pytest.mark.django_db
@pytest.mark.parametrize("name,url", ICON_PAGES, ids=[name for name, _ in ICON_PAGES])
def test_icon_only_controls_have_an_accessible_name(manager, name: str, url: Callable[[], str]):
    """A screen reader announces an icon-only control without aria-label as just "button" or "link"."""
    controls = _controls(manager, url())
    icon_only = [c for c in controls if c.icons and not c.text.strip()]

    unnamed = [(c.tag, c.icons) for c in icon_only if not (c.attrs.get("aria-label") or "").strip()]
    assert unnamed == []


@pytest.mark.django_db
def test_category_tree_toggle_is_named_in_the_shops_language(manager, settings):
    """The toggle of the category tree had a hard-coded German title and no aria-label."""
    parent = Category.objects.create(name="Garden", slug="garden")
    Category.objects.create(name="Roses", slug="roses", parent=parent)
    url = reverse("lfs_manage_category", args=[parent.id])

    def toggle_labels(language: str) -> set[str | None]:
        settings.LANGUAGE_CODE = language
        controls = _controls(manager, url)
        return {c.attrs.get("aria-label") for c in controls if "toggle-btn" in (c.attrs.get("class") or "").split()}

    english, german = toggle_labels("en"), toggle_labels("de")
    assert len(english) == 1 and None not in english
    assert len(german) == 1 and None not in german
    assert english != german


@pytest.mark.django_db
@pytest.mark.parametrize("name,url", VIEW_IN_SHOP_PAGES, ids=[name for name, _ in VIEW_IN_SHOP_PAGES])
def test_view_in_shop_opens_a_new_tab(manager, name: str, url: Callable[[], str]):
    """The icon promises a new tab; opening the shop in the same tab loses the management page."""
    links = [c for c in _controls(manager, url()) if c.has_icon(VIEW_IN_SHOP_ICON)]

    assert links, f"the {name} page shows no link to the shop; the test would pass without checking anything"
    for link in links:
        assert link.tag == "a"
        assert link.attrs.get("target") == "_blank"
        assert "noopener" in (link.attrs.get("rel") or "").split()


@pytest.mark.django_db
def test_view_in_shop_has_one_label_everywhere(manager):
    """Pages, products, categories and the shop were "View Page", "View Product", "View Shop", ... for the same
    action."""
    labels = set()
    for name, url in VIEW_IN_SHOP_PAGES:
        header_links = [c for c in _controls(manager, url()) if c.in_header and c.has_icon(VIEW_IN_SHOP_ICON)]
        labels |= {" ".join(c.text.split()) for c in header_links}

    assert len(labels) == 1, labels


@pytest.mark.django_db
def test_static_block_preview_does_not_use_the_eye_of_management_details(manager):
    """The eye means "details in the management" in the lists; the static block's preview opens a dialog instead."""
    url = reverse("lfs_manage_static_block", args=[StaticBlock.objects.create(name="Info").id])
    preview_url = reverse("lfs_preview_static_block", args=[StaticBlock.objects.get().id])

    preview = [c for c in _controls(manager, url) if c.attrs.get("hx-get") == preview_url]

    assert len(preview) == 1
    assert not preview[0].has_icon("bi-eye")


@pytest.mark.django_db
def test_static_block_select_preview_does_not_use_the_eye(manager):
    """The preview button beside the static block select of a category shows the block in a dialog as well."""
    category = Category.objects.create(name="Garden", slug="garden")
    controls = _controls(manager, reverse("lfs_manage_category", args=[category.id]))

    previews = [c for c in controls if "data-preview-url" in c.attrs]

    assert previews, "the category shows no static block select; the test would pass without checking anything"
    assert [c for c in previews if c.has_icon("bi-eye")] == []
