"""PIN unico, al posto degli account, per tenere fuori chi trova il link."""
import hashlib
from urllib.parse import urlencode

from django.conf import settings
from django.core.cache import cache
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.crypto import constant_time_compare

MAX_ERRORS = 20
WINDOW = 10 * 60
OPEN_PATHS = ("/entra/", "/manifest.webmanifest")


def _fingerprint():
    # Cambiando il PIN i vecchi accessi decadono.
    return hashlib.sha256(f"{settings.SECRET_KEY}:{settings.MASTERCHEF_PIN}".encode()).hexdigest()


def is_open(request):
    return not settings.MASTERCHEF_PIN or constant_time_compare(
        request.session.get("pin", ""), _fingerprint()
    )


def try_pin(request, pin):
    """True se entra, False se il PIN è sbagliato, None se ci sono stati troppi errori."""
    cache.add("pin-errors", 0, WINDOW)
    if cache.get("pin-errors", 0) >= MAX_ERRORS:
        return None
    if not constant_time_compare(pin.strip().casefold(), settings.MASTERCHEF_PIN.casefold()):
        try:
            cache.incr("pin-errors")
        except ValueError:
            cache.set("pin-errors", 1, WINDOW)
        return False
    request.session.cycle_key()
    request.session["pin"] = _fingerprint()
    return True


class PinMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path in OPEN_PATHS or is_open(request):
            return self.get_response(request)
        url = reverse("pin")
        if request.method == "GET" and request.path != "/":
            url += "?" + urlencode({"next": request.path})
        return redirect(url)
