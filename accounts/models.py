from django.contrib.auth.models import AbstractUser, UserManager as DjangoUserManager
from django.db import models


class Role(models.TextChoices):
    OWNER = "owner", "Właściciel"
    EMPLOYEE = "employee", "Pracownik"


class UserManager(DjangoUserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", Role.OWNER)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    """Użytkownik CRM. Konta nie są usuwane — tylko dezaktywowane (is_active=False)."""

    role = models.CharField("rola", max_length=20, choices=Role.choices, default=Role.EMPLOYEE)

    objects = UserManager()

    class Meta:
        verbose_name = "użytkownik"
        verbose_name_plural = "użytkownicy"
        ordering = ["last_name", "first_name", "username"]

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def is_owner(self) -> bool:
        return self.is_active and self.role == Role.OWNER
