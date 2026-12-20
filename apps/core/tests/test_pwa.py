"""Testes dos recursos PWA: manifest, service worker, página offline e ícones."""
from __future__ import annotations

import json
import struct
from pathlib import Path

import pytest
from django.conf import settings
from django.templatetags.static import static
from django.urls import reverse

from apps.core.pwa import static_cache_version


def _static_path(url: str) -> Path:
    """Converte uma URL /static/... no arquivo correspondente em static/."""
    prefix = static("")
    assert url.startswith(prefix), f"URL de estático inesperada: {url!r}"
    return settings.BASE_DIR / "static" / url[len(prefix):]


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


# ---------------------------------------------------------------------------
# Rotas e privacidade
# ---------------------------------------------------------------------------
def test_pwa_routes_are_named_and_public(client):
    assert reverse("core:manifest") == "/manifest.webmanifest"
    assert reverse("core:service_worker") == "/sw.js"
    assert reverse("core:offline") == "/offline/"

    for name in ("core:manifest", "core:service_worker", "core:offline"):
        assert client.get(reverse(name)).status_code == 200


@pytest.mark.parametrize("name", ["core:manifest", "core:service_worker", "core:offline"])
def test_pwa_routes_reject_post(client, name):
    assert client.post(reverse(name)).status_code == 405


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------
def test_manifest_headers_and_core_fields(client):
    response = client.get(reverse("core:manifest"))

    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/manifest+json")
    assert response["Cache-Control"] == "public, max-age=3600"

    data = json.loads(response.content)
    assert data["id"] == "/"
    assert data["name"] == "Gastos Cartão"
    assert data["short_name"] == "Gastos Cartão"
    assert data["lang"] == "pt-BR"
    assert data["start_url"] == "/"
    assert data["scope"] == "/"
    assert data["display"] == "standalone"
    assert "standalone" in data["display_override"]
    assert data["theme_color"] == "#0e4c5c"
    assert data["background_color"] == "#eef3f6"
    assert "finance" in data["categories"]


def test_manifest_icons_exist_and_match_declared_sizes(client):
    data = json.loads(client.get(reverse("core:manifest")).content)

    icons = {(icon["sizes"], icon["purpose"]) for icon in data["icons"]}
    assert ("192x192", "any") in icons
    assert ("512x512", "any") in icons
    assert ("192x192", "maskable") in icons
    assert ("512x512", "maskable") in icons

    for icon in data["icons"]:
        path = _static_path(icon["src"])
        assert path.is_file(), f"Ícone ausente: {icon['src']}"
        assert icon["type"] == "image/png"
        width, height = (int(part) for part in icon["sizes"].split("x"))
        assert _png_size(path) == (width, height)


def test_manifest_shortcuts_point_to_real_pages(client):
    data = json.loads(client.get(reverse("core:manifest")).content)

    shortcuts = {item["name"]: item for item in data["shortcuts"]}
    assert set(shortcuts) == {"Nova compra", "Relatório mensal", "Novo cartão"}
    assert shortcuts["Nova compra"]["url"] == reverse("cards:purchase_create")
    assert shortcuts["Relatório mensal"]["url"] == reverse("core:monthly_report")
    assert shortcuts["Novo cartão"]["url"] == reverse("cards:card_create")

    for shortcut in shortcuts.values():
        assert shortcut["description"]
        assert shortcut["icons"]
        for icon in shortcut["icons"]:
            path = _static_path(icon["src"])
            assert path.is_file()
            width, height = (int(part) for part in icon["sizes"].split("x"))
            assert _png_size(path) == (width, height)


