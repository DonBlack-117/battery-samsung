"""Escenarios de comportamiento escritos antes de la auditoría del 2026-12-21.

Formato dado/cuando/entonces: si un arreglo rompe un flujo principal, falla aquí.
"""

import pytest
from fastapi.testclient import TestClient

from battery_sam.adb import DeviceNotConnectedError
from battery_sam.config import Settings
from battery_sam.web import create_app


@pytest.fixture
def client(service):
    return TestClient(create_app(Settings(), service), base_url="http://127.0.0.1:5000")


def test_dado_telefono_conectado_cuando_lee_dos_veces_seguidas_entonces_guarda_una(
    client, store
):
    # Dado un S24 Ultra conectado y un intervalo de guardado de 10 min
    # Cuando el dashboard pide la lectura dos veces seguidas
    primera = client.get("/api/current").json()
    segunda = client.get("/api/current").json()
    # Entonces solo la primera entra al historial
    assert primera["saved"] is True and segunda["saved"] is False
    assert len(store.readings("S24 Ultra", 1)) == 1


def test_dado_telefono_desconectado_cuando_pide_lectura_entonces_503_y_nada_guardado(
    client, shell, store
):
    # Dado que ADB no ve ningún teléfono
    shell.error = DeviceNotConnectedError("No hay teléfono conectado.")
    # Cuando el dashboard pide la lectura
    r = client.get("/api/current")
    # Entonces recibe 503 con un código para la interfaz y el historial queda vacío
    assert r.status_code == 503 and r.json()["error"]["code"]
    assert store.readings("S24 Ultra", 1) == []


def test_dado_historial_cuando_exporta_csv_entonces_archivo_con_nombre_seguro(client):
    # Dado un historial con una lectura
    client.get("/api/current")
    # Cuando exporta el CSV
    r = client.get("/api/export.csv", params={"model": "S24 Ultra"})
    # Entonces baja un CSV con encabezado y nombre de archivo sin espacios
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "battery_history_S24_Ultra.csv" in r.headers["content-disposition"]
    assert len(r.text.strip().splitlines()) == 2


def test_dado_otro_sitio_cuando_pide_el_csv_entonces_403_sin_datos(client):
    # Dado un historial guardado
    client.get("/api/current")
    # Cuando una página de otro sitio intenta bajar el CSV
    r = client.get("/api/export.csv", headers={"Sec-Fetch-Site": "cross-site"})
    # Entonces se rechaza y no sale ninguna fila
    assert r.status_code == 403 and "health" not in r.text


def test_dado_modelo_inventado_cuando_exporta_entonces_404(client):
    # Dado un modelo que no está en el catálogo
    # Cuando se pide su CSV
    r = client.get("/api/export.csv", params={"model": "Nokia 3310"})
    # Entonces 404 y ningún archivo
    assert r.status_code == 404 and r.json()["error"]["code"] == "unknown_model"


@pytest.mark.parametrize("days", [0, 3651, -1])
def test_dado_dias_fuera_de_rango_cuando_pide_historial_entonces_422(client, days):
    # Dado un rango de días fuera de 1-3650
    # Cuando se pide el historial
    r = client.get("/api/history", params={"days": days})
    # Entonces se valida antes de consultar la base
    assert r.status_code == 422
