"""Management command lfs_seed: fill a shop that lfs_init has just set up with demo data, a small clothing shop.

It shows what LFS can do: categories with filters (size, colour, material), Women with more products than fit on a
page (the "load more" block), products with variants (size x colour, or shoe sizes for the Canvas Sneaker and the
Leather Chelsea Boot, each with its own SKU, stock and colour image, one of each sold out, the Oxford Shirt's listed
in a table), a sold-out product with the back-in-stock form (Trail Runner), a configurable product, a base price
per unit (the socks: price per pack, base price per pair), accessories and related products, invented brands as
manufacturers, delivery times, stock, topsellers and featured products, a voucher, reviews, and 40 orders over the
last months for the dashboard. Every name, brand, customer and address is invented (customers at example.com). The
product pictures are drawn with Pillow; there are no photos or third-party files.

Dates are relative to the run, so the dashboard looks alive for some weeks after it. The command creates no user:
the project creates its own login (``createsuperuser``).
"""

import datetime
import io
import random
from decimal import Decimal

from django.contrib.contenttypes.models import ContentType
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from PIL import Image as PILImage
from PIL import ImageChops, ImageDraw
from portlets.models import PortletAssignment, Slot
from reviews.models import Review

from lfs.addresses.models import Address
from lfs.catalog.models import (
    Category,
    DeliveryTime,
    GroupsPropertiesRelation,
    Image,
    Product,
    ProductAccessories,
    ProductPropertyValue,
    Property,
    PropertyGroup,
    PropertyOption,
    StaticBlock,
    Unit,
)
from lfs.catalog.settings import (
    CHOICES_YES,
    CONFIGURABLE_PRODUCT,
    DELIVERY_TIME_UNIT_DAYS,
    DELIVERY_TIME_UNIT_WEEKS,
    LIST,
    PRODUCT_WITH_VARIANTS,
    PROPERTY_SELECT_FIELD,
    PROPERTY_TEXT_FIELD,
    PROPERTY_VALUE_TYPE_DEFAULT,
    PROPERTY_VALUE_TYPE_DISPLAY,
    PROPERTY_VALUE_TYPE_FILTER,
    PROPERTY_VALUE_TYPE_VARIANT,
    SELECT,
    VARIANT,
)
from lfs.core.models import Action, ActionGroup, Country, Shop
from lfs.core.money import MoneyAmounts, sum_money
from lfs.core.utils import set_category_levels
from lfs.manufacturer.models import Manufacturer
from lfs.marketing.models import FeaturedProduct, Topseller
from lfs.order.models import Order, OrderItem
from lfs.order.settings import CANCELED, CLOSED, PAID, SENT, SUBMITTED
from lfs.page.models import Page
from lfs.payment.models import PaymentMethod
from lfs.portlet.models import FilterPortlet
from lfs.shipping.models import ShippingMethod
from lfs.tax.models import Tax
from lfs.voucher.models import Voucher, VoucherGroup
from lfs.voucher.settings import PERCENTAGE

VOUCHER = "WELCOME10"
ORDERS = 40
FIRST_ORDER_NUMBER = 10001

# Pictures --------------------------------------------------------------------------------------------------------

COLOURS = {
    "Sand": "#d8c3a5",
    "Sage": "#9caf88",
    "Navy": "#2b3a55",
    "White": "#f4f1ea",
    "Black": "#2b2b2b",
    "Coral": "#e8735a",
    "Light blue": "#9cc3e6",
    "Grey": "#9a9a9a",
    "Forest": "#3f5e45",
    "Indigo": "#3b4d7a",
    "Camel": "#b9874f",
    "Brown": "#6b4630",
    "Burgundy": "#7a2e3a",
    "Olive": "#77784a",
    "Mustard": "#d4a23a",
    "Stripes": "#f4f1ea",
    "Natural": "#e9dcc3",
    "Tortoise": "#7a5230",
}

Point = tuple[int, int]
Box = tuple[int, int, int, int]
# A part of a shape: a polygon, or ("ellipse", box), or ("handle", box) for the arc of a bag's handle.
ShapePart = list[Point] | tuple[str, Box]

