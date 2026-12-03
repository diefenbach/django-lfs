from typing import Dict, List, Tuple, Any, Optional

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext_lazy as _
from django.views.generic import UpdateView, FormView, CreateView, DeleteView, RedirectView, TemplateView

from lfs.catalog.models import StaticBlock, File
from lfs.manage.mixins import DirectDeleteMixin
from lfs.manage.static_blocks.forms import FileUploadForm


class ManageStaticBlocksView(PermissionRequiredMixin, RedirectView):
    """Dispatches to the first static block or to the add static block form."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        try:
            sb = StaticBlock.objects.all().order_by("name")[0]
            return reverse("lfs_manage_static_block", kwargs={"id": sb.id})
        except IndexError:
            return reverse("lfs_manage_no_static_blocks")


class NoStaticBlocksView(PermissionRequiredMixin, TemplateView):
    """Displays that no static blocks exist."""

    permission_required = "core.manage_shop"
    template_name = "manage/static_blocks/no_static_blocks.html"


class StaticBlockTabMixin:
    """Mixin for tab navigation in StaticBlock views."""

    template_name = "manage/static_blocks/static_block.html"
    tab_name: Optional[str] = None

    def get_static_block(self) -> StaticBlock:
        """Gets the StaticBlock object."""
        return get_object_or_404(StaticBlock, pk=self.kwargs["id"])

    def get_static_blocks_queryset(self):
        """Returns filtered StaticBlocks based on search parameter."""
        queryset = StaticBlock.objects.all().order_by("name")
        search_query = self.request.GET.get("q", "").strip()

        if search_query:
            queryset = queryset.filter(name__icontains=search_query)

        return queryset

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with tab navigation and StaticBlock."""
        ctx = super().get_context_data(**kwargs)
        static_block = getattr(self, "object", None) or self.get_static_block()

        ctx.update(
            {
                "static_block": static_block,
                "static_blocks": self.get_static_blocks_queryset(),
                "search_query": self.request.GET.get("q", ""),
                "active_tab": self.tab_name,
                "tabs": self._get_tabs(static_block),
            }
        )
        return ctx

    def _get_tabs(self, static_block: StaticBlock) -> List[Tuple[str, str]]:
        """Creates tab navigation URLs with search parameter."""
        search_query = self.request.GET.get("q", "").strip()

        data_url = reverse("lfs_manage_static_block", args=[static_block.pk])
        files_url = reverse("lfs_manage_static_block_files", args=[static_block.pk])

        # Add search parameter if present
        if search_query:
            from urllib.parse import urlencode

            query_params = urlencode({"q": search_query})
            data_url += "?" + query_params
            files_url += "?" + query_params

        return [
            ("data", data_url),
            ("files", files_url),
        ]


class StaticBlockDataView(PermissionRequiredMixin, StaticBlockTabMixin, UpdateView):
    """View for data tab of a StaticBlock."""

    model = StaticBlock
    fields = ["name", "html"]
    tab_name = "data"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Returns to the page given as ``next`` (e.g. the category whose pencil opened the block), if it is on this
        site; otherwise stays on the data tab."""
        next_url = self.request.GET.get("next", "")
        if url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={self.request.get_host()}, require_https=self.request.is_secure()
        ):
            return next_url
        return reverse("lfs_manage_static_block", kwargs={"id": self.object.pk})

    def form_valid(self, form):
        """Saves and shows success message."""
        response = super().form_valid(form)
        messages.success(self.request, _("Static block has been saved."))
        return response

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context for data tab."""
        ctx = super().get_context_data(**kwargs)
        return ctx


