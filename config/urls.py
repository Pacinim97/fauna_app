from django.conf import settings
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Fauna Selvatica – Amministrazione"
admin.site.site_title = "Fauna Selvatica"
admin.site.index_title = "Tabelle e utenti"

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("gestione/", include("gestione.urls")),
    path("", include("pubblico.urls")),
]
