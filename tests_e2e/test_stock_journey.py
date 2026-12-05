"""A product whose stock the shop manages: a visitor cannot order more than there is, and buying lowers the stock."""

from playwright.sync_api import Page, expect

from lfs.cart.models import CartItem
from lfs.catalog.models import Product
from tests_e2e.test_checkout_journey import fill_invoice_address


def stock(product: Product, amount: int) -> None:
    """Lets the shop manage the product's stock, with the given amount on hand."""
    Product.objects.filter(pk=product.pk).update(manage_stock_amount=True, stock_amount=amount)


def test_a_product_out_of_stock_cannot_be_put_into_the_cart(visitor_page: Page, rose_bush: Product) -> None:
    stock(rose_bush, 0)

    visitor_page.goto("/product/rose-bush/")

    expect(visitor_page.get_by_role("main").get_by_text("Not deliverable")).to_be_visible()
    expect(visitor_page.get_by_role("button", name="Add to cart")).to_have_count(0)


def test_the_cart_takes_no_more_than_the_stock(visitor_page: Page, rose_bush: Product, standard_shipping) -> None:
    stock(rose_bush, 2)

    visitor_page.goto("/product/rose-bush/")
    visitor_page.get_by_role("textbox", name="Quantity").fill("3")
    visitor_page.get_by_role("button", name="Add to cart").click()
    expect(visitor_page.get_by_role("heading", name="This product has been added to cart")).to_be_visible()
    assert [item.amount for item in CartItem.objects.all()] == [2]

    visitor_page.get_by_role("link", name="Cart").click()
    # The cart's script reacts to changes only once the page has loaded.
    visitor_page.wait_for_url("**/cart/", wait_until="load")
    amount = visitor_page.get_by_label("Amount")
    expect(amount).to_have_value("2")
    with visitor_page.expect_response("**/refresh-cart/"):
        amount.fill("5")
        amount.press("Tab")

    expect(visitor_page.get_by_label("Amount")).to_have_value("2")
    # 2 x 12.50; the checkout adds the shipping costs
    expect(visitor_page.get_by_text("Total: 25.00 EUR")).to_be_visible()
    assert [item.amount for item in CartItem.objects.all()] == [2]


def test_buying_lowers_the_stock_until_the_product_is_gone(
    visitor_page: Page, rose_bush: Product, standard_shipping
) -> None:
    stock(rose_bush, 2)

    visitor_page.goto("/product/rose-bush/")
    visitor_page.get_by_role("textbox", name="Quantity").fill("2")
    visitor_page.get_by_role("button", name="Add to cart").click()
    visitor_page.get_by_role("link", name="Cart").click()
    visitor_page.get_by_role("link", name="Checkout").click()
    visitor_page.get_by_role("main").get_by_role("link", name="Checkout").click()
    fill_invoice_address(visitor_page)
    visitor_page.get_by_role("button", name="Next").click()
    visitor_page.get_by_role("button", name="Next").click()
    visitor_page.get_by_role("button", name="Buy now").click()
    expect(visitor_page.get_by_role("heading", name="Thank you for your order!")).to_be_visible()

    rose_bush.refresh_from_db()
    assert rose_bush.stock_amount == 0
    visitor_page.goto("/product/rose-bush/")
    expect(visitor_page.get_by_role("main").get_by_text("Not deliverable")).to_be_visible()
    expect(visitor_page.get_by_role("button", name="Add to cart")).to_have_count(0)
