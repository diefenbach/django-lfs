"""The static block management, tested through real requests as a shop manager: the list and its search, adding,
saving, previewing and deleting a block, and uploading, updating and deleting its files."""

import re

import pytest
from django.contrib.messages import get_messages
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from lfs.catalog.models import File, StaticBlock

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("media_root")]


@pytest.fixture
def block():
    return StaticBlock.objects.create(name="Footer", html="<p>Hello</p>")


def messages_of(response) -> list[str]:
    """Return the messages the request added for the manager."""
    return [str(m) for m in get_messages(response.wsgi_request)]


def attach(block: StaticBlock, title: str, position: int = 999) -> File:
    """Attach a stored file to the block."""
    file = File(content=block, title=title, position=position)
    file.file.save(f"{title}.txt", ContentFile(b"content"), save=True)
    return file


class TestStartAndList:
    def test_shows_the_first_block_by_name(self, manager):
        StaticBlock.objects.create(name="Header")
        footer = StaticBlock.objects.create(name="Footer")

        assert manager.get(reverse("lfs_manage_static_blocks"))["Location"] == reverse(
            "lfs_manage_static_block", kwargs={"id": footer.id}
        )

    def test_without_blocks_shows_the_empty_page(self, manager):
        assert manager.get(reverse("lfs_manage_static_blocks"))["Location"] == reverse("lfs_manage_no_static_blocks")

    def test_search_filters_the_list_and_the_tabs_keep_it(self, manager, block):
        StaticBlock.objects.create(name="Header")

        response = manager.get(reverse("lfs_manage_static_block", kwargs={"id": block.id}), {"q": "foot & more"})

        assert list(response.context["static_blocks"]) == []
        assert all(url.endswith("?q=foot+%26+more") for _, url in response.context["tabs"])
        assert list(manager.get(response.request["PATH_INFO"], {"q": "foo"}).context["static_blocks"]) == [block]


class TestBlock:
    def test_adds_a_block(self, manager):
        """The form sits in an htmx modal: a plain redirect would load the block's page into the modal."""
        response = manager.post(reverse("lfs_manage_add_static_block"), {"name": "Footer"}, HTTP_HX_REQUEST="true")

        footer = StaticBlock.objects.get()
        assert response["HX-Redirect"] == reverse("lfs_manage_static_block", kwargs={"id": footer.id})
        assert messages_of(response) == ["Static block has been added."]

    def test_a_block_needs_a_name(self, manager):
        manager.post(reverse("lfs_manage_add_static_block"), {"name": ""})

        assert not StaticBlock.objects.exists()

    def test_saves_name_and_html(self, manager, block):
        url = reverse("lfs_manage_static_block", kwargs={"id": block.id})

        response = manager.post(url, {"name": "Shop footer", "html": "<p>Bye</p>"})

        block.refresh_from_db()
        assert (block.name, block.html) == ("Shop footer", "<p>Bye</p>")
        assert response["Location"] == url
        assert messages_of(response) == ["Static block has been saved."]

    def test_saving_returns_to_the_page_the_manager_came_from(self, manager, block):
        """From the pencil beside a category's static block select the manager returns to that category."""
        url = reverse("lfs_manage_static_block", kwargs={"id": block.id})

        response = manager.post(url + "?next=/manage/category/7/data", {"name": "Footer", "html": "<p>Hi</p>"})

        assert response["Location"] == "/manage/category/7/data"
        assert messages_of(response) == ["Static block has been saved."]

    def test_saving_ignores_a_return_address_on_another_site(self, manager, block):
        url = reverse("lfs_manage_static_block", kwargs={"id": block.id})

        response = manager.post(url + "?next=https://evil.example/", {"name": "Footer", "html": "<p>Hi</p>"})

        assert response["Location"] == url

    def test_preview_shows_the_html(self, manager, block):
        response = manager.get(reverse("lfs_preview_static_block", kwargs={"id": block.id}))

        assert "<p>Hello</p>" in response.content.decode()

    def test_confirmation_names_the_block(self, manager, block):
        response = manager.get(reverse("lfs_manage_delete_static_block_confirm", kwargs={"id": block.id}))

        assert response.context["static_block"] == block

    def test_deletes_the_block_with_its_files(self, manager, block):
        attach(block, "logo")

        response = manager.post(reverse("lfs_delete_static_block", kwargs={"id": block.id}))

        assert not StaticBlock.objects.exists()
        assert not File.objects.exists()
        assert response["Location"] == reverse("lfs_manage_static_blocks")


