"""Sprawdzanie uprawnień po stronie serwera.

Ukrycie linku w menu to nie zabezpieczenie — każdy widok tylko dla właściciela musi mieć
dekorator `owner_required`.
"""

from functools import wraps

from django.core.exceptions import PermissionDenied


def owner_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_owner:
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapper
