from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Household member. Custom from day one so fields can be added later."""

    def __str__(self):
        return self.get_full_name() or self.username
