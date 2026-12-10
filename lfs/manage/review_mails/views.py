"""The rating mails in the management: the orders due for a rating mail, and sending the mails."""

# django imports
from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic.base import TemplateView, View

# lfs imports
from lfs.manage.load_on_scroll import LoadOnScrollMixin, get_page
from lfs.order.models import Order

from .services import RatingMailService


# The session key of the orders the last sending mailed, shown once on the rating mails page.
SENT_SESSION_KEY = "lfs_rating_mails_sent"


class RatingMailManageView(PermissionRequiredMixin, LoadOnScrollMixin, TemplateView):
    """Displays the manage view for rating mails: the number of due orders and their list, whose rows load on
    scroll."""

    template_name = "manage/review_mails/review_mails.html"
    rows_template_name = "manage/review_mails/_due_orders_rows.html"
    permission_required = "core.manage_shop"

    def get_context_data(self, **kwargs: object) -> dict[str, object]:
        """Adds the requested page of the orders due for a rating mail as ``page``."""
        context = super().get_context_data(**kwargs)
        service = RatingMailService(request=self.request)
        context["page"] = get_page(self.request, service.get_orders_for_rating_mails(), 50)
        sent = self.request.session.pop(SENT_SESSION_KEY, None)
        if sent is not None:
            context["display_orders_sent"] = True
            context["orders_sent"] = Order.objects.filter(pk__in=sent).order_by("-created", "-pk")
        return context


class RatingMailSendView(PermissionRequiredMixin, View):
    """Sends the rating mails (POST only) and redirects to the rating mails page (post/redirect/get), so a refresh
    sends nothing again. The page shows the sent orders once (``SENT_SESSION_KEY``) and a message."""

    permission_required = "core.manage_shop"
    http_method_names = ["post"]

    def post(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        """Send the rating mails to the due orders (to the shop only in a test run)."""
        service = RatingMailService(request=request)
        is_test = request.POST.get("test") is not None
        include_bcc = request.POST.get("bcc") is not None

        sent_orders = service.send_rating_mails_batch(
            list(service.get_orders_for_rating_mails()), is_test=is_test, include_bcc=include_bcc
        )

        if is_test:
            message = _("Test mails sent to shop notification emails.")
        else:
            message = _("Rating mails sent to {} customers.").format(len(sent_orders))

        if request.headers.get("HX-Request") == "true":
            # In place: the result, the list of the orders still due and the button with their number.
            page_view = RatingMailManageView(request=request, kwargs={})
            context = page_view.get_context_data()
            context.update(
                display_orders_sent=True,
                orders_sent=sent_orders,
                sent_message=message,
                list_path=reverse("lfs_manage_rating_mails"),
            )
            return render(request, "manage/review_mails/_sent.html", context)

        request.session[SENT_SESSION_KEY] = [order.pk for order in sent_orders]
        if is_test:
            messages.info(request, message)
        else:
            messages.success(request, message)
        return HttpResponseRedirect(reverse("lfs_manage_rating_mails"), status=303)
