"""The image library of the management, tested through real requests as a shop manager: the list with its search
and paging, the preview, uploading and deleting. The library holds the images that belong to no product."""

import io
import re

import pytest
from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image as PILImage

from lfs.catalog.models import Image, Product

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root")]

LIST = reverse("lfs_manage_images_list")


def png(name: str = "photo.png") -> SimpleUploadedFile:
    """Return a small PNG upload."""
    buffer = io.BytesIO()
    PILImage.new("RGB", (4, 4), "red").save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def library_image(title: str) -> Image:
    return Image.objects.create(title=title)


def product_image(title: str) -> Image:
    return Image.objects.create(title=title, content=Product.objects.create(name="Lamp", slug=f"lamp-{len(title)}"))


def messages_of(response) -> list[str]:
    """Return the messages the request added for the manager."""
    return [str(m) for m in get_messages(response.wsgi_request)]


class TestList:
    def test_lists_the_library_newest_first_without_product_images(self, manager):
        first, second = library_image("Beach"), library_image("Forest")
        product_image("Lamp photo")

        assert list(manager.get(LIST).context["images"]) == [second, first]

    def test_search_finds_titles_that_start_with_the_term(self, manager):
        beach = library_image("Beach")
        library_image("Sunny beach")

        assert list(manager.get(LIST, {"q": "bea"}).context["images"]) == [beach]

    def test_htmx_search_returns_only_the_list_with_the_number_of_images_found(self, manager):
        library_image("Beach")
        library_image("Forest")

        html = manager.get(LIST, {"q": "bea"}, HTTP_HX_REQUEST="true").content.decode()

        assert "<html" not in html and "Beach" in html and "Forest" not in html
        count = re.search(r'id="images-count">\s*<span[^>]*data-list-count><span[^>]*>[^<]*</span>(\d+)<', html)
        assert count.group(1) == "1"

    def test_shows_50_per_page_and_the_last_page_for_a_page_beyond_it(self, manager):
        for i in range(52):
            library_image(f"Image {i}")

        assert len(manager.get(LIST).context["images"]) == 50
        assert len(manager.get(LIST, {"page": 9}).context["images"]) == 2  # a link to the page without JavaScript
        assert len(manager.get(LIST, {"page": "x"}).context["images"]) == 50


class TestPreview:
    def test_shows_a_library_image(self, manager):
        beach = library_image("Beach")
        beach.image.save("beach.png", png(), save=True)

        response = manager.get(reverse("lfs_manage_images_preview", kwargs={"image_id": beach.id}))

        assert response.context["image"] == beach

    def test_does_not_show_a_product_image(self, manager):
        lamp = product_image("Lamp photo")

        response = manager.get(reverse("lfs_manage_images_preview", kwargs={"image_id": lamp.id}))

        assert "image" not in response.context and response.context["error"] == "Image not found"


class TestUpload:
    def test_stores_the_uploaded_images_in_the_library_and_shows_the_list(self, manager):
        response = manager.post(reverse("lfs_manage_images_add"), {"files[]": [png("a.png"), png("b.png")]})

        assert sorted(Image.objects.filter(content_id=None).values_list("title", flat=True)) == ["a.png", "b.png"]
        assert response["Location"] == LIST
        assert messages_of(response) == ["Images have been added."]

    def test_refuses_a_file_that_is_not_an_image_and_keeps_the_others(self, manager):
        response = manager.post(
            reverse("lfs_manage_images_add"), {"files[]": [SimpleUploadedFile("notes.txt", b"just text"), png("a.png")]}
        )

        assert list(Image.objects.values_list("title", flat=True)) == ["a.png"]
        assert messages_of(response) == ["The image notes.txt could not be saved.", "Images have been added."]

    def test_a_failed_upload_names_the_file_and_logs_the_traceback(self, manager, caplog):
        """The exception text can reveal paths and internals; it belongs in the log, not in the browser."""
        with caplog.at_level("ERROR", logger="lfs.manage.images.views"):
            response = manager.post(
                reverse("lfs_manage_images_add"), {"files[]": [SimpleUploadedFile("notes.txt", b"just text")]}
            )

        [message] = messages_of(response)
        [record] = [r for r in caplog.records if r.name == "lfs.manage.images.views"]
        assert "notes.txt" in record.getMessage() and "notes.txt" in message
        assert record.exc_info is not None
        assert str(record.exc_info[1]) not in message
        assert not Image.objects.exists()

    def test_without_a_file_asks_for_one(self, manager):
        response = manager.post(reverse("lfs_manage_images_add"))

        assert response["Location"] == LIST
        assert messages_of(response) == ["Please select at least one image file."]

    def test_a_file_name_with_html_is_shown_as_text(self, manager):
        """A file name is the uploader's text; shown as HTML in the message it would run script in the management."""
        name = "<img src=x onerror=alert(1)>.txt"
        manager.post(reverse("lfs_manage_images_add"), {"files[]": [SimpleUploadedFile(name, b"just text")]})

        html = manager.get(LIST).content.decode()

        assert "&lt;img src=x onerror=alert(1)&gt;.txt" in html and "<img src=x" not in html

    def test_the_list_page_has_the_upload_form(self, manager):
        """The upload has no tab of its own any more; without the form on the list nothing could be uploaded."""
        html = manager.get(LIST).content.decode()

        form = re.search(r'<form id="image_upload"[^>]*action="([^"]+)"', html)
        assert form.group(1) == reverse("lfs_manage_images_add")
        assert 'type="file" name="files[]"' in html


