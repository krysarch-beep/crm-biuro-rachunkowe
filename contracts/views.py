from django.contrib import messages
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import User
from accounts.permissions import owner_required
from audit.services import log_create, log_update, snapshot
from clients.models import Client
from clients.views import get_visible_client

from . import services
from .forms import AnnexForm, ContractForm, PowerOfAttorneyForm
from .models import Contract, ContractAnnex, PowerOfAttorney


def _back(client):
    return redirect("clients:detail_tab", pk=client.pk, tab="umowy")


def client_contracts_context(client, today=None):
    """Dane do zakładki „Umowy i pełnomocnictwa” na karcie klienta."""
    today = today or timezone.localdate()
    contracts = list(client.contracts.prefetch_related("annexes"))
    poas = list(client.powers_of_attorney.select_related("proxy"))
    for c in contracts:
        c.active = c.is_active(today)
    for p in poas:
        p.current_status = p.status(today)
    return {
        "contracts": contracts, "poas": poas, "today": today,
        "has_active_contract": any(c.active for c in contracts),
        "has_active_upl1": any(p.kind == PowerOfAttorney.Kind.UPL1 and p.current_status == "aktywne" for p in poas),
    }


def _save_with_log(request, form, instance_before, client):
    with transaction.atomic():
        obj = form.save(commit=False)
        if instance_before is None:  # nowa umowa / nowe pełnomocnictwo
            obj.client = client
        obj.save()
        if instance_before is None:
            log_create(request.user, obj, client=client)
        else:
            log_update(request.user, obj, instance_before, client=client)
    return obj


def contract_form(request, pk, contract_pk=None):
    client = get_visible_client(request.user, pk)
    contract = get_object_or_404(Contract, pk=contract_pk, client=client) if contract_pk else None
    before = snapshot(contract) if contract else None
    form = ContractForm(request.POST or None, request.FILES or None, instance=contract)
    if request.method == "POST" and form.is_valid():
        _save_with_log(request, form, before, client)
        messages.success(request, "Zapisano umowę.")
        return _back(client)
    return render(request, "contracts/form.html", {
        "form": form, "client": client, "title": f"Umowa: {contract}" if contract else "Nowa umowa",
    })


def annex_add(request, pk, contract_pk):
    client = get_visible_client(request.user, pk)
    contract = get_object_or_404(Contract, pk=contract_pk, client=client)
    form = AnnexForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        annex = form.save(commit=False)
        annex.contract = contract
        with transaction.atomic():
            annex.save()
            log_create(request.user, annex, client=client)
        messages.success(request, "Dodano aneks.")
        return _back(client)
    return render(request, "contracts/form.html", {
        "form": form, "client": client, "title": f"Nowy aneks do: {contract}",
    })


def poa_form(request, pk, poa_pk=None):
    client = get_visible_client(request.user, pk)
    poa = get_object_or_404(PowerOfAttorney, pk=poa_pk, client=client) if poa_pk else None
    before = snapshot(poa) if poa else None
    form = PowerOfAttorneyForm(request.POST or None, request.FILES or None, instance=poa)
    if request.method == "POST" and form.is_valid():
        _save_with_log(request, form, before, client)
        messages.success(request, "Zapisano pełnomocnictwo.")
        return _back(client)
    return render(request, "contracts/form.html", {
        "form": form, "client": client, "title": f"Pełnomocnictwo: {poa}" if poa else "Nowe pełnomocnictwo",
    })


def scan_download(request, kind, pk):
    """Pobranie skanu — tylko dla osób, które widzą klienta (pliki nie mają publicznego adresu)."""
    models = {"umowa": Contract, "aneks": ContractAnnex, "pelnomocnictwo": PowerOfAttorney}
    if kind not in models:
        raise Http404
    obj = get_object_or_404(models[kind], pk=pk)
    client = obj.contract.client if kind == "aneks" else obj.client
    get_visible_client(request.user, client.pk)  # 404 dla cudzego klienta
    if not obj.scan:
        raise Http404
    try:
        handle = obj.scan.open("rb")
    except FileNotFoundError as exc:
        raise Http404("Brak pliku skanu na dysku.") from exc
    filename = f"{kind}_{client.nip}_{obj.pk}.pdf"
    return FileResponse(handle, content_type="application/pdf", as_attachment=False, filename=filename)


# --- Widoki zbiorcze ---------------------------------------------------------------------------

def expiring_list(request):
    today = timezone.localdate()
    items = services.expiring(Client.objects.visible_to(request.user), today)
    return render(request, "contracts/expiring.html", {"items": items, "today": today})


def missing_list(request):
    today = timezone.localdate()
    rows = services.missing(Client.objects.visible_to(request.user), today)
    return render(request, "contracts/missing.html", {"rows": rows, "today": today})


@owner_required
def proxy_list(request):
    users = User.objects.all()
    selected = None
    powers = []
    if request.GET.get("pracownik", "").isdigit():
        selected = get_object_or_404(User, pk=int(request.GET["pracownik"]))
        powers = services.proxy_powers(selected)
    return render(request, "contracts/proxy_list.html", {"users": users, "selected": selected, "powers": powers,
                                                          "today": timezone.localdate()})
