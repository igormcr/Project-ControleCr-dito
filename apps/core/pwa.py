"""Recursos PWA: manifest, service worker e página offline."""
from __future__ import annotations

import hashlib

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.http import require_safe

PWA_APP_NAME = "Gastos Cartão"
PWA_SHORT_NAME = "Gastos Cartão"
PWA_DESCRIPTION = (
    "Controle pessoal de gastos no cartão de crédito: cartões, compras "
    "parceladas, próximas faturas e relatórios mensais."
)
PWA_THEME_COLOR = "#0e4c5c"
PWA_BACKGROUND_COLOR = "#eef3f6"


def static_cache_version() -> str:
    """
    Impressão digital dos estáticos e da página offline.

    Entra no nome do cache e na URL dos arquivos precached, então qualquer
    alteração em CSS, JS, ícones ou offline.html invalida o cache antigo
    assim que o service worker é atualizado.
    """
    digest = hashlib.sha256()

    static_dir = settings.BASE_DIR / "static"
    if static_dir.exists():
        files = sorted(path for path in static_dir.rglob("*") if path.is_file())
        for path in files:
            digest.update(path.relative_to(static_dir).as_posix().encode("utf-8"))
            digest.update(path.read_bytes())

    offline_template = settings.BASE_DIR / "templates" / "pwa" / "offline.html"
    if offline_template.exists():
        digest.update(b"offline.html")
        digest.update(offline_template.read_bytes())

    return digest.hexdigest()[:12]


@require_safe
def manifest(request):
    """Manifest do aplicativo em `/manifest.webmanifest`."""
    data = {
        "id": "/",
        "name": PWA_APP_NAME,
        "short_name": PWA_SHORT_NAME,
        "description": PWA_DESCRIPTION,
        "lang": "pt-BR",
        "dir": "ltr",
        "start_url": reverse("core:dashboard"),
        "scope": "/",
        "display": "standalone",
        "display_override": ["standalone", "minimal-ui"],
        "orientation": "any",
        "background_color": PWA_BACKGROUND_COLOR,
        "theme_color": PWA_THEME_COLOR,
        "categories": ["finance", "productivity"],
        "icons": [
            {
                "src": static("icons/icon-192.png"),
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": static("icons/icon-512.png"),
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": static("icons/icon-maskable-192.png"),
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "maskable",
            },
            {
                "src": static("icons/icon-maskable-512.png"),
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
        "shortcuts": [
            {
                "name": "Nova compra",
                "short_name": "Nova compra",
                "description": "Registrar uma nova compra no cartão",
                "url": reverse("cards:purchase_create"),
                "icons": [
                    {
                        "src": static("icons/icon-96.png"),
                        "sizes": "96x96",
                        "type": "image/png",
                    }
                ],
            },
            {
                "name": "Relatório mensal",
                "short_name": "Relatório",
                "description": "Ver o relatório do mês atual",
                "url": reverse("core:monthly_report"),
                "icons": [
                    {
                        "src": static("icons/icon-96.png"),
                        "sizes": "96x96",
                        "type": "image/png",
                    }
                ],
            },
            {
                "name": "Novo cartão",
                "short_name": "Novo cartão",
                "description": "Cadastrar um novo cartão",
                "url": reverse("cards:card_create"),
                "icons": [
                    {
                        "src": static("icons/icon-96.png"),
                        "sizes": "96x96",
                        "type": "image/png",
                    }
                ],
            },
        ],
    }

    response = JsonResponse(data, json_dumps_params={"ensure_ascii": False})
    response["Content-Type"] = "application/manifest+json; charset=utf-8"
    response["Cache-Control"] = "public, max-age=3600"
    return response


@require_safe
def service_worker(request):
    """Service worker servido na raiz para controlar todo o escopo do site."""
    response = render(
        request,
        "pwa/sw.js",
        {"cache_version": static_cache_version()},
        content_type="application/javascript; charset=utf-8",
    )
    response["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response["Service-Worker-Allowed"] = "/"
    return response


@require_safe
def offline(request):
    """Página pública exibida pelo service worker quando não há conexão."""
    response = render(request, "pwa/offline.html")
    response["X-Robots-Tag"] = "noindex"
    return response
