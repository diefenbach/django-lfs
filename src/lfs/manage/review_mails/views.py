"""The rating mails in the management: the orders due for a rating mail, and sending the mails."""

# django imports
from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db.models import OuterRef, QuerySet, Subquery
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import pgettext_lazy
from django.views.generic.base import TemplateView, View
from reviews.models import Review

# lfs imports
from lfs.manage.list_ordering import ListOrdering, SetListOrderingView
from lfs.manage.load_on_scroll import LIST_PAGE_SIZE, LoadOnScrollMixin, get_page
from lfs.marketing.models import OrderRatingMail
from lfs.marketing.utils import get_orders_waiting_for_rating_mail
from lfs.order.models import Order
from lfs.manage.order_states import order_states

from .services import RatingMailService


# The session key of the orders the last sending mailed, shown once on the rating mails page.
SENT_SESSION_KEY = "lfs_rating_mails_sent"

# The columns the list of sent rating mails can be ordered by; the last sent mail comes first. The orders waiting for
# a mail keep their order: the first due comes first, as the send button mails them.
SENT_MAIL_ORDERING = ListOrdering(
    "rating-mail",
    {
        "send_date": "send_date",
        "number": "order__number",
        "created": "order__created",
        "customer": "order__customer_lastname",
        "email": "order__customer_email",
        "price": "order__price",
    },
    default="send_date",
)


def sent_rating_mails() -> QuerySet[OrderRatingMail]:
    """The rating mails sent, the newest first, each with its order and ``review_id``: the first review the order's
    customer (by e-mail address) wrote since the mail, None if there is none."""
    reviews = Review.objects.filter(
        user_email__iexact=OuterRef("order__customer_email"), creation_date__gte=OuterRef("send_date")
    ).exclude(user_email="")
    return (
        OrderRatingMail.objects.select_related("order")
        .annotate(review_id=Subquery(reviews.order_by("creation_date").values("pk")[:1]))
        .order_by("-send_date", "-pk")
    )


class RatingMailManageView(PermissionRequiredMixin, LoadOnScrollMixin, TemplateView):
    """Displays the manage view for rating mails: the number of due orders and their list, whose rows load on
    scroll."""

    template_name = "manage/review_mails/review_mails.html"
    permission_required = "core.manage_shop"

    @property
    def tab(self) -> str:
        """The open tab: "waiting" (the default) or "sent" (``?tab=sent``)."""
        return "sent" if self.request.GET.get("tab") == "sent" else "waiting"

    @property
    def rows_template_name(self) -> str:  # type: ignore[override]
        """The rows of the open tab's list."""
        return f"manage/review_mails/_{'sent_mails' if self.tab == 'sent' else 'waiting_orders'}_rows.html"

    def get_context_data(self, **kwargs: object) -> dict[str, object]:
        """Adds the open ``tab``, the requested page of its list as ``page`` (the sent mails in the chosen order,
        ``ordering`` and ``ordering_order``, or the orders waiting for a mail, due or not yet), the number of due
        orders (for the send button) as ``due_count``, and ``now``, which tells the due orders from the others; for
        the settings card the ``shop`` and the names of its ``rating_mail_states`` as ``rating_mail_state_names``."""
        context = super().get_context_data(**kwargs)
        service = RatingMailService(request=self.request)
        context["tab"] = self.tab
        context["due_count"] = service.get_orders_for_rating_mails().count()
        if self.tab == "sent":
            listed = SENT_MAIL_ORDERING.apply(sent_rating_mails(), self.request.session)
            context.update(SENT_MAIL_ORDERING.context(self.request.session))
        else:
            listed = get_orders_waiting_for_rating_mail(service.shop)
        context["page"] = get_page(self.request, listed, LIST_PAGE_SIZE)
        context["now"] = timezone.now()
        context["shop"] = service.shop
        context["rating_mail_state_names"] = [
            str(name) for state, name in order_states() if state in service.shop.rating_mail_states
        ]
        sent = self.request.session.pop(SENT_SESSION_KEY, None)
        if sent is not None:
            context["display_orders_sent"] = True
            context["orders_sent"] = Order.objects.filter(pk__in=sent).order_by("-created", "-pk")
        return context


class RatingMailSendView(PermissionRequiredMixin, View):
    """Sends the rating mails (POST only) and redirects to the rating mails page (post/redirect/get), so a refresh
    sends nothing again. The page shows the sent orders once (``SENT_SESSION_KEY``) and a message, a warning when
    mails could not be sent (their orders stay due)."""

    permission_required = "core.manage_shop"
    http_method_names = ["post"]

    def post(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        """Send the rating mails to the due orders (to the shop only in a test run)."""
        service = RatingMailService(request=request)
        is_test = request.POST.get("test") is not None
        include_bcc = request.POST.get("bcc") is not None

        due_orders = list(service.get_orders_for_rating_mails())
        sent_orders, failed = service.send_rating_mails_batch(due_orders, is_test=is_test, include_bcc=include_bcc)

        if is_test and failed:
            message = pgettext_lazy(
                "manage", "Test mails sent to shop notification emails. {failed} could not be sent."
            ).format(failed=failed)
        elif is_test:
            message = pgettext_lazy("manage", "Test mails sent to shop notification emails.")
        elif failed:
            message = pgettext_lazy(
                "manage", "Rating mails sent to {sent} customers. {failed} could not be sent and stay due."
            ).format(sent=len(sent_orders), failed=failed)
        else:
            message = pgettext_lazy("manage", "Rating mails sent to {} customers.").format(len(sent_orders))

        if request.headers.get("HX-Request") == "true":
            # In place: the result, the list of the orders still due and the button with their number.
            page_view = RatingMailManageView(request=request, kwargs={})
            context = page_view.get_context_data()
            context.update(
                display_orders_sent=True,
                orders_sent=sent_orders,
                sent_message=message,
                sent_warning=bool(failed),
                list_path=reverse("lfs_manage_rating_mails"),
            )
            return render(request, "manage/review_mails/_sent.html", context)

        request.session[SENT_SESSION_KEY] = [order.pk for order in sent_orders]
        if failed:
            messages.warning(request, message)
        elif is_test:
            messages.info(request, message)
        else:
            messages.success(request, message)
        return HttpResponseRedirect(reverse("lfs_manage_rating_mails"), status=303)


class SetRatingMailOrderingView(SetListOrderingView):
    """Orders the list of sent rating mails by a column."""

    list_ordering = SENT_MAIL_ORDERING
    list_url_name = "lfs_manage_rating_mails"

    def get_redirect_url(self, *args: object, **kwargs: object) -> str:
        """Back to the tab of the sent mails."""
        return f"{super().get_redirect_url(*args, **kwargs)}?tab=sent"
