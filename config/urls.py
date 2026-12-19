from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Gastos Cartão — Administração"
admin.site.site_title = "Gastos Cartão"
admin.site.index_title = "Painel administrativo"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.core.urls")),
    path("", include("apps.cards.urls")),
]
