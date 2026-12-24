"""Legge i piatti e i nomi scritti in /carica_menu, uno per riga."""
import re

from .models import Course, Dish, Voter

HEADINGS = [
    (r"antipast[oi]", Course.STARTER),
    (r"prim[oi]( piatt[oi])?", Course.FIRST),
    (r"second[oi]( piatt[oi])?", Course.SECOND),
    (r"dolc[ei]|dessert", Course.DESSERT),
]


def lines(text, limit):
    for line in text.splitlines():
        # Via gli elenchi puntati e il grassetto di chi incolla da WhatsApp o dalle note.
        line = " ".join(line.split()).strip("-–—•*·#_ ")
        if line:
            yield line[:limit]


def parse_dishes(text, course):
    """Coppie (portata, piatto). Un titolo come "Primi:" cambia la portata delle righe dopo."""
    for line in lines(text, 120):
        title = line.rstrip(":* ").casefold()
        heading = next((c for pattern, c in HEADINGS if re.fullmatch(pattern, title)), None)
        if heading:
            course = heading
        else:
            yield course, line


def update_rows(rows, prefix, data, limit):
    """Rinomina le righe cambiate e toglie quelle svuotate."""
    for row in rows:
        value = data.get(f"{prefix}{row.pk}")
        if value is None:
            continue
        value = " ".join(value.split())[:limit]
        if not value:
            row.delete()
        elif value != row.name:
            row.name = value
            row.save(update_fields=["name"])


def save_menu(data):
    update_rows(Dish.objects.all(), "dish-", data, 120)
    update_rows(Voter.objects.all(), "voter-", data, 30)

    # Chi ricarica lo stesso menu non si ritrova i piatti doppi.
    known = {(d.course, d.name.casefold()) for d in Dish.objects.all()}
    for start in Course:
        for course, name in parse_dishes(data.get(f"new-{start.value}", ""), start):
            if (course.value, name.casefold()) not in known:
                known.add((course.value, name.casefold()))
                Dish.objects.create(course=course.value, name=name)

    names = {v.name.casefold() for v in Voter.objects.all()}
    for name in lines(data.get("new-voters", ""), 30):
        if name.casefold() not in names:
            names.add(name.casefold())
            Voter.objects.create(name=name)
