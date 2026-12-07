import re

# django imports
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.views import View

# lfs imports
from lfs.core.utils import import_symbol
from lfs.criteria.base import criterion_class
from lfs.settings import lfs_setting

# The id of a row of the criteria form: ex<pk> for a stored criterion, a random hex id for a new one.
ROW_ID = re.compile(r"[0-9a-z]+")


class AddCriterionView(PermissionRequiredMixin, View):
    """
    Adds a new criterion form.
    """

    permission_required = "core.manage_shop"

    def get(self, request: HttpRequest) -> HttpResponse:
        """Return the form of the first criterion in LFS_CRITERIA, for a new criterion row."""
        default_criterion = lfs_setting("LFS_CRITERIA")[0]
        default_criterion = import_symbol(default_criterion[0])
        result = default_criterion().render(request)

        return HttpResponse(result)


class ChangeCriterionFormView(PermissionRequiredMixin, View):
    """
    Changes the changed criterion form to the given type (via request body)
    form.

    This is called via an AJAX request. The result is injected into the right
    DOM node.
    """

    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest) -> HttpResponse:
        """Return the form row of the posted criterion type for the row ``criterion_id``, which keeps its id (and so
        its place in the saved order); 400 for a type that LFS_CRITERIA does not list or an invalid row id."""
        criterion = criterion_class(request.POST.get("type", ""))
        if criterion is None:
            return HttpResponseBadRequest("Unknown criterion type.")
        row_id = request.POST.get("criterion_id", "")
        # The id goes into the row's field names and its htmx attributes.
        if not ROW_ID.fullmatch(row_id):
            return HttpResponseBadRequest("Invalid criterion row.")

        # A dummy pk, as before: the selectable values of a criterion with many-to-many values need one.
        return HttpResponse(criterion(pk=1).render(request, row_id))


# Keep function aliases for backwards compatibility
add_criterion = AddCriterionView.as_view()
change_criterion_form = ChangeCriterionFormView.as_view()
