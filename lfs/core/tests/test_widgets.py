"""The image widget of the management forms shows the current image next to the upload field."""

from types import SimpleNamespace

from lfs.core.widgets.image import LFSImageInput


def test_shows_the_current_image_with_a_delete_checkbox():
    html = LFSImageInput().render("image", SimpleNamespace(url="/media/a.jpg", url_60x60="/media/a.60x60.jpg"))

    assert '<img src="/media/a.60x60.jpg"' in html
    assert 'name="delete_image"' in html


def test_the_image_url_is_escaped():
    html = LFSImageInput().render("image", SimpleNamespace(url='/media/a.jpg"><script>alert(1)</script>'))

    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_without_an_image_there_is_only_the_upload_field():
    html = LFSImageInput().render("image", None)

    assert "<img" not in html
    assert "delete_image" not in html
