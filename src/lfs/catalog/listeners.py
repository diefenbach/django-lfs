import os

from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.db.models.signals import pre_delete
from django.dispatch import receiver
from django.utils import timezone

from lfs.catalog.models import BackInStockSubscription, File, Product, Property
from lfs.catalog.models import Image
from lfs.catalog.models import ProductAttachment
from lfs.catalog.models import PropertyGroup
from lfs.catalog.models import ProductPropertyValue
from lfs.catalog.models import PropertyOption
from lfs.catalog.models import GroupsPropertiesRelation
from lfs.catalog.settings import PROPERTY_VALUE_TYPE_FILTER
from lfs.catalog.settings import THUMBNAIL_SIZES
from lfs.settings import lfs_setting
from lfs.core.signals import property_type_changed
from lfs.core.signals import product_removed_property_group
from lfs.core.utils import get_default_shop
from lfs.mail.utils import send_back_in_stock_mail


@receiver(pre_delete, sender=PropertyOption)
def property_option_deleted_listener(sender, instance, **kwargs):
    """
    This is called before a PropertyOption is deleted.

    Deletes all property values that have the PropertyOption (passed by
    instance) selected which is about to be deleted.
    """
    prop = instance.property
    ProductPropertyValue.objects.filter(property=prop, value=str(instance.id)).delete()


@receiver(pre_delete, sender=PropertyGroup)
def property_group_deleted_listener(sender, instance, **kwargs):
    """
    This is called before a PropertyGroup is deleted.

    Deletes all ProductPropertyValue which are assigned to products and
    properties of the PropertyGroup which is about to be deleted.
    """
    ProductPropertyValue.objects.filter(property_group=instance).delete()


@receiver(pre_delete, sender=GroupsPropertiesRelation)
def property_removed_from_property_group_listener(sender, instance, **kwargs):
    """
    This is called before a GroupsPropertiesRelation is deleted, in other
    words when a Property is removed from a PropertyGroup.

    Deletes all ProductPropertyValue which are assigned to the property and
    the property group from which the property is about to be removed.
    """
    ProductPropertyValue.objects.filter(property_group=instance.group, property=instance.property).delete()


@receiver(product_removed_property_group)
def product_removed_from_property_group_listener(sender, **kwargs):
    """
    This is called when a product is removed from a property group.

    Deletes all ProductPropertyValue for this product and the properties which
    belong to this property group.
    """
    property_group = sender
    product = kwargs.get("product")

    ProductPropertyValue.objects.filter(product=product, property_group=property_group).delete()


@receiver(post_save, sender=Property)
def property_changed_to_not_filterable_listener(sender, instance, created, **kwargs):
    """
    This is called when a property that was filterable is set to not filterable

    Deletes all ProductPropertyValue for this property
    """
    if not instance.filterable:
        ProductPropertyValue.objects.filter(property=instance, type=PROPERTY_VALUE_TYPE_FILTER).delete()


@receiver(property_type_changed)
def property_type_changed_listener(sender, **kwargs):
    """
    This is called after the type of a property has been changed.

    Deletes all ProductPropertyValue which are assigned to the property.
    """
    ProductPropertyValue.objects.filter(property=sender).delete()


@receiver(post_delete, sender=Image)
def delete_image_files(sender, **kwargs):
    """
    Deletes Image files on file system after an Image object has been deleted.
    """
    if lfs_setting("LFS_DELETE_IMAGES"):
        image = kwargs.get("instance")
        try:
            path = image.image.path
        except ValueError:
            pass
        else:
            try:
                os.remove(path)
            except OSError:
                pass
            base, ext = os.path.splitext(path)
            for width, height in THUMBNAIL_SIZES:
                try:
                    os.remove("%s.%sx%s%s" % (base, width, height, ext))
                except OSError:
                    continue


@receiver(post_delete, sender=ProductAttachment)
@receiver(post_delete, sender=File)
def delete_file_files(sender, **kwargs):
    """
    Deletes File files on file system after an File object has been deleted.
    """
    if lfs_setting("LFS_DELETE_FILES"):
        file = kwargs.get("instance")
        try:
            path = file.file.path
        except ValueError:
            pass
        else:
            try:
                os.remove(path)
            except OSError:
                pass


def notify_back_in_stock(product_ids: list[int]) -> None:
    """Sends the back-in-stock mail to every confirmed, not yet notified subscription of these products that are now
    active and deliverable, and marks the subscriptions whose mail went out as notified (they get no further mail);
    one the mail server refused waits for the next save. Nothing is sent while the shop's back-in-stock notifications are off.

    The products are read again from the database: the saved instance may hold an F() expression as stock amount
    (``Product.decrease_stock_amount``), and a variant's deliverability depends on its parent.
    """
    if not get_default_shop().back_in_stock_notifications:
        return
    deliverable: dict[int, bool] = {}
    subscriptions = BackInStockSubscription.objects.filter(
        product_id__in=product_ids, confirmed__isnull=False, notified__isnull=True
    )
    for subscription in subscriptions.select_related("product").order_by("pk"):
        if subscription.product_id not in deliverable:
            product = Product.objects.get(pk=subscription.product_id)
            deliverable[product.pk] = product.is_active() and product.is_deliverable()
        if deliverable[subscription.product_id] and send_back_in_stock_mail(subscription):
            subscription.notified = timezone.now()
            subscription.save(update_fields=["notified"])


@receiver(post_save, sender=Product)
def product_saved_back_in_stock_listener(sender: type[Product], instance: Product, **kwargs: object) -> None:
    """Checks the saved product and, for a product with variants, its variants (whose deliverability follows the
    parent's) for back-in-stock mails, once the transaction is committed: a rolled back save sends nothing."""
    product_ids = [instance.pk]
    if instance.is_product_with_variants():
        product_ids += list(Product.objects.filter(parent_id=instance.pk).values_list("pk", flat=True))
    waiting = BackInStockSubscription.objects.filter(
        product_id__in=product_ids, confirmed__isnull=False, notified__isnull=True
    )
    if waiting.exists():
        transaction.on_commit(lambda: notify_back_in_stock(product_ids))
