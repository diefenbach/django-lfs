from typing import Dict, List, Tuple, Any, Optional

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.forms import modelform_factory
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import pgettext_lazy
from django.views.generic import UpdateView, FormView, CreateView, DeleteView, RedirectView, TemplateView

from lfs.catalog.models import StaticBlock, File
from lfs.manage.mixins import DirectDeleteMixin, HtmxRedirectMixin
from lfs.manage.static_blocks.forms import FileUploadForm
from lfs.manage.utils import save_sorted_items, upload_title

LABELS = {"name": pgettext_lazy("manage", "Name"), "html": pgettext_lazy("manage", "HTML")}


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
    form_class = modelform_factory(StaticBlock, fields=("name", "html"), labels=LABELS)
    tab_name = "data"
    help_anchor = "static-blocks-management-data"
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
        messages.success(self.request, pgettext_lazy("manage", "Static block has been saved."))
        return response

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context for data tab."""
        ctx = super().get_context_data(**kwargs)
        return ctx


class StaticBlockFilesView(PermissionRequiredMixin, StaticBlockTabMixin, FormView):
    """View for files tab of a StaticBlock."""

    tab_name = "files"
    help_anchor = "static-blocks-management-files"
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
        elif request.POST.get("action") == "update":
            return self._handle_file_update(request)

        return super().post(request, *args, **kwargs)

    def _handle_file_upload(self, request: HttpRequest) -> HttpResponse:
        """Stores the uploaded files at the end of the list, titled readably after their names."""
        static_block = self.get_static_block()
        for file_content in request.FILES.getlist("files[]"):
            file = File(content=static_block, title=upload_title(file_content.name, 100))
            file.file.save(file_content.name, file_content, save=True)

        self._refresh_file_positions()

        messages.success(self.request, pgettext_lazy("manage", "Files have been uploaded successfully."))
        return HttpResponseRedirect(self.get_success_url())

    def _handle_file_update(self, request: HttpRequest) -> HttpResponse:
        """Deletes the marked files (once confirmed) and saves the titles, descriptions and order of the others."""
        if save_sorted_items(self.get_static_block().files.all(), request.POST, {"title": 100, "description": 100}):
            messages.success(self.request, pgettext_lazy("manage", "Files have been saved."))
        else:
            messages.error(
                self.request, pgettext_lazy("manage", "Deleting files must be confirmed. Nothing has been saved.")
            )
        return HttpResponseRedirect(self.get_success_url())

    def _refresh_file_positions(self) -> None:
        """Normalizes file positions of a StaticBlock."""
        static_block = self.get_static_block()
        for i, file in enumerate(static_block.files.all()):
            file.position = (i + 1) * 10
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


class StaticBlockCreateView(HtmxRedirectMixin, SuccessMessageMixin, PermissionRequiredMixin, CreateView):
    """Provides a modal form to add a new static block."""

    model = StaticBlock
    form_class = modelform_factory(StaticBlock, fields=("name",), labels=LABELS)
    template_name = "manage/static_blocks/add_static_block.html"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Static block has been added.")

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
    success_message = pgettext_lazy("manage", "Static block has been deleted.")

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
