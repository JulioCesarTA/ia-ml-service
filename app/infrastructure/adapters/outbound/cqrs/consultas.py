"""Base de lectura CQRS en PostgreSQL (puerto ConsultasLectura). Solo-lectura."""
import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

# SPEC §10: solo consultas predefinidas y parametrizadas.
QUERIES = {
    "raciones_por_dia": "SELECT fecha, SUM(cantidad) AS total FROM raciones_vw WHERE fecha BETWEEN :desde AND :hasta GROUP BY fecha ORDER BY fecha",
    "desperdicio_por_plato": "SELECT plato_id, ROUND(AVG(pct_desperdicio), 1)::float AS pct FROM desperdicio_vw WHERE fecha BETWEEN :desde AND :hasta GROUP BY plato_id",
    "becarios_inactivos": "SELECT estudiante_id FROM beca_uso_vw WHERE ultima_racion < :desde",
    "asistencia_diaria": "SELECT fecha, total FROM asistencia_vw WHERE fecha BETWEEN :desde AND :hasta ORDER BY fecha",
    "costo_por_racion": 'SELECT plato_id, ROUND(AVG(costo_bs), 2)::float AS "costoBs" FROM costo_vw WHERE fecha BETWEEN :desde AND :hasta GROUP BY plato_id',
}


def _engine() -> Engine:
    url = os.getenv("CQRS_DATABASE_URL", "postgresql://cqrs:cqrs123@postgres-cqrs:5432/cqrs_read")
    if url.startswith("postgresql://"):                 # el driver instalado es psycopg 3
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return create_engine(url, pool_pre_ping=True)


_engine_singleton: Engine | None = None


def engine() -> Engine:
    global _engine_singleton
    if _engine_singleton is None:
        _engine_singleton = _engine()
    return _engine_singleton


class ConsultasCqrs:
    def consulta_predefinida(self, nombre: str, params: dict) -> list[dict]:
        sql = QUERIES.get(nombre)
        if not sql:
            raise ValueError(f"Query predefinida no existe: {nombre}")
        try:
            with engine().connect() as conn:
                rows = conn.execute(text(sql), params).mappings().all()
                return [dict(r) for r in rows]
        except Exception:
            # dev local: BD puede no tener aún las vistas
            return []
