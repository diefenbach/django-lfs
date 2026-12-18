"""Take the screenshots of the management interface for the documentation (``bin/screenshots``).

Sets up a throwaway shop with the test settings, fills it with demo data (a shop for kitchen textiles and
tableware), serves it on a free local port, and saves one PNG per entry of ``SHOTS`` into ``docs/images/``.
Run it again after a change to the management interface; the demo data is the same every time.
"""

import os
import random
import sys
import tempfile
import threading
from datetime import UTC, datetime, timedelta
from collections.abc import Callable
from typing import TYPE_CHECKING
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

if TYPE_CHECKING:
    from playwright.sync_api import FloatRect, Page

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "docs" / "images"
WORK = Path(tempfile.mkdtemp(prefix="lfs-screenshots-"))

sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "tests.settings"

import tests.settings as test_settings  # noqa: E402

# A database file instead of the in-memory one, because the server runs in another thread.
test_settings.DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": WORK / "shop.sqlite3"}}
test_settings.MEDIA_ROOT = WORK / "media"
test_settings.ROOT_URLCONF = "docs_screenshot_urls"
test_settings.LANGUAGE_CODE = "en"
# The management in the browser's language (Accept-Language), for the German screenshots of the German docs.
test_settings.LANGUAGES = [("en", "English"), ("de", "Deutsch")]
test_settings.MIDDLEWARE = [
    *test_settings.MIDDLEWARE[:2],
    "django.middleware.locale.LocaleMiddleware",
    *test_settings.MIDDLEWARE[2:],
]
# The add-ons the docs show (bin/screenshots installs them).
test_settings.INSTALLED_APPS = [*test_settings.INSTALLED_APPS, "lfs_bulk_prices", "lfs_carousel"]
test_settings.LFS_PRICE_CALCULATORS = [
    ["lfs.gross_price.calculator.GrossPriceCalculator", "Price includes tax"],
    ["lfs.net_price.calculator.NetPriceCalculator", "Price excludes tax"],
    ["lfs_bulk_prices.calculator.BulkPricesCalculator", "Bulk prices"],
]

import django  # noqa: E402
from django.utils import timezone  # noqa: E402

# A fixed "now", so the dashboard and the dates in the lists look the same on every run.
NOW = datetime(2026, 11, 20, 13, 0, tzinfo=UTC)
timezone.now = lambda: NOW

django.setup()

from django.urls import include, path, re_path  # noqa: E402
from django.views.static import serve  # noqa: E402
from lfs_carousel.views import carousel  # noqa: E402

# The test URLs plus the uploaded product images, which the test settings do not serve.
sys.modules["docs_screenshot_urls"] = type(sys)("docs_screenshot_urls")
sys.modules["docs_screenshot_urls"].urlpatterns = [
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": test_settings.MEDIA_ROOT}),
    path("bulk-prices/", include("lfs_bulk_prices.urls")),
    path("carousel/", include(carousel.urls)),
    path("", include("tests.urls")),
]

from django.contrib.auth.models import User  # noqa: E402
from django.contrib.contenttypes.models import ContentType  # noqa: E402
from reviews.models import Review  # noqa: E402

from lfs.addresses.models import Address  # noqa: E402
from lfs.cart.models import Cart, CartItem  # noqa: E402
from lfs.customer.models import Customer  # noqa: E402
from lfs.order.models import Order, OrderItem  # noqa: E402
from lfs.order.settings import CANCELED, CLOSED, PAID, SENT, SUBMITTED  # noqa: E402
from django.contrib.staticfiles.handlers import StaticFilesHandler  # noqa: E402
from django.core.files.base import ContentFile  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.core.wsgi import get_wsgi_application  # noqa: E402
from django.test import Client  # noqa: E402
from PIL import Image as PILImage  # noqa: E402
from PIL import ImageDraw  # noqa: E402

from lfs.catalog.models import (  # noqa: E402
    Category,
    DeliveryTime,
    File,
    GroupsPropertiesRelation,
    Image,
    Product,
    ProductPropertyValue,
    Property,
    PropertyGroup,
    PropertyOption,
    ProductAccessories,
    ProductAttachment,
    StaticBlock,
)
from lfs.catalog.settings import (  # noqa: E402
    PRODUCT_WITH_VARIANTS,
    PROPERTY_NUMBER_FIELD,
    PROPERTY_SELECT_FIELD,
    PROPERTY_VALUE_TYPE_DEFAULT,
    PROPERTY_VALUE_TYPE_DISPLAY,
    PROPERTY_VALUE_TYPE_FILTER,
    SELECT,
    STANDARD_PRODUCT,
)
from lfs.portlet.models import FilterPortlet  # noqa: E402
from portlets.models import PortletAssignment, Slot  # noqa: E402
from lfs.core.models import Action, Country, Shop  # noqa: E402
from lfs_bulk_prices.models import BulkPrice  # noqa: E402
from lfs_carousel.models import CarouselItem  # noqa: E402
from lfs.discounts.models import Discount  # noqa: E402
from lfs.discounts.settings import DISCOUNT_TYPE_PERCENTAGE  # noqa: E402
from lfs.customer_tax.models import CustomerTax  # noqa: E402
from lfs.manage.models import DashboardSettings  # noqa: E402
from lfs.marketing.models import FeaturedProduct, OrderRatingMail, Topseller  # noqa: E402
from lfs.manufacturer.models import Manufacturer  # noqa: E402
from lfs.page.models import Page  # noqa: E402
from lfs.payment.models import PaymentMethod, PaymentMethodPrice  # noqa: E402
from lfs.shipping.models import ShippingMethod, ShippingMethodPrice  # noqa: E402
from lfs.criteria.models import CartPriceCriterion, CountryCriterion, WeightCriterion  # noqa: E402
from lfs.tax.models import Tax  # noqa: E402
from lfs.voucher.models import Voucher, VoucherGroup, VoucherOptions  # noqa: E402
from lfs.voucher.settings import ABSOLUTE  # noqa: E402

PASSWORD = "screenshots-only"  # noqa: S105 - password of the local demo user the screenshots log in with

CATEGORIES = [("Kitchen textiles", "kitchen-textiles"), ("Knives", "knives"), ("Tableware", "tableware")]

