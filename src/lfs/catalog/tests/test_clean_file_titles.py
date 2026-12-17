"""The command clean_file_titles makes the titles of static block files and product attachments readable where they are
still the raw file name (empty, the file's name, or ending with its extension) or were cut off when they were stored,
and leaves titles written by hand alone; --dry-run only lists the changes."""

import io

import pytest
from django.core.files.base import ContentFile
from django.core.management import call_command

from lfs.catalog.models import File, Product, ProductAttachment, StaticBlock

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("shop", "media_root")]


def static_block_file(title: str, name: str) -> File:
    file = File(content=StaticBlock.objects.create(name="Downloads"), title=title)
    file.file.save(name, ContentFile(b"content"), save=True)
    return file


def attachment(title: str, name: str) -> ProductAttachment:
    product, _ = Product.objects.get_or_create(slug="rose", defaults={"name": "Rose"})
    item = ProductAttachment(product=product, title=title)
    item.file.save(name, ContentFile(b"%PDF"), save=True)
    return item


def run(*args: str) -> str:
    out = io.StringIO()
    call_command("clean_file_titles", *args, stdout=out)
    return out.getvalue()


def title_of(item: File | ProductAttachment) -> str:
    item.refresh_from_db()
    return item.title


def test_cleans_titles_that_are_still_the_file_name():
    upload_name = static_block_file("MW_Bauplan_Terrasse_2021.pdf", "MW_Bauplan_Terrasse_2021.pdf")
    other_extension_case = attachment("Data_sheet.PDF", "Data_sheet.pdf")
    empty = attachment("", "care_guide.pdf")

    out = run()

    assert title_of(upload_name) == "MW Bauplan Terrasse 2021"
    assert title_of(other_extension_case) == "Data sheet"
    assert title_of(empty) == "care guide"
    assert "Cleaned 3 titles (1 static block files, 2 product attachments)" in out


def test_leaves_titles_written_by_hand_alone():
    # Underscores without an extension: written so by hand, though the shop shows them as spaces.
    by_hand = static_block_file("Terms_of_delivery", "terms.pdf")
    with_dot = attachment("Version 1.2", "manual.pdf")

    out = run()

    assert title_of(by_hand) == "Terms_of_delivery"
    assert title_of(with_dot) == "Version 1.2"
    assert "Cleaned 0 titles" in out


def test_completes_titles_cut_off_when_they_were_stored():
    # Before LFS 1.19.0 a title was cut to 50 characters, raw or (after clean_file_titles) readable.
    cut_raw = static_block_file("MW_Bauplan_20", "MW_Bauplan_2021.pdf")
    cut_readable = attachment("Verlegung Designboden aktue", "Verlegung_Designboden_aktuell.pdf")
    cut_in_extension = attachment("Leistungserklaerung_LD_200.pd", "Leistungserklaerung_LD_200.pdf")

    out = run()

    assert title_of(cut_raw) == "MW Bauplan 2021"
    assert title_of(cut_readable) == "Verlegung Designboden aktuell"
    assert title_of(cut_in_extension) == "Leistungserklaerung LD 200"
    assert "Cleaned 3 titles (1 static block files, 2 product attachments)" in out


def test_completes_attachment_titles_cut_at_60_characters():
    # Up to LFS 1.19.3 an attachment's title held 60 characters, so clean_file_titles cut longer ones there.
    name = "Leistungserklaerung_megawood_Barfussdiele_Classic_Plus_Dielen_und_Unterkonstruktion_2024"
    cut = attachment(name.replace("_", " ")[:60], f"{name}.pdf")

    run()

    assert title_of(cut) == name.replace("_", " ")


