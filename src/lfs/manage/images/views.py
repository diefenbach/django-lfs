from typing import Dict, List, Tuple, Any, Optional
import logging

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib import messages
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect, JsonResponse
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.translation import npgettext, pgettext_lazy
from django.views.generic import TemplateView, View

from lfs.catalog.models import Image
from lfs.manage.load_on_scroll import LIST_PAGE_SIZE, LoadOnScrollMixin, get_page, is_rows_request

logger = logging.getLogger(__name__)


class ImagesTabMixin:
    """Mixin for tab navigation in Images views."""

    template_name = "manage/images/images.html"
    tab_name: Optional[str] = None

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Add tab navigation context."""
        ctx = super().get_context_data(**kwargs)

        ctx.update(
            {
                "tabs": self._get_tabs(),
                "active_tab": self.tab_name or "list",
                "search_query": self.request.GET.get("q", ""),
            }
        )

        return ctx

    def _get_tabs(self) -> List[Tuple[str, str]]:
        """Creates tab navigation URLs with search parameter."""
        search_query = self.request.GET.get("q", "").strip()

        # Add search parameter if present
        if search_query:
            from urllib.parse import urlencode

            query_params = urlencode({"q": search_query})
        else:
            query_params = ""

        tabs = [
            ("list", reverse("lfs_manage_images_list") + (f"?{query_params}" if query_params else "")),
            ("upload", reverse("lfs_manage_images_upload") + (f"?{query_params}" if query_params else "")),
        ]

        return tabs


class ImagesListView(PermissionRequiredMixin, LoadOnScrollMixin, ImagesTabMixin, TemplateView):
    """Display the images of the library, newest first, filtered by a search; the images load on scroll."""

    permission_required = "core.manage_shop"
    template_name = "manage/images/images.html"
    rows_template_name = "manage/images/tabs/_image_cards.html"
    tab_name = "list"
    help_anchor = "global-images-management-list"
    paginate_by = LIST_PAGE_SIZE

    def get_queryset(self):
        """Get filtered queryset based on search query."""
        query = self.request.GET.get("q", "")
        if query:
            return Image.objects.filter(content_id=None, title__istartswith=query).order_by("-id")
        return Image.objects.filter(content_id=None).order_by("-id")

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Add the page of images and the search to context."""
        context = super().get_context_data(**kwargs)
        images_page = get_page(self.request, self.get_queryset(), self.paginate_by)
        context.update(
            {
                "images": images_page.object_list,
                "images_page": images_page,
                "query": self.request.GET.get("q", ""),
            }
        )
        return context

    def render_to_response(self, context, **response_kwargs):
        """Answer the search (an htmx request without a page) with the list tab only, of which it takes the images
        and their number."""
        if self.request.headers.get("HX-Request") and not is_rows_request(self.request):
            return HttpResponse(render_to_string("manage/images/tabs/_list.html", context, request=self.request))
        return super().render_to_response(context, **response_kwargs)


class ImagePreviewView(PermissionRequiredMixin, View):
    """HTMX view for image preview modal."""

    permission_required = "core.manage_shop"
    http_method_names = ["get"]

    def get(self, request: HttpRequest, image_id: int) -> HttpResponse:
        """Return image preview modal content."""
        try:
            image = Image.objects.get(pk=image_id, content_id=None)
        except Image.DoesNotExist:
            context = {
                "error": pgettext_lazy("manage", "Image not found"),
            }
        else:
            context = {
                "image": image,
            }

        # Update modal title
        modal_title = (
            pgettext_lazy("manage", "Image Preview") if "image" in context else pgettext_lazy("manage", "Error")
        )

        html = render_to_string("manage/images/image_preview_modal.html", context, request=request)

        # Return both modal content and title update
        return HttpResponse(f'<div id="modal-title-lg" hx-swap-oob="true">{modal_title}</div>' + html)


class DeleteImagesConfirmView(PermissionRequiredMixin, View):
    """Show delete confirmation modal for selected images."""

    permission_required = "core.manage_shop"
    http_method_names = ["get"]

    def get(self, request: HttpRequest) -> HttpResponse:
        """Return delete confirmation modal content."""
        selected_image_ids = request.GET.getlist("images")
        selected_count = len(selected_image_ids)

        context = {
            "selected_image_ids": selected_image_ids,
            "selected_count": selected_count,
        }

        html = render_to_string("manage/images/delete_images_confirm.html", context, request=request)
        return HttpResponse(html)


class DeleteImagesView(PermissionRequiredMixin, View):
    """Delete selected images."""

    permission_required = "core.manage_shop"
    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        """Delete images specified in POST data."""
        image_ids = [i for i in request.POST.getlist("images") if i.isdigit()]
        # Only library images: product images are managed with their product.
        images = Image.objects.filter(pk__in=image_ids, content_id=None)
        deleted_count = images.count()

        if deleted_count > 0:
            images.delete()

            # Add success message
            message = npgettext(
                "manage",
                "%(count)d image has been successfully deleted.",
                "%(count)d images have been successfully deleted.",
                deleted_count,
            ) % {"count": deleted_count}

            messages.success(request, message)
        else:
            messages.warning(request, pgettext_lazy("manage", "No images were selected for deletion."))

        return HttpResponseRedirect(reverse("lfs_manage_images_list"))


class AddImagesView(PermissionRequiredMixin, View):
    """Handle image uploads via AJAX."""

    permission_required = "core.manage_shop"
    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> JsonResponse:
        """Store each uploaded file as a library image. A file that cannot be saved is logged with its traceback
        and reported to the browser with a generic message only."""
        results = []

        for file_content in request.FILES.getlist("files[]"):
            image = Image(title=file_content.name)
            try:
                image.image.save(file_content.name, file_content, save=True)
                results.append(
                    {"name": file_content.name, "type": "image/jpeg", "size": file_content.size, "success": True}
                )
            except Exception:
                image.delete()
                logger.exception("Upload of image %s failed", file_content.name)
                results.append(
                    {
                        "name": file_content.name,
                        "error": str(pgettext_lazy("manage", "The image could not be saved.")),
                        "success": False,
                    }
                )

        return JsonResponse({"results": results})


class ImagesUploadView(PermissionRequiredMixin, ImagesTabMixin, TemplateView):
    """Display images upload interface."""

    permission_required = "core.manage_shop"
    template_name = "manage/images/images.html"
    tab_name = "upload"
    help_anchor = "global-images-management-upload"