# Each shape is a list of parts on a 600 x 600 canvas.
# fmt: off
SHAPES: dict[str, list[ShapePart]] = {
    "tee": [[(170, 140), (250, 110), (350, 110), (430, 140), (500, 230), (440, 270), (420, 245), (420, 490),
             (180, 490), (180, 245), (160, 270), (100, 230)]],
    "shirt": [[(170, 140), (255, 105), (300, 150), (345, 105), (430, 140), (480, 330), (430, 340), (420, 260),
               (420, 500), (180, 500), (180, 260), (170, 340), (120, 330)]],
    "hoodie": [[(170, 160), (230, 120), (250, 70), (350, 70), (370, 120), (430, 160), (490, 380), (435, 390),
                (420, 280), (420, 500), (180, 500), (180, 280), (165, 390), (110, 380)]],
    "jumper": [[(170, 140), (250, 110), (275, 140), (300, 148), (325, 140), (350, 110), (430, 140), (490, 400),
                (435, 410), (420, 260), (420, 500), (180, 500), (180, 260), (165, 410), (110, 400)]],
    "dress": [[(240, 90), (270, 90), (300, 130), (330, 90), (360, 90), (370, 200), (350, 250), (460, 510),
               (140, 510), (250, 250), (230, 200)]],
    "skirt": [[(220, 150), (380, 150), (390, 190), (470, 470), (130, 470), (210, 190)]],
    "trousers": [[(200, 90), (400, 90), (420, 510), (330, 510), (300, 220), (270, 510), (180, 510)]],
    "coat": [[(180, 110), (260, 90), (300, 160), (340, 90), (420, 110), (470, 520), (400, 525), (390, 300),
              (390, 530), (210, 530), (210, 300), (200, 525), (130, 520)]],
    "vest": [[(200, 110), (260, 95), (300, 170), (340, 95), (400, 110), (420, 220), (410, 500), (190, 500),
              (180, 220)]],
    "sneaker": [[(110, 380), (130, 300), (230, 290), (330, 330), (470, 360), (500, 400), (490, 430), (110, 430)]],
    "boot": [[(170, 140), (300, 140), (310, 330), (470, 370), (500, 420), (490, 450), (160, 450), (170, 330)]],
    "loafer": [[(100, 390), (150, 340), (300, 330), (450, 350), (500, 395), (480, 430), (110, 430)]],
    "bag": [[(170, 230), (430, 230), (460, 500), (140, 500)], ("handle", (220, 110, 380, 300))],
    "scarf": [[(200, 90), (400, 90), (400, 200), (360, 200), (360, 520), (290, 520), (290, 200), (200, 200)]],
    "beanie": [("ellipse", (170, 160, 430, 420)), [(150, 330), (450, 330), (450, 420), (150, 420)]],
    "hat": [("ellipse", (90, 330, 510, 430)), ("ellipse", (200, 190, 400, 380))],
    "belt": [[(80, 270), (520, 270), (520, 330), (80, 330)], [(250, 255), (330, 255), (330, 345), (250, 345)]],
    "socks": [[(200, 100), (300, 100), (300, 360), (380, 420), (360, 480), (220, 440), (200, 400)],
              [(320, 140), (400, 140), (400, 360), (470, 410), (450, 470), (330, 430), (320, 400)]],
    "sunglasses": [("ellipse", (120, 250, 280, 370)), ("ellipse", (320, 250, 480, 370)),
                   [(270, 290), (330, 290), (330, 305), (270, 305)]],
}
# fmt: on


def _darker(hex_colour: str, factor: float = 0.65) -> tuple[int, int, int]:
    red, green, blue = (int(int(hex_colour[i : i + 2], 16) * factor) for i in (1, 3, 5))
    return red, green, blue


def _picture(shape: str, colour: str) -> ContentFile:
    """A flat drawing of ``shape`` in ``colour`` on a white background, as PNG."""
    fill = COLOURS[colour]
    outline = _darker(fill)
    canvas = PILImage.new("RGB", (600, 600), "white")
    draw = ImageDraw.Draw(canvas)
    draw.ellipse((90, 520, 510, 560), fill="#e7e1d8")  # shadow
    polygons = [part for part in SHAPES[shape] if isinstance(part, list)]
    for part in SHAPES[shape]:
        if isinstance(part, list):
            draw.polygon(part, fill=fill, outline=outline, width=6)
        elif part[0] == "ellipse":
            draw.ellipse(part[1], fill=fill, outline=outline, width=6)
        else:
            draw.arc(part[1], 180, 360, fill=outline, width=14)
    if colour == "Stripes":
        # The stripes only where the garment is, then its outline again on top of them.
        mask = PILImage.new("L", canvas.size, 0)
        mask_draw = ImageDraw.Draw(mask)
        for polygon in polygons:
            mask_draw.polygon(polygon, fill=255)
        stripes = PILImage.new("RGB", canvas.size, "#2b3a55")
        stripe_mask = PILImage.new("L", canvas.size, 0)
        stripe_draw = ImageDraw.Draw(stripe_mask)
        for y in range(150, 520, 44):
            stripe_draw.rectangle((0, y, 600, y + 12), fill=255)
        canvas.paste(stripes, (0, 0), ImageChops.multiply(stripe_mask, mask))
        for polygon in polygons:
            draw.polygon(polygon, outline=outline, width=6)
    # The shapes and their shadow fill x 80-520, y 70-560: cut the empty margin, so the product fills the picture.
    canvas = canvas.crop((50, 66, 550, 566)).resize((600, 600), PILImage.LANCZOS)
    buf = io.BytesIO()
    canvas.save(buf, "PNG")
    return ContentFile(buf.getvalue(), f"{shape}-{colour.lower().replace(' ', '-')}.png")


def _add_picture(product: Product, shape: str, colour: str) -> None:
    """Attach the drawing as the product's (or variant's) image."""
    image = Image(content=product, title=f"{product.name or product.parent.name} {colour}".strip())
    image.image.save(f"{product.slug}.png", _picture(shape, colour), save=True)