# name, slug, SKU, price, category slug, colour of the generated product image, short description
PRODUCTS = [
    (
        "Linen apron, sage",
        "linen-apron-sage",
        "AP-1042-SG",
        "29.90",
        "kitchen-textiles",
        (156, 175, 136),
        "Washed linen, adjustable neck strap, two front pockets.",
    ),
    (
        "Linen apron, charcoal",
        "linen-apron-charcoal",
        "AP-1042-CH",
        "29.90",
        "kitchen-textiles",
        (70, 72, 76),
        "Washed linen in charcoal.",
    ),
    (
        "Tea towel, set of 3",
        "tea-towel-set",
        "TT-0310",
        "19.50",
        "kitchen-textiles",
        (214, 196, 160),
        "Half linen, 50 × 70 cm.",
    ),
    (
        "Bread knife 21 cm",
        "bread-knife-21",
        "KN-2100",
        "34.90",
        "knives",
        (160, 120, 84),
        "Serrated blade, beech handle.",
    ),
    ("Chef's knife 20 cm", "chefs-knife-20", "KN-2000", "79.00", "knives", (120, 92, 70), "Forged steel, full tang."),
    (
        "Stoneware plate, 27 cm",
        "stoneware-plate-27",
        "TW-2700",
        "14.90",
        "tableware",
        (198, 206, 210),
        "Reactive glaze, dishwasher safe.",
    ),
    (
        "Stoneware bowl, 15 cm",
        "stoneware-bowl-15",
        "TW-1500",
        "11.90",
        "tableware",
        (176, 190, 196),
        "Reactive glaze, dishwasher safe.",
    ),
]

DESCRIPTION = (
    "<p>Our apron is made of heavy washed linen that gets softer with every wash. The neck strap is adjustable, the "
    "long ties go round the waist and tie at the front.</p><ul><li>100% linen, 230 g/m²</li><li>Two front pockets"
    "</li><li>Machine washable at 40 °C</li></ul>"
)


def product_image(colour: tuple[int, int, int]) -> ContentFile:
    """Return a 600 × 600 JPEG in ``colour`` with a lighter square, as a stand-in for a product photo."""
    image = PILImage.new("RGB", (600, 600), colour)
    lighter = tuple(min(255, c + 40) for c in colour)
    ImageDraw.Draw(image).rounded_rectangle((150, 150, 450, 450), radius=40, fill=lighter)
    data = BytesIO()
    image.save(data, "JPEG", quality=85)
    return ContentFile(data.getvalue())


def create_demo_data() -> None:
    """Create the shop, its categories and products, and the user who logs in to take the screenshots."""
    call_command("migrate", verbosity=0)
    call_command("lfs_init")
    germany = Country.objects.create(code="de", name="Germany")
    austria = Country.objects.create(code="at", name="Austria")
    shop = Shop.objects.get()
    shop.name = "Kitchen & Table"
    shop.shop_owner = "Kitchen & Table GmbH"
    shop.from_email = "shop@example.com"
    shop.notification_emails = "orders@example.com"
    shop.default_country = germany
    shop.save()
    shop.invoice_countries.set([germany, austria])
    shop.shipping_countries.set([germany, austria])
    User.objects.create_superuser("admin", "admin@example.com", PASSWORD, first_name="Alex")

    tax = Tax.objects.create(rate=Decimal("19"), description="VAT 19%")
    ShippingMethod.objects.filter(name="Standard").update(
        tax=tax, price=Decimal("4.90"), description="<p>DHL parcel, 1–2 working days</p>"
    )
    # Parcels up to 30 kg; free shipping from a cart price of 50 (the examples of the shipping how-to).
    standard = ShippingMethod.objects.get(name="Standard")
    WeightCriterion.objects.create(content=standard, operator=WeightCriterion.LESS_THAN_EQUAL, value=30, position=10)
    free = ShippingMethodPrice.objects.create(shipping_method=standard, price=0, priority=10, active=True)
    CartPriceCriterion.objects.create(
        content=free, operator=CartPriceCriterion.GREATER_THAN_EQUAL, value=50, position=10
    )
    colour_property = Property.objects.create(
        name="Colour", title="Colour", type=PROPERTY_SELECT_FIELD, filterable=True
    )
    for position, option in enumerate(["Sage", "Charcoal", "Natural"]):
        PropertyOption.objects.create(property=colour_property, name=option, position=(position + 1) * 10)
    Page.objects.filter(slug="imprint").update(
        short_text="Who runs this shop.",
        body="<p>Kitchen &amp; Table GmbH<br>Example Street 1<br>12345 Example Town</p>",
    )
    # Cash on delivery only within Germany, for a fee of 3.50 (the example of the payment how-to).
    cash = PaymentMethod.objects.get(name="Cash on delivery")
    cash.price, cash.tax = 3.5, tax
    cash.save()
    CountryCriterion.objects.create(content=cash, operator=CountryCriterion.IS_SELECTED, position=10).value.set(
        [germany]
    )
    PaymentMethod.objects.filter(name="Prepayment").update(
        description="<p>Pay by bank transfer; we ship when the money has arrived.</p>"
    )
    manufacturer = Manufacturer.objects.create(name="Nordlein", slug="nordlein")
    categories = {}
    for position, (name, slug) in enumerate(CATEGORIES):
        categories[slug] = Category.objects.create(
            name=name, slug=slug, position=(position + 1) * 10, description=f"<p>{name} for every day.</p>"
        )
    for name, slug, sku, price, category, colour, short in PRODUCTS:
        product = Product.objects.create(
            name=name,
            slug=slug,
            sku=sku,
            price=Decimal(price),
            tax=tax,
            active=True,
            manufacturer=manufacturer,
            sku_manufacturer=f"NL-{sku}",
            short_description=f"<p>{short}</p>",
            description=DESCRIPTION if slug == "linen-apron-sage" else f"<p>{short}</p>",
        )
        product.categories.add(categories[category])
        image = Image(content=product, title=name, position=10)
        image.image.save(f"{slug}.jpg", product_image(colour), save=True)
    create_customers_and_orders(germany, tax)
    create_product_with_variants()
    create_colour_filter(colour_property)
    create_addon_data()
    for position, slug in enumerate(["chefs-knife-20", "linen-apron-sage"]):
        FeaturedProduct.objects.create(product=Product.objects.get(slug=slug), position=(position + 1) * 10)
    discount = Discount.objects.create(
        name="Autumn sale", value=10, type=DISCOUNT_TYPE_PERCENTAGE, active=True, sums_up=True
    )
    CartPriceCriterion.objects.create(
        content=discount, operator=CartPriceCriterion.GREATER_THAN_EQUAL, value=100, position=10
    )
    discount.products.add(*Product.objects.filter(slug__in=["linen-apron-sage", "linen-apron-charcoal"]))
    create_product_details(colour_property, tax)
    create_shop_content(tax, germany)
    create_order_history(tax)


