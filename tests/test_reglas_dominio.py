"""Reglas de negocio que la comprobación de fallo (mutación) dejó sin prueba: cada caso fija una regla
que antes podía romperse sin que ninguna prueba fallara."""
import numpy as np
import pytest

from app.domain import horarios
from app.domain import saga as dom
from app.domain.analitica import regresion, vision
from app.domain.reportes import snapshot


# CU01 – la saga deshace los pasos en orden inverso: primero el pago, luego la porción, al final la reserva
def test_cu01_las_compensaciones_van_en_orden_inverso_a_los_pasos():
    estado = {"compensations": [dom.comp_cancelar_reserva("r1"),
                                dom.comp_liberar_porcion("m1", "p1"),
                                dom.comp_devolver_pago("pg1")]}
    assert [c["srv"] for c in dom.compensaciones_en_orden(estado)] == ["pagos", "menu", "comensales"]


# CU05 – un agente solo se programa cada N minutos, diario o semanal
@pytest.mark.parametrize("modo", ["mensual", "", None])
def test_cu05_un_horario_con_modo_desconocido_se_rechaza(modo):
    with pytest.raises(ValueError, match="Modo inválido"):
        horarios.validar({"modo": modo, "hora": "08:00", "cadaMin": 60, "dias": [0]})


def test_cu05_los_tres_modos_validos_se_aceptan():
    for h in ({"modo": "cada", "cadaMin": 15}, {"modo": "diario", "hora": "07:30"},
              {"modo": "semanal", "hora": "07:30", "dias": [4]}):
        assert horarios.validar(h)["modo"] == h["modo"]


# CU06 – el porcentaje de comida que queda en la bandeja nunca pasa de 100 %
def test_cu06_la_comida_restante_se_limita_a_100(monkeypatch):
    toda_comida = np.ones(10, dtype=bool)
    monkeypatch.setattr(vision, "mascara_comida", lambda d, c, f: (toda_comida, 0.9))
    _, restante, _ = vision.analizar_bandeja(np.zeros((10, 6)), None, None, f_ref=0.4)
    assert restante == 100.0


# CU07 – la demanda estimada nunca es negativa aunque el modelo devuelva un valor bajo cero
def test_cu07_la_demanda_estimada_no_baja_de_cero():
    class ModeloPesimista:
        def predict(self, x):
            return np.array([-7.5])
    m = {"modelo": ModeloPesimista(), "porPlato": {}, "globalMedio": 10.0, "tempDefecto": 24.0}
    assert regresion.predecir_valor(m, "2026-12-01", "ALMUERZO", "plato-x", 50, None) == 0.0


# CU08 – cada rol consulta solo sus conjuntos de datos
def test_cu08_la_caja_solo_ve_pagos_y_reservas():
    assert snapshot.permitidos(["servicio_caja"]) == {"pagos", "reservas"}


def test_cu08_un_rol_desconocido_no_ve_nada():
    assert snapshot.permitidos(["estudiante"]) == set()
