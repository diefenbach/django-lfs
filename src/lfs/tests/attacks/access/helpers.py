"""Helpers of the attack tests that are not fixtures."""

from django.apps import apps
from django.contrib.sessions.models import Session


def database_snapshot() -> dict[str, list[dict]]:
    """Every row of every table of the project, except the sessions, which a request may create or change freely."""
    return {
        model._meta.label: list(model.objects.order_by("pk").values())
        for model in apps.get_models()
        if model is not Session
    }
