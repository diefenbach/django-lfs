"""Former module-level name of the registration form setting.

``LFS_REGISTER_FORM`` has its default in ``lfs.settings.DEFAULTS`` and is read with ``lfs_setting()``.
``REGISTER_FORM`` still works for add-ons and themes that import it; each access reads the setting anew.
"""

from lfs.settings import settings_module_getattr

__getattr__ = settings_module_getattr(__name__, {"REGISTER_FORM": "LFS_REGISTER_FORM"})
