from django.core.paginator import Paginator
from django.shortcuts import render

from accounts.models import User
from accounts.permissions import owner_required

from .models import AuditEntry


@owner_required
def audit_log(request):
    entries = AuditEntry.objects.select_related("user", "client")
    selected_user = request.GET.get("user", "")
    if selected_user.isdigit():
        entries = entries.filter(user_id=int(selected_user))
    page = Paginator(entries, 100).get_page(request.GET.get("strona"))
    return render(request, "audit/audit_log.html", {
        "page": page, "users": User.objects.all(), "selected_user": selected_user,
    })