class TestFiles:
    def url(self, block) -> str:
        return reverse("lfs_manage_static_block_files", kwargs={"id": block.id})

    def test_lists_the_files_of_this_block(self, manager, block):
        attach(block, "footer-logo")
        attach(StaticBlock.objects.create(name="Header"), "header-logo")

        page = manager.get(self.url(block)).content.decode()

        assert "footer-logo" in page and "header-logo" not in page

    def test_lists_each_file_with_its_name_as_a_link_and_its_fields(self, manager, block):
        file = attach(block, "Terms")

        html = manager.get(self.url(block)).content.decode()

        assert f'href="{file.file.url}"' in html and ">Terms.txt</a>" in html
        assert "TXT · 7\xa0bytes" in html
        assert f'<label class="form-label small mb-1" for="title-{file.id}">Title</label>' in html
        assert f'<label class="form-label small mb-1" for="description-{file.id}">Description</label>' in html

    def test_uploads_files_titled_readably_after_their_names_and_numbers_them(self, manager, block):
        attach(block, "existing", position=5)

        response = manager.post(
            self.url(block),
            {"files[]": [SimpleUploadedFile("MW_Bauplan_Terrasse_2021.pdf", b"a"), SimpleUploadedFile(".pdf", b"b")]},
        )

        # A readable title from the file name; a name with nothing readable keeps the name.
        assert list(block.files.values_list("title", "position")) == [
            ("existing", 10),
            ("MW Bauplan Terrasse 2021", 20),
            (".pdf", 30),
        ]
        assert block.files.get(position=20).file.read() == b"a"
        assert response["Location"] == self.url(block)
        assert messages_of(response) == ["Files have been uploaded successfully."]

    def update_url(self, block) -> str:
        return reverse("lfs_manage_update_files_sb", kwargs={"id": block.id})

    def stored(self, block) -> list[tuple[str, int]]:
        return list(block.files.values_list("title", "position"))

    def test_lists_the_files_in_their_stored_order(self, manager, block):
        first, second = attach(block, "first", 20), attach(block, "second", 10)

        html = manager.get(self.url(block)).content.decode()

        assert re.findall(r'name="item" value="(\d+)"', html) == [str(second.id), str(first.id)]

    def test_saves_the_order_titles_and_descriptions(self, manager, block):
        first, second = attach(block, "first", 10), attach(block, "second", 20)

        response = manager.post(
            self.update_url(block),
            {
                "action": "update",
                "item": [second.id, first.id],
                f"title-{first.id}": "Logo",
                f"description-{second.id}": "x" * 120,
            },
        )

        assert self.stored(block) == [("second", 10), ("Logo", 20)]
        # The description is cut to the 100 characters the field holds.
        assert list(block.files.values_list("description", flat=True)) == ["x" * 100, ""]
        assert response["Location"] == self.url(block)
        assert messages_of(response) == ["Files have been saved."]

    def test_deletes_the_marked_files_with_the_confirmation_and_renumbers_the_rest(self, manager, block):
        first, second, third = attach(block, "first", 1), attach(block, "second", 2), attach(block, "third", 3)

        manager.post(
            self.update_url(block),
            {"action": "update", "item": [first.id, second.id, third.id], f"delete-{second.id}": "1", "confirmed": "1"},
        )

        assert self.stored(block) == [("first", 10), ("third", 20)]

    def test_without_the_confirmation_nothing_is_deleted_or_saved(self, manager, block):
        first, second = attach(block, "first", 10), attach(block, "second", 20)

        response = manager.post(
            self.update_url(block), {"action": "update", "item": [second.id, first.id], f"delete-{first.id}": "1"}
        )

        assert self.stored(block) == [("first", 10), ("second", 20)]
        assert messages_of(response) == ["Deleting files must be confirmed. Nothing has been saved."]

    def test_malformed_ids_change_nothing(self, manager, block):
        attach(block, "first", 10)

        response = manager.post(
            self.update_url(block), {"action": "update", "item": ["abc", ""], "delete-abc": "1", "confirmed": "1"}
        )

        assert response.status_code == 302
        assert self.stored(block) == [("first", 10)]

    def test_needs_the_permission_to_manage_the_shop(self, client, regular_user, block):
        file = attach(block, "first", 10)
        client.force_login(regular_user)

        client.post(self.update_url(block), {"action": "update", f"delete-{file.id}": "1", "confirmed": "1"})

        assert self.stored(block) == [("first", 10)]


class TestFilesOfOtherBlocks:
    """The files tab of one block must not change the files of another block."""

    def test_are_not_updated_or_deleted(self, manager, block):
        other = attach(StaticBlock.objects.create(name="Header"), "other", 10)

        manager.post(
            reverse("lfs_manage_update_files_sb", kwargs={"id": block.id}),
            {
                "action": "update",
                "item": [other.id],
                f"title-{other.id}": "Hacked",
                f"delete-{other.id}": "1",
                "confirmed": "1",
            },
        )

        other.refresh_from_db()
        assert (other.title, other.position) == ("other", 10)
