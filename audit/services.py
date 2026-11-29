"""Zapisywanie zmian do dziennika.

Użycie w widoku:
    before = snapshot(obj)
    ... zmiana i zapis obiektu ...
    log_update(request.user, obj, before, client=obj)
"""

import datetime

from django.db import models
from django.utils import formats

from .models import AuditEntry

# Pola techniczne, których nie pokazujemy w dzienniku.
SKIPPED_FIELDS = {"id", "password", "last_login", "created_at", "updated_at", "date_joined"}


def _display_value(instance, field):
    value = getattr(instance, field.attname)
    if value is None or value == "":
        return "—"
    if field.choices:
        return str(getattr(instance, f"get_{field.name}_display")())
    if isinstance(field, models.ForeignKey):
        return str(getattr(instance, field.name))
    if isinstance(value, bool):
        return "tak" if value else "nie"
    if isinstance(value, (datetime.date, datetime.datetime)):
        return formats.date_format(value, "SHORT_DATE_FORMAT")
    return str(value)


def snapshot(instance) -> dict:
    """Stan obiektu jako {etykieta pola: wartość do wyświetlenia}."""
    result = {}
    for field in instance._meta.concrete_fields:
        if field.name in SKIPPED_FIELDS:
            continue
        label = str(field.verbose_name)
        result[label[:1].upper() + label[1:]] = _display_value(instance, field)
    return result


def diff(before: dict, after: dict) -> dict:
    return {key: [before.get(key, "—"), value] for key, value in after.items() if before.get(key, "—") != value}


def _entry(user, action, instance, *, client=None, changes=None, description=""):
    return AuditEntry.objects.create(
        user=user if user is not None and user.is_authenticated else None,
        action=action,
        object_type=str(instance._meta.verbose_name),
        object_id=str(instance.pk or ""),
        object_repr=str(instance)[:300],
        client=client,
        changes=changes or {},
        description=description,
    )


def log_create(user, instance, *, client=None, action=AuditEntry.Action.CREATE, description=""):
    changes = {key: ["—", value] for key, value in snapshot(instance).items() if value != "—"}
    return _entry(user, action, instance, client=client, changes=changes, description=description)


def log_update(user, instance, before: dict, *, client=None, description=""):
    """Zapisuje zmianę, jeśli coś się faktycznie zmieniło. Zwraca wpis lub None."""
    changes = diff(before, snapshot(instance))
    if not changes and not description:
        return None
    return _entry(user, AuditEntry.Action.UPDATE, instance, client=client, changes=changes, description=description)


def log_event(user, instance, action, description, *, client=None):
    return _entry(user, action, instance, client=client, description=description)