class StaticBlockFilesView(PermissionRequiredMixin, StaticBlockTabMixin, FormView):
    """View for files tab of a StaticBlock."""

    tab_name = "files"
    template_name = "manage/static_blocks/static_block.html"
    permission_required = "core.manage_shop"
    form_class = FileUploadForm

    def get_static_block(self) -> StaticBlock:
        """Overrides to use id from kwargs."""
        return get_object_or_404(StaticBlock, pk=self.kwargs["id"])

    def get_success_url(self) -> str:
        """Stays on the files tab."""
        return reverse("lfs_manage_static_block_files", kwargs={"id": self.kwargs["id"]})

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Handles file uploads and updates."""
        # Handle file operations (upload/update/delete)
        if "files[]" in request.FILES:
            return self._handle_file_upload(request)
        elif "update" in request.POST:
            return self._handle_file_update(request)
        elif "delete" in request.POST:
            return self._handle_file_delete(request)

        return super().post(request, *args, **kwargs)

    def _handle_file_upload(self, request: HttpRequest) -> HttpResponse:
        """Handles file upload."""
        static_block = self.get_static_block()
        for file_content in request.FILES.getlist("files[]"):
            file = File(content=static_block, title=file_content.name)
            file.file.save(file_content.name, file_content, save=True)

        self._refresh_file_positions()

        messages.success(self.request, _("Files have been uploaded successfully."))
        return HttpResponseRedirect(self.get_success_url())

    def _handle_file_update(self, request: HttpRequest) -> HttpResponse:
        """Handles file update actions."""
        self._update_files_by_keys(request)
        messages.success(self.request, _("Files have been updated successfully."))
        return HttpResponseRedirect(self.get_success_url())

    def _handle_file_delete(self, request: HttpRequest) -> HttpResponse:
        """Handles file delete actions."""
        self._delete_files_by_keys(request)
        self._refresh_file_positions()
        messages.success(self.request, _("Files have been deleted successfully."))
        return HttpResponseRedirect(self.get_success_url())

    def _refresh_file_positions(self) -> None:
        """Normalizes file positions of a StaticBlock."""
        static_block = self.get_static_block()
        for i, file in enumerate(static_block.files.all()):
            file.position = (i + 1) * 10
            file.save()

    def _delete_files_by_keys(self, request: HttpRequest) -> None:
        """Deletes the block's files named by delete-<id> keys; ids of other files are ignored."""
        files = self.get_static_block().files
        for key in request.POST.keys():
            file_id = key.removeprefix("delete-")
            if key.startswith("delete-") and file_id.isdigit():
                files.filter(pk=file_id).delete()

    def _update_files_by_keys(self, request: HttpRequest) -> None:
        """Updates the titles (title-<id>) and positions (position-<id>) of the block's files.

        Ids of other files and positions that are not whole numbers are ignored.
        """
        files = self.get_static_block().files
        for key, value in request.POST.items():
            field, _, file_id = key.partition("-")
            if field not in ("title", "position") or not file_id.isdigit():
                continue
            if field == "position":
                try:
                    value = int(value)
                except ValueError:
                    continue
            file = files.filter(pk=file_id).first()
            if file is not None:
                setattr(file, field, value)
                file.save()

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with static block."""
        ctx = super().get_context_data(**kwargs)
        static_block = self.get_static_block()
        ctx.update(
            {
                "static_block": static_block,
            }
        )
        return ctx


class StaticBlockCreateView(SuccessMessageMixin, PermissionRequiredMixin, CreateView):
    """Provides a modal form to add a new static block."""

    model = StaticBlock
    fields = ["name"]
    template_name = "manage/static_blocks/add_static_block.html"
    permission_required = "core.manage_shop"
    success_message = _("Static block has been created.")

    def form_valid(self, form) -> HttpResponse:
        """Saves the block and sends the browser to its page with HX-Redirect: the form sits in an htmx modal, which
        would otherwise follow a plain redirect and show the whole page inside the modal."""
        response = super().form_valid(form)
        return HttpResponse(headers={"HX-Redirect": response.url})

    def get_success_url(self):
        return reverse("lfs_manage_static_block", kwargs={"id": self.object.id})


class StaticBlockDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """Provides a modal form to confirm deletion of a static block."""

    template_name = "manage/static_blocks/delete_static_block.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["static_block"] = get_object_or_404(StaticBlock, pk=self.kwargs["id"])
        return context


class StaticBlockDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes static block with passed id."""

    model = StaticBlock
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    success_message = _("Static block has been deleted.")

    def get_success_url(self):
        return reverse("lfs_manage_static_blocks")


class StaticBlockPreviewView(PermissionRequiredMixin, TemplateView):
    """Displays a preview of a static block"""

    permission_required = "core.manage_shop"
    template_name = "manage/static_blocks/preview.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["static_block"] = get_object_or_404(StaticBlock, pk=self.kwargs["id"])
        return context
