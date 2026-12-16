from typing import Any, Dict
import logging

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib import messages
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.translation import npgettext, pgettext, pgettext_lazy
from django.views.generic import TemplateView, View

from lfs.catalog.models import Image
from lfs.manage.images.usages import image_usages
from lfs.manage.load_on_scroll import LIST_PAGE_SIZE, LoadOnScrollMixin, get_page, is_rows_request

logger = logging.getLogger(__name__)


class ImagesListView(PermissionRequiredMixin, LoadOnScrollMixin, TemplateView):
    """Display the images of the library, newest first, filtered by a search; the images load on scroll. Each image
    can be marked for deletion; saving opens the delete dialog (DeleteImagesConfirmView). Below the list images are
    uploaded (AddImagesView)."""

    permission_required = "core.manage_shop"
    template_name = "manage/images/images.html"
    rows_template_name = "manage/images/_image_cards.html"
    help_anchor = "global-images-management"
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
        """Answer the search (an htmx request without a page) with the list only, of which it takes the images and
        their number."""
        if self.request.headers.get("HX-Request") and not is_rows_request(self.request):
            return HttpResponse(render_to_string("manage/images/_list.html", context, request=self.request))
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
    """The delete dialog for the images marked on the list (``images``, ids of library images): their number and the
    texts that still show them (lfs.manage.images.usages)."""

    permission_required = "core.manage_shop"
    http_method_names = ["get"]

    def get(self, request: HttpRequest) -> HttpResponse:
        """Return the dialog for the large modal."""
        image_ids = [i for i in request.GET.getlist("images") if i.isdigit()]
        images = list(Image.objects.filter(pk__in=image_ids, content_id=None))
        context = {
            "selected_image_ids": [image.pk for image in images],
            "selected_count": len(images),
            "usages": image_usages(images),
        }
        return HttpResponse(render_to_string("manage/images/delete_images_confirm.html", context, request=request))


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
    """Upload images into the library (the form below the list) and go back to the list."""

    permission_required = "core.manage_shop"
    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        """Store each uploaded file as a library image. A file that cannot be saved (e.g. no image) is logged with its
        traceback and named in an error message; the others are stored."""
        added = 0
        for file_content in request.FILES.getlist("files[]"):
            image = Image(title=file_content.name)
            try:
                image.image.save(file_content.name, file_content, save=True)
            except Exception:
                image.delete()
                logger.exception("Upload of image %s failed", file_content.name)
                messages.error(
                    request,
                    pgettext("manage", "The image %(name)s could not be saved.") % {"name": file_content.name},
                )
            else:
                added += 1

        if added:
            messages.success(request, pgettext("manage", "Images have been added."))
        elif not request.FILES.getlist("files[]"):
            messages.warning(request, pgettext("manage", "Please select at least one image file."))
        return HttpResponseRedirect(reverse("lfs_manage_images_list"))
