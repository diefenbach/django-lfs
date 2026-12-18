"""A visitor chooses a variant of a product, or the options of a configurable product, and gets exactly that into
the cart."""

import re
import pytest
from playwright.sync_api import Locator, Page, expect

from lfs.cart.models import CartItem
from lfs.catalog.models import (
    GroupsPropertiesRelation,
    Product,
    ProductAccessories,
    ProductPropertyValue,
    ProductsPropertiesRelation,
    Property,
    PropertyGroup,
    PropertyOption,
)
from lfs.catalog.settings import (
    CONFIGURABLE_PRODUCT,
    LIST,
    PRODUCT_WITH_VARIANTS,
    PROPERTY_NUMBER_FIELD,
    PROPERTY_SELECT_FIELD,
    PROPERTY_VALUE_TYPE_VARIANT,
    SELECT,
    VARIANT,
)
from lfs.tax.models import Tax


def shirt_with_sizes(tax: Tax, display_type: int) -> Product:
    """A shirt for 20.00 with the variants "Shirt M" (the shirt's price) and "Shirt L" (25.00); "Shirt L" comes first
    by position, so the product page starts with it."""
    shirt = Product.objects.create(
        name="Shirt",
        slug="shirt",
        price=20,
        tax=tax,
        active=True,
        sub_type=PRODUCT_WITH_VARIANTS,
        variants_display_type=display_type,
    )
    size = Property.objects.create(name="Size", title="Size", type=PROPERTY_SELECT_FIELD, position=10)
    ProductsPropertiesRelation.objects.create(product=shirt, property=size, position=1)
    for name, option, price, position in (("Shirt M", "M", None, 2), ("Shirt L", "L", 25, 1)):
        variant = Product.objects.create(
            name=name,
            slug=name.lower().replace(" ", "-"),
            sub_type=VARIANT,
            parent=shirt,
            active=True,
            active_name=True,
            price=price or 0,
            active_price=price is not None,
            variant_position=position,
        )
        ProductPropertyValue.objects.create(
            product=variant,
            property=size,
            value=str(PropertyOption.objects.create(name=option, property=size).pk),
            type=PROPERTY_VALUE_TYPE_VARIANT,
        )
    return shirt


def add_to_cart_and_open_it(page: Page) -> Locator:
    """Adds what the product page shows to the cart and returns the cart page's main area."""
    page.get_by_role("button", name="Add to cart").click()
    page.get_by_role("link", name="Cart").click()
    page.wait_for_url("**/cart/")
    return page.get_by_role("main")


def chosen_property(cart, title: str):
    """A property of the cart item as the cart lists it: its title as a term, its value (and surcharge) beside it."""
    return cart.locator(".item-properties > div").filter(has=cart.page.locator("dt", has_text=title))


def test_visitor_picks_a_variant_from_the_list(visitor_page: Page, tax: Tax) -> None:
    shirt_with_sizes(tax, LIST)

    visitor_page.goto("/product/shirt/")
    expect(visitor_page.get_by_role("heading", level=1)).to_have_text("Shirt L")
    # Each variant is a row labelled with its size, its own name below it, and its price; the row is the label of a
    # visually hidden radio button, so the visitor clicks the row.
    visitor_page.locator("label").filter(
        has=visitor_page.get_by_role("radio", name=re.compile(r"\bM Shirt M\b"))
    ).click()

    expect(visitor_page.get_by_role("heading", level=1)).to_have_text("Shirt M")
    expect(visitor_page.get_by_role("main").get_by_text("20.00 EUR*")).to_be_visible()
    cart = add_to_cart_and_open_it(visitor_page)

    expect(cart.get_by_role("link", name="Shirt M")).to_be_visible()
    expect(chosen_property(cart, "Size")).to_have_text(re.compile(r"Size\s*M$"))
    assert [item.product.name for item in CartItem.objects.all()] == ["Shirt M"]


def test_visitor_picks_a_variant_by_its_properties(visitor_page: Page, tax: Tax) -> None:
    shirt_with_sizes(tax, SELECT)

    visitor_page.goto("/product/shirt/")
    expect(visitor_page.get_by_role("heading", level=1)).to_have_text("Shirt L")
    expect(visitor_page.get_by_role("main").get_by_text("25.00 EUR*")).to_be_visible()
    # The select field has no label in the default theme; the shirt has only one property.
    visitor_page.get_by_role("main").get_by_role("combobox").select_option(label="M")

    expect(visitor_page.get_by_role("heading", level=1)).to_have_text("Shirt M")
    expect(visitor_page.get_by_role("main").get_by_text("20.00 EUR*")).to_be_visible()
    cart = add_to_cart_and_open_it(visitor_page)

    expect(cart.get_by_role("link", name="Shirt M")).to_be_visible()
    assert [item.product.name for item in CartItem.objects.all()] == ["Shirt M"]


