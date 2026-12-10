"""The rating mails in the management: the orders due for a rating mail, and sending the mails."""

# django imports
from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.http import HttpRequest, HttpResponse
from django.utils.translation import gettext_lazy as _
from django.views.generic.base import TemplateView

# lfs imports
from lfs.manage.load_on_scroll import LoadOnScrollMixin, get_page

from .services import RatingMailService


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
        return context


class RatingMailSendView(SuccessMessageMixin, RatingMailManageView):
    """Handles sending rating mails; the page shows the orders that are still due afterwards."""

    success_message = _("Rating mails have been sent successfully.")

    def post(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        """Send the rating mails to the due orders (to the shop only in a test run)."""
        service = RatingMailService(request=request)

        # Determine if this is a test run
        is_test = request.POST.get("test") is not None
        include_bcc = request.POST.get("bcc") is not None

        # Send mails
        sent_orders = service.send_rating_mails_batch(
            list(service.get_orders_for_rating_mails()), is_test=is_test, include_bcc=include_bcc
        )

        # Prepare context for response
        context = self.get_context_data(**kwargs)
        context["display_orders_sent"] = True
        context["orders_sent"] = sent_orders

        if is_test:
            messages.info(request, _("Test mails sent to shop notification emails."))
        else:
            messages.success(request, _("Rating mails sent to {} customers.").format(len(sent_orders)))

        return self.render_to_response(context)
