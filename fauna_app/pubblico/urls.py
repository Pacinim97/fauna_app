from django.urls import path

from . import views

app_name = "pubblico"

urlpatterns = [
    path("", views.home, name="home"),
    path("centri/", views.centri, name="centri"),
    path("statistiche/", views.statistiche_pubbliche, name="statistiche"),
]
