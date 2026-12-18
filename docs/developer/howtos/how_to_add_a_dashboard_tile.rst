.. _how_to_add_a_dashboard_tile:

===========================
How to add a dashboard tile
===========================

A dashboard tile shows one figure of the shop on the management dashboard, for instance the revenue of the last 30
days. The tiles are entries in the list ``TILES`` in ``lfs/manage/dashboard/tiles.py``.

Each user lays out the dashboard on a grid of four columns. The user decides which tiles to see, in which cell, and
how many columns wide. This is stored in ``lfs.manage.models.DashboardSettings``. The dashboard only computes the data
of the tiles a user sees.

A tile needs four things.

1. A data function
==================

Add a function to ``lfs/manage/dashboard/services.py``. It computes the figures with a few aggregate queries,
independent of how many orders or products the shop has. Describe what it returns with a ``TypedDict``. Build on the
:ref:`shop figures <api_shop_figures>` (such as ``revenue_orders``) instead of computing revenue or stock anew::

    def get_new_customers() -> int:
        """Returns the number of customers registered in the last 30 days."""
        since = timezone.localtime() - datetime.timedelta(days=30)
        return Customer.objects.filter(user__date_joined__gte=since).count()

2. A snippet
============

Add a template to ``lfs/manage/templates/manage/dashboard/tiles/``. It is rendered with ``tile`` (the ``Tile``) and
``data`` (what the tile's ``get_data`` returns) into a cell of the grid.

* The cell decides the position and width. So the snippet has no column of its own. Its root is the card, with
  ``h-100``, so all tiles in a row have the same height.
* Use ``tile.key`` as the id of the card and ``tile.title`` as its heading.
* The grid adds what the customize mode needs: the tile can be dragged, and its edges resize it. The snippet does not
  have to do this.
* The snippet must be readable at widths from one to four columns and fit a single row. A list in it shows as many
  entries as fit, if its entries are the rows of a table directly in the card's body, or the children of an element
  with the class ``dashboard-fit``. ``dashboard.js`` hides the others.
* Cut a long name to one line with ``text-truncate`` (in a table cell also with the class ``dashboard-name``). Give it
  a ``title``.
* When the tile's figure comes from a list of the management interface, a footer leads to it, as in the example.

.. code-block:: html+django

    {% load i18n %}
    <section id="{{ tile.key }}" class="card border-0 shadow-sm h-100">
        <div class="card-header bg-primary-subtle d-flex align-items-center gap-2">
            <h3 class="h6 card-title mb-0">{{ tile.title }}</h3>
        </div>
        <div class="card-body">
            <p class="h3 fw-bold">{{ data.count|floatformat:"0g" }}</p>
        </div>
        <div class="card-footer text-end">
            <a class="btn btn-outline-primary btn-sm" href="{% url 'lfs_manage_customers' %}">{% trans 'Show customers' %}</a>
        </div>
    </section>

A tile that has nothing to show under some condition renders nothing in that case. ``out_of_stock.html`` does this
when no product manages its stock. The sidebar of "Customize" lists such a tile anyway, so it can be switched on and
off.

3. An entry in ``TILES``
========================

Add a ``Tile`` to ``TILES`` in ``lfs/manage/dashboard/tiles.py``. Give it a function that turns the request into the
data of the snippet::

    def _new_customers(request: HttpRequest) -> Mapping[str, object]:
        return {"count": services.get_new_customers()}


    TILES: list[Tile] = [
        ...
        Tile("new-customers", _("New customers"), _SNIPPETS + "new_customers.html", _new_customers),
    ]

``key``
    It is stored in the settings of every user who customizes the dashboard. So it must never change. Keys of tiles
    that no longer exist are ignored.

``width``
    The number of columns (1 to 4) the tile takes until a user changes it. It is 1 if left out. The charts and lists
    of LFS take 2.

``default``
    ``True`` shows the tile to users who never customized their dashboard. Leave it ``False`` for a new tile. So the
    dashboard of existing shops does not change. Users switch the tile on with "Customize". Users who already
    customized their dashboard see a new tile only after switching it on, whatever its default.

The position in ``TILES`` determines the tile's place in the default layout and in the sidebar of "Customize". In the
default layout, each default tile goes into the first free cells it fits into. A tile that a user switches on goes
into the first free cells of the user's grid.

4. Tests and documentation
==========================

Test the tile through a request to the dashboard (see ``lfs/manage/tests/dashboard/``). Test:

* the figures in the tile's ``data``,
* what the snippet shows,
* invalid and empty cases,
* that the number of queries does not grow with the data.

Describe the tile in the user documentation of the dashboard (``docs/user/management/dashboard.rst``). Translate its
texts.
