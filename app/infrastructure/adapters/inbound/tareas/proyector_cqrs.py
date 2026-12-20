"""Proyector CQRS (adaptador de entrada): consume la cola `cqrs-projector` del bus de eventos y actualiza la base de lectura.

Cada evento de dominio (reserva, porción, pago) marca la proyección como vieja: se refrescan las vistas materializadas
de cqrs_read (raciones, asistencia, becas, costo) y se copian las bandejas analizadas por visión (desperdicio).
Sin eventos, igual refresca cada 10 minutos. Si el bus o la base no están, reintenta sin tumbar el servicio.
"""
import json
import logging
import os
import sqlite3
import threading
import time

from sqlalchemy import text

from app.infrastructure.adapters.outbound.cqrs.consultas import engine

log = logging.getLogger("proyector-cqrs")
VISTAS = ("raciones_vw", "asistencia_vw", "beca_uso_vw", "costo_vw")
CADA_S = 600


def _cola():
    import boto3
    sqs = boto3.client("sqs", endpoint_url=os.getenv("AWS_ENDPOINT_URL") or None,
                       region_name=os.getenv("AWS_REGION", "us-east-1"))
    url = sqs.get_queue_url(QueueName=os.getenv("CQRS_COLA", "cqrs-projector"))["QueueUrl"]
    return sqs, url


def _copiar_bandejas(ruta_sqlite: str) -> int:
    if not os.path.exists(ruta_sqlite):
        return 0
    with sqlite3.connect(ruta_sqlite, timeout=10) as s:
        filas = s.execute("SELECT id, plato_id, fecha, turno, restante FROM bandejas WHERE plato_id IS NOT NULL AND fecha IS NOT NULL").fetchall()
    if not filas:
        return 0
    with engine().begin() as c:
        c.execute(text("INSERT INTO bandejas(id, plato_id, fecha, turno, restante) VALUES (:id, :p, :f, :t, :r) "
                       "ON CONFLICT (id) DO UPDATE SET restante = EXCLUDED.restante"),
                  [{"id": i, "p": p, "f": f[:10], "t": t, "r": r} for i, p, f, t, r in filas])
    return len(filas)


def proyectar(ruta_sqlite: str) -> None:
    with engine().begin() as c:
        for v in VISTAS:
            c.execute(text(f"REFRESH MATERIALIZED VIEW {v}"))
    n = _copiar_bandejas(ruta_sqlite)
    log.info("proyección CQRS actualizada (%s bandejas)", n)


def _bucle(ruta_sqlite: str) -> None:
    time.sleep(30)
    sqs = url = None
    ultima = 0.0
    while True:
        try:
            if sqs is None:
                sqs, url = _cola()
            r = sqs.receive_message(QueueUrl=url, MaxNumberOfMessages=10, WaitTimeSeconds=20)
            msgs = r.get("Messages", [])
            tipos = []
            for m in msgs:
                try:
                    cuerpo = json.loads(m["Body"])
                    cuerpo = json.loads(cuerpo["Message"]) if "Message" in cuerpo and "type" not in cuerpo else cuerpo
                    tipos.append(cuerpo.get("type", "?"))
                except Exception:
                    tipos.append("?")
            if msgs or time.time() - ultima > CADA_S:
                proyectar(ruta_sqlite)
                ultima = time.time()
                if msgs:
                    log.info("eventos proyectados: %s", ", ".join(tipos))
            for m in msgs:                     # se borran recién después de proyectar
                sqs.delete_message(QueueUrl=url, ReceiptHandle=m["ReceiptHandle"])
        except Exception as e:
            log.warning("proyector CQRS: %s (reintento en 60 s)", str(e)[:200])
            sqs = None
            time.sleep(60)


def iniciar(ruta_sqlite: str) -> None:
    if os.getenv("CQRS_PROYECTOR", "1") != "0":
        threading.Thread(target=_bucle, args=(ruta_sqlite,), daemon=True, name="proyector-cqrs").start()
