"""
idealista_client.py
===================
Cliente oficial para la API de Idealista.
Gestiona autenticación OAuth2 y búsqueda de propiedades.

Documentación API: https://developers.idealista.com/access-request
"""

import time
import base64
import requests
from config import (
    IDEALISTA_API_KEY, IDEALISTA_SECRET,
    ZONAS_BUSQUEDA, FILTROS_BUSQUEDA
)

BASE_URL   = "https://api.idealista.com"
TOKEN_URL  = f"{BASE_URL}/oauth/token"
SEARCH_URL = f"{BASE_URL}/3.5/es/search"

_token_cache = {"token": None, "expires_at": 0}


def _obtener_token() -> str:
    """OAuth2 client_credentials. El token dura ~7 días, lo cacheamos."""
    ahora = time.time()
    if _token_cache["token"] and ahora < _token_cache["expires_at"] - 60:
        return _token_cache["token"]

    credenciales = base64.b64encode(
        f"{IDEALISTA_API_KEY}:{IDEALISTA_SECRET}".encode()
    ).decode()

    r = requests.post(
        TOKEN_URL,
        headers={
            "Authorization": f"Basic {credenciales}",
            "Content-Type":  "application/x-www-form-urlencoded",
        },
        data={"grant_type": "client_credentials", "scope": "read"},
        timeout=15,
    )
    r.raise_for_status()
    data = r.json()

    _token_cache["token"]      = data["access_token"]
    _token_cache["expires_at"] = ahora + data.get("expires_in", 604800)

    print("✓ Token Idealista obtenido")
    return _token_cache["token"]


def buscar_zona(zona: dict) -> list:
    """
    Busca pisos en una zona concreta.
    Devuelve lista de propiedades crudas de la API.
    """
    token = _obtener_token()

    params = {
        **FILTROS_BUSQUEDA,
        "locationId": zona["location_id"],
        "country":    "es",
        "language":   "es",
        "numPage":    1,
    }

    r = requests.get(
        SEARCH_URL,
        headers={"Authorization": f"Bearer {token}"},
        params=params,
        timeout=20,
    )

    if r.status_code == 401:
        # Token expirado — forzar renovación
        _token_cache["token"] = None
        token = _obtener_token()
        r = requests.get(
            SEARCH_URL,
            headers={"Authorization": f"Bearer {token}"},
            params=params,
            timeout=20,
        )

    if r.status_code != 200:
        print(f"  ⚠ Error {r.status_code} en zona {zona['nombre']}: {r.text[:200]}")
        return []

    data = r.json()
    elementos = data.get("elementList", [])
    print(f"  ✓ {zona['nombre']}: {len(elementos)} pisos encontrados")
    return elementos


def normalizar_piso(raw: dict, nombre_zona: str) -> dict:
    """
    Convierte el JSON crudo de Idealista a nuestro formato interno.
    Todos los campos que usamos después están aquí.
    """
    precio  = raw.get("price")
    metros  = raw.get("size")
    precio_m2 = round(precio / metros, 0) if precio and metros else None

    return {
        "id":           str(raw.get("propertyCode", "")),
        "zona":         nombre_zona,
        "titulo":       raw.get("suggestedTexts", {}).get("title", raw.get("description", "")[:80]),
        "url":          raw.get("url", ""),
        "precio":       precio,
        "metros":       metros,
        "precio_m2":    precio_m2,
        "habitaciones": raw.get("rooms"),
        "planta":       str(raw.get("floor", "")),
        "direccion":    raw.get("address", ""),
        "descripcion":  raw.get("description", ""),
        "tiene_ascensor": raw.get("hasLift"),
        "exterior":     raw.get("exterior"),
        "tiene_terraza": raw.get("hasTerrace"),
        "tiene_garaje": raw.get("parkingSpace", {}).get("hasParkingSpace") if raw.get("parkingSpace") else False,
        "anyo_construccion": raw.get("constructionYear"),
        "estado":       raw.get("status", ""),
        "raw_json":     raw,
    }


def obtener_todos_pisos() -> list:
    """Recorre todas las zonas y devuelve lista de pisos normalizados."""
    todos = []
    for zona in ZONAS_BUSQUEDA:
        print(f"\n→ Buscando en {zona['nombre']}...")
        try:
            raw_list = buscar_zona(zona)
            for raw in raw_list:
                piso = normalizar_piso(raw, zona["nombre"])
                todos.append(piso)
            time.sleep(2)  # Respetar rate limits
        except Exception as e:
            print(f"  ✗ Error en {zona['nombre']}: {e}")
    return todos