def test_title_above_the_columns_names_the_chosen_variant(visitor_page: Page, tax: Tax) -> None:
    """The title stands outside #product-inline, which product.js replaces; without the script setting it, the
    heading kept naming the variant the page opened with."""
    shirt_with_sizes(tax, LIST)

    visitor_page.goto("/product/shirt/")
    title = visitor_page.locator("h1.product-title")
    expect(title).to_have_text("Shirt L")
    expect(visitor_page.locator("#product-inline h1")).to_have_count(0)
    visitor_page.locator("label").filter(
        has=visitor_page.get_by_role("radio", name=re.compile(r"\bM Shirt M\b"))
    ).click()

    expect(visitor_page).to_have_url(re.compile(r"/product/shirt-m/$"))
    expect(title).to_have_text("Shirt M")


@pytest.fixture
def sign(tax: Tax) -> Product:
    """A configurable sign for 10.00 in white (no extra charge) or gold (5.00 more)."""
    group = PropertyGroup.objects.create(name="Signs")
    colour = Property.objects.create(
        name="colour", title="Colour", type=PROPERTY_SELECT_FIELD, position=1, configurable=True
    )
    GroupsPropertiesRelation.objects.create(group=group, property=colour)
    PropertyOption.objects.create(property=colour, name="White", price=0)
    PropertyOption.objects.create(property=colour, name="Gold", price=5)
    sign = Product.objects.create(
        name="Sign", slug="sign", price=10, tax=tax, active=True, sub_type=CONFIGURABLE_PRODUCT
    )
    group.products.set([sign])
    return sign


def test_visitor_configures_a_product_and_pays_for_the_chosen_option(visitor_page: Page, sign: Product) -> None:
    visitor_page.goto("/product/sign/")
    price = visitor_page.locator(".product-price .standard-price")
    expect(price).to_contain_text("10.00 EUR*")
    visitor_page.get_by_role("main").get_by_role("combobox").select_option(label="Gold / 5.00 EUR")
    # The product page shows the price with the chosen option before anything goes into the cart.
    expect(price).to_contain_text("15.00 EUR*")
    cart = add_to_cart_and_open_it(visitor_page)

    expect(chosen_property(cart, "Colour")).to_have_text(re.compile(r"Colour\s*Gold \+5\.00 EUR"))
    # 10.00 for the sign and 5.00 for gold
    expect(cart.get_by_text("Total: 15.00 EUR")).to_be_visible()
    item = CartItem.objects.get()
    assert [str(PropertyOption.objects.get(pk=v.value)) for v in item.properties.all()] == ["Gold"]


def test_visitor_configures_an_accessory_offered_after_adding_a_product(
    visitor_page: Page, rose_bush: Product, sign: Product
) -> None:
    """The Add button of a configurable accessory ended in a 500; now it leads to its page to choose the options."""
    ProductAccessories.objects.create(product=rose_bush, accessory=sign, quantity=1)
    visitor_page.goto("/product/rose-bush/")
    visitor_page.get_by_role("button", name="Add to cart").click()
    expect(visitor_page.get_by_role("heading", name="This product has been added to cart")).to_be_visible()

    visitor_page.get_by_role("link", name="Configure").click()

    visitor_page.wait_for_url("**/product/sign/")
    assert [item.product.name for item in CartItem.objects.all()] == ["Rose Bush"]
    visitor_page.get_by_role("main").get_by_role("combobox").select_option(label="Gold / 5.00 EUR")
    cart = add_to_cart_and_open_it(visitor_page)

    expect(chosen_property(cart, "Colour")).to_have_text(re.compile(r"Colour\s*Gold \+5\.00 EUR"))
    assert [item.product.name for item in CartItem.objects.order_by("pk")] == ["Rose Bush", "Sign"]


def test_visitor_adding_more_of_a_configurable_product_than_in_stock_is_told_so(
    visitor_page: Page, sign: Product
) -> None:
    """With a number field the product page's script adds the product and then opens the added-to-cart page; the
    message about the stock must still be there."""
    width = Property.objects.create(
        name="width", title="Width", type=PROPERTY_NUMBER_FIELD, configurable=True, unit_min=1, unit_max=3, unit_step=1
    )
    GroupsPropertiesRelation.objects.create(group=PropertyGroup.objects.get(name="Signs"), property=width, position=2)
    Product.objects.filter(pk=sign.pk).update(manage_stock_amount=True, stock_amount=1)
    visitor_page.goto("/product/sign/")
    visitor_page.get_by_role("textbox", name="Width").fill("2")
    visitor_page.get_by_role("textbox", name="Quantity").fill("2")

    with visitor_page.expect_response("**/product-form-dispatcher/") as answer:
        visitor_page.get_by_role("button", name="Add to cart").click()

    # Sent by the script (fetch), not as a form, else this test would not cover it.
    assert answer.value.request.resource_type == "fetch"
    expect(visitor_page.get_by_role("heading", name="This product has been added to cart")).to_be_visible()
    expect(visitor_page.get_by_text("Sorry, but 'Sign' is only one time available.")).to_be_visible()
    assert [item.amount for item in CartItem.objects.all()] == [1]
