"""
telegram_notifier.py
====================
Envía alertas a Telegram cuando aparece un piso con score alto.
Formato rico con todos los datos relevantes de un vistazo.
"""

import asyncio
import requests
from config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, SCORE_MINIMO_ALERTA


def _emoji_clasificacion(clasificacion: str) -> str:
    mapa = {
        "CHOLLO":      "🔥",
        "BUENA COMPRA": "🟢",
        "PRECIO JUSTO": "🟡",
        "CARO":         "🔴",
    }
    return mapa.get(clasificacion, "❓")


def _emoji_calle(calidad: str) -> str:
    return {"BUENA": "✅", "MEDIA": "🟡", "MALA": "🔴"}.get(calidad, "❓")


def _emoji_derramas(riesgo: str) -> str:
    return {"BAJO": "✅", "MEDIO": "⚠️", "ALTO": "🔴"}.get(riesgo, "❓")


def construir_mensaje(piso: dict) -> str:
    emoji = _emoji_clasificacion(piso.get("clasificacion", ""))

    precio_str   = f"{piso['precio']:,.0f}€" if piso.get("precio") else "–"
    pm2_str      = f"{piso['precio_m2']:,.0f}€/m²" if piso.get("precio_m2") else "–"
    metros_str   = f"{piso['metros']:.0f}m²" if piso.get("metros") else "–"
    desc_str     = f"{piso['descuento_pct']:+.1f}% vs mercado" if piso.get("descuento_pct") else "–"
    rent_str     = f"{piso['rentabilidad']:.2f}%" if piso.get("rentabilidad") else "–"
    alq_str      = f"~{piso['alquiler_est']:,.0f}€/mes" if piso.get("alquiler_est") else "–"
    reforma_str  = f"{piso['reforma_estimada']:,.0f}€" if piso.get("reforma_estimada") else "Sin reforma"

    red_flags = piso.get("red_flags", [])
    positivos = piso.get("positivos", [])
    flags_str = "\n".join(f"  ⚠️ {f}" for f in red_flags[:4]) if red_flags else "  Ninguno detectado"
    pos_str   = "\n".join(f"  ✅ {p}" for p in positivos[:4]) if positivos else "  Sin destacados"

    mensaje = f"""
{emoji} *{piso.get('clasificacion', 'NUEVO PISO')}* — Score: *{piso.get('score_total', 0)}/100*

📍 *{piso.get('zona', '')}* · {piso.get('direccion', 'Sin dirección')}

💰 *{precio_str}* · {pm2_str} · {metros_str}
📊 {desc_str} · Margen negociación: ~{piso.get('margen_neg_pct', 0)}%
🏠 Alquiler estimado: {alq_str} · Rentabilidad bruta: {rent_str}
🔧 Reforma estimada: {reforma_str}

📐 Scoring detallado:
  Personal: {piso.get('score_personal', 0)}/40 · Inversión: {piso.get('score_inversion', 0)}/30
  Alquiler: {piso.get('score_alquiler', 0)}/20 · Edificio: {piso.get('score_edificio', 0)}/10

🏘️ Calidad calle: {_emoji_calle(piso.get('calidad_calle', ''))} {piso.get('calidad_calle', '–')}
🏗️ Riesgo derramas: {_emoji_derramas(piso.get('riesgo_derramas', ''))} {piso.get('riesgo_derramas', '–')}

🔴 Red flags:
{flags_str}

✅ Puntos a favor:
{pos_str}

💬 Argumentos negociación:
  _{piso.get('argumentos_negociacion', '–')}_

🎯 Conclusión: *{piso.get('conclusion', '–')}*

🔗 {piso.get('url', '')}
""".strip()

    return mensaje


def enviar_alerta(piso: dict) -> bool:
    """Envía mensaje a Telegram. Devuelve True si fue exitoso."""
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("  ⚠ Telegram no configurado (TELEGRAM_TOKEN o TELEGRAM_CHAT_ID vacíos)")
        return False

    mensaje = construir_mensaje(piso)
    url     = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"

    try:
        r = requests.post(url, json={
            "chat_id":    TELEGRAM_CHAT_ID,
            "text":       mensaje,
            "parse_mode": "Markdown",
            "disable_web_page_preview": False,
        }, timeout=10)

        if r.status_code == 200:
            print(f"  ✓ Alerta Telegram enviada: {piso.get('titulo', piso['id'])}")
            return True
        else:
            print(f"  ✗ Error Telegram {r.status_code}: {r.text[:200]}")
            return False

    except Exception as e:
        print(f"  ✗ Excepción Telegram: {e}")
        return False


def enviar_resumen_diario(pisos: list):
    """Resumen diario con el top 5 del día."""
    if not pisos:
        texto = "📭 *Resumen diario* — Sin nuevas oportunidades hoy."
    else:
        top5 = sorted(pisos, key=lambda x: x.get("score_total", 0), reverse=True)[:5]
        lineas = [f"📊 *Resumen diario* — {len(pisos)} pisos analizados\n"]
        for i, p in enumerate(top5, 1):
            emoji = _emoji_clasificacion(p.get("clasificacion", ""))
            lineas.append(
                f"{i}. {emoji} *{p.get('zona', '')}* — Score {p.get('score_total', 0)}/100"
                f" · {p.get('precio', 0):,.0f}€ · {p.get('clasificacion', '')}"
            )
        texto = "\n".join(lineas)

    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        requests.post(url, json={
            "chat_id":    TELEGRAM_CHAT_ID,
            "text":       texto,
            "parse_mode": "Markdown",
        }, timeout=10)
    except Exception as e:
        print(f"  ✗ Error resumen diario: {e}")


def enviar_mensaje_inicio():
    """Avisa por Telegram que el agente ha arrancado."""
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        requests.post(url, json={
            "chat_id":    TELEGRAM_CHAT_ID,
            "text":       "🤖 *Agente de pisos Madrid iniciado*\nMonitorizando Chamberí, Chamartín, Tetuán, Salamanca, Retiro y Arganzuela cada 4 horas.",
            "parse_mode": "Markdown",
        }, timeout=10)
    except Exception:
        pass
