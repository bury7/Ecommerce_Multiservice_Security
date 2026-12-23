from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.core.cache import cache
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from config.ip import client_ip

# Every account can reserve stock, so a bot with many accounts could empty the shop.
# shortcut: counted in this process's memory, use a shared cache with more than one worker.
ACCOUNTS_PER_HOUR = 10


@require_http_methods(["GET", "POST"])
def register(request: HttpRequest) -> HttpResponse:
    form = UserCreationForm(request.POST or None)
    status = 200
    if request.method == "POST" and form.is_valid():
        counter = f"registrations:{client_ip(request)}"
        cache.add(counter, 0, timeout=60 * 60)
        if cache.incr(counter) <= ACCOUNTS_PER_HOUR:
            login(request, form.save(), backend="django.contrib.auth.backends.ModelBackend")
            return redirect("catalogue")
        form.add_error(None, "Too many new accounts from your address. Try again in an hour.")
        status = 429
    return render(request, "registration/register.html", {"form": form}, status=status)