# Catalog ---------------------------------------------------------------------------------------------------------

BRANDS = [
    ("Fjordline", "fjordline"),
    ("Maple & Co", "maple-co"),
    ("Northwind Supply", "northwind-supply"),
    ("Atelier Lumen", "atelier-lumen"),
    ("Kestrel Footwear", "kestrel-footwear"),
]

CATEGORIES = [
    ("Women", "women", "Dresses, tops, skirts and trousers"),
    ("Men", "men", "Shirts, trousers, jackets and coats"),
    ("Shoes", "shoes", "Sneakers, boots and loafers"),
    ("Accessories", "accessories", "Bags, belts, scarves and hats"),
    ("Sale", "sale", "Reduced while stocks last"),
]

# Size and colour make the variants, material describes products; all three filter categories.
PROPERTIES = [
    ("Size", ["XS", "S", "M", "L", "XL", *(f"EU {n}" for n in range(38, 46))], True),
    ("Colour", list(COLOURS), True),
    ("Material", ["Cotton", "Linen", "Wool", "Denim", "Leather", "Suede", "Canvas", "Polyester"], False),
]

# (name, slug, brand, categories, price, sale price, shape, material, colours, sizes, delivery time, stock)
# With colours and sizes the product has a variant for each pair; otherwise colours holds its one colour. The
# delivery time is "fast" (the shop's default from lfs_init), "medium" or "slow".
# fmt: off
PRODUCTS: list[tuple[str, str, str, list[str], float, float | None, str, str, list[str], list[str], str, int]] = [
    ("Linen Summer Dress", "linen-summer-dress", "Fjordline", ["women"], 89, None, "dress", "Linen",
     ["Sand", "Sage", "Navy"], ["S", "M", "L"], "fast", 6),
    ("Organic Cotton Tee", "organic-cotton-tee", "Maple & Co", ["women"], 24.90, None, "tee", "Cotton",
     ["White", "Black", "Coral"], ["XS", "S", "M", "L"], "fast", 12),
    ("High-Waist Jeans", "high-waist-jeans", "Northwind Supply", ["women"], 79, None, "trousers", "Denim",
     ["Indigo"], [], "fast", 15),
    ("Merino Cardigan", "merino-cardigan", "Atelier Lumen", ["women"], 119, None, "coat", "Wool",
     ["Burgundy"], [], "medium", 4),
    ("Pleated Midi Skirt", "pleated-midi-skirt", "Fjordline", ["women"], 69, None, "skirt", "Polyester",
     ["Mustard"], [], "fast", 9),
    ("Striped Breton Top", "striped-breton-top", "Maple & Co", ["women", "sale"], 39, 27, "tee", "Cotton",
     ["Stripes"], [], "fast", 20),
    ("Oxford Shirt", "oxford-shirt", "Northwind Supply", ["men"], 59, None, "shirt", "Cotton",
     ["Light blue", "White"], ["S", "M", "L", "XL"], "fast", 8),
    ("Hooded Sweatshirt", "hooded-sweatshirt", "Maple & Co", ["men"], 64, None, "hoodie", "Cotton",
     ["Grey", "Forest"], ["M", "L", "XL"], "fast", 7),
    ("Chino Trousers", "chino-trousers", "Northwind Supply", ["men"], 74, None, "trousers", "Cotton",
     ["Camel"], [], "fast", 11),
    ("Wool Overcoat", "wool-overcoat", "Atelier Lumen", ["men"], 289, None, "coat", "Wool",
     ["Navy"], [], "slow", 2),
    ("Quilted Vest", "quilted-vest", "Fjordline", ["men"], 89, None, "vest", "Polyester",
     ["Olive"], [], "fast", 6),
    ("Rain Jacket", "rain-jacket", "Fjordline", ["men", "sale"], 129, 89, "coat", "Polyester",
     ["Mustard"], [], "fast", 5),
    ("Canvas Sneaker", "canvas-sneaker", "Kestrel Footwear", ["shoes"], 69, None, "sneaker", "Canvas",
     ["White"], [f"EU {n}" for n in range(38, 45)], "fast", 4),
    ("Trail Runner", "trail-runner", "Kestrel Footwear", ["shoes"], 119, None, "sneaker", "Polyester",
     ["Forest"], [], "medium", 6),
    ("Leather Chelsea Boot", "leather-chelsea-boot", "Kestrel Footwear", ["shoes"], 159, None, "boot", "Leather",
     ["Brown"], [f"EU {n}" for n in range(40, 46)], "medium", 3),
    ("Suede Loafer", "suede-loafer", "Atelier Lumen", ["shoes"], 129, None, "loafer", "Suede",
     ["Camel"], [], "medium", 5),
    ("Espadrille", "espadrille", "Kestrel Footwear", ["shoes", "sale"], 49, 29, "loafer", "Canvas",
     ["Navy"], [], "fast", 10),
    ("Leather Belt", "leather-belt", "Northwind Supply", ["accessories"], 45, None, "belt", "Leather",
     ["Brown"], [], "fast", 18),
    ("Wool Scarf", "wool-scarf", "Atelier Lumen", ["accessories"], 55, None, "scarf", "Wool",
     ["Burgundy"], [], "fast", 9),
    ("Knit Beanie", "knit-beanie", "Maple & Co", ["accessories"], 29, None, "beanie", "Wool",
     ["Mustard"], [], "fast", 16),
    ("Cotton Socks, 3 pairs", "cotton-socks", "Maple & Co", ["accessories"], 19, None, "socks", "Cotton",
     ["Grey"], [], "fast", 30),
    ("Sunglasses", "sunglasses", "Atelier Lumen", ["accessories"], 99, None, "sunglasses", "Polyester",
     ["Tortoise"], [], "fast", 4),
    ("Straw Hat", "straw-hat", "Fjordline", ["accessories", "sale"], 45, 29, "hat", "Canvas",
     ["Natural"], [], "fast", 1),
    ("Personalised Tote Bag", "personalised-tote-bag", "Maple & Co", ["accessories"], 35, None, "bag", "Canvas",
     ["Natural"], [], "medium", 0),
    ("Shirt Dress", "shirt-dress", "Fjordline", ["women"], 79, None, "dress", "Cotton",
     ["Light blue", "White"], ["XS", "S", "M", "L"], "fast", 5),
    ("Wide-Leg Linen Trousers", "wide-leg-linen-trousers", "Fjordline", ["women"], 85, None, "trousers", "Linen",
     ["Sand"], [], "fast", 8),
    ("Denim Jacket", "denim-jacket", "Northwind Supply", ["women"], 99, None, "coat", "Denim",
     ["Indigo"], [], "fast", 6),
    ("Wrap Blouse", "wrap-blouse", "Atelier Lumen", ["women"], 69, None, "shirt", "Polyester",
     ["Coral"], [], "medium", 7),
    ("Cable Knit Jumper", "cable-knit-jumper", "Maple & Co", ["women"], 95, None, "jumper", "Wool",
     ["Natural"], [], "fast", 5),
    ("Denim Mini Skirt", "denim-mini-skirt", "Northwind Supply", ["women", "sale"], 55, 39, "skirt", "Denim",
     ["Black"], [], "fast", 9),
    ("Trench Coat", "trench-coat", "Atelier Lumen", ["women"], 229, None, "coat", "Cotton",
     ["Camel"], [], "slow", 3),
    ("Ribbed Tank Top", "ribbed-tank-top", "Maple & Co", ["women"], 19.90, None, "vest", "Cotton",
     ["White"], [], "fast", 25),
    ("Turtleneck Jumper", "turtleneck-jumper", "Atelier Lumen", ["women"], 109, None, "jumper", "Wool",
     ["Grey"], [], "medium", 4),
    ("Linen Shirt", "linen-shirt", "Fjordline", ["men"], 69, None, "shirt", "Linen",
     ["White", "Sand"], ["M", "L", "XL"], "fast", 6),
    ("Merino Crew Jumper", "merino-crew-jumper", "Atelier Lumen", ["men"], 115, None, "jumper", "Wool",
     ["Navy"], [], "medium", 5),
]
# fmt: on

