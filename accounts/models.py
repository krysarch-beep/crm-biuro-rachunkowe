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


class AbsenceQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_cancelled=False)

    def covering(self, day):
        return self.active().filter(start__lte=day, end__gte=day)


class Absence(models.Model):
    """Nieobecność pracownika. Terminy nieobecnego pokazują się w tym czasie u zastępcy klienta."""

    user = models.ForeignKey(User, verbose_name="pracownik", on_delete=models.PROTECT, related_name="absences")
    start = models.DateField("od")
    end = models.DateField("do")
    note = models.CharField("uwagi", max_length=200, blank=True)
    is_cancelled = models.BooleanField("odwołana", default=False)
    created_by = models.ForeignKey(User, verbose_name="wpisał(a)", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    objects = AbsenceQuerySet.as_manager()

    class Meta:
        verbose_name = "nieobecność"
        verbose_name_plural = "nieobecności"
        ordering = ["-start"]

    def __str__(self):
        return f"{self.user}: {self.start:%d.%m.%Y}–{self.end:%d.%m.%Y}"

    def covers(self, day) -> bool:
        return not self.is_cancelled and self.start <= day <= self.end