# ---------------------------------------------------------------------------
# Service worker
# ---------------------------------------------------------------------------
def test_service_worker_headers_and_version(client):
    version = static_cache_version()
    assert len(version) == 12
    assert all(char in "0123456789abcdef" for char in version)

    response = client.get(reverse("core:service_worker"))

    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/javascript")
    assert response["Service-Worker-Allowed"] == "/"
    assert response["Cache-Control"] == "no-cache, no-store, must-revalidate"

    body = response.content.decode()
    assert body.startswith('"use strict";')
    assert f'const CACHE_VERSION = "{version}";' in body
    assert 'const OFFLINE_URL = "/offline/";' in body
    assert "?v=${CACHE_VERSION}" in body
    assert "self.skipWaiting()" in body
    assert "self.clients.claim()" in body


def test_service_worker_precaches_only_public_assets(client):
    body = client.get(reverse("core:service_worker")).content.decode()

    for url in (
        "/static/css/main.css",
        "/static/js/main.js",
        "/static/icons/icon-192.png",
        "/static/icons/icon-512.png",
        "/static/icons/apple-touch-icon.png",
    ):
        assert f'"{url}"' in body
        assert _static_path(url).is_file()

    # Nenhuma página autenticada/privada entra no service worker.
    for private in ("/purchases/", "/cards/", "/reports/", "/accounts/", "/admin/"):
        assert private not in body


def test_service_worker_never_caches_navigation_html(client):
    body = client.get(reverse("core:service_worker")).content.decode()

    # Navegação: rede primeiro, fallback para a página offline pública.
    assert 'request.mode === "navigate"' in body
    assert "caches.match(OFFLINE_URL, { ignoreSearch: true })" in body
    assert 'return new Response("Você está sem conexão.' in body
    # Apenas /static/ é guardado em cache em tempo de execução.
    assert 'url.pathname.startsWith("/static/")' in body
    assert "caches.open(STATIC_CACHE).then((cache) => cache.put(request, copy))" in body
    # Domínios externos (CDN do Bootstrap) passam direto pela rede.
    assert "url.origin !== self.location.origin" in body


def test_cache_version_is_deterministic_and_invalidates_on_change(tmp_path, settings):
    static_dir = tmp_path / "static"
    (static_dir / "css").mkdir(parents=True)
    css = static_dir / "css" / "main.css"
    css.write_text("body { color: red; }", encoding="utf-8")

    offline = tmp_path / "templates" / "pwa" / "offline.html"
    offline.parent.mkdir(parents=True)
    offline.write_text("<h1>Offline</h1>", encoding="utf-8")

    settings.BASE_DIR = tmp_path

    first = static_cache_version()
    assert first == static_cache_version()
    assert len(first) == 12

    css.write_text("body { color: blue; }", encoding="utf-8")
    second = static_cache_version()
    assert second != first

    offline.write_text("<h1>Sem rede</h1>", encoding="utf-8")
    assert static_cache_version() != second


# ---------------------------------------------------------------------------
# Página offline
# ---------------------------------------------------------------------------
def test_offline_page_is_public_self_contained_and_neutral(client):
    response = client.get(reverse("core:offline"))

    assert response.status_code == 200
    assert response["X-Robots-Tag"] == "noindex"

    html = response.content.decode()
    assert "Você está sem conexão" in html
    assert "Tentar novamente" in html
    assert "noindex" in html
    assert 'addEventListener("online"' in html

    # Sem dependências externas: precisa funcionar com a rede desligada.
    assert "cdn.jsdelivr" not in html
    assert "<script src=" not in html
    assert "<link" not in html
    assert "https://" not in html
    assert "http://" not in html.replace("http://www.w3.org/2000/svg", "")

    # Página pública e neutra: nada de dados, rotas privadas ou CSRF.
    for token in ("/purchases/", "/cards/", "/accounts/", "csrfmiddlewaretoken", "admin"):
        assert token not in html


