=================
How To Use Celery
=================

LFS sends its e-mails during the request, with Django's mail functions. This
covers order confirmations, notifications and rating mails. If the mail server
is slow, the customer waits for it.

To send the mails in the background, use an e-mail backend that hands them to a
task queue. LFS needs no changes for that.

One way is `Celery <https://docs.celeryq.dev/>`_ with `django-celery-email
<https://pypi.org/project/django-celery-email/>`_:

#. Set up Celery for the Django project and a broker such as Redis. See `First steps with Django
   <https://docs.celeryq.dev/en/stable/django/first-steps-with-django.html>`_.

#. Install django-celery-email and add ``"djcelery_email"`` to ``INSTALLED_APPS``. Then set::

    EMAIL_BACKEND = "djcelery_email.backends.CeleryEmailBackend"
    CELERY_EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

#. Start a Celery worker next to the shop.

From then on, the shop puts every mail into the queue. The worker sends it.
