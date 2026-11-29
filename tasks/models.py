from django.conf import settings
from django.db import models
from django.db.models import Q

from clients.models import Client


class TaskQuerySet(models.QuerySet):
    def visible_to(self, user):
        """Właściciel — wszystkie; pracownik — swoje (przypisane lub utworzone) i dotyczące jego klientów."""
        if not user.is_authenticated or not user.is_active:
            return self.none()
        if user.is_owner:
            return self.all()
        return self.filter(Q(assigned_to=user) | Q(created_by=user) | Q(client__in=Client.objects.visible_to(user)))

    def open(self):
        return self.filter(status__in=Task.OPEN_STATUSES)


class Task(models.Model):
    """Zadanie ad hoc z terminem, np. „Odpowiedzieć na wezwanie US”."""

    class Status(models.TextChoices):
        TODO = "todo", "do zrobienia"
        IN_PROGRESS = "in_progress", "w toku"
        DONE = "done", "zrobione"
        CANCELLED = "cancelled", "anulowane"

    OPEN_STATUSES = (Status.TODO, Status.IN_PROGRESS)

    title = models.CharField("zadanie", max_length=200)
    description = models.TextField("opis", blank=True)
    due_date = models.DateField("termin", db_index=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="przypisane do", on_delete=models.PROTECT,
                                    related_name="tasks")
    client = models.ForeignKey(Client, verbose_name="klient", null=True, blank=True, on_delete=models.PROTECT,
                               related_name="tasks")
    status = models.CharField("status", max_length=15, choices=Status.choices, default=Status.TODO)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="utworzył(a)", on_delete=models.PROTECT,
                                   related_name="+")
    done_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="wykonał(a)", null=True, blank=True,
                                on_delete=models.PROTECT, related_name="+")
    done_at = models.DateTimeField("wykonano", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TaskQuerySet.as_manager()

    class Meta:
        verbose_name = "zadanie"
        verbose_name_plural = "zadania"
        ordering = ["due_date", "id"]

    def __str__(self):
        return self.title

    @property
    def is_open(self) -> bool:
        return self.status in self.OPEN_STATUSES
