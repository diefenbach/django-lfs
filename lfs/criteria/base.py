# django imports
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import BadRequest
from django.http import HttpRequest

# lfs imports
from django.core.cache import cache
from lfs.core.utils import import_symbol
from lfs.settings import lfs_setting


def criterion_class(path: str) -> type | None:
    """Return the criterion class at ``path`` if LFS_CRITERIA lists it, otherwise None.

    The path comes from the management's form; checking it against LFS_CRITERIA keeps a crafted form from importing
    and instantiating any other class.
    """
    if path in [entry[0] for entry in lfs_setting("LFS_CRITERIA")]:
        return import_symbol(path)
    return None


class Criteria(object):
    """
    Base class for objects which have criteria.
    """

    def is_valid(self, request, product=None):
        """
        Returns ``True`` if the object is valid, otherwise ``False``.
        """
        for criterion in self.get_criteria():
            criterion.request = request
            criterion.product = product
            if not criterion.is_valid():
                return False
        return True

    def get_criteria(self):
        """
        Returns all criteria of the object.
        """
        content_type = ContentType.objects.get_for_model(self)
        cache_key = "criteria_for_model_{}_{}".format(self.pk, content_type.pk)
        criteria = cache.get(cache_key, None)
        if criteria is None:
            criteria = []
            from lfs.criteria.models import Criterion

            for criterion in Criterion.objects.filter(content_id=self.pk, content_type=content_type):
                criteria.append(criterion.get_content_object())
            cache.set(cache_key, criteria)
        return criteria

    def save_criteria(self, request: HttpRequest) -> None:
        """Replace the criteria of the object with the rows of the management's criteria form (request.POST).

        Each row sends ``type-<row id>``, ``operator-<row id>`` and ``value-<row id>``; ``criterion`` lists the row
        ids in the order the criteria get (positions 10, 20, 30, ...). A stored criterion's row id is ``ex<pk>``; when
        its single value is sent empty, it keeps the value it had, while a value with several choices (checkboxes)
        sent without any is stored empty. Rows whose type LFS_CRITERIA does not list are skipped.

        Raises BadRequest, and changes nothing, when ``criterion`` does not name each row of the form exactly once.
        """
        order = request.POST.getlist("criterion")
        rows = [key.removeprefix("type-") for key in request.POST if key.startswith("type-")]
        if len(order) != len(set(order)) or set(order) != set(rows):
            raise BadRequest("The order of the criteria does not name each criterion of the form once.")

        # The values of the stored criteria, by their row id, for rows sent with an empty value.
        existing_values = {}
        for co in self.get_criteria():
            existing_values[f"ex{co.id}"] = (f"{co.__class__.__module__}.{co.__class__.__name__}", co.get_value())
            co.delete()

        for index, row_id in enumerate(order):
            model = request.POST[f"type-{row_id}"]
            klass = criterion_class(model)
            if klass is None:
                continue
            operator = request.POST.get(f"operator-{row_id}")
            criterion = klass.objects.create(content=self, operator=operator, position=(index + 1) * 10)

            if criterion.get_value_type() == criterion.MULTIPLE_SELECT:
                # No checked value means none: the list is stored as sent, even when it is empty.
                value = request.POST.getlist(f"value-{row_id}")
            else:
                value = request.POST.get(f"value-{row_id}")
                if (not value or value.strip() == "") and existing_values.get(row_id, (None,))[0] == model:
                    value = existing_values[row_id][1]

            criterion.update(value)

        content_type = ContentType.objects.get_for_model(self)
        cache_key = "criteria_for_model_{}_{}".format(self.pk, content_type.pk)
        cache.delete(cache_key)
