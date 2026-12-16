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
from lfs.manufacturer.models import Manufacturer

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


def mark_management_texts(catalogs: list[dict]) -> None:
    """Prefix every translation with the context "manage", so a text shows whether it was looked up with it."""
    for catalog in catalogs:
        for key, value in list(catalog.items()):
            if isinstance(key, str) and key.startswith("manage\x04"):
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

    assert missing == []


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

    assert missing == []


def test_a_theme_translation_of_a_field_name_does_not_change_the_management_form(manager, german_catalogs):
    """The theme (or Django's admin) may translate "Name" for the shop; the management keeps its own word."""
    german_catalogs[0]["Name"] = "Theme-Name"
    acme = Manufacturer.objects.create(name="Acme", slug="acme")

    content = manager.get(reverse("lfs_manage_manufacturer", kwargs={"id": acme.id})).content.decode()

    assert "Theme-Name" not in content