# ---------------------------------------------------------------------------
# Template base e arquivos do front-end
# ---------------------------------------------------------------------------
def test_base_template_exposes_pwa_metadata_and_install_banner(client):
    response = client.get(reverse("core:login"))
    html = response.content.decode()

    assert 'viewport-fit=cover' in html
    assert '<link rel="manifest" href="/manifest.webmanifest">' in html
    assert 'rel="apple-touch-icon"' in html
    assert "/static/icons/apple-touch-icon.png" in html
    assert 'rel="icon"' in html
    assert 'name="apple-mobile-web-app-capable" content="yes"' in html
    assert 'name="apple-mobile-web-app-title" content="Gastos Cartão"' in html
    assert 'name="theme-color"' in html
    assert f'data-sw-url="{reverse("core:service_worker")}"' in html

    assert 'id="gc-install-banner"' in html
    assert 'id="gc-install-action"' in html
    assert 'id="gc-install-dismiss"' in html
    assert 'id="gc-install-banner" class="gc-install-banner" role="region" aria-label="Instalar o aplicativo" hidden' in html


def test_frontend_assets_implement_install_banner_and_month_fallback():
    base = settings.BASE_DIR
    js = (base / "static" / "js" / "main.js").read_text(encoding="utf-8")
    css = (base / "static" / "css" / "main.css").read_text(encoding="utf-8")

    for snippet in (
        "navigator.serviceWorker.register",
        'window.isSecureContext',
        "beforeinstallprompt",
        "appinstalled",
        "gc-install-dismissed",
        "display-mode: standalone",
        "Adicionar à Tela de Início",
        "supportsMonthInput",
        "gc-month-fallback",
        'input.type = "hidden"',
        'padStart(2, "0")',
    ):
        assert snippet in js, f"Trecho ausente em main.js: {snippet}"

    for snippet in (
        "[hidden]",
        ".gc-install-banner",
        "@media (display-mode: standalone)",
        ".gc-month-fallback",
        "env(safe-area-inset",
    ):
        assert snippet in css, f"Trecho ausente em main.css: {snippet}"


def test_install_banner_never_covers_guest_pages(client):
    # Login e cadastro não têm a classe que libera o banner de instalação.
    for name in ("core:login", "core:signup"):
        html = client.get(reverse(name)).content.decode()
        assert 'class="gc-body' in html
        assert "gc-authed" not in html

    base = settings.BASE_DIR
    js = (base / "static" / "js" / "main.js").read_text(encoding="utf-8")
    css = (base / "static" / "css" / "main.css").read_text(encoding="utf-8").replace("\r\n", "\n")

    # O JS só inicializa o banner em páginas autenticadas e não fica preso no
    # estado "Aguardando permissão do navegador…".
    assert 'const isAuthedPage = document.body.classList.contains("gc-authed");' in js
    assert "if (banner && isAuthedPage)" in js
    assert "Aguardando permissão do navegador" not in js

    # O CSS esconde o banner em páginas públicas (defesa em profundidade).
    assert (
        "body:not(.gc-authed) .gc-install-banner {\n"
        "  display: none !important;\n"
        "}"
    ) in css


# ---------------------------------------------------------------------------
# Ícones
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("name", "size"),
    [
        ("icon-192.png", 192),
        ("icon-512.png", 512),
        ("icon-maskable-192.png", 192),
        ("icon-maskable-512.png", 512),
        ("apple-touch-icon.png", 180),
        ("icon-96.png", 96),
        ("favicon-32.png", 32),
    ],
)
def test_icon_png_dimensions(name, size):
    path = settings.BASE_DIR / "static" / "icons" / name
    assert path.is_file(), f"Ícone ausente: {name}"
    assert _png_size(path) == (size, size)


def test_favicon_ico_and_svg_icon_exist():
    icons = settings.BASE_DIR / "static" / "icons"

    ico = (icons / "favicon.ico").read_bytes()
    assert ico[:4] == b"\x00\x00\x01\x00"

    svg = (icons / "icon.svg").read_text(encoding="utf-8")
    assert svg.lstrip().startswith("<svg")
    assert 'viewBox="0 0 64 64"' in svg