def create_product_details(colour: Property, tax: Tax) -> None:
    """Fill the tabs of the sage apron: properties, accessories, related products, attachment, stock and SEO."""
    apron = Product.objects.get(slug="linen-apron-sage")
    textiles = PropertyGroup.objects.get(name="Textiles")
    material = Property.objects.create(name="Material", title="Material", type=PROPERTY_SELECT_FIELD)
    for position, option in enumerate(["Linen", "Half linen", "Cotton"]):
        PropertyOption.objects.create(property=material, name=option, position=(position + 1) * 10)
    length = Property.objects.create(
        name="Length", title="Length", type=PROPERTY_NUMBER_FIELD, unit="cm", filterable=True
    )
    GroupsPropertiesRelation.objects.create(group=textiles, property=material, position=20)
    GroupsPropertiesRelation.objects.create(group=textiles, property=length, position=30)
    values = [
        (material, str(PropertyOption.objects.get(property=material, name="Linen").id)),
        (length, "90"),
    ]
    for prop, value in values:
        for value_type in (PROPERTY_VALUE_TYPE_FILTER, PROPERTY_VALUE_TYPE_DEFAULT, PROPERTY_VALUE_TYPE_DISPLAY):
            ProductPropertyValue.objects.create(
                product=apron, property=prop, property_group=textiles, value=value, type=value_type
            )
    for position, slug in enumerate(["tea-towel-set", "linen-napkin"]):
        ProductAccessories.objects.create(
            product=apron, accessory=Product.objects.get(slug=slug), position=(position + 1) * 10, quantity=1
        )
    apron.related_products.add(*Product.objects.filter(slug__in=["linen-apron-charcoal", "tea-towel-set"]))
    attachment = ProductAttachment(
        product=apron, title="Care instructions", description="Washing and ironing linen.", position=10
    )
    attachment.file.save("care-instructions.pdf", pdf_file("Care instructions"), save=True)
    days = DeliveryTime.objects.get()
    Product.objects.filter(slug="linen-apron-sage").update(
        manage_stock_amount=True,
        stock_amount=24,
        weight=0.4,
        length=40,
        width=30,
        height=3,
        delivery_time=days,
        manual_delivery_time=True,
        meta_title="<name> – washed linen",
        meta_keywords="apron, linen, kitchen",
        meta_description="Apron of heavy washed linen in sage, with an adjustable neck strap and two pockets.",
    )
    # Stock for the dashboard and the product list filtered by it: a product and a variant out of stock, the other
    # variants and a product in stock, and one product running low.
    Product.objects.filter(slug="chefs-knife-20").update(manage_stock_amount=True, stock_amount=0)
    Product.objects.filter(slug="stoneware-bowl-15").update(manage_stock_amount=True, stock_amount=3)
    napkins = Product.objects.filter(parent__slug="linen-napkin").order_by("variant_position")
    napkins.update(manage_stock_amount=True, stock_amount=40)
    napkins.filter(pk=napkins[1].pk).update(stock_amount=0)
    for position, slug in enumerate(["stoneware-plate-27", "tea-towel-set", "bread-knife-21"]):
        Topseller.objects.create(product=Product.objects.get(slug=slug), position=(position + 1) * 10)


def pdf_file(title: str) -> ContentFile:
    """Return a one-page PDF with ``title``, as a stand-in for an attachment or a downloadable file."""
    image = PILImage.new("RGB", (595, 842), "white")
    ImageDraw.Draw(image).text((60, 60), title, fill="black")
    data = BytesIO()
    image.save(data, "PDF")
    return ContentFile(data.getvalue())


def create_shop_content(tax: Tax, germany: Country) -> None:
    """Create a static block with a file, images of the image library, a voucher group, a customer tax and a payment
    price."""
    block = StaticBlock.objects.create(
        name="Shipping info", html="<p>Free shipping in Germany from 50 € – delivered in 1–2 working days.</p>"
    )
    file = File(
        content=block,
        title="Shipping rates",
        description="Rates by country and weight.",
        slug="shipping-rates",
        position=10,
    )
    file.file.save("shipping-rates.pdf", pdf_file("Shipping rates"), save=True)
    for title, colour in [
        ("Linen close-up", (190, 170, 140)),
        ("Workshop", (110, 120, 105)),
        ("Table", (205, 190, 170)),
    ]:
        image = Image(title=title)
        image.image.save(f"{title.lower().replace(' ', '-')}.jpg", product_image(colour), save=True)
    admin = User.objects.get(username="admin")
    group = VoucherGroup.objects.create(name="Newsletter 2026", creator=admin)
    VoucherOptions.objects.create(number_prefix="NL-", number_length=8)
    for number in ["NL-7KQ2MWXA", "NL-B4RT9ZHE", "NL-CU3PLN6D", "NL-H8VJX2SY", "NL-Q5EGW7TB"]:
        Voucher.objects.create(
            number=number,
            group=group,
            creator=admin,
            kind_of=ABSOLUTE,
            value=5,
            tax=tax,
            effective_from=30,
            end_date=datetime(2026, 12, 31).date(),
        )
    switzerland = Country.objects.create(code="ch", name="Switzerland")
    shop = Shop.objects.get()
    shop.invoice_countries.add(switzerland)
    shop.shipping_countries.add(switzerland)
    export = CustomerTax.objects.create(rate=0, description="No German VAT for customers in Switzerland")
    CountryCriterion.objects.create(content=export, operator=CountryCriterion.IS_SELECTED, position=10).value.set(
        [switzerland]
    )
    cash = PaymentMethod.objects.get(name="Cash on delivery")
    free_cash = PaymentMethodPrice.objects.create(payment_method=cash, price=0, priority=10, active=True)
    CartPriceCriterion.objects.create(
        content=free_cash, operator=CartPriceCriterion.GREATER_THAN_EQUAL, value=100, position=10
    )


