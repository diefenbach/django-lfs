"""The help links of the management interface lead to the page of the documentation that describes them.

Each management template names its help page in ``{% block help_link %}``; the help menu opens
``LFS_DOCS`` + that path. A missing block sends the shop manager to the start page of the docs, a
renamed or mistyped page gives a 404. On a page with tabs each tab view names the section that describes
it in ``help_anchor``; a mistyped or removed label sends the manager to the top of the page.
"""

import re
from collections import defaultdict
from pathlib import Path

import pytest
from django.urls import URLPattern, URLResolver, get_resolver, reverse
from django.views import View

import lfs
from lfs.catalog.models import Product

LFS = Path(lfs.__file__).resolve().parent
TEMPLATES = LFS / "manage" / "templates"
DOCS = LFS.parents[1] / "docs"  # the repository root, above src/
HELP_LINK = re.compile(r"{%\s*block help_link\s*%}(.*?){%\s*endblock")
EXTENDS_BASE = re.compile(r"""{%\s*extends\s+["']manage/base\.html["']\s*%}""")
LABEL = re.compile(r"^\.\. _([^:]+):\s*$", re.MULTILINE)


def page_templates() -> list[Path]:
    """Return every management template that is a full page, i.e. extends ``manage/base.html``."""
    return [t for t in sorted(TEMPLATES.rglob("*.html")) if EXTENDS_BASE.search(t.read_text())]


def help_links() -> dict[str, str]:
    """Return the help link of every management template that has one, by template path."""
    links = {}
    for template in sorted(TEMPLATES.rglob("*.html")):
        match = HELP_LINK.search(template.read_text())
        if match and match.group(1).strip():
            links[str(template.relative_to(TEMPLATES))] = match.group(1).strip()
    return links


def test_every_page_has_a_help_link():
    assert page_templates(), "no page templates found; did the templates move?"
    links = help_links()
    without_link = [
        str(t.relative_to(TEMPLATES)) for t in page_templates() if str(t.relative_to(TEMPLATES)) not in links
    ]
    assert without_link == []


def test_every_help_link_points_to_a_page_of_the_docs():
    assert help_links(), "no help links found; did the templates move?"
    missing = {
        template: link
        for template, link in help_links().items()
        if link.startswith("/") or not (DOCS / link).with_suffix(".rst").is_file()
    }
    assert missing == {}


def test_no_docs_page_is_the_help_page_of_two_areas():
    """Each area (template folder) has its own page; a link copied from another area shows the wrong page."""
    areas_by_link = defaultdict(set)
    for template, link in help_links().items():
        areas_by_link[link].add(Path(template).parent.as_posix())
    shared = {link: sorted(areas) for link, areas in areas_by_link.items() if len(areas) > 1}
    assert shared == {}


def _url_patterns(resolver: URLResolver) -> list[URLPattern]:
    patterns = []
    for pattern in resolver.url_patterns:
        patterns += _url_patterns(pattern) if isinstance(pattern, URLResolver) else [pattern]
    return patterns


def tab_views() -> dict[str, list[type[View]]]:
    """Return the tab views (views with a ``tab_name``) of every management page with more than one tab, by the
    page's template."""
    views_by_template = defaultdict(set)
    for pattern in _url_patterns(get_resolver()):
        view = getattr(pattern.callback, "view_class", None)
        if getattr(view, "tab_name", None) and getattr(view, "template_name", None):
            views_by_template[view.template_name].add(view)
    return {
        template: sorted(views, key=lambda view: view.__name__)
        for template, views in views_by_template.items()
        if len(views) > 1
    }


def section_ids(docs_page: str) -> set[str]:
    """Return the ids Sphinx gives the labels (``.. _label:``) of a page of the docs: lower case, with hyphens."""
    text = (DOCS / docs_page).with_suffix(".rst").read_text()
    return {re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-") for label in LABEL.findall(text)}


def test_section_ids_are_the_ids_sphinx_gives_the_labels():
    ids = section_ids("user/management/catalog/products.html")

    assert "products-management-stock" in ids
    assert "products_management_stock" not in ids


def test_every_tab_names_its_help_section():
    """``help_anchor = None`` says that the docs have no section for the tab; then the page is shown."""
    assert tab_views(), "no tab views found; did the views move?"
    without_anchor = [
        view.__name__ for views in tab_views().values() for view in views if not hasattr(view, "help_anchor")
    ]
    assert without_anchor == []


def test_every_help_anchor_is_a_section_of_the_help_page():
    links = help_links()
    missing = {
        view.__name__: f"{links[template]}#{view.help_anchor}"
        for template, views in tab_views().items()
        for view in views
        if getattr(view, "help_anchor", None) and view.help_anchor not in section_ids(links[template])
    }
    assert missing == {}


@pytest.mark.django_db
def test_the_help_link_leads_to_the_section_of_the_open_tab(admin_client, shop, settings):
    settings.LFS_DOCS = "https://docs.example.com/"
    product = Product.objects.create(name="Rose", slug="rose", active=True)

    content = admin_client.get(reverse("lfs_manage_product_stock", args=[product.pk])).content.decode()

    assert 'href="https://docs.example.com/user/management/catalog/products.html#products-management-stock"' in content
