from django import forms
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _


class LFSImageInput(forms.FileInput):
    """A custom image widget which displays the current image."""

    def render(self, name, value, attrs=None, renderer=None):
        output = super(LFSImageInput, self).render(name, value, attrs=None, renderer=None)

        if value and hasattr(value, "url_60x60"):
            output += format_html('<div><img src="{}" /></div>', value.url_60x60)
        elif value and hasattr(value, "url"):
            output += format_html('<div><img src="{}" /></div>', value.url)

        if value:
            output += format_html(
                '<div><input type="checkbox" name="delete_image" id="id_delete_image" /> '
                '<label for="delete_image">{}</label></div>',
                _("Delete image"),
            )

        return output
