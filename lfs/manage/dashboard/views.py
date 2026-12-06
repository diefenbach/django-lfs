"""The start page of the management: what the shop manager has to do and how the shop is going."""

from django.contrib.auth.decorators import permission_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from lfs.manage.dashboard import services


@permission_required("core.manage_shop")
def dashboard(request: HttpRequest, template_name: str = "manage/dashboard/dashboard.html") -> HttpResponse:
    """Shows the dashboard. The figures come from ``lfs.manage.dashboard.services``."""
    context = {
        "todos": services.get_todos(),
        "revenue": services.get_revenue(),
        "monthly_revenue": services.get_monthly_revenue(),
        "latest_orders": services.get_latest_orders(),
        "top_products": services.get_top_products(),
    }
    return render(request, template_name, context)