def create_order_history(tax: Tax) -> None:
    """Create about a year and a month of closed orders before the demo orders, for the charts of the dashboard.

    The orders grow by about a fifth from the previous year to this one; a few are canceled. Random, but the same on
    every run.
    """
    rng = random.Random(7)  # noqa: S311 - demo data, the same on every run
    shipping = ShippingMethod.objects.get(name="Standard")
    payment = PaymentMethod.objects.get(name="Prepayment")
    products = list(Product.objects.filter(sub_type=STANDARD_PRODUCT, active=True))
    names = [("Mia", "Schulz"), ("Paul", "Wagner"), ("Emma", "Fischer"), ("Ben", "Koch"), ("Sofia", "Richter")]
    country = Country.objects.get(code="de")
    addresses = {
        name: Address.objects.create(
            firstname=name[0],
            lastname=name[1],
            line1="Example Street 9",
            city="Berlin",
            zip_code="10115",
            country=country,
        )
        for name in names
    }
    address_type = ContentType.objects.get_for_model(Address)
    first_day = (NOW - timedelta(days=400)).replace(hour=0, minute=0)
    orders = []
    for day in range(397):
        date = first_day + timedelta(days=day)
        growth = 1 + 0.2 * day / 397
        for _ in range(rng.choices([0, 1, 2, 3], [2, 4, 3, 1])[0]):
            first, last = rng.choice(names)
            items = [(rng.choice(products), rng.randint(1, 3)) for _ in range(rng.randint(1, 2))]
            price = round(sum(float(p.price) * amount for p, amount in items) * growth + 4.9, 2)
            orders.append(
                (
                    Order(
                        number=f"H-{len(orders) + 1:05d}",
                        customer_firstname=first,
                        customer_lastname=last,
                        customer_email=f"{first.lower()}@example.com",
                        shipping_method=shipping,
                        payment_method=payment,
                        shipping_price=4.9,
                        price=price,
                        tax=round(price * 19 / 119, 2),
                        state=CANCELED if rng.random() < 0.04 else CLOSED,
                        sa_content_type=address_type,
                        sa_object_id=addresses[(first, last)].id,
                        ia_content_type=address_type,
                        ia_object_id=addresses[(first, last)].id,
                    ),
                    items,
                    date + timedelta(hours=rng.randint(8, 21), minutes=rng.randint(0, 59)),
                )
            )
    Order.objects.bulk_create([order for order, _, _ in orders])
    OrderItem.objects.bulk_create(
        OrderItem(
            order=order,
            product=product,
            product_name=product.name,
            product_sku=product.sku,
            product_amount=amount,
            product_price_gross=product.price,
            price_gross=product.price * amount,
            product_tax=round(product.price * amount * 19 / 119, 2),
        )
        for order, items, _ in orders
        for product, amount in items
    )
    for order, _, created in orders:
        Order.objects.filter(id=order.id).update(created=created, state_modified=created)
    # The rating mails went out for all but the orders of the last month.
    OrderRatingMail.objects.bulk_create(
        OrderRatingMail(order=order)
        for order, _, created in orders
        if order.state == CLOSED and created < NOW - timedelta(days=17)
    )
    # Each mail went out 14 days after its order was closed (the shop's default delay).
    mails = list(OrderRatingMail.objects.select_related("order"))
    for mail in mails:
        mail.send_date = mail.order.state_modified + timedelta(days=14)
    OrderRatingMail.objects.bulk_update(mails, ["send_date"])


# The dashboard of the video: the default layout without "Out of stock", "Due rating mails" and "Quick links", so the
# third row has free cells to switch a tile into, move it and let a tile grow into.
VIDEO_LAYOUT = [
    {"key": "greeting", "row": 0, "col": 0, "width": 1, "height": 2},
    {"key": "latest-orders", "row": 0, "col": 1, "width": 2, "height": 2},
    {"key": "open-orders", "row": 0, "col": 3, "width": 1, "height": 2},
    {"key": "reviews-to-moderate", "row": 2, "col": 0, "width": 1, "height": 1},
    {"key": "revenue-today", "row": 3, "col": 0, "width": 1, "height": 1},
    {"key": "revenue-month", "row": 3, "col": 1, "width": 1, "height": 1},
    {"key": "revenue-year", "row": 3, "col": 2, "width": 1, "height": 1},
    {"key": "average-order-value", "row": 3, "col": 3, "width": 1, "height": 1},
    {"key": "revenue-per-day", "row": 4, "col": 0, "width": 2, "height": 2},
    {"key": "revenue-per-month", "row": 4, "col": 2, "width": 2, "height": 2},
]


def set_video_layout() -> None:
    """Give the admin the dashboard layout of ``VIDEO_LAYOUT``, in a thread of its own: in the thread of Playwright,
    which runs an event loop, Django refuses queries."""

    def store() -> None:
        DashboardSettings.objects.update_or_create(
            user=User.objects.get(username="admin"), defaults={"tiles": VIDEO_LAYOUT}
        )

    thread = threading.Thread(target=store)
    thread.start()
    thread.join()


# first name, last name, e-mail, city, order state, products with amounts
CUSTOMERS = [
    (
        "Anna",
        "Becker",
        "anna.becker@example.com",
        "Hamburg",
        SUBMITTED,
        [("linen-apron-sage", 1), ("tea-towel-set", 2)],
    ),
    ("Jonas", "Weber", "jonas.weber@example.com", "Leipzig", PAID, [("bread-knife-21", 1)]),
    (
        "Lena",
        "Hoffmann",
        "lena.hoffmann@example.com",
        "Freiburg",
        SENT,
        [("stoneware-plate-27", 6), ("stoneware-bowl-15", 6)],
    ),
]


