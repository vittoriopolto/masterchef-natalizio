"""Il PIN, al posto degli account: tiene fuori chi trova il link e sceglie la votazione."""
import hashlib
from urllib.parse import urlencode

from django.conf import settings
from django.core.cache import cache
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.crypto import constant_time_compare

from .models import Poll

MAX_ERRORS = 20
WINDOW = 10 * 60
OPEN_PATHS = ("/entra/", "/entra", "/manifest.webmanifest")


def clean_pin(pin):
    """Maiuscole e spazi in più non contano: dal telefono scappano facilmente."""
    return " ".join(pin.split()).casefold()


def _fingerprint(poll):
    # Cambiando il PIN i vecchi accessi decadono.
    pin = poll.pin or settings.MASTERCHEF_PIN
    return hashlib.sha256(f"{settings.SECRET_KEY}:{pin}".encode()).hexdigest()


def current_poll(request):
    """La votazione aperta su questo telefono, None se deve ancora inserire il PIN."""
    # Gli accessi fatti prima che ci fossero più votazioni valgono per la principale.
    chosen = {"pk": request.session["poll"]} if "poll" in request.session else {"pin": ""}
    poll = Poll.objects.filter(**chosen).first()
    if not settings.MASTERCHEF_PIN:
        return poll or Poll.objects.get(pin="")
    if poll and constant_time_compare(request.session.get("pin", ""), _fingerprint(poll)):
        return poll
    return None


def enter(request, poll):
    request.session.cycle_key()
    request.session["poll"] = poll.pk
    request.session["pin"] = _fingerprint(poll)


def try_pin(request, pin):
    """True se entra, False se il PIN è sbagliato, None se ci sono stati troppi errori."""
    cache.add("pin-errors", 0, WINDOW)
    if cache.get("pin-errors", 0) >= MAX_ERRORS:
        return None
    pin = clean_pin(pin)
    if pin and pin == clean_pin(settings.MASTERCHEF_PIN):
        poll = Poll.objects.get(pin="")
    else:
        poll = Poll.objects.filter(pin=pin).first() if pin else None
    if not poll:
        try:
            cache.incr("pin-errors")
        except ValueError:
            cache.set("pin-errors", 1, WINDOW)
        return False
    enter(request, poll)
    return True


def ask_pin(request):
    url = reverse("pin")
    if request.method == "GET" and request.path != "/":
        url += "?" + urlencode({"next": request.path})
    return redirect(url)


class PinMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.poll = current_poll(request)
        if request.path in OPEN_PATHS or request.poll:
            return self.get_response(request)
        return ask_pin(request)