# Sold out: one variant of each product with variants, the last size in the last colour, and for the Linen Summer
# Dress size M, Navy. The Trail Runner is sold out, so its page offers the back-in-stock form instead of the cart
# button.
SOLD_OUT = {"linen-summer-dress": ("M", "Navy")}
SOLD_OUT_PRODUCT = "trail-runner"
LIST_VARIANTS = "oxford-shirt"
CONFIGURABLE = "personalised-tote-bag"

ACCESSORIES = {
    "linen-summer-dress": ["leather-belt", "straw-hat", "sunglasses"],
    "wool-overcoat": ["wool-scarf", "knit-beanie", "leather-chelsea-boot"],
    "oxford-shirt": ["leather-belt", "chino-trousers"],
    "canvas-sneaker": ["cotton-socks"],
}
RELATED = {
    "organic-cotton-tee": ["striped-breton-top", "high-waist-jeans"],
    "high-waist-jeans": ["organic-cotton-tee", "canvas-sneaker"],
    "hooded-sweatshirt": ["chino-trousers", "trail-runner"],
    "suede-loafer": ["espadrille", "leather-chelsea-boot"],
}
FEATURED = ["linen-summer-dress", "wool-overcoat", "canvas-sneaker", "personalised-tote-bag"]
TOPSELLERS = ["organic-cotton-tee", "oxford-shirt", "canvas-sneaker"]
# Most orders contain one of these.
POPULAR = ["organic-cotton-tee", "linen-summer-dress", "canvas-sneaker", "oxford-shirt"]

# Pages, reviews, customers ---------------------------------------------------------------------------------------

PAGES = [
    ("Imprint", "imprint", "<p>Demo GmbH, Example Street 1, 12345 Example Town. This shop is a demo of LFS.</p>"),
    (
        "Terms and Conditions",
        "terms-and-conditions",
        "<p>Orders in this demo shop are not real: nothing is shipped and nothing is paid.</p>",
    ),
    ("Privacy", "privacy", "<p>The demo stores what you enter only until it is reset.</p>"),
    (
        "Shipping",
        "versandkosten",
        f"<p>Standard shipping costs 4.90 EUR. Use the voucher code <strong>{VOUCHER}</strong>"
        " for 10 % off your first order.</p>",
    ),
]