def create_customers_and_orders(country: Country, tax: Tax) -> None:
    """Create registered customers with an address and an order each, an open cart, and a product review."""
    shipping = ShippingMethod.objects.get(name="Standard")
    payment = PaymentMethod.objects.get(name="Prepayment")
    address_type = ContentType.objects.get_for_model(Address)
    for number, (first, last, email, city, state, items) in enumerate(CUSTOMERS, start=1):
        user = User.objects.create_user(email.split("@")[0], email, PASSWORD, first_name=first, last_name=last)
        customer = Customer.objects.create(user=user, session=f"session-{number}")
        address = Address.objects.create(
            customer=customer,
            firstname=first,
            lastname=last,
            line1=f"Example Street {number}",
            city=city,
            zip_code=f"2{number}000",
            country=country,
            email=email,
        )
        customer.sa_content_type = customer.ia_content_type = address_type
        customer.sa_object_id = customer.ia_object_id = address.id
        customer.save()
        products = [(Product.objects.get(slug=slug), amount) for slug, amount in items]
        price = sum(product.price * amount for product, amount in products) + shipping.price
        order = Order.objects.create(
            number=f"2026-{number:05d}",
            user=user,
            session=customer.session,
            customer_firstname=first,
            customer_lastname=last,
            customer_email=email,
            shipping_method=shipping,
            payment_method=payment,
            shipping_price=shipping.price,
            price=price,
            tax=round(price * 19 / 119, 2),
            state=state,
            sa_content_type=address_type,
            sa_object_id=address.id,
            ia_content_type=address_type,
            ia_object_id=address.id,
        )
        for product, amount in products:
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name=product.name,
                product_sku=product.sku,
                product_amount=amount,
                product_price_gross=product.price,
                price_gross=product.price * amount,
                product_tax=round(product.price * amount * 19 / 119, 2),
            )
    cart = Cart.objects.create(session="session-open-cart")
    CartItem.objects.create(cart=cart, product=Product.objects.get(slug="chefs-knife-20"), amount=1)
    CartItem.objects.create(cart=cart, product=Product.objects.get(slug="linen-apron-charcoal"), amount=2)
    Review.objects.create(
        content_type=ContentType.objects.get_for_model(Product),
        content_id=Product.objects.get(slug="bread-knife-21").id,
        user_name="Jonas",
        user_email="jonas.weber@example.com",
        score=5,
        active=False,
        comment="Cuts even the crustiest sourdough without crumbs.",
    )
    # Fixed dates instead of "now", so that taking the screenshots again changes only what really changed.
    when = datetime(2026, 11, 20, 10, 30, tzinfo=UTC)
    for days, order in enumerate(Order.objects.order_by("-id")):
        Order.objects.filter(id=order.id).update(created=when - timedelta(days=days), state_modified=when)
    for days, user in enumerate(User.objects.order_by("-id")):
        User.objects.filter(id=user.id).update(date_joined=when - timedelta(days=days))
    Cart.objects.update(creation_date=when, modification_date=when)
    Review.objects.update(creation_date=when)


def create_product_with_variants() -> None:
    """Create the linen napkin with three colour variants as the variants how-to does, through the management views."""
    napkin = Product.objects.create(
        name="Linen napkin",
        slug="linen-napkin",
        sku="NP-4040",
        price=12.9,
        tax=Tax.objects.get(),
        active=True,
        sub_type=PRODUCT_WITH_VARIANTS,
        variants_display_type=SELECT,
    )
    client = Client()
    client.login(username="admin", password=PASSWORD)
    url = f"/manage/product/{napkin.id}/variants/"
    colours = ["Sage", "Charcoal", "Natural"]
    client.post(
        url,
        {
            "action": "save",
            "local_property": "new-1",
            "new_property_name-new-1": "Colour",
            "local_property_option": [f"new-{i}" for i in range(2, 5)],
            **{f"new_option_name-new-{i}": name for i, name in enumerate(colours, start=2)},
            **{f"new_option_property-new-{i}": "new-1" for i in range(2, 5)},
        },
    )
    colour = Property.objects.get(name="Colour", local=True)
    # Local properties have no property group; their options are named 0|<property id>|<option id>.
    keys = [f"new-{option.id}" for option in colour.options.all()]
    client.post(
        url,
        {
            "action": "save",
            "variant": keys,
            **{f"new_variant_options-new-{o.id}": f"0|{colour.id}|{o.id}" for o in colour.options.all()},
        },
    )
    variants = napkin.variants.order_by("variant_position")
    variants.update(active=True)
    napkin.default_variant = variants.first()
    napkin.save()


def create_colour_filter(colour: Property) -> None:
    """Give three textiles a colour through a property group and put the filter portlet into the shop's left slot."""
    textiles = PropertyGroup.objects.create(name="Textiles")
    GroupsPropertiesRelation.objects.create(group=textiles, property=colour, position=10)
    for slug, name in [
        ("linen-apron-sage", "Sage"),
        ("linen-apron-charcoal", "Charcoal"),
        ("tea-towel-set", "Natural"),
    ]:
        product = Product.objects.get(slug=slug)
        textiles.products.add(product)
        option = PropertyOption.objects.get(property=colour, name=name)
        for value_type in (PROPERTY_VALUE_TYPE_FILTER, PROPERTY_VALUE_TYPE_DEFAULT, PROPERTY_VALUE_TYPE_DISPLAY):
            ProductPropertyValue.objects.create(
                product=product, property=colour, property_group=textiles, value=str(option.id), type=value_type
            )
    PortletAssignment.objects.create(
        slot=Slot.objects.get(name="Left"),
        content=Shop.objects.get(),
        portlet=FilterPortlet.objects.create(),
        position=10,
    )


def create_addon_data() -> None:
    """Give the tea towels bulk prices and the start page a carousel of two items."""
    towels = Product.objects.get(slug="tea-towel-set")
    towels.price_calculator = "lfs_bulk_prices.calculator.BulkPricesCalculator"
    towels.save()
    for amount, price in [(1, 19.5), (5, 17.9), (10, 15.9)]:
        BulkPrice.objects.create(product=towels, amount=amount, price_absolute=price)
    shop = Shop.objects.get()
    for position, (title, colour) in enumerate([("Autumn linen", (190, 150, 110)), ("New knives", (120, 92, 70))]):
        item = CarouselItem(content=shop, title=title, text=f"{title} – now in the shop.", position=position * 10)
        item.image.save(f"carousel-{position}.jpg", product_image(colour), save=True)


class QuietHandler(WSGIRequestHandler):
    """Request handler that does not log every request."""

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - BaseHTTPRequestHandler's signature
        """Drop the access log line."""


