import tempfile
from pathlib import Path

from django.core.cache import cache
from django.test import TestCase, override_settings

from .models import Dish, Vote, Voter

MENU = """*Antipasti*
- Crostini
• Insalata russa

PRIMI PIATTI:
Lasagne
4 formaggi
Secondi
Arrosto
Dolci:
Pandoro
"""


class MenuTests(TestCase):
    def test_whole_menu_is_split_and_reload_adds_nothing(self):
        for _ in range(2):
            self.client.post("/carica_menu", {"new-antipasti": MENU})
        self.assertEqual(list(Dish.objects.values_list("course", "name")), [
            ("antipasti", "Crostini"), ("antipasti", "Insalata russa"), ("primi", "Lasagne"),
            ("primi", "4 formaggi"), ("secondi", "Arrosto"), ("dolci", "Pandoro"),
        ])

    def test_rename_keeps_votes_and_empty_removes(self):
        a = Dish.objects.create(course="primi", name="Lasagna")
        b = Dish.objects.create(course="primi", name="Risotto")
        Vote.objects.create(dish=a, voter=Voter.objects.create(name="Anna"), score=9)
        self.client.post("/carica_menu", {f"dish-{a.pk}": "Lasagne", f"dish-{b.pk}": " ", "new-voters": "anna\nBruno"})
        self.assertEqual(Dish.objects.get().name, "Lasagne")
        self.assertEqual(Vote.objects.get().score, 9)
        self.assertEqual([v.name for v in Voter.objects.all()], ["Anna", "Bruno"])


class VoteTests(TestCase):
    def setUp(self):
        self.dish = Dish.objects.create(course="dolci", name="Pandoro")

    def vote(self, score, dish=None):
        return self.client.post("/vota/", {"dish": dish or self.dish.pk, "score": score})

    def test_name_is_needed(self):
        self.assertRedirects(self.client.get("/"), "/chi_sei/")
        self.assertEqual(self.vote(8).status_code, 403)

    def test_vote_change_and_remove(self):
        self.client.post("/chi_sei/", {"name": "Anna"})
        self.vote(8)
        self.vote(10)
        self.assertEqual(Vote.objects.get().score, 10)
        for bad in ("11", "-1", "x", "7.5", ""):
            self.assertEqual(self.vote(bad).status_code, 400)
        self.assertEqual(self.vote(5, 999).status_code, 404)
        self.vote(0)
        self.assertFalse(Vote.objects.exists())

    def test_same_name_is_not_taken_over(self):
        Voter.objects.create(name="Anna")
        self.assertContains(self.client.post("/chi_sei/", {"name": "anna"}), "c&#x27;è già")
        self.assertNotIn("voter", self.client.session)

    def test_results_show_votes_and_average(self):
        for name, score in (("Anna", 7), ("Bruno", 8), ("Carla", 10)):
            Vote.objects.create(dish=self.dish, voter=Voter.objects.create(name=name), score=score)
        page = self.client.get("/risultati")
        self.assertContains(page, "8,33")
        self.assertContains(page, "<b>10</b><b>8</b><b>7</b>")

    def test_results_by_menu_or_by_votes(self):
        anna, bruno = (Voter.objects.create(name=n) for n in ("Anna", "Bruno"))
        dishes = {"Pandoro": self.dish}
        for course, name in (("antipasti", "Crostini"), ("primi", "Lasagne"), ("secondi", "Arrosto")):
            dishes[name] = Dish.objects.create(course=course, name=name)
        for name, voter, score in (("Pandoro", anna, 9), ("Lasagne", anna, 10), ("Lasagne", bruno, 8), ("Arrosto", bruno, 10)):
            Vote.objects.create(dish=dishes[name], voter=voter, score=score)

        def order(url):
            return [d.name for _, group in self.client.get(url).context["groups"] for d in group]

        self.assertEqual(order("/risultati"), ["Crostini", "Lasagne", "Arrosto", "Pandoro"])
        self.assertEqual(order("/risultati?ordine=voti"), ["Arrosto", "Lasagne", "Pandoro", "Crostini"])


@override_settings(MASTERCHEF_PIN="nala")
class PinTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_pin_opens_the_page_asked_for(self):
        self.assertRedirects(self.client.get("/risultati"), "/entra/?next=%2Frisultati")
        self.assertContains(self.client.post("/entra/", {"pin": "boh"}), "PIN sbagliato")
        self.assertRedirects(self.client.post("/entra/", {"pin": " Nala ", "next": "/risultati"}), "/risultati")

    def test_choir_needs_the_pin_and_opens_in_the_browser(self):
        with tempfile.TemporaryDirectory() as folder, override_settings(DATA_DIR=Path(folder)):
            self.assertRedirects(self.client.get("/coro"), "/entra/?next=%2Fcoro")
            self.client.post("/entra/", {"pin": "nala"})
            self.assertEqual(self.client.get("/coro").status_code, 404)
            (Path(folder) / "coro.pdf").write_bytes(b"%PDF-1.7")
            response = self.client.get("/coro")
            self.assertEqual(b"".join(response.streaming_content), b"%PDF-1.7")
            self.assertEqual(response["Content-Type"], "application/pdf")
            self.assertTrue(response["Content-Disposition"].startswith("inline"))

    def test_never_leaves_the_site(self):
        response = self.client.post("/entra/", {"pin": "nala", "next": "https://example.com/"})
        self.assertRedirects(response, "/", target_status_code=302)
