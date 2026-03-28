"""
config.py
=========
Toda la configuración del agente en un solo lugar.
Las variables sensibles vienen de .env (local) o de Railway (nube).
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ─── APIs ─────────────────────────────────────────────────────────────────────
IDEALISTA_API_KEY  = os.getenv("IDEALISTA_API_KEY", "")
IDEALISTA_SECRET   = os.getenv("IDEALISTA_SECRET", "")
ANTHROPIC_API_KEY  = os.getenv("ANTHROPIC_API_KEY", "")
TELEGRAM_TOKEN     = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID", "")

# ─── Comportamiento del agente ────────────────────────────────────────────────
SCORE_MINIMO_ALERTA = int(os.getenv("SCORE_MINIMO_ALERTA", "72"))
INTERVALO_HORAS     = int(os.getenv("INTERVALO_HORAS", "4"))

# ─── Búsquedas en Idealista ──────────────────────────────────────────────────
# locationId: códigos oficiales de la API de Idealista para Madrid
# Formato: 0-EU-ES-28-07-001-{código_barrio}
ZONAS_BUSQUEDA = [
    {"nombre": "Chamberí",          "location_id": "0-EU-ES-28-07-001-079"},
    {"nombre": "Chamartín",         "location_id": "0-EU-ES-28-07-001-054"},
    {"nombre": "Tetuán",            "location_id": "0-EU-ES-28-07-001-120"},
    {"nombre": "Salamanca",         "location_id": "0-EU-ES-28-07-001-099"},
    {"nombre": "Retiro",            "location_id": "0-EU-ES-28-07-001-097"},
    {"nombre": "Arganzuela",        "location_id": "0-EU-ES-28-07-001-026"},
]

FILTROS_BUSQUEDA = {
    "operation":    "sale",
    "propertyType": "homes",
    "minPrice":     240000,
    "maxPrice":     400000,
    "minSize":      60,
    "maxItems":     50,
    "order":        "publicationDate",
    "sort":         "desc",
    # Solo plantas intermedias y últimas (no bajos)
    "floor":        "2,3,4,5,6,7,8,9,10,11,12",
}

# ─── Precios de referencia €/m² por zona (mercado 2025) ──────────────────────
PRECIOS_REFERENCIA_M2 = {
    "Chamberí":   5_800,
    "Chamartín":  5_200,
    "Tetuán":     4_100,
    "Salamanca":  7_200,
    "Retiro":     5_900,
    "Arganzuela": 4_400,
}

# ─── Alquiler estimado €/m²/mes por zona ─────────────────────────────────────
ALQUILER_M2_MES = {
    "Chamberí":   22,
    "Chamartín":  19,
    "Tetuán":     16,
    "Salamanca":  26,
    "Retiro":     21,
    "Arganzuela": 17,
}

# ─── Zonas y calles penalizadas / priorizadas ─────────────────────────────────
TETUÁN_CALLES_BUENAS    = ["sor angela de la cruz", "general peron", "orense", "azca", "raimundo fernandez villaverde"]
TETUÁN_ZONAS_PENALIZADAS = ["bellas vistas", "valdeacederas", "berruguete"]

# ─── Base de datos ────────────────────────────────────────────────────────────
DB_PATH = "pisos.db"
