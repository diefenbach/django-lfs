"""Product attachments: the file type a shop shows next to an attachment, and how the product page lists them."""

import pytest

from lfs.catalog.models import ProductAttachment


class TestFileType:
    @pytest.mark.parametrize(
        "name, expected",
        [
            ("files/manual.pdf", "PDF"),
            ("files/photo.jpg", "JPG"),
            ("files/SCAN.PDF", "PDF"),
            ("files/archive.tar.gz", "GZ"),
            ("files/README", ""),
            ("files.v2/README", ""),
            ("", ""),
        ],
    )
    def test_is_the_upper_case_extension_of_the_file_name(self, name, expected):
        assert ProductAttachment(file=name).file_type == expected
