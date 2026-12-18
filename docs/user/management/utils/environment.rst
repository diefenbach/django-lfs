===========
Environment
===========

.. image:: /images/manage_environment.png
   :alt: The environment page

"System" > "Environment" shows what the shop runs on. This helps to report a problem or to check an update.

The four tiles at the top show the versions of LFS, Django and Python. The fourth tile shows the database and the
version of its server.

Below, the installed apps are listed in three groups, each sorted by name:

LFS extensions
    The LFS add-ons, such as ``lfs_paypal``.

Apps in project
    Apps whose code lives in the shop's project instead of an installed package. They show "in project" instead of
    a version.

Other packages
    Every other installed app.

Each app shows the package that provides it and the package's version, e.g. ``lfs-paypal`` for ``lfs_paypal``.

"Copy for support" copies all of this as plain text to the clipboard. Paste it into a support request or an issue.
