"""
main.py
=======
Orquestador principal del agente.
Ejecuta el ciclo completo: buscar → analizar → guardar → alertar.
También arranca el scheduler para ejecución periódica.
"""

import time
import logging
from datetime import datetime
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger

from config import INTERVALO_HORAS, SCORE_MINIMO_ALERTA
from database import inicializar_db, piso_existe, guardar_piso, obtener_pisos_sin_alerta, marcar_alerta_enviada
from idealista_client import obtener_todos_pisos
from analyzer import analizar_piso
from telegram_notifier import enviar_alerta, enviar_resumen_diario, enviar_mensaje_inicio

logging.basicConfig(
    level   = logging.INFO,
    format  = "%(asctime)s [%(levelname)s] %(message)s",
    datefmt = "%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)


def ciclo_completo():
    """
    Un ciclo completo del agente:
    1. Obtener pisos de Idealista
    2. Filtrar nuevos (no vistos antes)
    3. Analizar con Claude
    4. Guardar en base de datos
    5. Enviar alertas de los que superen el score mínimo
    """
    inicio = datetime.now()
    log.info("=" * 60)
    log.info(f"CICLO INICIADO — {inicio.strftime('%Y-%m-%d %H:%M:%S')}")
    log.info("=" * 60)

    # ── 1. Obtener pisos ─────────────────────────────────────────
    log.info("Paso 1/4 — Buscando pisos en Idealista...")
    try:
        pisos_raw = obtener_todos_pisos()
    except Exception as e:
        log.error(f"Error obteniendo pisos: {e}")
        return

    log.info(f"→ {len(pisos_raw)} pisos obtenidos en total")

    # ── 2. Filtrar ya vistos ──────────────────────────────────────
    nuevos = [p for p in pisos_raw if not piso_existe(p["id"])]
    log.info(f"Paso 2/4 — {len(nuevos)} pisos nuevos (no vistos antes)")

    if not nuevos:
        log.info("Sin pisos nuevos en este ciclo.")
        return

    # ── 3. Analizar con Claude ────────────────────────────────────
    log.info("Paso 3/4 — Analizando con Claude API...")
    pisos_analizados = []
    for i, piso in enumerate(nuevos, 1):
        log.info(f"  [{i}/{len(nuevos)}] {piso['zona']} — {piso.get('titulo', piso['id'])[:60]}")
        try:
            piso_analizado = analizar_piso(piso)
            pisos_analizados.append(piso_analizado)
            log.info(f"    → Score: {piso_analizado['score_total']}/100 — {piso_analizado['clasificacion']}")
        except Exception as e:
            log.error(f"    ✗ Error analizando {piso['id']}: {e}")
            pisos_analizados.append(piso)  # Guardar sin análisis antes de perderlo
        time.sleep(1)  # Pequeña pausa entre llamadas a Claude

    # ── 4. Guardar en base de datos ───────────────────────────────
    log.info("Paso 4/4 — Guardando en base de datos...")
    for p in pisos_analizados:
        try:
            guardar_piso(p)
        except Exception as e:
            log.error(f"  ✗ Error guardando {p.get('id')}: {e}")

    # ── 5. Enviar alertas ─────────────────────────────────────────
    candidatos = obtener_pisos_sin_alerta(SCORE_MINIMO_ALERTA)
    log.info(f"\n🚨 {len(candidatos)} pisos con score ≥{SCORE_MINIMO_ALERTA} sin alerta enviada")

    for piso in candidatos:
        enviado = enviar_alerta(piso)
        if enviado:
            marcar_alerta_enviada(piso["id"])
        time.sleep(2)  # Evitar flood en Telegram

    # Resumen del ciclo
    duracion = (datetime.now() - inicio).seconds
    log.info(f"\n✓ Ciclo completado en {duracion}s")
    log.info(f"  Nuevos analizados: {len(pisos_analizados)}")
    log.info(f"  Alertas enviadas: {len(candidatos)}")
    log.info("=" * 60)


def arrancar():
    """Punto de entrada principal."""
    log.info("🏠 AGENTE DE PISOS MADRID — Arrancando...")

    # Inicializar base de datos
    inicializar_db()

    # Avisar por Telegram que el agente ha arrancado
    enviar_mensaje_inicio()

    # Ejecutar un ciclo inmediato al arrancar
    log.info("Ejecutando ciclo inicial...")
    ciclo_completo()

    # Programar ciclos periódicos
    scheduler = BlockingScheduler(timezone="Europe/Madrid")
    scheduler.add_job(
        ciclo_completo,
        trigger  = IntervalTrigger(hours=INTERVALO_HORAS),
        id       = "ciclo_pisos",
        name     = f"Ciclo cada {INTERVALO_HORAS}h",
        max_instances = 1,   # Evitar solapamiento
        misfire_grace_time = 300,
    )

    # Resumen diario a las 9:00
    scheduler.add_job(
        lambda: enviar_resumen_diario([]),
        "cron",
        hour = 9,
        minute = 0,
        id = "resumen_diario",
    )

    log.info(f"✓ Scheduler activo — ciclo cada {INTERVALO_HORAS} horas")
    log.info("  (Ctrl+C para detener)\n")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("Agente detenido.")


if __name__ == "__main__":
    arrancar()
