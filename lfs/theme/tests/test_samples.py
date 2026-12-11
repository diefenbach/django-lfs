"""Free samples on the product page (lfs_samples): one sample goes with the button, several are a list to choose
from above it, and the chosen one is what the form sends."""

import re

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import translation

from lfs.catalog.models import Product

lfs_samples_models = pytest.importorskip("lfs_samples.models", reason="needs the lfs-samples add-on")
IsSample = lfs_samples_models.IsSample
ProductSamplesRelation = lfs_samples_models.ProductSamplesRelation


@pytest.fixture
def board(db):
    """A deck board without samples."""
    call_command("loaddata", "lfs_shop.xml", verbosity=0)
    return Product.objects.create(name="Terrassendiele", slug="diele", active=True, price=20)


def add_samples(board: Product, *names: str) -> list[Product]:
    samples = []
    for name in names:
        sample = Product.objects.create(name=name, slug=name.lower().replace(" ", "-"), active=True, price=0)
        IsSample.objects.create(product=sample)
        ProductSamplesRelation.objects.create(product=board, sample=sample)
        samples.append(sample)
    return samples


def samples_box(client) -> str:
    """The samples part of the product form; empty when the page has none."""
    with translation.override("de"):
        html = client.get(reverse("lfs_product", kwargs={"slug": "diele"})).content.decode()
    match = re.search(r'<div class="product-samples[^"]*">(.*?)</button>', html, re.S)
    return match.group(1) if match else ""


def test_product_without_samples_offers_none(client, board):
    assert samples_box(client) == ""


def test_one_sample_is_sent_with_the_button_without_a_list(client, board):
    [sample] = add_samples(board, "Muster Lärche")

    box = samples_box(client)

    assert f'<input type="hidden" name="sample_id" value="{sample.id}"/>' in box
    assert "sample-list" not in box
    assert 'class="product-sample btn btn-outline-primary"' in box


def test_several_samples_are_a_list_with_the_first_chosen(client, board):
    first, second = add_samples(board, "Muster glatt", "Muster geriffelt")

    box = samples_box(client)

    radios = re.findall(r'<input class="visually-hidden" type="radio" name="sample_id" value="(\d+)"( checked)?>', box)
    assert radios == [(str(first.id), " checked"), (str(second.id), "")]
    assert re.findall(r'<span class="variant-values">([^<]+)</span>', box) == ["Muster glatt", "Muster geriffelt"]
    assert 'type="hidden" name="sample_id"' not in box
