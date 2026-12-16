"""The labels, help texts and duplicate errors of the management's forms carry the translation context "manage".

A ModelForm takes its labels and help texts from the model's ``verbose_name`` and ``help_text``, and Django builds
the error for a duplicate unique value from the model's ``verbose_name``. These texts have no context, so the
catalog of an app installed before lfs.core (the shop's theme, Django's admin) translates them for the shop, and its
wording replaced the management's ("E-Mail-Adresse", "Product mit diesem Wert existiert bereits"). The models stay
as they are, because the shop's own forms use the same texts; the management's forms set their own.
"""

import importlib
import inspect
import pkgutil
from collections.abc import Iterator

import pytest
from django import forms
from django.core.exceptions import FieldDoesNotExist
from django.urls import URLPattern, URLResolver, get_resolver, reverse
from django.utils import translation
from django.utils.translation import trans_real
from django.views.generic.edit import ModelFormMixin

import lfs.manage
import lfs.order_numbers.forms
import lfs.portlet.models
from lfs.catalog.models import Product
from lfs.catalog.settings import PRODUCT_WITH_VARIANTS
from lfs.manage.tests.shop.test_shop_views import page_form_data
from lfs.manufacturer.models import Manufacturer
from lfs.order.models import Order
from lfs.order_numbers.models import OrderNumberGenerator

pytestmark = pytest.mark.django_db

MARK = "MANAGE:"


@pytest.fixture
def german_catalogs(settings, mocker) -> list[dict]:
    """The German catalogs of the running shop, looked up in this order (Django keeps one per plural rule), patched
    for the test: entries changed here are undone afterwards."""
    settings.LANGUAGE_CODE = "de"
    catalogs = trans_real.translation("de")._catalog._catalogs
    for catalog in catalogs:
        mocker.patch.dict(catalog, {})
    return catalogs


# The management's contexts: "manage", and "back-in-stock state" for the state "Notified" of the back-in-stock
# filter, whose English word the list's column (German "Benachrichtigt am") already has in "manage".
MANAGEMENT_CONTEXTS = ("manage\x04", "back-in-stock state\x04")


def mark_management_texts(catalogs: list[dict]) -> None:
    """Prefix every translation with a context of the management, so a text shows whether it was looked up with it."""
    for catalog in catalogs:
        for key, value in list(catalog.items()):
            if isinstance(key, str) and key.startswith(MANAGEMENT_CONTEXTS):
                catalog[key] = MARK + value


def management_form_classes() -> Iterator[type[forms.BaseForm]]:
    """Yield every form of the management: those in its modules, the portlets' and the order number generator's,
    and the forms the management's views build from their ``fields``."""
    modules = [lfs.order_numbers.forms]
    for package in (lfs.manage, lfs.portlet.models):
        for info in pkgutil.walk_packages(package.__path__, package.__name__ + "."):
            if ".tests" not in info.name and ".migrations" not in info.name:
                modules.append(importlib.import_module(info.name))

    seen = set()
    for module in modules:
        for _name, cls in inspect.getmembers(module, inspect.isclass):
            if issubclass(cls, forms.BaseForm) and cls.__module__ == module.__name__ and cls not in seen:
                seen.add(cls)
                yield cls

    for view_class in management_views():
        if issubclass(view_class, ModelFormMixin) and (view_class.form_class or view_class.fields):
            view = view_class()
            view.object = None
            cls = view.get_form_class()
            if cls not in seen:
                seen.add(cls)
                yield cls


def management_views() -> Iterator[type]:
    """Yield the class of every class-based view below the management's URLs."""
    resolver = get_resolver()
    pending = [p for p in resolver.url_patterns if isinstance(p, URLResolver) and "lfs.manage" in str(p.urlconf_name)]
    while pending:
        pattern = pending.pop()
        if isinstance(pattern, URLResolver):
            pending.extend(pattern.url_patterns)
        elif isinstance(pattern, URLPattern) and hasattr(pattern.callback, "view_class"):
            yield pattern.callback.view_class


def visible_texts(cls: type[forms.BaseForm]) -> Iterator[tuple[str, str]]:
    """Yield (where, text) for each label and help text a form shows."""
    try:
        form = cls()
        fields = form.fields
    except Exception:  # forms that need an object to work on
        fields = cls.base_fields
    for name, field in fields.items():
        if field.widget.is_hidden:
            continue
        label = field.label if field.label is not None else forms.BoundField(forms.Form(), field, name).label
        if label:
            yield f"{cls.__module__}.{cls.__name__}.{name} label", str(label)
        if field.help_text:
            yield f"{cls.__module__}.{cls.__name__}.{name} help_text", str(field.help_text)


def test_every_label_and_help_text_of_a_management_form_has_the_context(german_catalogs):
    """Catches a management form field whose label or help text comes from the model (no context, so the theme's
    catalog can replace it), is not translated at all, or has no German translation with the context."""
    mark_management_texts(german_catalogs)

    with translation.override("de"):
        missing = [
            f"{where}: {text}"
            for cls in management_form_classes()
            for where, text in visible_texts(cls)
            if not text.startswith(MARK)
        ]

    assert missing == [], "\n".join(missing)


