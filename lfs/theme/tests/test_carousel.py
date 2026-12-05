"""Carousel slides of the optional lfs_carousel add-on, as the theme renders them."""

from types import SimpleNamespace

from django.template.loader import render_to_string


def slide(link: str) -> SimpleNamespace:
    """A carousel item as the add-on's `carousel_show` tag passes it to the template."""
    image = SimpleNamespace(url="/media/images/fence.png", width=600, height=300)
    return SimpleNamespace(image=image, title="Fences", text="On stock", link=link)


def test_slide_image_links_to_the_url_of_the_item():
    html = render_to_string("lfs_carousel/carousel.html", {"items": [slide("https://example.com/fences/")]})
    assert '<a href="https://example.com/fences/"><img class="slide-image" src="/media/images/fence.png"' in html


def test_slide_image_without_url_is_not_a_link():
    html = render_to_string("lfs_carousel/carousel.html", {"items": [slide("")]})
    assert "<a " not in html
    assert '<img class="slide-image"' in html
