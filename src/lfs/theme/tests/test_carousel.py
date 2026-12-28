"""Carousel slides of the optional lfs_carousel add-on, as the theme renders them."""

import re
from types import SimpleNamespace

from django.template.loader import render_to_string
from django.utils import translation


def slide(link: str = "", text: str = "On stock") -> SimpleNamespace:
    """A carousel item as the add-on's `carousel_show` tag passes it to the template."""
    image = SimpleNamespace(url="/media/images/fence.png", width=600, height=300)
    return SimpleNamespace(image=image, title="Fences", text=text, link=link)


def test_slide_image_links_to_the_url_of_the_item():
    html = render_to_string("lfs_carousel/carousel.html", {"items": [slide("https://example.com/fences/")]})
    assert '<a href="https://example.com/fences/"><img class="slide-image" src="/media/images/fence.png"' in html


def test_slide_image_without_url_is_not_a_link():
    html = render_to_string("lfs_carousel/carousel.html", {"items": [slide("")]})
    assert "<a " not in html
    assert '<img class="slide-image"' in html


def test_slide_text_is_a_block_without_the_editors_empty_paragraphs():
    text = "<p>&nbsp;</p><ul><li>Larch</li></ul><p><br /></p>"
    html = render_to_string("lfs_carousel/carousel.html", {"items": [slide(text=text)]})
    assert '<div class="slide-body"><ul><li>Larch</li></ul></div>' in html


def test_arrows_and_bullets_are_one_row_below_the_slides():
    html = render_to_string("lfs_carousel/carousel.html", {"items": [slide()]})
    controls = re.search(r'</div>\s*<div class="carousel-controls">(.*?)</div>\s*</div>', html, re.DOTALL)
    assert controls is not None
    classes = re.findall(r'class="(swiper-[a-z-]+)"', controls.group(1))
    assert classes == ["swiper-button-prev", "swiper-pagination", "swiper-button-next"]


def test_screen_reader_labels_are_translated():
    with translation.override("de"):
        html = render_to_string("lfs_carousel/carousel.html", {"items": [slide()]})
    assert 'data-prev-slide-message="Vorheriges Bild"' in html
    assert 'data-next-slide-message="Nächstes Bild"' in html
    assert 'data-pagination-bullet-message="Zu Bild {{index}}"' in html
    assert 'data-slide-label-message="{{index}} von {{slidesLength}}"' in html


def test_slide_with_a_url_has_a_button_unless_its_text_brings_a_link():
    def buttons(item: SimpleNamespace) -> int:
        return render_to_string("lfs_carousel/carousel.html", {"items": [item]}).count('<a class="btn-primary"')

    assert buttons(slide("/fences/")) == 1
    assert buttons(slide("")) == 0
    assert buttons(slide("/fences/", text='<h3><a href="/fences/">Fences</a></h3>')) == 0
