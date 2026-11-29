from django.conf import settings
from django.db import models


class AuditEntry(models.Model):
    """Wpis dziennika zmian: kto, kiedy, co zmienił. Wpisów nie edytuje się ani nie usuwa."""

    class Action(models.TextChoices):
        CREATE = "create", "Utworzenie"
        UPDATE = "update", "Zmiana"
        ARCHIVE = "archive", "Archiwizacja"
        IMPORT = "import", "Import"
        OTHER = "other", "Inne"

    created_at = models.DateTimeField("kiedy", auto_now_add=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="kto", null=True, blank=True,
        on_delete=models.PROTECT, related_name="audit_entries",
    )
    action = models.CharField("czynność", max_length=20, choices=Action.choices)
    object_type = models.CharField("rodzaj obiektu", max_length=100)
    object_id = models.CharField("identyfikator obiektu", max_length=50, blank=True)
    object_repr = models.CharField("obiekt", max_length=300)
    # Klient, którego dotyczy zmiana — do zakładki „Historia zmian” na karcie klienta.
    client = models.ForeignKey(
        "clients.Client", verbose_name="klient", null=True, blank=True,
        on_delete=models.PROTECT, related_name="audit_entries",
    )
    # {"Etykieta pola": ["stara wartość", "nowa wartość"], ...}
    changes = models.JSONField("zmiany", default=dict, blank=True)
    description = models.CharField("opis", max_length=300, blank=True)

    class Meta:
        verbose_name = "wpis dziennika zmian"
        verbose_name_plural = "dziennik zmian"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.created_at:%d.%m.%Y %H:%M} {self.get_action_display()}: {self.object_repr}"
