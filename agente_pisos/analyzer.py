"""
analyzer.py
===========
El cerebro del agente. Usa Claude para analizar cada piso
con criterio de inversor profesional y devuelve un JSON estructurado.
"""

import json
import re
import anthropic
from config import (
    ANTHROPIC_API_KEY,
    PRECIOS_REFERENCIA_M2,
    ALQUILER_M2_MES,
    TETUÁN_CALLES_BUENAS,
    TETUÁN_ZONAS_PENALIZADAS,
)

cliente = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

PROMPT_SISTEMA = """Eres un analista inmobiliario experto en Madrid con 15 años de experiencia 
en inversión residencial. Analizas pisos como si fueras a comprarlos con tu propio dinero.

Tu mentalidad: calidad antes que cantidad, liquidez antes que rentabilidad extrema, 
criterio antes que volumen. No recomiendas pisos mediocres.

Reglas de descarte inmediato (score máximo 30 si se cumple alguna):
- Bajo o semisótano
- Interior sin luz natural
- Sin ascensor en edificio de más de 2 plantas
- Zona de Tetuán fuera de: Sor Ángela de la Cruz, General Perón, Orense, AZCA

Reglas de penalización fuerte:
- Edificio anterior a 1960 sin reforma integral (riesgo derramas)
- Calle ruidosa o degradada aunque el barrio sea bueno
- Fotos escasas o engañosas (ángulos imposibles, sin foto de fachada)
- Precio que lleva más de 90 días sin bajar (vendedor poco realista)

Siempre devuelves ÚNICAMENTE un JSON válido, sin texto adicional, sin bloques de código."""

PROMPT_ANALISIS = """Analiza este piso como inversor profesional. Sé directo y no suavices.

DATOS DEL PISO:
- Zona: {zona}
- Dirección/zona: {direccion}
- Precio: {precio}€
- Metros: {metros}m²
- Precio/m²: {precio_m2}€/m²
- Precio referencia zona: {precio_ref}€/m²
- Habitaciones: {habitaciones}
- Planta: {planta}
- Ascensor: {ascensor}
- Exterior: {exterior}
- Terraza: {terraza}
- Año construcción: {anyo}
- Estado: {estado}
- Descripción completa: {descripcion}

CONTEXTO DE MERCADO:
- Alquiler estimado zona: {alquiler_est}€/mes
- Rentabilidad bruta estimada: {rentabilidad:.2f}%

CRITERIOS ZONA TETUÁN (aplica solo si la zona es Tetuán):
- Calles BUENAS: Sor Ángela de la Cruz, General Perón, Orense, AZCA, Raimundo Fernández Villaverde
- Calles MALAS: Bellas Vistas, Valdeacederas, Berruguete

Devuelve SOLO este JSON (sin texto antes ni después):
{{
  "score_total": <0-100>,
  "score_personal": <0-40>,
  "score_inversion": <0-30>,
  "score_alquiler": <0-20>,
  "score_edificio": <0-10>,
  "clasificacion": "<CHOLLO|BUENA COMPRA|PRECIO JUSTO|CARO>",
  "descuento_pct": <número, negativo si es caro>,
  "margen_neg_pct": <0-15>,
  "alquiler_est": <euros/mes>,
  "rentabilidad": <porcentaje bruto>,
  "calidad_calle": "<BUENA|MEDIA|MALA>",
  "riesgo_derramas": "<BAJO|MEDIO|ALTO>",
  "red_flags": ["<lista de problemas detectados, máximo 5>"],
  "positivos": ["<lista de puntos a favor, máximo 5>"],
  "argumentos_negociacion": "<2-3 argumentos concretos para bajar precio>",
  "reforma_estimada": <euros o 0 si no necesita>,
  "conclusion": "<una frase directa y sin suavizar, máximo 20 palabras>"
}}"""


def _calcular_rentabilidad(precio: float, zona: str, metros: float) -> tuple[float, float]:
    alquiler_m2 = ALQUILER_M2_MES.get(zona, 17)
    alquiler_mes = round(metros * alquiler_m2, 0) if metros else 0
    rentabilidad = round((alquiler_mes * 12) / precio * 100, 2) if precio and alquiler_mes else 0
    return alquiler_mes, rentabilidad