def stored_image(name: str) -> Image:
    """Return a library image with a stored file, e.g. images/beach.png."""
    image = library_image(name)
    image.image.save(name, png(name), save=True)
    return image


def confirm(manager, *images: Image):
    """Open the delete dialog for the given images, as the save pill does with the images marked for deletion."""
    return manager.get(reverse("lfs_manage_images_delete_confirm"), {"images": [image.id for image in images]})


class TestDeleteDialog:
    def test_counts_the_marked_images(self, manager):
        a, b = library_image("A"), library_image("B")

        assert confirm(manager, a, b).context["selected_count"] == 2

    def test_does_not_count_product_images(self, manager):
        """A posted id of a product image is no image of the library; the dialog must not count it as deleted."""
        lamp = product_image("Lamp photo")
        beach = library_image("Beach")

        assert confirm(manager, lamp, beach).context["selected_count"] == 1

    def test_names_the_texts_that_show_the_images(self, manager):
        """Deleting an image that a page or a static block shows leaves a broken image in the shop; the dialog says
        where. The editor inserts the original or one of its sizes, with an absolute or a relative URL."""
        from lfs.catalog.models import Category, StaticBlock
        from lfs.page.models import Page

        beach, forest = stored_image("beach.png"), stored_image("forest.png")
        Page.objects.create(title="About", slug="about", body=f'<p><img src="{beach.image.url}"></p>')
        Page.objects.create(title="Team", slug="team", short_text='<img src="../../media/images/forest.200x200.png">')
        StaticBlock.objects.create(name="Teaser", html='<img src="/media/images/beach.400x400.png">')
        Category.objects.create(name="Garden", slug="garden", description='<img src="/media/images/other.png">')

        response = confirm(manager, beach, forest)

        usages = {usage["kind"]: usage["count"] for usage in response.context["usages"]}
        assert usages == {"pages": 2, "static_blocks": 1}
        html = response.content.decode()
        assert all(usage["label"] in html for usage in response.context["usages"])

    def test_does_not_mistake_another_image_with_a_longer_name(self, manager):
        """images/beach_a1b2.png (an upload of a second beach.png) starts like images/beach; it is another file."""
        from lfs.page.models import Page

        beach = stored_image("beach.png")
        Page.objects.create(title="About", slug="about", body='<img src="/media/images/beach_a1b2.png">')
        Page.objects.create(title="Team", slug="team", body='<img src="/media/myimages/beach.png">')

        assert confirm(manager, beach).context["usages"] == []

    def test_finds_the_images_in_product_descriptions_and_text_portlets(self, manager):
        from lfs.portlet.models import TextPortlet

        beach = stored_image("beach.png")
        Product.objects.create(name="Chair", slug="chair", short_description=f'<img src="{beach.image.url}">')
        TextPortlet.objects.create(title="Hint", text=f'<img src="{beach.image.url}">')

        usages = {usage["kind"]: usage["count"] for usage in confirm(manager, beach).context["usages"]}

        assert usages == {"products": 1, "text_portlets": 1}

    def test_names_texts_with_a_non_ascii_file_name_in_its_url_encoding(self, manager):
        """The URL of images/bäume.png is images/b%C3%A4ume.png; the editor inserts that."""
        from lfs.page.models import Page

        trees = stored_image("bäume.png")
        Page.objects.create(title="About", slug="about", body=f'<img src="{trees.image.url}">')

        assert "%C3%A4" in trees.image.url
        assert [usage["kind"] for usage in confirm(manager, trees).context["usages"]] == ["pages"]


class TestDelete:

    def test_deletes_the_selected_images(self, manager):
        a, b, c = library_image("A"), library_image("B"), library_image("C")

        response = manager.post(reverse("lfs_manage_images_delete"), {"images": [a.id, c.id]})

        assert list(Image.objects.all()) == [b]
        assert response["Location"] == LIST
        assert messages_of(response) == ["2 images have been successfully deleted."]

    def test_without_a_selection_deletes_nothing(self, manager):
        library_image("A")

        response = manager.post(reverse("lfs_manage_images_delete"))

        assert Image.objects.count() == 1
        assert messages_of(response) == ["No images were selected for deletion."]

    def test_does_not_delete_product_images(self, manager):
        """Only library images are listed; a posted id of a product image must not delete it."""
        lamp = product_image("Lamp photo")
        beach = library_image("Beach")

        response = manager.post(reverse("lfs_manage_images_delete"), {"images": [lamp.id, beach.id]})

        assert list(Image.objects.all()) == [lamp]
        assert messages_of(response) == ["1 image has been successfully deleted."]


def test_uploading_without_a_csrf_token_is_refused(admin_user, shop):
    """Another site could otherwise make a logged-in manager's browser upload images; the page sends the token."""
    from django.test import Client

    client = Client(enforce_csrf_checks=True)
    client.force_login(admin_user)

    response = client.post(reverse("lfs_manage_images_add"), {"files[]": [png()]})

    assert response.status_code == 403
    assert not Image.objects.exists()


def test_uploading_with_the_pages_csrf_token_works(admin_user, shop):
    from django.test import Client

    client = Client(enforce_csrf_checks=True)
    client.force_login(admin_user)
    token = client.get(LIST).context["csrf_token"]

    client.post(reverse("lfs_manage_images_add"), {"files[]": [png()], "csrfmiddlewaretoken": str(token)})

    assert Image.objects.count() == 1