def test_completes_cut_off_titles_without_the_suffix_django_added_to_the_file_name():
    # Django stores a second upload of the same name as name_<7 random characters>.pdf; the title was cut from the
    # uploaded name, so it is compared with and completed from the name without the suffix.
    cut_in_extension = attachment("Leistungserklaerung_LD_200.pd", "Leistungserklaerung_LD_200_7cpSNLK.pdf")
    cut_readable = attachment("Verlegung Designboden aktue", "Verlegung_Designboden_aktuell_mieb2fD.pdf")
    # A word of seven lower-case letters is more likely part of the uploaded name than a suffix Django added.
    word_like_suffix = attachment("Einzelseite_Verlegung_Designbo", "Einzelseite_Verlegung_Designboden_aktuell.pdf")
    # Uploading a stored file again stacks suffixes; a date code of four digits is part of the name.
    stacked_suffixes = attachment("Datenblatt_DE_1", "Datenblatt_DE_1222_3_0ZF2AJE.pdf")
    # The title was cut from a name that already had a suffix: the suffix is dropped.
    cut_in_suffix = attachment("Laminat_M_0323_gWhgh", "Laminat_M_0323_gWhghjU_HstcZ7E.pdf")

    out = run()

    assert title_of(cut_in_extension) == "Leistungserklaerung LD 200"
    assert title_of(cut_readable) == "Verlegung Designboden aktuell"
    assert title_of(word_like_suffix) == "Einzelseite Verlegung Designboden aktuell"
    assert title_of(stacked_suffixes) == "Datenblatt DE 1222"
    assert title_of(cut_in_suffix) == "Laminat M 0323"
    assert "Cleaned 5 titles (0 static block files, 5 product attachments)" in out


def test_leaves_complete_titles_and_titles_that_only_start_like_the_file_name_alone():
    complete = static_block_file("MW Bauplan 2021", "MW_Bauplan_2021.pdf")
    other_case = attachment("mw bauplan 2021", "MW_Bauplan_2021.pdf")
    by_hand = attachment("MW Bauplan neu", "MW_Bauplan_2021.pdf")
    # Complete titles of files Django stored under a taken name, with a number (older Django) or 7 random characters.
    with_random_suffix = attachment("meister Parkett 1", "meister_Parkett_1_yp74Gzb.pdf")
    with_lower_case_suffix = attachment(
        "leistungserklaerung-pc-200-geoelt", "leistungserklaerung-pc-200-geoelt_Dhlxoen.pdf"
    )
    with_number_suffix = attachment("leistungserklaerung-pd-450", "leistungserklaerung-pd-450_14.pdf")
    with_stacked_suffixes = attachment("leistungserklaerung-pd-550", "leistungserklaerung-pd-550_2_vIchXo1.pdf")
    by_hand_with_suffix = attachment("MW Bauplan neu", "MW_Bauplan_aB3xY9z.pdf")

    out = run()

    assert title_of(complete) == "MW Bauplan 2021"
    assert title_of(other_case) == "mw bauplan 2021"
    assert title_of(by_hand) == "MW Bauplan neu"
    assert title_of(with_random_suffix) == "meister Parkett 1"
    assert title_of(with_lower_case_suffix) == "leistungserklaerung-pc-200-geoelt"
    assert title_of(with_number_suffix) == "leistungserklaerung-pd-450"
    assert title_of(with_stacked_suffixes) == "leistungserklaerung-pd-550"
    assert title_of(by_hand_with_suffix) == "MW Bauplan neu"
    assert "Cleaned 0 titles" in out


def test_dry_run_lists_the_changes_and_changes_nothing():
    file = static_block_file("price_list.pdf", "price_list.pdf")
    item = attachment("", "care_guide.pdf")
    cut = attachment("Verlegung Designboden aktue", "Verlegung_Designboden_aktuell.pdf")

    out = run("--dry-run")

    assert title_of(file) == "price_list.pdf"
    assert title_of(item) == ""
    assert title_of(cut) == "Verlegung Designboden aktue"
    assert f"Static block file #{file.id}: 'price_list.pdf' -> 'price list'" in out
    assert f"Product attachment #{item.id}: '' -> 'care guide'" in out
    assert f"Product attachment #{cut.id}: 'Verlegung Designboden aktue' -> 'Verlegung Designboden aktuell'" in out
    assert "Would clean 3 titles (1 static block files, 2 product attachments)" in out
