"""Scaling of uploaded images for their thumbnails."""

from PIL import Image


def scale_to_max_size(image, max_width, max_height):
    """Returns an image, that isn't bigger than max_width and max_height.

    That means one side is exactly given value and the other is smaller. In
    other words the image fits at any rate in the given box max_width x
    max_height.
    """
    # resize proportinal
    width, height = image.size

    # The ratios between the wanted and the actual width and height.

    prop_width = float(max_width) / width
    prop_height = float(max_height) / height

    # The smaller ratio applies to both sides, so that the other side is at most as long as wanted.

    if prop_height < prop_width:
        width = int(prop_height * width)
        image = image.resize((width, max_height), Image.LANCZOS)
    else:
        height = int(prop_width * height)
        image = image.resize((max_width, height), Image.LANCZOS)

    return image
