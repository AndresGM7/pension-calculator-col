"""La app sirve la pagina y la calculadora desde el mismo origen que la API."""
import re
from pathlib import Path

from fastapi.testclient import TestClient

from src.api.main import app

LANDING = Path(__file__).resolve().parents[1] / "landing"
client = TestClient(app)


def test_raiz_sirve_la_pagina_html():
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert 'id="calc-form"' in r.text


def test_health_y_api_siguen_respondiendo_con_la_pagina_montada():
    assert client.get("/health").json()["status"] == "ok"
    r = client.get("/api/v1/pension/info/regimenes")
    assert r.status_code == 200


def test_calculadora_redirige_a_la_ancla():
    r = client.get("/calculadora", follow_redirects=False)
    assert r.status_code == 301
    assert r.headers["location"] == "/#calculadora"


def test_los_recursos_de_la_pagina_existen():
    for ruta in ("styles.css", "app.js", "favicon.svg", "fonts/piazzolla-latin-wght-normal.woff2", "fonts/chivo-mono-latin-wght-normal.woff2"):
        assert client.get("/" + ruta).status_code == 200, ruta


def test_la_pagina_no_carga_nada_de_terceros():
    html = (LANDING / "index.html").read_text(encoding="utf-8")
    css = (LANDING / "styles.css").read_text(encoding="utf-8")
    externos = re.findall(r'(?:src|href)="(https?://[^"]+)"', html)
    permitidos = ("github.com/AndresGM7", "andresgiraldo.dev", "ko-fi.com/andresgiraldo")
    assert all(any(p in url for p in permitidos) for url in externos), externos
    assert "http" not in css.replace("http://www.w3.org", "")


def test_la_pagina_no_promete_lo_que_no_existe():
    html = (LANDING / "index.html").read_text(encoding="utf-8").lower()
    for frase in ("comprar", "stripe", "usdt", "premium", "único comparador", "unico comparador"):
        assert frase not in html, frase


def test_el_script_llama_a_la_api_en_el_mismo_origen():
    js = (LANDING / "app.js").read_text(encoding="utf-8")
    assert 'const API = "/api/v1/pension"' in js
    assert "fly.dev" not in js


def test_rutas_desconocidas_de_la_api_responden_404_en_cualquier_metodo():
    for metodo in ("get", "post", "put", "delete"):
        r = getattr(client, metodo)("/api/v1/pension/no-existe")
        assert r.status_code == 404, metodo
    assert client.post("/api/otra").status_code == 404


def test_la_pagina_no_pide_el_salario_cuando_hay_historia_laboral():
    js = (LANDING / "app.js").read_text(encoding="utf-8")
    assert "synthetic && Number.isNaN(salario)" in js
    assert "toISOString" not in js


def test_ruta_existente_con_metodo_equivocado_responde_405_con_allow():
    r = client.post("/api/v1/pension/info/regimenes")
    assert r.status_code == 405
    assert "GET" in r.headers["allow"]


def test_metodos_poco_comunes_en_api_desconocida_responden_404():
    for metodo in ("TRACE", "PATCH", "HEAD"):
        assert client.request(metodo, "/api/otra").status_code == 404, metodo