REVIEWS = [
    ("linen-summer-dress", "Erika", 5, "Light and comfortable, perfect for summer evenings."),
    ("linen-summer-dress", "Anna", 4, "Lovely colour. I took a size larger than usual."),
    ("organic-cotton-tee", "Max", 5, "Soft fabric that keeps its shape after washing."),
    ("canvas-sneaker", "Lukas", 4, "Comfortable from day one."),
    ("wool-overcoat", "Jonas", 5, "Warm, well cut and worth the price."),
    ("oxford-shirt", "Paul", 3, "Good shirt, the sleeves are a bit long for me."),
]

# (first name, last name, street, zip code, city, in Germany); the others live in the USA.
CUSTOMERS = [
    ("Max", "Mustermann", "Musterstraße 1", "10115", "Berlin", True),
    ("Erika", "Musterfrau", "Beispielweg 7", "20095", "Hamburg", True),
    ("Hans", "Beispiel", "Probegasse 3", "80331", "München", True),
    ("Lisa", "Testmann", "Demoallee 12", "50667", "Köln", True),
    ("John", "Doe", "1 Example Street", "10001", "New York", False),
    ("Jane", "Doe", "22 Sample Avenue", "94105", "San Francisco", False),
    ("Otto", "Normal", "Hauptstraße 5", "60311", "Frankfurt", True),
    ("Mia", "Muster", "Ringstraße 9", "70173", "Stuttgart", True),
]

TOUR = [
    ("/category-women/", "funnel", "Filters and scrolling", "in Women"),
    ("/product/linen-summer-dress/", "palette", "Size and colour", "Linen Summer Dress, one combination sold out"),
    ("/product/oxford-shirt/", "table", "Variants in a table", "Oxford Shirt"),
    ("/product/canvas-sneaker/", "rulers", "Shoe sizes", "Canvas Sneaker, the largest sold out"),
    ("/product/trail-runner/", "bell", "Back-in-stock e-mail", "Trail Runner, sold out"),
    ("/product/personalised-tote-bag/", "pencil", "Configurable product", "Personalised Tote Bag with your own text"),
    ("/product/cotton-socks/", "calculator", "Base price", "Cotton Socks, price per pack and per pair"),
    ("/category-sale/", "tag", "Sale prices", "in Sale"),
]


def _shop_description() -> str:
    """The start page: what the demo is, the voucher, and a tour of what to try."""
    links = "\n".join(
        f'<div class="col"><a class="d-flex gap-3 h-100 p-3 rounded-3 bg-body-tertiary text-decoration-none '
        f'text-body" href="{url}"><i class="bi bi-{icon} fs-4" aria-hidden="true"></i><span><strong '
        f'class="d-block">{title}</strong><span class="small text-body-secondary">{text}</span></span></a></div>'
        for url, icon, title, text in TOUR
    )
    return f"""
<h1 class="first-heading">Welcome to the Demo Shop</h1>
<p>Clothes, shoes and accessories from five invented brands, to try out
<a href="https://django-lfs.com/">LFS</a>, the online shop based on Django. Browse the categories, filter by size,
colour and material, and order whatever you like: nothing is shipped and no money changes hands.</p>
<p>Use the voucher code <strong>{VOUCHER}</strong> at checkout for 10 % off.</p>
<div class="demo-tour border border-2 rounded-3 px-4 pt-3 pb-4 mt-4" style="border-style: dashed !important;">
<h2 class="h4 mt-0 mb-3">Tour of this demo</h2>
<div class="row row-cols-1 row-cols-sm-2 row-cols-lg-4 g-3 demo-links">
{links}
</div>
</div>
"""


def _slugify(text: str) -> str:
    return text.lower().replace(" ", "-")


