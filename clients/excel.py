"""Import i eksport klientów w formacie Excel (.xlsx).

Ten sam układ kolumn służy do importu i eksportu — wyeksportowany plik można poprawić
i wczytać w innym systemie, a szablon importu to „pusty eksport”.
"""

import datetime
import io
from dataclasses import dataclass, field

from django.db import transaction
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from accounts.models import User
from audit.models import AuditEntry
from audit.services import log_create

from .forms import ClientForm, ContactPersonForm
from .models import Client, ContactPerson

YES = {"tak", "t", "x", "1", "true", "prawda", "yes"}
NO = {"nie", "n", "0", "false", "fałsz", "no", ""}


@dataclass(frozen=True)
class Column:
    header: str
    field: str
    kind: str = "text"  # text | choice | bool | date | user | int | zus | month | contact
    required: bool = False
    choices: tuple = ()
    aliases: dict = field(default_factory=dict)
    hint: str = ""


VAT_ALIASES = {"miesięczny": "monthly", "jpk_v7m": "monthly", "v7m": "monthly",
               "kwartalny": "quarterly", "jpk_v7k": "quarterly", "v7k": "quarterly"}

COLUMNS = [
    Column("Nazwa pełna", "name", required=True),
    Column("Nazwa skrócona", "short_name"),
    Column("NIP", "nip", required=True, hint="10 cyfr; spacje, kreski i „PL” są usuwane"),
    Column("REGON", "regon", hint="9 lub 14 cyfr"),
    Column("KRS", "krs", hint="10 cyfr"),
    Column("Ulica i numer", "street"),
    Column("Kod pocztowy", "postal_code", hint="00-000"),
    Column("Miejscowość", "city"),
    Column("Status", "status", "choice", choices=Client.Status.choices, hint="puste = aktywny"),
    Column("Początek współpracy", "cooperation_start", "date", hint="DD.MM.RRRR"),
    Column("Forma prawna", "legal_form", "choice", required=True, choices=Client.LegalForm.choices),
    Column("Ewidencja", "bookkeeping", "choice", required=True, choices=Client.Bookkeeping.choices),
    Column("Podatek dochodowy", "income_tax", "choice", required=True, choices=Client.IncomeTax.choices),
    Column("Zaliczki", "advance_payments", "choice", required=True, choices=Client.AdvancePayments.choices),
    Column("VAT", "vat", "choice", required=True, choices=Client.Vat.choices, aliases=VAT_ALIASES),
    Column("VAT-UE", "vat_eu", "bool", hint="tak / nie (puste = nie)"),
    Column("OSS", "oss", "bool", hint="tak / nie (puste = nie)"),
    Column("IOSS", "ioss", "bool", hint="tak / nie (puste = nie)"),
    Column("Termin ZUS", "zus_payment_day", "zus", hint="15, 20 albo puste = nie dotyczy"),
    Column("Miesiąc końca roku obrotowego", "fiscal_year_end_month", "month", hint="1–12, puste = 12 (rok kalendarzowy)"),
    Column("Status OPP", "is_opp", "bool", hint="tak / nie — fundacje i stowarzyszenia"),
    Column("Działalność gospodarcza (NGO)", "ngo_business_activity", "bool", hint="tak / nie — fundacje i stowarzyszenia"),
    Column("Opiekun", "primary_owner", "user", required=True, hint="login pracownika"),
    Column("Zastępca", "deputy", "user", required=True, hint="login pracownika, inny niż opiekun"),
    Column("Kanał dokumentów", "documents_channel", "choice", choices=Client.DocumentsChannel.choices,
           hint="puste = e-mail / skany"),
    Column("Dzień dostarczenia dokumentów", "documents_due_day", "int", hint="1–31, np. 10"),
    Column("Osoba kontaktowa", "contact_full_name", "contact", hint="imię i nazwisko (opcjonalnie)"),
    Column("Telefon", "contact_phone", "contact"),
    Column("E-mail", "contact_email", "contact"),
]

MAX_FILE_SIZE = 5 * 1024 * 1024
HEADER_FILL = PatternFill("solid", fgColor="DDE7F3")


def _norm(text) -> str:
    return " ".join(str(text or "").replace("*", "").split()).casefold()


# --- Szablon i eksport ---------------------------------------------------------------------

