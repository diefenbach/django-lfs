# 1. MCP server and REST API as add-ons

- Status: Accepted
- Date: 2026-12-18

## Context

Shop owners want to ask their shop questions from an assistant such as Claude: "How did November go compared with
last year?", "Which orders have been open for three days?", "What is almost sold out?". The Model Context Protocol
(MCP) lets an assistant call tools of a server for this. A REST API for other clients is likely to follow and needs
the same figures and the same authentication.

The figures exist already, but some of them were computed inside the management (dashboard tiles, order list,
product list). A second consumer must not compute them anew, or the assistant and the dashboard would disagree.

django-lfs is installed by shops that will never use MCP or an API. Every dependency of django-lfs is one they carry,
update and audit.

## Decision

- The MCP server is the add-on `lfs-mcp` (package `lfs_mcp`); a REST API will be the add-on `lfs-api`. django-lfs
  has no dependency on `mcp` or Django REST framework (DRF).
- The business logic the tools need lives in django-lfs core, in `lfs.order` and `lfs.catalog`, and the management,
  the MCP server and the API call the same functions: `lfs.order.figures` (revenue rule, sales summary, top products),
  `lfs.order.filters.filter_orders`, `lfs.catalog.stock`, `lfs.catalog.product_filters.filter_products` and
  `lfs.catalog.guest_prices.get_guest_prices`. The add-ons only check input, call these functions and shape the
  output.
- The MCP server runs as a separate process next to the shop (`python -m lfs_mcp.server`) with the shop's settings
  and database, and speaks Streamable HTTP under `/mcp`; the web server forwards `/mcp` to it.
- Clients authenticate with a bearer token per user (`Authorization: Bearer <token>`), stored with
  `rest_framework.authtoken`, which the add-on brings. Only active users with `core.manage_shop` are let in.
- Round 1 is read-only (sales summary, order search and detail, product search and detail, stock report) and
  returns no personal customer data: no names, addresses, email addresses, phone numbers, bank data or order notes.
- Money is returned as strings with two decimals (`"119.00"`), so clients see exact amounts and the format does not
  change between django-lfs 1.x, which stores prices as floats, and 2.0, which may store them as decimals.

## Alternatives considered

- **MCP server and API in core.** One package and one release, but every shop would carry `mcp` and DRF and their
  updates, and the core release would be tied to a fast-moving protocol library.
- **An optional extra `django-lfs[mcp]`.** Keeps the dependencies optional, but the code still lives and is
  released with core, its tests run in core's CI, and an extra is easy to install by accident without the process,
  the web server rule and the tokens it needs.
- **OAuth instead of tokens.** The standard way for MCP clients to sign in, without a secret to copy. It needs an
  authorization server, client registration and consent pages; for a shop owner who connects their own assistant a
  token is enough. It can be added later beside the tokens.
- **Hashed tokens with `django-rest-knox`.** Tokens would not be readable from the database, but it is another
  dependency and its tokens cannot be shown again. DRF's tokens are enough while the server only reads data that the
  database holds anyway.

## Consequences

- DRF stores tokens in plain text: whoever can read the database can act as a token's user against the MCP server.
  Accepted for round 1, which only reads; revisit before tools that write (switch to hashed tokens, see above).
- The add-ons have their own repository, version and release cadence. A release of `lfs-mcp` states the lowest
  django-lfs version it needs.
- The core functions listed above become public API that the add-ons depend on: they are documented in the
  developer documentation ("Shop figures"), and a change to their arguments or results needs a HISTORY entry and,
  when it breaks callers, upgrade notes.
- Product prices are those a guest in the shop's default country sees (`get_guest_prices`), because the server has
  no shop request; prices for larger amounts (bulk prices) and customer-specific prices are not shown in round 1.
- Tools that write data and tools with customer data come later, each with its own decision on permissions and data
  protection.

## Links

- Core functions: `src/lfs/order/figures.py`, `src/lfs/order/filters.py`, `src/lfs/catalog/stock.py`,
  `src/lfs/catalog/product_filters.py`, `src/lfs/catalog/guest_prices.py`
- Developer documentation: `docs/developer/api.rst`, section "Shop figures"
