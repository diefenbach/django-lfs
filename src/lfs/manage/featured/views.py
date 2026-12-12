from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest, HttpResponseRedirect
from django.urls import reverse
from django.views.generic.base import TemplateView, View

from lfs.manage.product_lists import offered_products
from lfs.marketing import product_lists
from lfs.marketing.models import FeaturedProduct


class ManageFeaturedView(PermissionRequiredMixin, TemplateView):
    """Main view for managing featured products with two-column layout."""

    template_name = "manage/featured/featured.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: object) -> dict[str, object]:
        """The featured list, and the products offered to add to it with the filters of the request."""
        context = super().get_context_data(**kwargs)
        featured = list(FeaturedProduct.objects.select_related("product__parent").order_by("position"))
        listed = [entry.product for entry in featured]
        offered = offered_products(self.request, "featured", [product.id for product in listed])
        product_lists.add_variant_options(listed + list(offered["page"] or []))
        context.update({"featured": featured, "listed": listed, **offered})
        return context


class SaveFeaturedView(PermissionRequiredMixin, View):
    """Saves the list of featured products as a whole, as the save pill sends it: the form fields ``products`` hold the ids
    of the products in their new order. Unknown or repeated products are refused with 400 and nothing is stored."""

    permission_required = "core.manage_shop"

    def post(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        """Store the list and redirect to the page, keeping the products filter."""
        try:
            product_ids = product_lists.parse_ids(request.POST.getlist("products"))
            product_lists.save_list(FeaturedProduct.objects, product_ids)
        except product_lists.InvalidIds as error:
            return HttpResponseBadRequest(str(error))
        return _redirect_to_page()


def _redirect_to_page() -> HttpResponseRedirect:
    """Redirect to the featured page so that it shows the products with the filters and page stored in the
    session."""
    return HttpResponseRedirect(reverse("lfs_manage_featured") + "?keep-filters=1")