def _header_row(ws):
    for idx, col in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=idx, value=col.header + (" *" if col.required else ""))
        cell.font = Font(bold=True)
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[get_column_letter(idx)].width = max(14, min(40, len(col.header) + 6))
    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 32


def _add_dropdowns(ws, last_row=1000):
    logins = list(User.objects.filter(is_active=True).values_list("username", flat=True))
    for idx, col in enumerate(COLUMNS, start=1):
        options = None
        if col.kind == "choice":
            options = [label for _, label in col.choices]
        elif col.kind == "bool":
            options = ["tak", "nie"]
        elif col.kind == "user" and logins:
            options = logins
        elif col.kind == "zus":
            options = ["15", "20"]
        if not options or len(",".join(options)) > 250:
            continue
        dv = DataValidation(type="list", formula1='"' + ",".join(options) + '"', allow_blank=True,
                            showErrorMessage=False)
        ws.add_data_validation(dv)
        letter = get_column_letter(idx)
        dv.add(f"{letter}2:{letter}{last_row}")


def _instruction_sheet(wb):
    ws = wb.create_sheet("Instrukcja")
    ws.append(["Kolumna", "Wymagana", "Dopuszczalne wartości / uwagi"])
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = HEADER_FILL
    for col in COLUMNS:
        values = ", ".join(label for _, label in col.choices) if col.choices else ""
        note = "; ".join(x for x in (values, col.hint) if x)
        ws.append([col.header, "tak" if col.required else "", note])
    ws.append([])
    ws.append(["Wypełniaj arkusz „Klienci”. Jeden wiersz = jeden klient. Nie zmieniaj nagłówków."])
    ws.append(["Przed zapisem CRM pokaże podgląd i listę błędów — nic nie zostanie zapisane, "
               "dopóki plik nie będzie poprawny."])
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 10
    ws.column_dimensions["C"].width = 90


def _to_bytes(wb) -> bytes:
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def build_template() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Klienci"
    _header_row(ws)
    _add_dropdowns(ws)
    _instruction_sheet(wb)
    return _to_bytes(wb)


def _export_value(client, contact, col):
    if col.kind == "contact":
        if not contact:
            return None
        return getattr(contact, col.field.removeprefix("contact_")) or None
    value = getattr(client, col.field)
    if col.kind == "choice":
        return getattr(client, f"get_{col.field}_display")()
    if col.kind == "bool":
        return "tak" if value else "nie"
    if col.kind == "user":
        return value.username if value else None
    return value if value != "" else None


def build_export(clients) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Klienci"
    _header_row(ws)
    for row_idx, client in enumerate(clients, start=2):
        contact = next((c for c in client.contacts.all() if c.is_active), None)
        for col_idx, col in enumerate(COLUMNS, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=_export_value(client, contact, col))
            if col.kind == "date" and cell.value:
                cell.number_format = "DD.MM.YYYY"
            if col.field in {"nip", "regon", "krs"}:
                cell.number_format = "@"  # tekst — Excel nie zgubi zer na początku
    ws.auto_filter.ref = ws.dimensions
    _instruction_sheet(wb)
    return _to_bytes(wb)


# --- Import --------------------------------------------------------------------------------

class ImportFileError(Exception):
    """Błąd całego pliku (zły format, brak wymaganych kolumn)."""


@dataclass
class RowResult:
    row_number: int
    name: str
    nip: str
    errors: list
    form: ClientForm | None = None
    contact_form: ContactPersonForm | None = None

    @property
    def ok(self) -> bool:
        return not self.errors


def _cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.strftime("%d.%m.%Y")
    return str(value).strip()


def _convert(col: Column, raw, users: dict, errors: list):
    """Zamienia wartość z komórki na wartość dla formularza. Błędy dopisuje do `errors`."""
    text = _cell_text(raw)
    if col.kind == "choice":
        if not text:
            return ""
        lookup = {_norm(label): value for value, label in col.choices}
        lookup.update({_norm(value): value for value, _ in col.choices})
        lookup.update(col.aliases)
        if (value := lookup.get(_norm(text))) is None:
            allowed = ", ".join(label for _, label in col.choices)
            errors.append(f"{col.header}: nieznana wartość „{text}” (dozwolone: {allowed}).")
            return ""
        return value
    if col.kind == "bool":
        if _norm(text) in YES:
            return "on"
        if _norm(text) not in NO:
            errors.append(f"{col.header}: wpisz „tak” lub „nie” (jest „{text}”).")
        return ""
    if col.kind == "user":
        if not text:
            return ""
        user = users.get(_norm(text))
        if user is None:
            errors.append(f"{col.header}: nie ma aktywnego użytkownika „{text}” (podaj login).")
            return ""
        return str(user.pk)
    if col.kind == "zus":
        if _norm(text) in {"", "nie dotyczy", "brak", "-"}:
            return ""
        return text.rstrip(".")
    if col.kind == "month":
        return text or "12"
    if col.kind == "date" and isinstance(raw, (datetime.datetime, datetime.date)):
        return raw.strftime("%d.%m.%Y")
    return text


