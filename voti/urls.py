from django.urls import path, re_path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("chi_sei/", views.who, name="who"),
    path("vota/", views.vote, name="vote"),
    re_path(r"^carica_menu/?$", views.load_menu, name="load_menu"),
    re_path(r"^risultati/?$", views.results, name="results"),
    re_path(r"^coro/?$", views.choir, name="choir"),
    path("entra/", views.pin, name="pin"),
    path("manifest.webmanifest", views.manifest, name="manifest"),
]
