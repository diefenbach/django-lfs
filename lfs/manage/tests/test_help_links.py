"""The help links of the management interface lead to the page of the documentation that describes them.

Each management template names its help page in ``{% block help_link %}``; the help menu opens
``LFS_DOCS`` + that path. A missing block sends the shop manager to the start page of the docs, a
renamed or mistyped page gives a 404.
"""

import re
from collections import defaultdict
from pathlib import Path

import lfs

LFS = Path(lfs.__file__).resolve().parent
TEMPLATES = LFS / "manage" / "templates"
DOCS = LFS.parent / "docs"
HELP_LINK = re.compile(r"{%\s*block help_link\s*%}(.*?){%\s*endblock")
EXTENDS_BASE = re.compile(r"""{%\s*extends\s+["']manage/base\.html["']\s*%}""")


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
