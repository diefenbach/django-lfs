"""The `tidy_editor_html` filter, which removes the spacing an HTML editor leaves in carousel texts."""

import pytest
from django.template import Context, Template


def tidy(html: str) -> str:
    """Render `html`, marked safe as the carousel's text is, through the filter as a template does."""
    return Template("{% load lfs_theme_tags %}{{ html|safe|tidy_editor_html }}").render(Context({"html": html}))


@pytest.mark.parametrize(
    "empty",
    [
        "<p></p>",
        "<p>&nbsp;</p>",
        "<p> &nbsp; &#160; </p>",
        "<p>\xa0</p>",
        "<p><br></p>",
        '<p style="text-align: right;"><br /><br /></p>',
    ],
)
def test_empty_paragraphs_are_removed(empty: str) -> None:
    assert tidy(f"{empty}<p>On stock</p>{empty}") == "<p>On stock</p>"


def test_line_breaks_at_the_start_and_end_are_removed() -> None:
    assert tidy("<br /><br />On stock<br> <br />&nbsp;") == "On stock"


def test_line_breaks_next_to_a_block_are_removed() -> None:
    html = '<p>On stock<br /><br /></p><br /><h3><a href="/fences/"><br />Fences</a></h3>'
    assert tidy(html) == '<p>On stock</p><h3><a href="/fences/">Fences</a></h3>'


def test_blanks_at_the_start_of_a_block_are_removed() -> None:
    html = '<ul><li>&nbsp;Larch</li></ul><h3><strong>&nbsp; &nbsp; <a href="/larch/">Larch</a></strong></h3>'
    assert tidy(html) == '<ul><li>Larch</li></ul><h3><strong><a href="/larch/">Larch</a></strong></h3>'


def test_line_breaks_and_blanks_within_text_are_kept() -> None:
    html = "<p>Send us a&nbsp;<strong>photo</strong>.<br /><br />We publish it.<br />Thank you!</p>"
    assert tidy(html) == html


def test_html_is_neither_escaped_nor_changed_otherwise() -> None:
    html = '<p class="lead">Fences &amp; gates: <a href="/search/?q=a&amp;b=1">search</a></p>'
    assert tidy(html) == html


def test_html_not_marked_safe_is_escaped() -> None:
    html = Template("{% load lfs_theme_tags %}{{ html|tidy_editor_html }}").render(
        Context({"html": "<p>&nbsp;</p><script>alert(1)</script>"})
    )
    assert html == "&lt;script&gt;alert(1)&lt;/script&gt;"


@pytest.mark.parametrize("nothing", ["", " ", "<p>&nbsp;</p><br />"])
def test_empty_content_gives_nothing(nothing: str) -> None:
    assert tidy(nothing) == ""
