import uuid
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import owner_required
from audit.models import AuditEntry

from .excel import MAX_FILE_SIZE, ImportFileError, build_export, build_template, parse_import, save_import
from .views import filtered_clients

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
SESSION_KEY = "client_import_file"


def _xlsx_response(content: bytes, filename: str) -> HttpResponse:
    response = HttpResponse(content, content_type=XLSX)
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _tmp_path(token: str) -> Path:
    # Token pochodzi z sesji, ale i tak sprawdzamy format, żeby nie dało się wskazać innego pliku.
    return settings.IMPORT_TMP_DIR / f"{uuid.UUID(token).hex}.xlsx"


def _discard_tmp(request):
    if token := request.session.pop(SESSION_KEY, None):
        _tmp_path(token).unlink(missing_ok=True)


@owner_required
def export_clients(request):
    _, clients = filtered_clients(request)
    clients = list(clients.prefetch_related("contacts"))
    AuditEntry.objects.create(
        user=request.user, action=AuditEntry.Action.OTHER, object_type="lista klientów",
        object_repr=f"Eksport do Excela: {len(clients)} klientów",
    )
    stamp = timezone.localdate().strftime("%Y-%m-%d")
    return _xlsx_response(build_export(clients), f"klienci_{stamp}.xlsx")


@owner_required
def import_template(request):
    return _xlsx_response(build_template(), "szablon_importu_klientow.xlsx")


@owner_required
def import_upload(request):
    context = {}
    if request.method == "POST":
        upload = request.FILES.get("file")
        if not upload:
            messages.error(request, "Wybierz plik do wczytania.")
        elif not upload.name.lower().endswith(".xlsx"):
            messages.error(request, "Obsługiwane są tylko pliki .xlsx (Excel 2007 i nowsze).")
        elif upload.size > MAX_FILE_SIZE:
            messages.error(request, "Plik jest za duży (limit 5 MB).")
        else:
            _discard_tmp(request)
            token = str(uuid.uuid4())
            path = _tmp_path(token)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("wb") as fh:
                for chunk in upload.chunks():
                    fh.write(chunk)
            try:
                results = parse_import(path)
            except ImportFileError as exc:
                path.unlink(missing_ok=True)
                messages.error(request, str(exc))
            else:
                if not results:
                    path.unlink(missing_ok=True)
                    messages.error(request, "W pliku nie ma żadnych wierszy z klientami.")
                else:
                    request.session[SESSION_KEY] = token
                    context = {
                        "results": results,
                        "error_count": sum(1 for r in results if not r.ok),
                        "file_name": upload.name,
                    }
    return render(request, "clients/import.html", context)


@owner_required
@require_POST
def import_confirm(request):
    token = request.session.get(SESSION_KEY)
    path = _tmp_path(token) if token else None
    if not path or not path.exists():
        messages.error(request, "Nie ma wczytanego pliku — wczytaj go ponownie.")
        return redirect("clients:import")
    try:
        results = parse_import(path)
    except ImportFileError as exc:
        messages.error(request, str(exc))
        _discard_tmp(request)
        return redirect("clients:import")
    if any(not r.ok for r in results):
        messages.error(request, "Plik zawiera błędy — popraw go i wczytaj ponownie. Nic nie zapisano.")
        return redirect("clients:import")
    created = save_import(results, request.user)
    _discard_tmp(request)
    messages.success(request, f"Zaimportowano klientów: {len(created)}.")
    return redirect("clients:list")
