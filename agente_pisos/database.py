"""
database.py
===========
Gestión de la base de datos SQLite.
Guarda pisos, evita duplicados y registra historial de precios.
"""

import sqlite3
import json
from datetime import datetime
from config import DB_PATH


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def inicializar_db():
    conn = get_conn()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS pisos (
            id              TEXT PRIMARY KEY,
            zona            TEXT,
            titulo          TEXT,
            url             TEXT,
            precio          REAL,
            metros          REAL,
            precio_m2       REAL,
            habitaciones    INTEGER,
            planta          TEXT,
            direccion       TEXT,
            score_total     INTEGER,
            score_personal  INTEGER,
            score_inversion INTEGER,
            score_alquiler  INTEGER,
            score_edificio  INTEGER,
            clasificacion   TEXT,
            descuento_pct   REAL,
            margen_neg_pct  REAL,
            alquiler_est    REAL,
            rentabilidad    REAL,
            red_flags       TEXT,
            positivos       TEXT,
            calidad_calle   TEXT,
            riesgo_derramas TEXT,
            conclusion      TEXT,
            alerta_enviada  INTEGER DEFAULT 0,
            primera_vez     TEXT,
            ultima_vez      TEXT,
            raw_json        TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS historial_precios (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            piso_id   TEXT,
            precio    REAL,
            fecha     TEXT,
            FOREIGN KEY (piso_id) REFERENCES pisos(id)
        )
    """)

    conn.commit()
    conn.close()
    print("✓ Base de datos lista")


def piso_existe(piso_id: str) -> bool:
    conn = get_conn()
    row = conn.execute("SELECT id FROM pisos WHERE id = ?", (piso_id,)).fetchone()
    conn.close()
    return row is not None


def guardar_piso(datos: dict):
    """Inserta o actualiza un piso. Registra historial de precios si cambia."""
    conn = get_conn()
    ahora = datetime.now().isoformat()

    existe = conn.execute(
        "SELECT precio FROM pisos WHERE id = ?", (datos["id"],)
    ).fetchone()

    if existe:
        # Actualizar última vez visto
        conn.execute(
            "UPDATE pisos SET ultima_vez = ?, precio = ?, precio_m2 = ? WHERE id = ?",
            (ahora, datos.get("precio"), datos.get("precio_m2"), datos["id"])
        )
        # Registrar cambio de precio si lo hay
        if existe["precio"] and datos.get("precio") and existe["precio"] != datos["precio"]:
            conn.execute(
                "INSERT INTO historial_precios (piso_id, precio, fecha) VALUES (?, ?, ?)",
                (datos["id"], datos["precio"], ahora)
            )
    else:
        conn.execute("""
            INSERT INTO pisos VALUES (
                :id, :zona, :titulo, :url, :precio, :metros, :precio_m2,
                :habitaciones, :planta, :direccion,
                :score_total, :score_personal, :score_inversion,
                :score_alquiler, :score_edificio,
                :clasificacion, :descuento_pct, :margen_neg_pct,
                :alquiler_est, :rentabilidad,
                :red_flags, :positivos, :calidad_calle,
                :riesgo_derramas, :conclusion,
                0, :primera_vez, :ultima_vez, :raw_json
            )
        """, {
            **datos,
            "primera_vez": ahora,
            "ultima_vez":  ahora,
            "red_flags":   json.dumps(datos.get("red_flags", []),  ensure_ascii=False),
            "positivos":   json.dumps(datos.get("positivos", []),   ensure_ascii=False),
            "raw_json":    json.dumps(datos.get("raw_json", {}),    ensure_ascii=False),
        })
        conn.execute(
            "INSERT INTO historial_precios (piso_id, precio, fecha) VALUES (?, ?, ?)",
            (datos["id"], datos.get("precio"), ahora)
        )

    conn.commit()
    conn.close()


def marcar_alerta_enviada(piso_id: str):
    conn = get_conn()
    conn.execute(
        "UPDATE pisos SET alerta_enviada = 1 WHERE id = ?", (piso_id,)
    )
    conn.commit()
    conn.close()


def obtener_pisos_sin_alerta(score_minimo: int) -> list:
    conn = get_conn()
    rows = conn.execute("""
        SELECT * FROM pisos
        WHERE score_total >= ?
          AND alerta_enviada = 0
        ORDER BY score_total DESC
    """, (score_minimo,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def obtener_todos_ordenados() -> list:
    conn = get_conn()
    rows = conn.execute("""
        SELECT * FROM pisos ORDER BY score_total DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]