class _Seeder:
    """Creates the demo data step by step; each step uses what the earlier ones created."""

    def __init__(self) -> None:
        self.random = random.Random(2009)  # noqa: S311 - the same demo shop on every run, not for security
        self.now = timezone.now()
        self.products: dict[str, Product] = {}

    def run(self) -> None:
        """Create all demo data."""
        self._shop()
        self._catalog_structure()
        self._products()
        self._socks_and_tote()
        self._marketing()
        self._pages()
        self._reviews()
        self._orders()
        # Products exist for half a year, so the dashboard's shelf warmers have something to show.
        Product.objects.update(creation_date=self.now - datetime.timedelta(days=180))

    def _shop(self) -> None:
        """Shop preferences, Germany, VAT, delivery times, shipping, payment and the brands."""
        self.germany, _ = Country.objects.get_or_create(code="de", defaults={"name": "Germany"})
        shop = Shop.objects.get()
        shop.name = "Demo Shop"
        shop.shop_owner = "Demo GmbH"
        shop.from_email = "shop@example.com"
        shop.notification_emails = "shop@example.com"
        shop.city = ""  # no city: the dashboard's weather tile would ask an external service
        shop.product_cols = 3
        shop.product_rows = 4
        shop.back_in_stock_notifications = True  # sold-out products offer an e-mail when they are back
        shop.description = _shop_description()
        shop.save()
        shop.invoice_countries.add(self.germany)
        shop.shipping_countries.add(self.germany)

        self.vat = Tax.objects.create(rate=19, description="VAT 19 %")
        self.delivery_times = {
            "fast": shop.delivery_time,  # 1-2 days, from lfs_init
            "medium": DeliveryTime.objects.create(min=3, max=5, unit=DELIVERY_TIME_UNIT_DAYS),
            "slow": DeliveryTime.objects.create(min=1, max=2, unit=DELIVERY_TIME_UNIT_WEEKS),
        }
        self.prepayment = PaymentMethod.objects.get(name="Prepayment")
        self.cash = PaymentMethod.objects.get(name="Cash on delivery")
        self.standard = ShippingMethod.objects.get(name="Standard")
        self.standard.price = 4.90
        self.standard.save()

        self.brands = {
            name: Manufacturer.objects.create(name=name, slug=slug, short_description=f"{name} is an invented brand.")
            for name, slug in BRANDS
        }

    def _catalog_structure(self) -> None:
        """Categories with the filter portlet, and the properties size, colour and material."""
        self.categories = {
            slug: Category.objects.create(
                name=name,
                slug=slug,
                position=(position + 1) * 10,
                short_description=text,
                product_cols=3,
                product_rows=4,
            )
            for position, (name, slug, text) in enumerate(CATEGORIES)
        }
        set_category_levels()

        # The filters (size, colour, material, price, brand) stand in the left column of every category.
        filters = FilterPortlet.objects.create(title="Filter", show_manufacturer_filters=True)
        left = Slot.objects.get(name="Left")
        for category in self.categories.values():
            PortletAssignment.objects.create(slot=left, content=category, portlet=filters, position=1)

        self.clothing = PropertyGroup.objects.create(name="Clothing")
        self.properties: dict[str, Property] = {}
        self.options: dict[tuple[str, str], str] = {}
        for position, (name, options, variants) in enumerate(PROPERTIES):
            prop = Property.objects.create(
                name=name,
                title=name,
                type=PROPERTY_SELECT_FIELD,
                filterable=True,
                variants=variants,
                display_on_product=not variants,
                position=(position + 1) * 10,
            )
            GroupsPropertiesRelation.objects.create(group=self.clothing, property=prop, position=(position + 1) * 10)
            for i, option in enumerate(options):
                created = PropertyOption.objects.create(property=prop, name=option, position=(i + 1) * 10)
                self.options[(name, option)] = str(created.id)  # LFS stores the option's id as the value
            self.properties[name] = prop

    def _set_value(self, product: Product, prop: str, value: str, *types: int) -> None:
        """Store the option ``value`` of ``prop`` for ``product`` with each of the given value types."""
        for value_type in types:
            ProductPropertyValue.objects.create(
                product=product,
                property=self.properties[prop],
                property_group=self.clothing,
                value=self.options[(prop, value)],
                type=value_type,
            )

    def _products(self) -> None:
        """The products of PRODUCTS, with a variant for each size and colour, and a picture for each."""
        fast = self.delivery_times["fast"]
        for position, (
            name,
            slug,
            brand,
            cats,
            price,
            sale,
            shape,
            material,
            colours,
            sizes,
            delivery,
            stock,
        ) in enumerate(PRODUCTS):
            product = Product.objects.create(
                name=name,
                slug=slug,
                sku=f"DS-{position + 1:03d}",
                price=price,
                tax=self.vat,
                active=True,
                manufacturer=self.brands[brand],
                short_description=f"<p>{name} by {brand}, made of {material.lower()}.</p>",
                description=(
                    f"<p>The {name.lower()} is part of the invented {brand} collection of this demo shop. "
                    f"Material: {material}.</p><p>Nothing here is real: the product, the brand and the picture are "
                    "made up to show what LFS can do.</p>"
                ),
                for_sale=sale is not None,
                for_sale_price=sale or 0.0,
                manual_delivery_time=self.delivery_times[delivery] != fast,
                delivery_time=self.delivery_times[delivery],
                manage_stock_amount=not sizes and slug != CONFIGURABLE,
                stock_amount=0 if sizes or slug == SOLD_OUT_PRODUCT else stock,
                weight=0.5,
            )
            product.property_groups.add(self.clothing)
            for cat in cats:
                self.categories[cat].products.add(product)
            self._set_value(product, "Material", material, PROPERTY_VALUE_TYPE_FILTER, PROPERTY_VALUE_TYPE_DISPLAY)
            _add_picture(product, shape, colours[0])
            if sizes:
                self._variants(product, shape, colours, sizes, stock)
            else:
                self._set_value(product, "Colour", colours[0], PROPERTY_VALUE_TYPE_FILTER)
            self.products[slug] = product

    def _variants(self, product: Product, shape: str, colours: list[str], sizes: list[str], stock: int) -> None:
        """A variant of ``product`` for each pair of size and colour, each with its own SKU, stock and picture."""
        product.sub_type = PRODUCT_WITH_VARIANTS
        # The Oxford Shirt lists its variants in a table; the others choose size and colour in select boxes.
        product.variants_display_type = LIST if product.slug == LIST_VARIANTS else SELECT
        sold_out = SOLD_OUT.get(product.slug, (sizes[-1], colours[-1]))
        variant_position = 0
        for colour in colours:
            for size in sizes:
                variant_position += 10
                variant = Product.objects.create(
                    name="",
                    slug=f"{product.slug}-{_slugify(size)}-{_slugify(colour)}",
                    parent=product,
                    sub_type=VARIANT,
                    active=True,
                    sku=f"{product.sku}-{colour[:3].upper()}-{size.removeprefix('EU ')}",
                    active_sku=True,
                    active_images=True,
                    variant_position=variant_position,
                    price=product.price,
                    manage_stock_amount=True,
                    stock_amount=0 if (size, colour) == sold_out else stock + self.random.randint(-2, 4),
                )
                self._set_value(variant, "Size", size, PROPERTY_VALUE_TYPE_VARIANT, PROPERTY_VALUE_TYPE_FILTER)
                self._set_value(variant, "Colour", colour, PROPERTY_VALUE_TYPE_VARIANT, PROPERTY_VALUE_TYPE_FILTER)
                _add_picture(variant, shape, colour)
                if product.default_variant is None:
                    product.default_variant = variant
        product.save()

    def _socks_and_tote(self) -> None:
        """The socks get a base price per pair; the tote bag becomes a configurable product."""
        # The socks are sold by the pack of three and show their base price per pair below the price.
        socks = self.products["cotton-socks"]
        socks.price_unit = "pack"
        socks.active_base_price = CHOICES_YES
        socks.base_price_unit = "pair"
        socks.base_price_amount = 3
        socks.save()
        for name in ["pack", "pair"]:  # the product form offers the shop's units
            Unit.objects.get_or_create(name=name, defaults={"position": Unit.objects.count() * 10 + 10})

        # The customer chooses the print, and the gift wrap costs extra.
        tote = self.products[CONFIGURABLE]
        tote.sub_type = CONFIGURABLE_PRODUCT
        tote.save()
        personalisation = PropertyGroup.objects.create(name="Personalisation")
        personalisation.products.add(tote)
        for position, (name, kind, options) in enumerate(
            [
                ("Print", PROPERTY_SELECT_FIELD, [("Plain", 0.0), ("Initials", 5.0), ("Small logo", 8.0)]),
                ("Gift wrap", PROPERTY_SELECT_FIELD, [("No", 0.0), ("Yes", 3.5)]),
                ("Initials", PROPERTY_TEXT_FIELD, []),
            ]
        ):
            prop = Property.objects.create(name=name, title=name, type=kind, configurable=True, position=position)
            GroupsPropertiesRelation.objects.create(group=personalisation, property=prop, position=(position + 1) * 10)
            for i, (option, option_price) in enumerate(options):
                PropertyOption.objects.create(property=prop, name=option, price=option_price, position=(i + 1) * 10)
            if options:
                ProductPropertyValue.objects.create(
                    product=tote,
                    property=prop,
                    property_group=personalisation,
                    value=str(prop.options.first().id),
                    type=PROPERTY_VALUE_TYPE_DEFAULT,
                )

    def _marketing(self) -> None:
        """Accessories, related products, featured products, topsellers and the voucher."""
        for slug, accessories in ACCESSORIES.items():
            for position, accessory in enumerate(accessories):
                ProductAccessories.objects.create(
                    product=self.products[slug], accessory=self.products[accessory], position=position
                )
        for slug, related in RELATED.items():
            self.products[slug].related_products.add(*(self.products[r] for r in related))
        for position, slug in enumerate(FEATURED):
            FeaturedProduct.objects.create(product=self.products[slug], position=position)
        for position, slug in enumerate(TOPSELLERS):
            Topseller.objects.create(product=self.products[slug], position=position)

        welcome = VoucherGroup.objects.create(name="Welcome")
        Voucher.objects.create(number=VOUCHER, group=welcome, kind_of=PERCENTAGE, value=10, tax=self.vat, limit=None)

    def _pages(self) -> None:
        """The legal pages, static blocks, and the footer linking the pages instead of lfs_init's links."""
        for title, slug, body in PAGES:
            Page.objects.update_or_create(slug=slug, defaults={"title": title, "body": body, "active": True})
        for name in ["About us", "Shipping", "Contact"]:
            StaticBlock.objects.get_or_create(name=name, defaults={"html": f"<p>{name} information.</p>"})
        footer = ActionGroup.objects.get(name="Footer")
        footer.actions.all().delete()
        for position, (title, slug, _) in enumerate(PAGES):
            Action.objects.create(group=footer, title=title, link=f"/page/{slug}/", position=position, active=True)

    def _reviews(self) -> None:
        """Active reviews of some products, written in the last two months."""
        product_type = ContentType.objects.get_for_model(Product)
        for slug, name, score, comment in REVIEWS:
            review = Review.objects.create(
                content_type=product_type,
                content_id=self.products[slug].id,
                user_name=name,
                user_email=f"{name.lower()}@example.com",
                comment=comment,
                score=score,
                active=True,
            )
            created = self.now - datetime.timedelta(days=self.random.randint(3, 60))
            Review.objects.filter(pk=review.pk).update(creation_date=created)

    def _orders(self) -> None:
        """ORDERS orders over the last five months, for the dashboard: the newest three submitted, three paid."""
        from lfs.order_numbers.models import OrderNumberGenerator

        usa = Country.objects.get(code="us")
        sellable = [p for p in self.products.values() if p.slug != CONFIGURABLE]
        weights = [6 if p.slug in POPULAR else 1 for p in sellable]
        address_type = ContentType.objects.get_for_model(Address)

        for n in range(ORDERS):
            first, last, street, zip_code, city, in_germany = self.random.choice(CUSTOMERS)
            created = self.now - datetime.timedelta(
                days=self.random.randint(0, 150) if n >= 6 else self.random.randint(0, 3),
                hours=self.random.randint(0, 12),
                minutes=self.random.randint(0, 59),
            )
            address = Address.objects.create(
                firstname=first,
                lastname=last,
                line1=street,
                zip_code=zip_code,
                city=city,
                state="" if in_germany else "NY",
                country=self.germany if in_germany else usa,
                email=f"{first.lower()}.{last.lower()}@example.com",
            )
            chosen = self.random.choices(sellable, weights=weights, k=self.random.randint(1, 3))
            lines = []
            for product in dict.fromkeys(chosen):  # each product once
                if product.variants.exists():
                    item = product.variants.filter(stock_amount__gt=0).order_by("?").first()
                else:
                    item = product
                amount = self.random.randint(1, 2)
                gross = product.for_sale_price if product.for_sale else product.price
                lines.append((item, product, amount, gross))
            # Rounded as LFS rounds a cart: each line from its rounded unit price, totals as sums of the parts.
            rate = Decimal(19)
            shipping = MoneyAmounts.from_gross(self.standard.price, rate)
            units = [MoneyAmounts.from_gross(gross, rate) for _, _, _, gross in lines]
            line_amounts = [
                MoneyAmounts.from_gross(unit.gross * amount, rate)
                for unit, (_, _, amount, _) in zip(units, lines, strict=True)
            ]
            if n < 3:
                state = SUBMITTED
            elif n < 6:
                state = PAID
            else:
                state = self.random.choice([SENT, SENT, SENT, CLOSED, CLOSED, CANCELED])
            order = Order.objects.create(
                number=f"{FIRST_ORDER_NUMBER + n}",
                state=state,
                price=sum_money(line.gross for line in line_amounts) + shipping.gross,
                tax=sum_money(line.tax for line in line_amounts) + shipping.tax,
                customer_firstname=first,
                customer_lastname=last,
                customer_email=address.email,
                sa_content_type=address_type,
                sa_object_id=address.id,
                ia_content_type=address_type,
                ia_object_id=address.id,
                shipping_method=self.standard,
                shipping_price=shipping.gross,
                shipping_tax=shipping.tax,
                payment_method=self.random.choice([self.prepayment, self.prepayment, self.cash]),
            )
            for (item, product, amount, _), unit, line in zip(lines, units, line_amounts, strict=True):
                OrderItem.objects.create(
                    order=order,
                    product=item,
                    product_amount=amount,
                    product_sku=item.get_sku(),
                    product_name=product.name,
                    product_price_gross=unit.gross,
                    product_price_net=unit.net,
                    product_tax=unit.tax,
                    price_gross=line.gross,
                    price_net=line.net,
                    tax=line.tax,
                )
            Order.objects.filter(pk=order.pk).update(created=created, state_modified=created)
            Address.objects.filter(pk=address.pk).update(order=order)

        # The shop's order numbers continue after the demo orders.
        OrderNumberGenerator.objects.filter(id="order_number").update(last=FIRST_ORDER_NUMBER - 1 + ORDERS)


class Command(BaseCommand):
    """Fill a shop that ``lfs_init`` has just set up with demo data: ``python manage.py lfs_seed``."""

    help = "Fills a new shop (after lfs_init) with demo data: products, pictures, orders, reviews"

    def handle(self, *args: str, **options: object) -> None:
        """Create the demo data, all or nothing.

        Raises CommandError when ``lfs_init`` has not run (no shop) or the catalog already has products, so demo
        data never mixes with a real shop's. Creates no user.
        """
        if not Shop.objects.exists():
            raise CommandError("There is no shop: run lfs_init first.")
        if Product.objects.exists():
            raise CommandError("The catalog already has products: lfs_seed only fills a new, empty shop.")
        with transaction.atomic():
            _Seeder().run()
        self.stdout.write(f"Seeded the demo shop: {Product.objects.count()} products, {ORDERS} orders")