def test_every_unique_field_of_a_management_form_has_its_own_duplicate_error(german_catalogs):
    """Catches a unique field whose duplicate error Django would build from the model's verbose_name, untranslated
    ("Product mit diesem Wert existiert bereits")."""
    mark_management_texts(german_catalogs)

    missing = []
    with translation.override("de"):
        for cls in management_form_classes():
            meta = getattr(cls, "_meta", None)
            if not isinstance(meta, forms.models.ModelFormOptions) or meta.model is None:
                continue
            for name in cls.base_fields:
                try:
                    model_field = meta.model._meta.get_field(name)
                except FieldDoesNotExist:
                    continue
                if getattr(model_field, "unique", False):
                    message = (meta.error_messages or {}).get(name, {}).get("unique", "")
                    if not str(message).startswith(MARK):
                        missing.append(f"{cls.__module__}.{cls.__name__}.{name}")

    assert missing == [], "\n".join(missing)


def test_a_theme_translation_of_a_field_name_does_not_change_the_management_form(manager, german_catalogs):
    """The theme (or Django's admin) may translate "Name" for the shop; the management keeps its own word."""
    german_catalogs[0]["Name"] = "Theme-Name"
    acme = Manufacturer.objects.create(name="Acme", slug="acme")

    content = manager.get(reverse("lfs_manage_manufacturer", kwargs={"id": acme.id})).content.decode()

    assert "Theme-Name" not in content


def visible_choices(cls: type[forms.BaseForm]) -> Iterator[tuple[str, str]]:
    """Yield (where, text) for each option of a choice field a form shows; options from the database (a model
    choice field's objects) are data, not texts of the management, and the empty option is left out."""
    try:
        fields = cls().fields
    except Exception:  # forms that need an object to work on
        fields = cls.base_fields
    for name, field in fields.items():
        if field.widget.is_hidden or isinstance(field, forms.ModelChoiceField):
            continue
        if not isinstance(field, (forms.ChoiceField, forms.TypedChoiceField)):
            continue
        for value, text in field.choices:
            options = text if isinstance(text, (list, tuple)) else [(value, text)]
            for option_value, option_text in options:
                if option_value not in ("", None) and str(option_text).strip("-"):
                    yield f"{cls.__module__}.{cls.__name__}.{name}={option_value!r}", str(option_text)


def test_every_option_of_a_management_form_has_the_context(german_catalogs):
    """Catches a choice of a management form that comes from a list in the settings or a model, translated without
    context, so the theme's catalog can replace it (a theme that says "Standard" for something else renames the
    product type), or is not translated at all."""
    mark_management_texts(german_catalogs)

    with translation.override("de"):
        missing = [
            f"{where}: {text}"
            for cls in management_form_classes()
            for where, text in visible_choices(cls)
            if not text.startswith(MARK)
        ]

    assert missing == [], "\n".join(missing)


def test_a_theme_translation_of_a_product_type_does_not_change_the_management(manager, german_catalogs):
    """The theme may say "Produkt mit Varianten" its own way for the shop; the product's data tab keeps the
    management's word for the product type."""
    german_catalogs[0]["Product with variants"] = "Theme-Variantenprodukt"
    product = Product.objects.create(name="Bench", slug="bench", sub_type=PRODUCT_WITH_VARIANTS)

    content = manager.get(reverse("lfs_manage_product_data", kwargs={"id": product.id})).content.decode()

    assert "Theme-Variantenprodukt" not in content
    assert "Produkt mit Varianten" in content


def test_a_theme_translation_of_an_order_state_changes_the_shop_but_not_the_management(manager, german_catalogs, order):
    """The shop's order history and mails name the state in the theme's words; the management's order list, order
    page and state filter keep their own."""
    german_catalogs[0]["Paid"] = "Theme-Bezahlt"

    listed = manager.get(reverse("lfs_manage_orders")).content.decode()
    shown = manager.get(reverse("lfs_manage_order", kwargs={"order_id": order.id})).content.decode()

    assert "Theme-Bezahlt" not in listed + shown
    assert ">Bezahlt</span>" in listed
    assert '<option value="1">Bezahlt</option>' in listed
    with translation.override("de"):
        assert order.get_state_display() == "Theme-Bezahlt"


@pytest.mark.parametrize(
    "change, msgid, german",
    [
        (
            {"format": "Order {}"},
            "This format cannot produce an order number. Use %d for the number, e.g. ACME-%04d.",
            "Mit diesem Format lässt sich keine Bestellnummer bilden.",
        ),
        (
            {"last": "100"},
            "The next order number would be %(number)s, which an order already has.",
            "Die nächste Bestellnummer wäre LFS-101, die bereits eine Bestellung hat.",
        ),
    ],
)
def test_a_theme_translation_does_not_change_the_errors_of_the_order_numbers(
    manager, german_catalogs, order, change, msgid, german
):
    """The errors of the order number form are the management's; a theme translating the same English sentence for
    something of its own does not replace them."""
    german_catalogs[0][msgid] = "Theme-Fehler"
    OrderNumberGenerator.objects.create(id="order_number", last=105, format="LFS-%d")
    Order.objects.filter(id=order.id).update(number="LFS-101")
    url = reverse("lfs_manage_shop_order_numbers")
    data = page_form_data(manager.get(url).content.decode()) | change

    content = manager.post(url, data, follow=True).content.decode()

    assert "Theme-Fehler" not in content
    assert german in content
