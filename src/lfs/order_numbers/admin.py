"""Django admin for the order number generator."""

from django.contrib import admin

from lfs.order_numbers.models import OrderNumberGenerator


@admin.register(OrderNumberGenerator)
class OrderNumberGeneratorAdmin(admin.ModelAdmin):
    """Lists the last number and the format."""

    list_display = ["last", "format"]