def serve_shop() -> str:
    """Serve the shop with its static and uploaded files in a background thread; return its base URL."""
    server: WSGIServer = make_server(
        "127.0.0.1", 0, StaticFilesHandler(get_wsgi_application()), handler_class=QuietHandler
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}"


def product_id(slug: str) -> int:
    """Return the id of the demo product ``slug``."""
    return Product.objects.get(slug=slug).id


def open_price_criteria(page: "Page") -> None:
    """Open the dialog with the criteria of the first price on the Prices tab."""
    page.click("[hx-get*='/criteria/'][hx-target='#modal-body-lg']")
    page.wait_for_selector(".modal.show")
    page.wait_for_timeout(500)


def scroll_to_variants(page: "Page") -> None:
    """Scroll the main column to the list of variants."""
    page.locator("input[name=default_variant]").first.scroll_into_view_if_needed()
    page.mouse.wheel(0, -120)
    page.wait_for_timeout(300)


def _id(model: type, **lookup: object) -> int:
    """Return the id of the one demo object of ``model`` that matches ``lookup``."""
    return model.objects.get(**lookup).id


def manage(url_name: str, model: type | None = None, /, **lookup: object) -> Callable[[], str]:
    """Return a function that returns the management URL ``url_name``, for the demo object of ``model`` and ``lookup``."""
    from django.urls import reverse

    def url() -> str:
        if model is None:
            return reverse(url_name)
        return reverse(url_name, args=[_id(model, **lookup)])

    return url


APRON = {"slug": "linen-apron-sage"}
TEXTILES = {"slug": "kitchen-textiles"}
COLOUR = {"name": "Colour", "local": False}
PREPAYMENT = {"name": "Prepayment"}
CASH = {"name": "Cash on delivery"}


def show_all_out_of_stock(page: "Page") -> None:
    """Click ``Show all`` in the tile "Out of stock": the product list filtered by the products out of stock."""
    page.locator("#out-of-stock .card-footer button[type=submit]").click()
    page.wait_for_load_state("networkidle")


def dark_mode(page: "Page") -> None:
    """Show the page in dark mode, as with a system in dark mode (take_screenshots goes back to light)."""
    page.emulate_media(color_scheme="dark")
    page.reload()
    page.wait_for_load_state("networkidle")


# File name in docs/images/ (without .png), a function that returns the path to show, and optionally what to do on
# the page before the screenshot.
SHOTS: list[tuple[str, Callable[[], str]] | tuple[str, Callable[[], str], Callable[["Page"], None]]] = [
    ("manage_dashboard", manage("lfs_manage_dashboard")),
    ("manage_dashboard_dark", manage("lfs_manage_dashboard"), dark_mode),
    ("manage_product_data", manage("lfs_manage_product_data", Product, **APRON)),
    ("manage_product_categories", manage("lfs_manage_product_categories", Product, **APRON)),
    ("manage_product_images", manage("lfs_manage_product_images", Product, **APRON)),
    ("manage_product_attachments", manage("lfs_manage_product_attachments", Product, **APRON)),
    ("manage_product_variants", manage("lfs_manage_product_variants", Product, slug="linen-napkin")),
    ("manage_product_properties", manage("lfs_manage_product_properties", Product, **APRON)),
    ("manage_product_accessories", manage("lfs_manage_product_accessories", Product, **APRON)),
    ("manage_product_related", manage("lfs_manage_product_related", Product, **APRON)),
    ("manage_product_stock", manage("lfs_manage_product_stock", Product, **APRON)),
    ("manage_product_seo", manage("lfs_manage_product_seo", Product, **APRON)),
    ("manage_product_portlets", manage("lfs_manage_product_portlets", Product, **APRON)),
    ("manage_products_overview", manage("lfs_manage_products_list")),
    ("manage_products_overview_out_of_stock", manage("lfs_manage_dashboard"), show_all_out_of_stock),
    ("manage_category_data", manage("lfs_manage_category", Category, **TEXTILES)),
    ("manage_category_view", manage("lfs_manage_category_view", Category, **TEXTILES)),
    ("manage_category_products", manage("lfs_manage_category_products", Category, **TEXTILES)),
    ("manage_category_seo", manage("lfs_manage_category_seo", Category, **TEXTILES)),
    ("manage_category_portlets", manage("lfs_manage_category_portlets", Category, **TEXTILES)),
    ("manage_property_data", manage("lfs_manage_property", Property, **COLOUR)),
    ("manage_property_property_groups", manage("lfs_manage_property_property_groups", Property, **COLOUR)),
    ("manage_property_products", manage("lfs_manage_property_products", Property, **COLOUR)),
    ("manage_property_group_data", manage("lfs_manage_property_group", PropertyGroup, name="Textiles")),
    ("manage_property_group_products", manage("lfs_manage_property_group_products", PropertyGroup, name="Textiles")),
    (
        "manage_property_group_properties",
        manage("lfs_manage_property_group_properties", PropertyGroup, name="Textiles"),
    ),
    ("manage_shop_data", manage("lfs_manage_shop_data")),
    ("manage_shop_default_values", manage("lfs_manage_shop_default_values")),
    ("manage_shop_order_numbers", manage("lfs_manage_shop_order_numbers")),
    ("manage_shop_seo", manage("lfs_manage_shop_seo")),
    ("manage_shop_portlets", manage("lfs_manage_shop_portlets")),
    ("manage_action_data", manage("lfs_manage_action", Action, title="Imprint")),
    ("manage_delivery_time_data", manage("lfs_manage_delivery_time", DeliveryTime)),
    ("manage_images_list", manage("lfs_manage_images_list")),
    ("manage_manufacturer_data", manage("lfs_manage_manufacturer", Manufacturer, slug="nordlein")),
    ("manage_manufacturer_products", manage("lfs_manage_manufacturer_products", Manufacturer, slug="nordlein")),
    ("manage_manufacturer_seo", manage("lfs_manage_manufacturer_seo", Manufacturer, slug="nordlein")),
    ("manage_manufacturer_portlets", manage("lfs_manage_manufacturer_portlets", Manufacturer, slug="nordlein")),
    ("manage_payment_method_data", manage("lfs_manage_payment_method", PaymentMethod, **PREPAYMENT)),
    ("manage_payment_method_criteria", manage("lfs_manage_payment_method_criteria", PaymentMethod, **CASH)),
    ("manage_payment_method_prices", manage("lfs_manage_payment_method_prices", PaymentMethod, **CASH)),
    ("manage_shipping_method_data", manage("lfs_manage_shipping_method", ShippingMethod, name="Standard")),
    ("manage_product_tax_data", manage("lfs_manage_tax", Tax)),
    ("manage_customer_tax_data", manage("lfs_manage_customer_tax", CustomerTax)),
    ("manage_customer_tax_criteria", manage("lfs_manage_customer_tax_criteria", CustomerTax)),
    ("manage_page_data", manage("lfs_manage_page", Page, slug="imprint")),
    ("manage_page_seo", manage("lfs_manage_page_seo", Page, slug="imprint")),
    ("manage_page_portlets", manage("lfs_manage_page_portlets", Page, slug="imprint")),
    ("manage_static_block_data", manage("lfs_manage_static_block", StaticBlock)),
    ("manage_static_block_files", manage("lfs_manage_static_block_files", StaticBlock)),
    ("manage_orders", manage("lfs_manage_orders")),
    ("manage_order", manage("lfs_manage_order", Order, number="2026-00001")),
    ("manage_customers", manage("lfs_manage_customers")),
    ("manage_customer", manage("lfs_manage_customer", Customer, session="session-1")),
    ("manage_carts", manage("lfs_manage_carts")),
    ("manage_cart", manage("lfs_manage_cart", Cart)),
    ("manage_reviews", manage("lfs_manage_reviews")),
    ("manage_review", manage("lfs_manage_review", Review)),
    ("manage_discount_data", manage("lfs_manage_discount", Discount)),
    ("manage_discount_criteria", manage("lfs_manage_discount_criteria", Discount)),
    ("manage_discount_products", manage("lfs_manage_discount_products", Discount)),
    ("manage_voucher_group_data", manage("lfs_manage_voucher_group", VoucherGroup)),
    ("manage_voucher_group_vouchers", manage("lfs_manage_voucher_group_vouchers", VoucherGroup)),
    ("manage_voucher_group_options", manage("lfs_manage_voucher_group_options", VoucherGroup)),
    ("manage_featured", manage("lfs_manage_featured")),
    ("manage_topseller", manage("lfs_manage_topseller")),
    ("manage_rating_mails", manage("lfs_manage_rating_mails")),
    ("manage_environment", manage("lfs_manage_environment")),
    ("manage_miscellaneous", manage("lfs_manage_tools")),
    ("howto_shipping_criteria", manage("lfs_manage_shipping_method_criteria", ShippingMethod, name="Standard")),
    ("howto_shipping_prices", manage("lfs_manage_shipping_method_prices", ShippingMethod, name="Standard")),
    (
        "howto_shipping_price_criteria",
        manage("lfs_manage_shipping_method_prices", ShippingMethod, name="Standard"),
        open_price_criteria,
    ),
    ("howto_payment_criteria", manage("lfs_manage_payment_method_criteria", PaymentMethod, **CASH)),
    ("addon_bulk_prices", lambda: f"/manage/product/{product_id('tea-towel-set')}/tabs/bulk_prices/"),
    ("addon_carousel", manage("lfs_manage_shop_carousel")),
    ("howto_filters_shop", lambda: "/category-kitchen-textiles/"),
    ("howto_variants", manage("lfs_manage_product_variants", Product, slug="linen-napkin"), scroll_to_variants),
]