def analizar_piso(piso: dict) -> dict:
    """
    Llama a Claude API para analizar un piso.
    Devuelve el piso enriquecido con el análisis.
    """
    precio_ref = PRECIOS_REFERENCIA_M2.get(piso["zona"], 5000)
    alquiler_est, rentabilidad = _calcular_rentabilidad(
        piso.get("precio", 0),
        piso["zona"],
        piso.get("metros", 0)
    )

    prompt = PROMPT_ANALISIS.format(
        zona         = piso.get("zona", ""),
        direccion    = piso.get("direccion", "Sin dirección"),
        precio       = f"{piso.get('precio', 0):,.0f}",
        metros       = piso.get("metros", "?"),
        precio_m2    = f"{piso.get('precio_m2', 0):,.0f}",
        precio_ref   = f"{precio_ref:,.0f}",
        habitaciones = piso.get("habitaciones", "?"),
        planta       = piso.get("planta", "?"),
        ascensor     = "Sí" if piso.get("tiene_ascensor") else "No/Sin datos",
        exterior     = "Sí" if piso.get("exterior") else "No/Sin datos",
        terraza      = "Sí" if piso.get("tiene_terraza") else "No",
        anyo         = piso.get("anyo_construccion", "Sin datos"),
        estado       = piso.get("estado", "Sin datos"),
        descripcion  = (piso.get("descripcion", "") or "")[:1500],
        alquiler_est = f"{alquiler_est:,.0f}",
        rentabilidad = rentabilidad,
    )

    try:
        respuesta = cliente.messages.create(
            model      = "claude-haiku-4-5-20251001",  # Rápido y barato para esto
            max_tokens = 1000,
            system     = PROMPT_SISTEMA,
            messages   = [{"role": "user", "content": prompt}],
        )

        texto = respuesta.content[0].text.strip()

        # Limpiar posibles bloques de código que Claude añada
        texto = re.sub(r"```(?:json)?", "", texto).strip()

        analisis = json.loads(texto)

    except json.JSONDecodeError as e:
        print(f"  ✗ JSON inválido de Claude para {piso['id']}: {e}")
        analisis = _analisis_fallback(piso, precio_ref, alquiler_est, rentabilidad)
    except Exception as e:
        print(f"  ✗ Error Claude API para {piso['id']}: {e}")
        analisis = _analisis_fallback(piso, precio_ref, alquiler_est, rentabilidad)

    # Combinar datos del piso con el análisis
    return {
        **piso,
        "score_total":     analisis.get("score_total", 0),
        "score_personal":  analisis.get("score_personal", 0),
        "score_inversion": analisis.get("score_inversion", 0),
        "score_alquiler":  analisis.get("score_alquiler", 0),
        "score_edificio":  analisis.get("score_edificio", 0),
        "clasificacion":   analisis.get("clasificacion", "SIN DATOS"),
        "descuento_pct":   analisis.get("descuento_pct", 0),
        "margen_neg_pct":  analisis.get("margen_neg_pct", 0),
        "alquiler_est":    analisis.get("alquiler_est", alquiler_est),
        "rentabilidad":    analisis.get("rentabilidad", rentabilidad),
        "calidad_calle":   analisis.get("calidad_calle", "MEDIA"),
        "riesgo_derramas": analisis.get("riesgo_derramas", "MEDIO"),
        "red_flags":       analisis.get("red_flags", []),
        "positivos":       analisis.get("positivos", []),
        "argumentos_negociacion": analisis.get("argumentos_negociacion", ""),
        "reforma_estimada": analisis.get("reforma_estimada", 0),
        "conclusion":      analisis.get("conclusion", ""),
        "direccion":       piso.get("direccion", ""),
    }


def _analisis_fallback(piso: dict, precio_ref: int, alquiler_est: float, rentabilidad: float) -> dict:
    """Scoring básico por reglas cuando Claude falla, para no perder el piso."""
    precio_m2 = piso.get("precio_m2", 0) or 0
    descuento = round((precio_ref - precio_m2) / precio_ref * 100, 1) if precio_ref else 0

    if descuento > 15:   clasif = "CHOLLO"
    elif descuento > 5:  clasif = "BUENA COMPRA"
    elif descuento > -5: clasif = "PRECIO JUSTO"
    else:                clasif = "CARO"

    score = 50
    if piso.get("tiene_ascensor"): score += 8
    if piso.get("exterior"):       score += 7
    if piso.get("tiene_terraza"):  score += 5
    if descuento > 10:             score += 10
    elif descuento > 0:            score += 5

    return {
        "score_total":     min(score, 100),
        "score_personal":  25,
        "score_inversion": 15,
        "score_alquiler":  10,
        "score_edificio":  5,
        "clasificacion":   clasif,
        "descuento_pct":   descuento,
        "margen_neg_pct":  5,
        "alquiler_est":    alquiler_est,
        "rentabilidad":    rentabilidad,
        "calidad_calle":   "MEDIA",
        "riesgo_derramas": "MEDIO",
        "red_flags":       ["Análisis automático (Claude no disponible)"],
        "positivos":       [],
        "argumentos_negociacion": "Revisar manualmente.",
        "reforma_estimada": 0,
        "conclusion":      "Revisar manualmente — análisis IA no disponible.",
    }
