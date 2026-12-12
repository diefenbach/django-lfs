"""The shop's portlets: the slot that collects them for a page (with those inherited from the shop), and what each
portlet shows for a category, a product or the shop."""

import copy

import pytest
from django.contrib.contenttypes.models import ContentType
from django.template import Context, Template
from portlets.models import PortletAssignment, PortletBlocking, Slot

from lfs.cart import utils as cart_utils
from lfs.cart.models import CartItem
from lfs.catalog.models import Category, DeliveryTime, Product
from lfs.catalog.settings import DELIVERY_TIME_UNIT_DAYS, PRODUCT_WITH_VARIANTS, VARIANT
from lfs.manufacturer.models import Manufacturer
from lfs.marketing.models import FeaturedProduct, Topseller
from lfs.page.models import Page
from lfs.portlet.models import (
    CartPortlet,
    CategoriesPortlet,
    DeliveryTimePortlet,
    FeaturedPortlet,
    FilterPortlet,
    ForsalePortlet,
    LatestPortlet,
    PagesPortlet,
    RecentProductsPortlet,
    RelatedProductsPortlet,
    TextPortlet,
    TopsellerPortlet,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop")]


@pytest.fixture
def quiet_filter_template(settings):
    """A filter portlet template that shows nothing without a category, as the theme's does. The test must not depend
    on the installed lfs-theme: 1.1.0 still renders a script outside of ``{% if show %}``."""
    templates = copy.deepcopy(settings.TEMPLATES)
    templates[0]["APP_DIRS"] = False
    templates[0]["OPTIONS"]["loaders"] = [
        ("django.template.loaders.locmem.Loader", {"lfs/portlets/filter.html": "{% if show %}Filter{% endif %}"}),
        "django.template.loaders.app_directories.Loader",
    ]
    settings.TEMPLATES = templates


@pytest.fixture
def tools():
    """Tools (with a spade, and Garden below it with a rake) and Kitchen (with a pan)."""
    tools = Category.objects.create(name="Tools", slug="tools", level=1, position=1)
    garden = Category.objects.create(name="Garden", slug="garden", parent=tools, level=2)
    kitchen = Category.objects.create(name="Kitchen", slug="kitchen", level=1, position=2)
    for category, name in ((tools, "Spade"), (garden, "Rake"), (kitchen, "Pan")):
        category.products.add(Product.objects.create(name=name, slug=name.lower(), price=10, active=True))
    return tools


def assign(portlet, slot_name, obj):
    portlet.save()
    slot, _ = Slot.objects.get_or_create(name=slot_name)
    return PortletAssignment.objects.create(slot=slot, content=obj, portlet=portlet)


def slot(request, name="Left", **context):
    return Template("{% load lfs_portlets_tags %}{% lfs_portlet_slot '" + name + "' %}").render(
        Context({"request": request, **context})
    )


def slots_information(request, **context) -> dict:
    """Return the ``Slot<name>`` flags that ``lfs_slots_information`` puts into the context."""
    ctx = Context({"request": request, **context})
    Template("{% load lfs_portlets_tags %}{% lfs_slots_information %}").render(ctx)
    return {key: ctx[key] for key in ("SlotLeft", "SlotRight") if key in ctx}


def render(portlet, request, **context):
    return portlet.render(Context({"request": request, **context}))


class TestSlot:
    def test_the_shops_portlets_show_on_its_pages_and_are_inherited_by_categories(self, request_, shop, tools):
        assign(TextPortlet(title="Opening hours", text="Mon-Fri"), "Left", shop)
        assign(TextPortlet(title="Tools news", text="New spades"), "Left", tools)

        assert "Opening hours" in slot(request_)
        assert "Tools news" not in slot(request_)
        page = slot(request_, category=tools)
        assert "Opening hours" in page and "Tools news" in page

    def test_a_blocked_slot_does_not_inherit(self, request_, shop, tools):
        assign(TextPortlet(title="Opening hours", text="Mon-Fri"), "Left", shop)
        PortletBlocking.objects.create(
            slot=Slot.objects.get(name="Left"),
            content_type=ContentType.objects.get_for_model(tools),
            content_id=tools.id,
        )

        assert "Opening hours" not in slot(request_, category=tools)

    def test_inherited_portlets_come_first_farthest_parent_first_up_to_a_parent_that_blocks(
        self, request_, shop, tools
    ):
        garden = Category.objects.get(slug="garden")
        assign(TextPortlet(title="Opening hours", text="Mon-Fri"), "Left", shop)
        assign(TextPortlet(title="Tools news", text="New spades"), "Left", tools)
        assign(TextPortlet(title="Garden news", text="New rakes"), "Left", garden)

        page = slot(request_, category=garden)
        assert page.index("Opening hours") < page.index("Tools news") < page.index("Garden news")

        PortletBlocking.objects.create(
            slot=Slot.objects.get(name="Left"),
            content_type=ContentType.objects.get_for_model(tools),
            content_id=tools.id,
        )
        page = slot(request_, category=garden)
        assert "Opening hours" not in page
        assert page.index("Tools news") < page.index("Garden news")

    def test_a_removed_portlet_is_gone_at_once(self, request_, shop, tools):
        assignment = assign(TextPortlet(title="Opening hours", text="Mon-Fri"), "Left", shop)
        assert "Opening hours" in slot(request_, category=tools)

        assignment.delete()

        assert "Opening hours" not in slot(request_, category=tools)

    def test_an_added_portlet_shows_at_once(self, request_, shop, tools):
        assign(TextPortlet(title="Opening hours", text="Mon-Fri"), "Left", shop)
        assert "Holidays" not in slot(request_, category=tools)

        assign(TextPortlet(title="Holidays", text="Closed"), "Left", shop)

        assert "Holidays" in slot(request_, category=tools)

    def test_without_the_slot_nothing_is_shown(self, request_):
        assert "portlet" not in slot(request_, name="Nowhere")

    def test_a_slot_whose_portlets_show_nothing_is_empty(self, request_, tools, quiet_filter_template):
        """The filter portlet of a category shows nothing on its products; the theme would show an empty column."""
        assign(FilterPortlet(title="Filter"), "Right", tools)
        spade = Product.objects.get(slug="spade")

        assert slots_information(request_, product=spade)["SlotRight"] is False
        assert slot(request_, name="Right", product=spade).strip() == ""

    def test_a_slot_with_a_portlet_that_shows_something_is_not_empty(self, request_, shop, tools):
        assign(FilterPortlet(title="Filter"), "Right", tools)
        assign(TextPortlet(title="Opening hours", text="Mon-Fri"), "Left", shop)

        flags = slots_information(request_, category=tools)

        assert flags["SlotRight"] is True and flags["SlotLeft"] is True

    def test_a_slot_renders_its_portlets_only_once_per_page(self, request_, shop, mocker):
        """The information renders the portlets to see whether they show something; the slot reuses them."""
        assign(TextPortlet(title="Opening hours", text="Mon-Fri"), "Left", shop)
        render_spy = mocker.spy(TextPortlet, "render")

        html = Template(
            "{% load lfs_portlets_tags %}{% lfs_slots_information %}{% if SlotLeft %}{% lfs_portlet_slot 'Left' %}{% endif %}"
        ).render(Context({"request": request_}))

        assert "Opening hours" in html
        assert render_spy.call_count == 1


class TestPortlets:
    def test_text(self, request_):
        html = render(TextPortlet(title="Opening hours", text="<b>Mon-Fri</b>"), request_)

        assert "Opening hours" in html and "<b>Mon-Fri</b>" in html

    def test_cart_shows_the_amount_and_the_price(self, request_):
        cart = cart_utils.create_cart(request_)
        CartItem.objects.create(
            cart=cart, product=Product.objects.create(name="Spade", slug="spade", price=12.5, active=True), amount=2
        )

        html = render(CartPortlet(title="Basket"), request_)

        assert "Basket" in html and "2" in html and "25.00" in html

    def test_categories_shows_the_tree_expanded_along_the_current_category(self, request_, tools):
        html = render(CategoriesPortlet(title="Shop", start_level=1, expand_level=1), request_, category=tools)

        assert "Tools" in html and "Garden" in html and "Kitchen" in html

    def test_two_categories_portlets_keep_their_own_settings(self, request_, tools):
        first = CategoriesPortlet.objects.create(title="First", start_level=1, expand_level=1)
        second = CategoriesPortlet.objects.create(title="Second", start_level=1, expand_level=1)

        render(first, request_, category=tools)

        assert "Second" in render(second, request_, category=tools)

    def test_pages_lists_the_active_pages(self, request_):
        Page.objects.create(title="Imprint", slug="imprint", active=True)
        Page.objects.create(title="Draft", slug="draft", active=False)

        html = render(PagesPortlet(title="Information"), request_)

        assert "Imprint" in html and "Draft" not in html

    def test_recent_products_leaves_out_the_current_deleted_and_inactive_ones(self, request_):
        Product.objects.create(name="Spade", slug="spade", active=True)
        current = Product.objects.create(name="Rake", slug="rake", active=True)
        Product.objects.create(name="Old", slug="old", active=False)
        request_.session["RECENT_PRODUCTS"] = ["rake", "gone", "old", "spade"]

        products = render_products(RecentProductsPortlet(title="Recent"), request_, product=current)

        assert products == ["Spade"]

    def test_featured_products_of_the_current_category(self, request_, tools):
        for name in ("Spade", "Rake", "Pan"):
            FeaturedProduct.objects.create(product=Product.objects.get(name=name))

        all_ = render(FeaturedPortlet(title="Featured", limit=5), request_)
        current = render(FeaturedPortlet(title="Featured", limit=5, current_category=True), request_, category=tools)

        assert all(name in all_ for name in ("Spade", "Rake", "Pan"))
        assert "Spade" in current and "Rake" in current and "Pan" not in current
        spade = Product.objects.get(name="Spade")
        on_product = render(FeaturedPortlet(title="Featured", limit=5, current_category=True), request_, product=spade)
        assert "Rake" in on_product and "Pan" not in on_product

    def test_latest_products_newest_first_and_of_the_current_category(self, request_, tools):
        html = render(LatestPortlet(title="New", limit=2), request_)
        current = render(LatestPortlet(title="New", limit=5, current_category=True), request_, category=tools)

        assert "Pan" in html and "Rake" in html and "Spade" not in html
        assert "Spade" in current and "Rake" in current and "Pan" not in current

    def test_latest_products_shows_the_default_variant_and_no_inactive_product(self, request_):
        shirt = Product.objects.create(name="Shirt", slug="shirt", sub_type=PRODUCT_WITH_VARIANTS, active=True)
        Product.objects.create(slug="shirt-s", parent=shirt, sub_type=VARIANT, active=True)
        Product.objects.create(name="Hidden", slug="hidden", active=False)

        html = render(LatestPortlet(title="New", limit=5), request_)

        assert 'href="/product/shirt-s/"' in html and "Hidden" not in html

    def test_products_for_sale_are_active_and_of_the_current_category(self, request_, tools):
        Product.objects.filter(name__in=["Spade", "Pan"]).update(for_sale=True, for_sale_price=5)
        Product.objects.create(name="Hidden", slug="hidden", for_sale=True, for_sale_price=5, active=False)

        all_ = render(ForsalePortlet(title="Sale", limit=5), request_)
        current = render(ForsalePortlet(title="Sale", limit=5, current_category=True), request_, category=tools)

        assert "Spade" in all_ and "Pan" in all_ and "Hidden" not in all_
        assert "Spade" in current and "Pan" not in current

    @pytest.mark.parametrize("portlet_class", [FeaturedPortlet, LatestPortlet, ForsalePortlet])
    def test_a_product_without_category_shows_no_products_of_a_current_category(self, request_, portlet_class):
        loner = Product.objects.create(name="Loner", slug="loner", active=True, for_sale=True, for_sale_price=1)

        html = render(portlet_class(title="Products", limit=5, current_category=True), request_, product=loner)

        assert "Loner" not in html

    def test_filter_offers_the_manufacturers_of_the_category_only_on_a_category_page(self, request_, tools):
        maker = Manufacturer.objects.create(name="Gardena", slug="gardena")
        Product.objects.filter(name="Spade").update(manufacturer=maker)
        portlet = FilterPortlet(title="Filter", show_manufacturer_filters=True, show_price_filters=True)

        assert "Gardena" in render(portlet, request_, category=tools)
        portlet.show_manufacturer_filters = False
        assert "Gardena" not in render(portlet, request_, category=tools)
        assert "Gardena" not in render(FilterPortlet(title="Filter", show_manufacturer_filters=True), request_)

    def test_delivery_time_of_the_product_only_on_a_product_page(self, request_):
        dt = DeliveryTime.objects.create(min=3, max=5, unit=DELIVERY_TIME_UNIT_DAYS)
        spade = Product.objects.create(name="Spade", slug="spade", manual_delivery_time=True, delivery_time=dt)

        assert "3" in render(DeliveryTimePortlet(title="Delivery"), request_, product=spade)
        assert "Delivery" not in render(DeliveryTimePortlet(title="Delivery"), request_)

    def test_topseller_shows_the_active_topsellers(self, request_):
        Topseller.objects.create(product=Product.objects.create(name="Spade", slug="spade", active=True))
        Topseller.objects.create(product=Product.objects.create(name="Hidden", slug="hidden", active=False))

        html = render(TopsellerPortlet(title="Best", limit=5), request_)

        assert "Spade" in html and "Hidden" not in html

    def test_related_products_of_the_product(self, request_):
        spade = Product.objects.create(name="Spade", slug="spade", active=True)
        spade.related_products.add(Product.objects.create(name="Rake", slug="rake", active=True))

        assert "Rake" in render(RelatedProductsPortlet(title="Related"), request_, product=spade)


def render_products(portlet, request, **context):
    """The names of the products a product list portlet shows."""
    html = render(portlet, request, **context)
    return [p.name for p in Product.objects.all() if p.name in html]