# The languages of the screenshots: the browser's locale, and the suffix of the file name, which Sphinx's
# figure_language_filename (docs/conf.py) picks in the build of that language.
LANGUAGES = [("en", "en-GB", ""), ("de", "de-DE", ".de")]
VIDEO_NAME = "dashboard_video"
VIDEOS = ROOT / "docs" / "_static" / "videos"
VIEWPORT = {"width": 1280, "height": 800}
VIDEO_VIEWPORT = {"width": 1440, "height": 900}
# The video is scaled down from the window, which keeps it small; the docs show it narrower anyway.
VIDEO_SIZE = {"width": 960, "height": 600}

# A pointer for the video, as the headless browser draws none: it follows the mouse, also while a tile is dragged.
POINTER_SCRIPT = """
window.addEventListener("DOMContentLoaded", () => {
    const pointer = document.createElement("div");
    pointer.innerHTML = '<svg width="22" height="26" viewBox="0 0 22 26"><path d="M2 2 L2 21 L7 16.5 L10.5 24 L13.5 22.6'
        + ' L10 15.2 L17 15.2 Z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    pointer.style.cssText = "position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;"
        + "transform:translate(-100px,-100px)";
    document.body.appendChild(pointer);
    const follow = (event) => {
        pointer.style.transform = `translate(${event.clientX - 2}px, ${event.clientY - 2}px)`;
    };
    for (const type of ["mousemove", "pointermove", "dragover", "drag"]) {
        document.addEventListener(type, follow, true);
    }
    if (window.__pointer) {
        follow(window.__pointer);
    }
    document.addEventListener("mousemove", (event) => {
        window.__pointer = { clientX: event.clientX, clientY: event.clientY };
    }, true);
});
"""


def save_png(data: bytes, path: Path) -> None:
    """Save the screenshot ``data`` as an optimised PNG at ``path``."""
    PILImage.open(BytesIO(data)).convert("RGB").save(path, optimize=True)


def login(username: str) -> str:
    """Log ``username`` in and return the session key for the browser."""
    client = Client()
    client.login(username=username, password=PASSWORD)
    return client.cookies["sessionid"].value


def take_screenshots(base: str, only: list[str]) -> None:
    """Log in and save the screenshots named in ``only`` (all when empty) at 1280 × 800 pixels, in each language."""
    from playwright.sync_api import sync_playwright

    session = login("admin")
    # Look the paths up before the browser starts: Playwright runs an event loop, in which Django refuses queries.
    paths = [(name, url(), rest[0] if rest else None) for name, url, *rest in SHOTS if not only or name in only]
    if not paths:
        return
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for _, locale, suffix in LANGUAGES:
            context = browser.new_context(viewport=VIEWPORT, locale=locale)
            context.add_cookies([{"name": "sessionid", "value": session, "url": base}])
            page = context.new_page()
            for name, url, action in paths:
                page.emulate_media(color_scheme="light")
                response = page.goto(base + url)
                page.wait_for_load_state("networkidle")
                if response is None or response.status != 200:
                    raise SystemExit(f"{name}: {url} answered {response.status if response else 'nothing'}")
                if action:
                    action(page)
                # The product list scrolls to the selected product; show every list from its top.
                if not action:
                    page.evaluate("document.querySelectorAll('*').forEach(e => { e.scrollTop = 0; })")
                path = IMAGES / f"{name}{suffix}.png"
                save_png(page.screenshot(animations="disabled"), path)
                print(path.relative_to(ROOT))
            context.close()
        browser.close()


