from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import Avg, Count, Prefetch
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from .menu import save_menu
from .models import Dish, Vote, Voter, by_course
from .pin import is_open, try_pin


def current_voter(request):
    return Voter.objects.filter(pk=request.session.get("voter") or 0).first()


@require_GET
def home(request):
    voter = current_voter(request)
    if not voter:
        return redirect("who")
    mine = dict(voter.votes.values_list("dish_id", "score"))
    dishes = list(Dish.objects.all())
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
            voter = Voter.objects.filter(pk=pk).first() if pk.isdecimal() else None
            error = None if voter else "Questo nome non c'è più: scegline un altro."
        else:
            voter, name = None, " ".join(request.POST.get("name", "").split())[:30]
            if not name:
                error = "Scrivi il tuo nome."
            elif name.casefold() in {v.name.casefold() for v in Voter.objects.all()}:
                error = f"{name} c'è già. Se sei tu, tocca il nome qui sopra; altrimenti aggiungi l'iniziale del cognome."
            else:
                voter = Voter.objects.create(name=name)
        if voter:
            request.session["voter"] = voter.pk
            return redirect("home")
    return render(request, "voti/who.html", {
        "voters": Voter.objects.annotate(given=Count("votes")),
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
    dish = Dish.objects.filter(pk=dish_id).first()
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
            save_menu(request.POST)
        messages.success(request, "Menu salvato.")
        return redirect("load_menu")
    return render(request, "voti/load_menu.html", {
        "menu": by_course(Dish.objects.annotate(given=Count("votes"))),
        "voters": Voter.objects.annotate(given=Count("votes")),
    })


@require_GET
def results(request):
    dishes = Dish.objects.annotate(average=Avg("votes__score"), given=Count("votes")).prefetch_related(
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


@require_GET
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
    if is_open(request):
        return redirect(after)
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
