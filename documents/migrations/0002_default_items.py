"""Domyślne pozycje listy kontrolnej dokumentów — propozycja startowa do weryfikacji przez właściciela.

Właściciel zmienia je w Ustawienia → Domyślna lista dokumentów. Migracja dodaje tylko brakujące nazwy.
"""

from django.db import migrations

DEFAULTS = [
    # nazwa, formy prawne, ewidencja, aktywna
    ("Wyciągi bankowe", [], [], True),
    ("Faktury kosztowe spoza KSeF", [], [], True),
    ("Faktury sprzedaży spoza KSeF (np. paragony z NIP, faktury dla osób prywatnych)", [], [], True),
    ("Potwierdzenia zapłaty ZUS i podatków", [], [], True),
    ("Nowe umowy i aneksy (jeśli były w miesiącu)", [], [], True),
    ("Raporty kasowe", [], ["full"], True),
    ("Raport miesięczny z kasy fiskalnej", [], [], False),
]


def load(apps, schema_editor):
    Item = apps.get_model("documents", "DefaultDocumentItem")
    for order, (name, forms, books, active) in enumerate(DEFAULTS, start=1):
        if not Item.objects.filter(name=name).exists():
            Item.objects.create(name=name, cond_legal_forms=forms, cond_bookkeeping=books, is_active=active,
                                sort_order=order * 10)


class Migration(migrations.Migration):
    dependencies = [("documents", "0001_initial")]

    operations = [migrations.RunPython(load, migrations.RunPython.noop)]