def _user_lookup() -> dict:
    lookup = {}
    for user in User.objects.filter(is_active=True):
        lookup[_norm(user.username)] = user
        if full := user.get_full_name():
            lookup.setdefault(_norm(full), user)
    return lookup


def parse_import(file) -> list[RowResult]:
    """Czyta plik i sprawdza każdy wiersz. Niczego nie zapisuje do bazy."""
    try:
        wb = load_workbook(file, read_only=True, data_only=True)
    except Exception as exc:  # openpyxl rzuca różne wyjątki dla uszkodzonych plików
        raise ImportFileError("Nie udało się odczytać pliku. Czy to na pewno plik Excel .xlsx?") from exc
    ws = wb["Klienci"] if "Klienci" in wb.sheetnames else wb.worksheets[0]
    rows = ws.iter_rows(values_only=True)
    header = next(rows, None)
    if not header:
        raise ImportFileError("Plik jest pusty.")
    positions = {_norm(h): i for i, h in enumerate(header) if h is not None}
    missing = [c.header for c in COLUMNS if c.required and _norm(c.header) not in positions]
    if missing:
        raise ImportFileError("Brak wymaganych kolumn: " + ", ".join(missing) + ". Użyj szablonu z CRM.")

    users = _user_lookup()
    results, seen_nips = [], {}
    for row_number, row in enumerate(rows, start=2):
        if row is None or all(v is None or str(v).strip() == "" for v in row):
            continue
        errors, data = [], {}
        for col in COLUMNS:
            pos = positions.get(_norm(col.header))
            raw = row[pos] if pos is not None and pos < len(row) else None
            data[col.field] = _convert(col, raw, users, errors)
        data["status"] = data["status"] or Client.Status.ACTIVE
        data["documents_channel"] = data["documents_channel"] or Client.DocumentsChannel.EMAIL

        form = ClientForm(data)
        if not form.is_valid():
            for name, field_errors in form.errors.items():
                label = form.fields[name].label if name in form.fields else ""
                for message in field_errors:
                    errors.append(f"{label}: {message}" if label else message)
        nip = form.cleaned_data.get("nip", "")
        if nip:
            if nip in seen_nips:
                errors.append(f"NIP {nip} powtarza się w pliku (także w wierszu {seen_nips[nip]}).")
            else:
                seen_nips[nip] = row_number

        contact_form = None
        if data["contact_full_name"] or data["contact_phone"] or data["contact_email"]:
            contact_form = ContactPersonForm({
                "full_name": data["contact_full_name"], "phone": data["contact_phone"],
                "email": data["contact_email"], "is_active": "on",
            })
            if not contact_form.is_valid():
                for name, field_errors in contact_form.errors.items():
                    label = contact_form.fields[name].label
                    errors.extend(f"Osoba kontaktowa — {label}: {m}" for m in field_errors)

        results.append(RowResult(row_number, data.get("name", ""), nip or data.get("nip", ""), errors, form, contact_form))
    wb.close()
    return results


def save_import(results: list[RowResult], user) -> list[Client]:
    """Zapisuje wszystkie wiersze naraz. Wywołuj tylko, gdy żaden wiersz nie ma błędów."""
    if any(not r.ok for r in results):
        raise ValueError("Import zawiera błędy — nic nie zapisano.")
    created = []
    with transaction.atomic():
        for result in results:
            client = result.form.save()
            log_create(user, client, client=client, action=AuditEntry.Action.IMPORT,
                       description="Import z Excela")
            if result.contact_form is not None:
                contact: ContactPerson = result.contact_form.save(commit=False)
                contact.client = client
                contact.save()
                log_create(user, contact, client=client, action=AuditEntry.Action.IMPORT,
                           description="Import z Excela")
            created.append(client)
    return created
