# LFS – Lightning Fast Shop

**A complete online shop for Django: storefront, checkout and a management interface, ready to run.**

[![CI](https://github.com/diefenbach/django-lfs/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/diefenbach/django-lfs/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/django-lfs)](https://pypi.org/project/django-lfs/)
[![Python versions](https://img.shields.io/pypi/pyversions/django-lfs)](https://pypi.org/project/django-lfs/)
[![License: BSD-3-Clause](https://img.shields.io/badge/license-BSD--3--Clause-blue)](https://github.com/diefenbach/django-lfs/blob/main/LICENSE.txt)

| The shop | The management interface |
| --- | --- |
| [![A category page of the demo shop with the filter](https://raw.githubusercontent.com/diefenbach/django-lfs/main/docs/images/readme/shop.png)](https://demo.django-lfs.com/category-men/) | [![The dashboard of the management interface](https://raw.githubusercontent.com/diefenbach/django-lfs/main/docs/images/readme/manage-dashboard.png)](https://demo.django-lfs.com/manage/) |

## Try it

- **Live demo:** open [demo.django-lfs.com](https://demo.django-lfs.com). The management interface is at
  [/manage/](https://demo.django-lfs.com/manage/), with user `demo@example.com` and password `demo`. The demo is
  reset every hour.
- **Docker:** run the demo shop on your own computer.

  ```sh
  docker run --rm --pull=always -p 8000:8000 ghcr.io/diefenbach/lfs
  ```

  Then open http://localhost:8000/ for the shop and http://localhost:8000/manage/dashboard/ for the management
  interface (user `admin`, password `admin`). The image is for trying LFS only; see
  [lfs-docker](https://github.com/diefenbach/lfs-docker).
- **Your own project:** `pip install django-lfs`, then follow the
  [installation guide](https://docs.django-lfs.com/introduction/installation.html).

LFS runs on Python 3.12 or newer and Django 5.2 (LTS), with any database that Django supports. PostgreSQL is used in
production.

## Why LFS?

- **A complete shop, ready to run.** Theme, cart, checkout, order mails and management come in one package. A new shop
  starts with configuration, not with building the storefront first.
- **A management interface for the people who run the shop.** Products, orders, customers, prices, shipping and
  content are managed in a dedicated interface, not in the Django admin.
- **One Django project.** The pages are rendered on the server with Bootstrap 5 and htmx. There is no JavaScript build
  and no second application to deploy.
- **Rules instead of code.** Prices, taxes, shipping and payment follow rules configured in the management interface.
  The parts that differ between shops are plugins.
- **In use since 2009 and actively developed.** More than 6,000 tests, unit tests with pytest and end-to-end tests in a
  real browser with Playwright.

Django has other good e-commerce projects. [Saleor](https://github.com/saleor/saleor) is a powerful headless commerce
platform with a GraphQL API, made for teams that build their own frontend. [Oscar](https://github.com/django-oscar/django-oscar)
is a mature and flexible domain-driven framework to build a shop from. LFS fits when you want a complete shop with
storefront, checkout and management interface, ready to run in one Django project.

### In production

LFS runs the three online shops of Holz Höhne, a timber merchant in Germany:
[holzimgarten.com](https://www.holzimgarten.com) (garden wood), [holzhandel-im-netz.de](https://www.holzhandel-im-netz.de/)
and [erfurtholz.de](https://erfurtholz.de).

## Features

- **Catalog:** categories, products with variants and properties, accessories, attachments, manufacturers and
  suppliers, filterable product lists and a search ([products](https://docs.django-lfs.com/user/concepts/products.html),
  [filters](https://docs.django-lfs.com/user/howtos/how_to_filters.html)).
- **Prices and taxes:** net and gross prices, and tax rates by product and customer country
  ([taxes](https://docs.django-lfs.com/user/concepts/taxes.html)).
- **Shipping and payment:** any number of methods with their own prices and delivery times; criteria such as cart value,
  country or weight decide what a customer is offered
  ([shipping](https://docs.django-lfs.com/user/concepts/shipping_methods.html),
  [payment](https://docs.django-lfs.com/user/concepts/payment_methods.html)).
- **Checkout and orders:** a checkout in three steps, order management with states, and order mails
  ([orders](https://docs.django-lfs.com/user/management/customer/orders.html)).
- **Marketing:** vouchers, discounts, top sellers, featured products and product reviews
  ([marketing](https://docs.django-lfs.com/user/concepts/marketing.html)).
- **Content:** pages, static blocks and portlets to build the shop's pages without touching templates
  ([portlets](https://docs.django-lfs.com/user/concepts/portlets.html)).
- **SEO:** structured data (JSON-LD), also for variants, canonical URLs and a sitemap
  ([products](https://docs.django-lfs.com/user/concepts/products.html)).
- **Management interface:** a dashboard and pages for products, orders, customers and content, with exports for price
  comparison sites ([dashboard](https://docs.django-lfs.com/user/management/dashboard.html)).
- **Languages:** shop and management in Chinese (simplified and traditional), Czech, Dutch, English, French, German,
  Italian, Polish, Romanian, Russian and Spanish (Spain and Mexico). English and German are maintained by the project.
  The other translations are complete but largely machine-assisted; corrections are welcome
  ([translations](https://docs.django-lfs.com/misc/contributing_translations.html)).

The full documentation is at [docs.django-lfs.com](https://docs.django-lfs.com), in English and German.

## Extending

LFS is a regular Django project made of separate apps (`lfs.catalog`, `lfs.cart`, `lfs.checkout`, `lfs.order`,
`lfs.manage` and others). The parts that differ between shops are pluggable: write a class and register it in the
settings.

| Plugin point | Class | What it does |
| --- | --- | --- |
| [Price calculators](https://docs.django-lfs.com/developer/howtos/how_to_add_product_pricing.html) | `lfs.plugins.PriceCalculator` | Calculate a product's price |
| [Payment processors](https://docs.django-lfs.com/developer/howtos/how_to_add_own_payment_methods.html) | `lfs.plugins.PaymentMethodProcessor` | Connect payment providers |
| [Shipping price calculators](https://docs.django-lfs.com/developer/howtos/how_to_shipping_price.html) | `lfs.plugins.ShippingMethodPriceCalculator` | Calculate shipping costs |
| [Criteria](https://docs.django-lfs.com/developer/howtos/how_to_add_own_criteria/index.html) | `lfs.criteria.models.Criterion` | Decide when a shipping method, payment method, discount or tax rate applies |

Add-ons live in their own repositories:

| Add-on | What it does |
| --- | --- |
| [lfs-paypal](https://docs.django-lfs.com/addons/paypal.html) | Payment with PayPal |
| [lfs-stripe](https://docs.django-lfs.com/addons/stripe.html) | Payment with Stripe |
| [lfs-bulk-prices](https://docs.django-lfs.com/addons/bulk_prices.html) | Graduated prices |
| [lfs-samples](https://docs.django-lfs.com/addons/samples.html) | Free samples of products |
| [lfs-canonical](https://github.com/diefenbach/lfs_canonical) | Canonical URLs |
| [lfs-gtm](https://docs.django-lfs.com/addons/gtm.html) | Google Tag Manager with Consent Mode |
| [lfs-carousel](https://docs.django-lfs.com/addons/carousel.html) | Image carousel |

The default theme is part of django-lfs (`src/lfs/theme`). LFS itself depends on
[django-address-formats](https://github.com/diefenbach/django-address-formats),
[django-portlets](https://github.com/diefenbach/django-portlets) and
[django-reviews](https://github.com/diefenbach/django-reviews).

## Contributing and support

Bug reports and pull requests are welcome in the [issue tracker](https://github.com/diefenbach/django-lfs/issues).
[CONTRIBUTING.md](https://github.com/diefenbach/django-lfs/blob/main/CONTRIBUTING.md) explains how to run LFS from a
clone, run the tests and work on an add-on. Please report security vulnerabilities privately, as described in the
[security policy](https://github.com/diefenbach/django-lfs/blob/main/SECURITY.md).

LFS is developed by [IQ++](https://www.iqpp.de). If you plan a shop or need an extension, get in touch there.

If LFS is useful to you, a star helps others find it.

## License

LFS is licensed under the BSD 3-Clause license, see
[LICENSE.txt](https://github.com/diefenbach/django-lfs/blob/main/LICENSE.txt). The people who built LFS are listed in
[CREDITS.txt](https://github.com/diefenbach/django-lfs/blob/main/CREDITS.txt), the changes of each release in
[HISTORY.txt](https://github.com/diefenbach/django-lfs/blob/main/HISTORY.txt). The management interface bundles
TinyMCE under the GPL; see [Third-party licences](#third-party-licences).

## Third-party licences

The management interface bundles third-party libraries in `src/lfs/manage/static/lfs/manage/vendor/`:

- TinyMCE: GPL-2.0-or-later (`tinymce/license.md`). LFS configures it with `license_key: 'gpl'`. A shop that
  distributes LFS with TinyMCE must follow the GPL, or use a commercial TinyMCE license. The source code of the bundled
  version (8.9.3) is at https://github.com/tinymce/tinymce/tree/8.9.3.
- Bootstrap, Bootstrap Icons, flatpickr, SortableJS: MIT
- htmx: 0BSD
- Tom Select: Apache-2.0 (`tom-select/LICENSE`)

The default theme bundles in `src/lfs/theme/static/lfs_theme/vendor/`:

- Bootstrap, Swiper: MIT
- htmx: 0BSD
- the fonts Bricolage Grotesque and IBM Plex Sans: OFL-1.1 (`fonts/*-LICENSE.txt`)
