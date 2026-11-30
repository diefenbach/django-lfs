# django imports
import hashlib

from django.core.exceptions import FieldDoesNotExist
from django.db import models
from django.db.models.query import QuerySet
from django.conf import settings
from django.core.cache import cache
from django.http import Http404
from django.shortcuts import _get_queryset
from django.utils.encoding import force_str


def key_from_instance(instance):
    opts = instance._meta
    return "%s.%s:%s" % (opts.app_label, opts.module_name, instance.pk)


class SimpleCacheQuerySet(QuerySet):
    def filter(self, *args, **kwargs):
        pk = None
        for val in ("pk", "pk__exact", "id", "id__exact"):
            if val in kwargs:
                pk = kwargs[val]
                break
        if pk is not None:
            opts = self.model._meta
            key = "%s.%s.%s:%s" % (settings.CACHE_MIDDLEWARE_KEY_PREFIX, opts.app_label, opts.module_name, pk)
            obj = cache.get(key)
            if obj is not None:
                self._result_cache = [obj]
        return super(SimpleCacheQuerySet, self).filter(*args, **kwargs)


class SimpleCacheManager(models.Manager):
    def get_query_set(self):
        return SimpleCacheQuerySet(self.model)


def object_cache_key(model: type[models.Model], **lookup: object) -> str:
    """Returns the cache key under which ``lfs_get_object`` keeps the object of ``model`` found by ``lookup``.

    The key names the fields, so that ``pk=5`` and ``slug="5"`` do not share it; ``id`` counts as ``pk``.
    """
    fields = ",".join(
        "%s=%s" % ("pk" if field == "id" else field, force_str(value)) for field, value in sorted(lookup.items())
    )
    key = "%s-%s-%s" % (force_str(settings.CACHE_MIDDLEWARE_KEY_PREFIX), model.__name__.lower(), fields)
    return hashlib.md5(key.encode("utf-8")).hexdigest()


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


def lfs_get_object(klass, **kwargs):
    """
    Returns the object of ``klass`` (a Model, Manager or QuerySet) matching the keyword arguments, or None.

    The object is kept in the cache under ``object_cache_key``; the cache listeners delete it when the object is
    saved or deleted. Like with get(), MultipleObjectsReturned is raised if more than one object is found.
    """
    queryset = _get_queryset(klass)
    cache_key = object_cache_key(queryset.model, **kwargs)
    object = cache.get(cache_key)
    if object is not None:
        return object

    try:
        object = queryset.get(**kwargs)
    except queryset.model.DoesNotExist:
        return None
    else:
        cache.set(cache_key, object)
        return object


def lfs_get_object_or_404(klass, **kwargs):
    """
    Like ``lfs_get_object``, but raises Http404 if no object matches.
    """
    object = lfs_get_object(klass, **kwargs)
    if object is None:
        model = _get_queryset(klass).model
        raise Http404("No %s matches the given query." % model._meta.object_name)
    return object


def clear_cache():
    """Clears the complete cache."""
    # memcached
    try:
        cache._cache.flush_all()
    except AttributeError:
        pass
    else:
        return

    try:
        cache._cache.clear()
    except AttributeError:
        pass
    try:
        cache._expire_info.clear()
    except AttributeError:
        pass

    try:
        cache.clear()
    except AttributeError:
        pass


def delete_cache(cache_key):
    cache.delete(cache_key)
    cache.delete(hashlib.md5(cache_key.encode("utf-8")).hexdigest())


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
