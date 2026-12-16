"""The file type and size a shop shows next to a product attachment or a file of a static block."""

import pytest
from django.core.files.base import ContentFile

from lfs.catalog.models import File, ProductAttachment

FILE_NAMES = [
    ("files/manual.pdf", "PDF"),
    ("files/photo.jpg", "JPG"),
    ("files/SCAN.PDF", "PDF"),
    ("files/archive.tar.gz", "GZ"),
    ("files/README", ""),
    ("files.v2/README", ""),
    ("", ""),
]


class TestFileType:
    @pytest.mark.parametrize("name, expected", FILE_NAMES)
    def test_of_an_attachment_is_the_upper_case_extension_of_the_file_name(self, name, expected):
        assert ProductAttachment(file=name).file_type == expected

    @pytest.mark.parametrize("name, expected", FILE_NAMES)
    def test_of_a_static_block_file_is_the_upper_case_extension_of_the_file_name(self, name, expected):
        assert File(file=name).file_type == expected


@pytest.mark.django_db
@pytest.mark.usefixtures("media_root")
class TestFileSize:
    @pytest.fixture(params=[ProductAttachment, File])
    def stored(self, request) -> ProductAttachment | File:
        """An attachment or a static block file with 2048 bytes on the storage."""
        model = request.param
        instance = model(title="Manual") if model is ProductAttachment else model(title="Manual", slug="manual")
        instance.file.save("manual.pdf", ContentFile(b"x" * 2048))
        return instance

    def test_is_the_number_of_bytes_on_the_storage(self, stored):
        assert stored.file_size == 2048

    def test_is_none_with_a_warning_when_the_file_is_missing_on_the_storage(self, stored, caplog):
        stored.file.storage.delete(stored.file.name)

        assert stored.file_size is None
        assert [r.levelname for r in caplog.records] == ["WARNING"]
        assert stored.file.name in caplog.records[0].getMessage()

    @pytest.mark.parametrize("model", [ProductAttachment, File])
    def test_is_none_without_a_file(self, model, caplog):
        assert model().file_size is None
        assert caplog.records == []
