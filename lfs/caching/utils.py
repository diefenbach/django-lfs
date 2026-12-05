"""The shop's object cache (lfs_get_object, lfs_get_object_or_404) and helpers to delete cache entries."""

import hashlib
from typing import TypeVar

from django.core.exceptions import FieldDoesNotExist
from django.db import models
from django.conf import settings
from django.core.cache import cache
from django.http import Http404
from django.shortcuts import _get_queryset
from django.utils.encoding import force_str

ModelT = TypeVar("ModelT", bound=models.Model)


def object_cache_key(model: type[models.Model], **lookup: object) -> str:
    """Returns the cache key under which ``lfs_get_object`` keeps the object of ``model`` found by ``lookup``.

    The key names the fields, so that ``pk=5`` and ``slug="5"`` do not share it; ``id`` counts as ``pk``.
    """
    fields = ",".join(
        "%s=%s" % ("pk" if field == "id" else field, force_str(value)) for field, value in sorted(lookup.items())
    )
    key = "%s-%s-%s" % (force_str(settings.CACHE_MIDDLEWARE_KEY_PREFIX), model.__name__.lower(), fields)
    return hashlib.md5(key.encode("utf-8"), usedforsecurity=False).hexdigest()


def delete_object_cache(instance: models.Model, slug: str | None = None) -> None:
    """Deletes ``instance`` from the object cache, as kept by id and, for models with a slug, by ``slug`` (default:
    the instance's current slug)."""
    model = type(instance)
    cache.delete(object_cache_key(model, pk=instance.pk))
    if has_slug(model):
        cache.delete(object_cache_key(model, slug=instance.slug if slug is None else slug))


def has_slug(model: type[models.Model]) -> bool:
    """Returns whether ``model`` has a field ``slug``, by which the shop looks its objects up."""
    try:
        model._meta.get_field("slug")
    except FieldDoesNotExist:
        return False
    return True


def lfs_get_object(
    klass: type[ModelT] | models.Manager[ModelT] | models.QuerySet[ModelT], **kwargs: object
) -> ModelT | None:
    """
    Returns the object of ``klass`` (a Model, Manager or QuerySet) matching the keyword arguments, or None.

    A value the field cannot take (such as ``pk="abc"`` from a request) matches no object, so None is returned
    instead of a ValueError. The object is kept in the cache under ``object_cache_key``; the cache listeners delete
    it when the object is saved or deleted. Like with get(), MultipleObjectsReturned is raised if more than one object is found.
    """
    queryset = _get_queryset(klass)
    cache_key = object_cache_key(queryset.model, **kwargs)
    object = cache.get(cache_key)
    if object is not None:
        return object

    try:
        object = queryset.get(**kwargs)
    except (queryset.model.DoesNotExist, ValueError):
        return None
    else:
        cache.set(cache_key, object)
        return object


def lfs_get_object_or_404(
    klass: type[ModelT] | models.Manager[ModelT] | models.QuerySet[ModelT], **kwargs: object
) -> ModelT:
    """
    Like ``lfs_get_object``, but raises Http404 if no object matches (also for a value the field cannot take).
    """
    object = lfs_get_object(klass, **kwargs)
    if object is None:
        model = _get_queryset(klass).model
        raise Http404("No %s matches the given query." % model._meta.object_name)
    return object


def clear_cache() -> None:
    """Clears the complete cache."""
    cache.clear()


def delete_cache(cache_key: str) -> None:
    """Deletes ``cache_key`` and its md5 hash, as some entries are kept under the hash of their key."""
    cache.delete(cache_key)
    cache.delete(hashlib.md5(cache_key.encode("utf-8"), usedforsecurity=False).hexdigest())


def get_cache_group_id(group_code):
    """Get id for group_code that is stored in cache. This id is supposed to be included in cache key for all items
    from specific group.
    """
    cache_group_key = "%s-%s-GROUP" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, group_code)
    group_id = cache.get(cache_group_key, 0)
    if group_id == 0:
        group_id = 1
        cache.set(cache_group_key, group_id, cache.default_timeout * 2)
    return group_id


def invalidate_cache_group_id(group_code):
    """Invalidation of group is in fact only incrementation of group_id"""
    cache_group_key = "%s-%s-GROUP" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, group_code)
    try:
        cache.incr(cache_group_key)
    except ValueError:
        pass
