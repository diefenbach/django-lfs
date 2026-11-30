"""Management command that creates the missing thumbnails of the shop, category and product images."""

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    """Creates the thumbnails that are missing in storage, in the sizes of each image field; keeps existing ones."""

    help = "Regenerate thumbnails for Shop, Category and Image models if they are missing."

    def handle(self, *args: str, **options: object) -> None:
        """Walks all shops, categories and product images and writes each missing thumbnail to the field's storage.

        An image whose original file is missing is reported on stderr and skipped, so the others are still done.
        """
        from lfs.catalog.models import Category, Image
        from lfs.core.fields import thumbs
        from lfs.core.models import Shop

        for model in [Shop, Category, Image]:
            sizes = model._meta.get_field("image").sizes
            for obj in model.objects.all():
                img_file = obj.image
                if not img_file.name:
                    continue
                if not img_file.storage.exists(img_file.name):
                    self.stderr.write("Missing %s, skipped" % img_file.name)
                    continue

                self.stdout.write("Converting %s" % img_file.name)
                for w, h in sizes:
                    split = img_file.name.rsplit(".", 1)
                    thumb_name = "%s.%sx%s.%s" % (split[0], w, h, split[1])
                    if img_file.storage.exists(thumb_name):
                        self.stdout.write("\tSize %sx%s already exists" % (w, h))
                        continue

                    thumb_content = thumbs.generate_thumb(img_file, (w, h), split[1])
                    img_file.storage.save(thumb_name, thumb_content)
                    self.stdout.write("\tSize %sx%s created" % (w, h))
