from typing import Dict, List, Tuple, Any, Optional

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect, Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import pgettext_lazy
from django.views.generic import UpdateView, CreateView, DeleteView, RedirectView, TemplateView

from lfs.caching.utils import lfs_get_object_or_404
from lfs.manage.mixins import DirectDeleteMixin, HtmxRedirectMixin
from lfs.manage.pages.forms import PageAddForm, PageForm
from lfs.manage.forms import seo_form
from lfs.manage.portlets.views import PortletsInlineView
from lfs.page.models import Page


class ManagePagesView(PermissionRequiredMixin, RedirectView):
    """Dispatches to the first page or, without one, to the page that says there are none."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args: Any, **kwargs: Any) -> str:
        """Return the first page by title, or the empty page that offers to add one.

        The root page does not count: it only holds the portlets of all pages.
        """
        page = Page.objects.exclude(slug="").order_by("title").first()
        if page is None:
            return reverse("lfs_manage_no_pages")
        return reverse("lfs_manage_page", kwargs={"id": page.id})


class NoPagesView(PermissionRequiredMixin, TemplateView):
    """Displays that no pages exist yet and offers to add one."""

    template_name = "manage/pages/no_pages.html"
    permission_required = "core.manage_shop"


class PageTabMixin:
    """Mixin for tab navigation in Page views."""

    template_name = "manage/pages/page.html"
    tab_name: Optional[str] = None

    def get_page(self) -> Page:
        """Gets the Page object."""
        return get_object_or_404(Page, pk=self.kwargs["id"])

    def get_pages_queryset(self):
        """Returns the pages of the list, filtered by the search parameter; the root page is listed apart."""
        queryset = Page.objects.exclude(slug="").order_by("title")
        search_query = self.request.GET.get("q", "").strip()

        if search_query:
            queryset = queryset.filter(title__icontains=search_query)

        return queryset

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with tab navigation and Page."""
        ctx = super().get_context_data(**kwargs)
        page = getattr(self, "object", None) or self.get_page()

        ctx.update(
            {
                "page": page,
                "active_tab": self.tab_name,
                "tabs": self._get_tabs(page),
                **self._get_navigation_context(page),
            }
        )
        return ctx

    def _get_tabs(self, page: Page) -> List[Tuple[str, str]]:
        """Creates tab navigation URLs with search parameter."""
        search_query = self.request.GET.get("q", "").strip()

        portlets_url = reverse("lfs_manage_page_portlets", args=[page.pk])

        # Add search parameter if present
        if search_query:
            from urllib.parse import urlencode

            query_params = urlencode({"q": search_query})
            portlets_url += "?" + query_params

        tabs = []

        # The root page has only the portlets tab
        if page.is_root:
            tabs.append(("portlets", portlets_url))
        else:
            # For other pages, show data, seo, and portlets tabs
            data_url = reverse("lfs_manage_page", args=[page.pk])
            seo_url = reverse("lfs_manage_page_seo", args=[page.pk])

            if search_query:
                from urllib.parse import urlencode

                query_params = urlencode({"q": search_query})
                data_url += "?" + query_params
                seo_url += "?" + query_params

            tabs.extend(
                [
                    ("data", data_url),
                    ("seo", seo_url),
                    ("portlets", portlets_url),
                ]
            )

        return tabs

    def _get_navigation_context(self, page: Page) -> Dict[str, Any]:
        """Returns navigation context data; ``root`` is None in a shop without root page."""
        return {
            "root": Page.get_root(),
            "page": page,
            "pages": self.get_pages_queryset(),
            "search_query": self.request.GET.get("q", ""),
        }


class PageDataView(PermissionRequiredMixin, PageTabMixin, UpdateView):
    """View for data tab of a Page."""

    model = Page
    form_class = PageForm
    tab_name = "data"
    help_anchor = "pages-management-data"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Redirects root page to portlets tab."""
        if self.get_page().is_root:
            return HttpResponseRedirect(reverse("lfs_manage_page_portlets", kwargs={"id": self.kwargs["id"]}))
        return super().get(request, *args, **kwargs)

    def get_success_url(self) -> str:
        """Stays on the data tab after successful save."""
        return reverse("lfs_manage_page", kwargs={"id": self.object.pk})

    def form_valid(self, form):
        """Saves and shows success message."""
        # Handle file deletion if checkbox is checked
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "Page has been saved."))
        return response


class PageSEOView(PermissionRequiredMixin, PageTabMixin, UpdateView):
    """View for SEO tab of a Page."""

    model = Page
    form_class = seo_form(Page)
    tab_name = "seo"
    help_anchor = "pages-management-seo"
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"

    def get_success_url(self) -> str:
        """Stays on the SEO tab after successful save."""
        return reverse("lfs_manage_page_seo", kwargs={"id": self.object.pk})

    def form_valid(self, form):
        """Saves and shows success message."""
        response = super().form_valid(form)
        messages.success(self.request, pgettext_lazy("manage", "SEO data has been saved."))
        return response

    def get(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Prevents access to root page SEO."""
        if self.get_page().is_root:
            return HttpResponseForbidden()
        return super().get(request, *args, **kwargs)

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        """Prevents access to root page SEO."""
        if self.get_page().is_root:
            return HttpResponseForbidden()
        return super().post(request, *args, **kwargs)


class PagePortletsView(PermissionRequiredMixin, PageTabMixin, TemplateView):
    """View for portlets tab of a Page."""

    tab_name = "portlets"
    help_anchor = "pages-management-portlets"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        """Extends context with portlets."""
        ctx = super().get_context_data(**kwargs)
        page = self.get_page()
        ctx["portlets"] = PortletsInlineView().get(self.request, page)
        return ctx


class PageCreateView(HtmxRedirectMixin, SuccessMessageMixin, PermissionRequiredMixin, CreateView):
    """Provides a form to add a new page."""

    model = Page
    form_class = PageAddForm
    template_name = "manage/pages/add_page.html"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Page has been added.")

    def get_success_url(self):
        return reverse("lfs_manage_page", kwargs={"id": self.object.id})

    def form_valid(self, form):
        """Saves the page."""
        response = super().form_valid(form)
        return response


class PageDeleteConfirmView(PermissionRequiredMixin, TemplateView):
    """Provides a modal form to confirm deletion of a page."""

    template_name = "manage/pages/delete_page.html"
    permission_required = "core.manage_shop"

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        """Refuses the root page, which cannot be deleted."""
        if get_object_or_404(Page, pk=self.kwargs["id"]).is_root:
            return HttpResponseForbidden()
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["page"] = get_object_or_404(Page, pk=self.kwargs["id"])
        return context


class PageDeleteView(DirectDeleteMixin, SuccessMessageMixin, PermissionRequiredMixin, DeleteView):
    """Deletes page with passed id."""

    model = Page
    pk_url_kwarg = "id"
    permission_required = "core.manage_shop"
    success_message = pgettext_lazy("manage", "Page has been deleted.")

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        """Refuses the root page, which holds the portlets of all pages and cannot be deleted."""
        if self.get_object().is_root:
            return HttpResponseForbidden()
        return super().post(request, *args, **kwargs)

    def get_success_url(self):
        return reverse("lfs_manage_pages")


class PageViewByIDView(PermissionRequiredMixin, RedirectView):
    """Displays page with passed id."""

    permission_required = "core.manage_shop"

    def get_redirect_url(self, *args, **kwargs):
        page = lfs_get_object_or_404(Page, pk=self.kwargs["id"])
        if page.is_root:
            raise Http404()
        return reverse("lfs_page_view", kwargs={"slug": page.slug})