def glide(page: "Page", x: float, y: float, steps: int = 25) -> None:
    """Move the mouse to ``x``, ``y`` in ``steps`` steps, so the pointer of the video glides there."""
    page.mouse.move(x, y, steps=steps)


def box(page: "Page", selector: str) -> "FloatRect":
    """Return where the element ``selector`` is in the window; stop when it is not shown."""
    rect = page.locator(selector).first.bounding_box()
    if rect is None:
        raise SystemExit(f"{selector} is not shown")
    return rect


def centre(page: "Page", selector: str) -> tuple[float, float]:
    """Return the centre of the element ``selector`` in the window."""
    rect = box(page, selector)
    return rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2


def customize_dashboard(page: "Page") -> None:
    """Show the dashboard and customize it: switch "Due rating mails" on, move it, let "Latest orders" grow, and
    Done."""
    from playwright.sync_api import TimeoutError as PlaywrightTimeout

    page.wait_for_timeout(1500)
    glide(page, *centre(page, "[hx-get$='/dashboard/customize/']"))
    page.wait_for_timeout(500)
    page.mouse.down()
    page.mouse.up()
    page.wait_for_selector(".dashboard-editing")
    page.wait_for_timeout(1800)
    switch = "#tile-due-rating-mails"
    glide(page, *centre(page, switch))
    page.wait_for_timeout(600)
    page.mouse.down()
    page.mouse.up()
    page.wait_for_selector(".dashboard-cell[data-key='due-rating-mails']")
    page.wait_for_timeout(1800)
    # Drag the new tile onto the free cell at the end of its row. The headless browser now and then misses the start
    # of a drag while it records; then the tile stays where it is, and the drag is tried again.
    moved = ".dashboard-cell[data-key='due-rating-mails'][data-col='3']"
    for _attempt in range(3):
        # Grab it beside its figure, where there is no text that the press could start to select.
        tile = box(page, ".dashboard-cell[data-key='due-rating-mails']")
        x, y = tile["x"] + tile["width"] * 0.7, tile["y"] + tile["height"] * 0.35
        glide(page, x, y)
        page.wait_for_timeout(500)
        page.mouse.down()
        page.wait_for_timeout(200)
        # A first short move starts the drag; the browser then sends dragover events to the cells on the way.
        glide(page, x + 10, y + 10, steps=10)
        page.wait_for_timeout(300)
        glide(page, *centre(page, ".dashboard-free-cell[data-row='2'][data-col='3']"), steps=40)
        page.wait_for_timeout(400)
        page.mouse.up()
        try:
            page.wait_for_selector(moved, timeout=3000)
            break
        except PlaywrightTimeout:
            continue
    else:
        raise SystemExit("Dragging the tile in the dashboard video failed three times.")
    page.wait_for_timeout(1500)
    # Let "Latest orders" grow by a row: drag its bottom edge down into the free cells below it.
    edge = box(page, ".dashboard-cell[data-key='latest-orders'] .dashboard-resize-edge[data-edge='bottom']")
    free = box(page, ".dashboard-free-cell[data-row='2'][data-col='1']")
    glide(page, edge["x"] + edge["width"] / 2, edge["y"] + edge["height"] / 2)
    page.wait_for_timeout(500)
    page.mouse.down()
    glide(page, edge["x"] + edge["width"] / 2, free["y"] + free["height"] / 2, steps=40)
    page.wait_for_timeout(500)
    page.mouse.up()
    page.wait_for_selector(".dashboard-cell[data-key='latest-orders'][style*='--rowspan: 3']")
    page.wait_for_timeout(1500)
    # Scroll a little, so the sidebar sticks below the header and shows Done in a window of 900 pixels.
    page.mouse.wheel(0, 150)
    page.wait_for_timeout(800)
    glide(page, *centre(page, "[data-dashboard-done]"))
    page.wait_for_timeout(600)
    page.mouse.down()
    page.mouse.up()
    page.wait_for_selector(".dashboard-editing", state="detached")
    page.wait_for_timeout(2200)


def record_dashboard_video(base: str) -> None:
    """Record the customizing of the dashboard in each language into docs/_static/videos/ (WebM, with a PNG of the
    first frame as its poster)."""
    from playwright.sync_api import sync_playwright

    session = login("admin")
    VIDEOS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for _, locale, suffix in LANGUAGES:
            set_video_layout()
            context = browser.new_context(
                viewport=VIDEO_VIEWPORT,
                locale=locale,
                record_video_dir=WORK / "videos",
                record_video_size=VIDEO_SIZE,
            )
            context.add_init_script(POINTER_SCRIPT)
            context.add_cookies([{"name": "sessionid", "value": session, "url": base}])
            page = context.new_page()
            page.goto(base + "/manage/dashboard/")
            page.wait_for_load_state("networkidle")
            page.mouse.move(VIDEO_VIEWPORT["width"] * 0.55, VIDEO_VIEWPORT["height"] * 0.6)
            poster = VIDEOS / f"dashboard_customize{suffix}.png"
            save_png(page.screenshot(), poster)
            customize_dashboard(page)
            context.close()
            if page.video is None:
                raise SystemExit("The browser recorded no video.")
            video = VIDEOS / f"dashboard_customize{suffix}.webm"
            page.video.save_as(video)
            print(poster.relative_to(ROOT))
            print(video.relative_to(ROOT), f"{video.stat().st_size / 1e6:.1f} MB")
        browser.close()


if __name__ == "__main__":
    names = sys.argv[1:]
    create_demo_data()
    base = serve_shop()
    shots = [name for name in names if name != VIDEO_NAME]
    if shots or not names:
        take_screenshots(base, shots)
    if not names or VIDEO_NAME in names:
        record_dashboard_video(base)
