"""Authentication backend that lets customers log in with their e-mail address."""

from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.models import User
from django.http import HttpRequest


class EmailBackend(ModelBackend):
    """Authenticate against email addresses, in any case.

    Of several users with the address (older shops have some, in different case), the one whose password matches
    logs in. Deactivated users are refused, as by Django's ModelBackend.
    """

    def authenticate(
        self, request: HttpRequest | None, username: str | None = None, password: str | None = None, **kwargs: object
    ) -> User | None:
        """Returns the active user with the e-mail ``username`` (any case) and the password, or None."""
        if not username or password is None:
            return None
        for user in User.objects.filter(email__iexact=username).order_by("pk"):
            if user.check_password(password) and self.user_can_authenticate(user):
                return user
        return None
