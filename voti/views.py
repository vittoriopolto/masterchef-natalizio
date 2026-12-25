from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import Avg, Count, Prefetch
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from .menu import save_menu
from .models import Poll, Vote, by_course
from .pin import ask_pin, clean_pin, enter, try_pin


def main_only(view):
    """Per le pagine che si aprono solo con il PIN principale."""
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        return view(request, *args, **kwargs) if request.poll.is_main else ask_pin(request)
    return wrapped


def voter_key(poll):
    # Ogni telefono ricorda un nome per votazione.
    return "voter" if poll.is_main else f"voter-{poll.pk}"


def current_voter(request):
    return request.poll.voters.filter(pk=request.session.get(voter_key(request.poll)) or 0).first()


@require_GET
def home(request):
    voter = current_voter(request)
    if not voter:
        return redirect("who")
    mine = dict(voter.votes.values_list("dish_id", "score"))
    dishes = list(request.poll.dishes.all())
    for dish in dishes:
        dish.mine = mine.get(dish.pk)
    return render(request, "voti/home.html", {
        "voter": voter,
        "dishes": dishes,
        "menu": by_course(dishes),
        "voted": len(mine),
        "scores": range(1, 11),
    })


def who(request):
    error, name = None, ""
    if request.method == "POST":
        if "voter" in request.POST:
            pk = request.POST["voter"]
            voter = request.poll.voters.filter(pk=pk).first() if pk.isdecimal() else None
            error = None if voter else "Questo nome non c'è più: scegline un altro."
        else:
            voter, name = None, " ".join(request.POST.get("name", "").split())[:30]
            if not name:
                error = "Scrivi il tuo nome."
            elif name.casefold() in {v.name.casefold() for v in request.poll.voters.all()}:
                error = f"{name} c'è già. Se sei tu, tocca il nome qui sopra; altrimenti aggiungi l'iniziale del cognome."
            else:
                voter = request.poll.voters.create(name=name)
        if voter:
            request.session[voter_key(request.poll)] = voter.pk
            return redirect("home")
    return render(request, "voti/who.html", {
        "voters": request.poll.voters.annotate(given=Count("votes")),
        "error": error,
        "name": name,
    })


@require_POST
def vote(request):
    voter = current_voter(request)
    if not voter:
        return JsonResponse({"error": "Scegli di nuovo il tuo nome."}, status=403)
    dish_id, score = request.POST.get("dish", ""), request.POST.get("score", "")
    if not dish_id.isdecimal() or score not in map(str, range(11)):
        return JsonResponse({"error": "Voto non valido."}, status=400)
    dish = request.poll.dishes.filter(pk=dish_id).first()
    if not dish:
        return JsonResponse({"error": "Questo piatto non è più nel menu."}, status=404)
    if score == "0":
        Vote.objects.filter(dish=dish, voter=voter).delete()
    else:
        Vote.objects.update_or_create(dish=dish, voter=voter, defaults={"score": int(score)})
    return JsonResponse({"ok": True})


def load_menu(request):
    if request.method == "POST":
        with transaction.atomic():
            save_menu(request.poll, request.POST)
        messages.success(request, "Menu salvato.")
        return redirect("load_menu")
    return render(request, "voti/load_menu.html", {
        "menu": by_course(request.poll.dishes.annotate(given=Count("votes"))),
        "voters": request.poll.voters.annotate(given=Count("votes")),
    })


@require_GET
def results(request):
    dishes = request.poll.dishes.annotate(average=Avg("votes__score"), given=Count("votes")).prefetch_related(
        Prefetch("votes", Vote.objects.order_by("-score"))
    )
    by_votes = request.GET.get("ordine") == "voti"
    if by_votes:
        # A pari media passa avanti chi ha più voti. Chi non ne ha resta in fondo.
        ranking = sorted(dishes, key=lambda d: (-(d.average or 0), -d.given))
        groups = [("Classifica", ranking)]
    else:
        groups = [(course.label, items) for course, items in by_course(dishes)]
    return render(request, "voti/results.html", {"groups": groups, "by_votes": by_votes, "empty": not dishes})


@main_only
def polls(request):
    error, name, pin = None, "", ""
    if request.method == "POST":
        name = " ".join(request.POST.get("name", "").split())[:40]
        pin = clean_pin(request.POST.get("pin", ""))[:30]
        if not name:
            error = "Scrivi un nome per la votazione."
        elif len(pin) < 4:
            error = "Il PIN deve avere almeno 4 caratteri."
        elif pin == clean_pin(settings.MASTERCHEF_PIN) or Poll.objects.filter(pin=pin).exists():
            error = "Questo PIN apre già un'altra votazione: scegline uno diverso."
        else:
            poll = Poll.objects.create(name=name, pin=pin)
            enter(request, poll)
            messages.success(request, f"{name} è pronta e si apre con il PIN {pin}. Ora carica il menu.")
            return redirect("load_menu")
    return render(request, "voti/polls.html", {
        "polls": Poll.objects.annotate(
            total_dishes=Count("dishes", distinct=True), total_votes=Count("dishes__votes", distinct=True)
        ),
        "main_pin": settings.MASTERCHEF_PIN,
        "error": error,
        "name": name,
        "pin": pin,
    })


@require_POST
@main_only
def poll_open(request, pk):
    enter(request, get_object_or_404(Poll, pk=pk))
    return redirect("load_menu")


@require_POST
@main_only
def poll_delete(request, pk):
    poll = get_object_or_404(Poll, pk=pk)
    if poll.is_main or Vote.objects.filter(dish__poll=poll).exists():
        messages.error(request, f"{poll.name} ha dei voti: non si può eliminare.")
    else:
        poll.delete()
        messages.success(request, f"{poll.name} eliminata.")
    return redirect("polls")


@require_GET
@main_only
def choir(request):
    """Il libretto dei canti: sta solo sul server, in data/coro.pdf."""
    path = settings.DATA_DIR / "coro.pdf"
    if not path.exists():
        raise Http404
    response = FileResponse(path.open("rb"), filename="Coro di Natale.pdf", content_type="application/pdf")
    response["Cache-Control"] = "private, max-age=600"
    return response


def pin(request):
    after = request.POST.get("next") or request.GET.get("next") or "/"
    if not url_has_allowed_host_and_scheme(after, allowed_hosts=None):
        after = "/"
    error = None
    if request.method == "POST":
        outcome = try_pin(request, request.POST.get("pin", ""))
        if outcome:
            return redirect(after)
        error = "PIN sbagliato, riprova." if outcome is False else "Troppi tentativi: riprova tra dieci minuti."
    return render(request, "voti/pin.html", {"error": error, "next": after})


@require_GET
def manifest(request):
    return JsonResponse({
        "name": "Masterchef natalizio",
        "short_name": "Masterchef",
        "lang": "it",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#a81c26",
        "theme_color": "#a81c26",
        "icons": [
            {"src": static(f"voti/icon-{s}.png"), "sizes": f"{s}x{s}", "type": "image/png",
             "purpose": "any maskable"}
            for s in (192, 512)
        ],
    }, content_type="application/manifest+json")
