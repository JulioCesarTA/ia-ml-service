"""CU04 – Ver dashboards y KPI: reglas de cálculo de los siete indicadores (app/domain/analitica/kpis.py)."""
from datetime import date

import pandas as pd

from app.domain.analitica import kpis

HOY = pd.Timestamp(date.today())


def cargador(**datos):
    """Cada conjunto vacío salvo los que la prueba entrega."""
    def cargar(nombre):
        return datos.get(nombre, pd.DataFrame())
    return cargar


def kpi(resultado, id_):
    return next(k for k in resultado["kpis"] if k["id"] == id_)


def test_sin_datos_los_siete_indicadores_salen_sin_datos_con_su_motivo():
    r = kpis.calcular(cargador())
    assert len(r["kpis"]) == 7
    assert all(k["estado"] == "sin_datos" and k["detalle"] for k in r["kpis"])


def test_ocupacion_es_lo_apartado_sobre_el_cupo_y_se_califica_con_la_meta():
    menus = pd.DataFrame({"fecha": [HOY, HOY - pd.Timedelta(days=1)], "turno": ["ALMUERZO", "CENA"],
                          "cupo": [100, 100], "apartadas": [90, 50]})
    k = kpi(kpis.calcular(cargador(menus=menus)), "ocupacion")
    assert k["valor"] == 70.0 and k["estado"] == "ok"


def test_ocupacion_baja_es_critica():
    menus = pd.DataFrame({"fecha": [HOY], "turno": ["ALMUERZO"], "cupo": [100], "apartadas": [20]})
    assert kpi(kpis.calcular(cargador(menus=menus)), "ocupacion")["estado"] == "critico"


def test_la_cancelacion_cuenta_las_reservas_canceladas_y_mas_es_peor():
    reservas = pd.DataFrame({"fecha": [HOY] * 4, "estado": ["Cancelada", "Consumida", "Confirmada", "Consumida"]})
    k = kpi(kpis.calcular(cargador(reservas=reservas)), "cancelacion")
    assert k["valor"] == 25.0 and k["estado"] == "alerta"


def test_los_ingresos_solo_suman_pagos_cobrados_de_los_ultimos_siete_dias():
    pagos = pd.DataFrame({"fecha": [HOY, HOY, HOY - pd.Timedelta(days=20)], "estado": ["Cobrado", "Pendiente", "Cobrado"],
                          "monto": [10.0, 99.0, 50.0], "metodo": ["qr_bancario", "qr_bancario", "efectivo"]})
    k = kpi(kpis.calcular(cargador(pagos=pagos)), "ingresos")
    assert k["valor"] == 10.0


def test_insumos_en_riesgo_cuenta_stock_bajo_y_lotes_que_vencen_en_siete_dias():
    insumos = pd.DataFrame({"insumo": ["Arroz", "Fideo", "Sal"], "estado": ["Bajo", "En rango", "En rango"],
                            "diasParaVencer": [None, 3, 40], "stock": [5, 20, 9], "minimo": [10, 5, 1],
                            "unidad": ["kg", "kg", "kg"]})
    k = kpi(kpis.calcular(cargador(insumos=insumos)), "insumos")
    assert k["valor"] == 2 and k["estado"] == "critico"


def test_un_servicio_caido_no_tumba_a_los_demas_indicadores():
    def cargar(nombre):
        if nombre == "pagos":
            raise ConnectionError("pagos no responde")
        return pd.DataFrame()
    r = kpis.calcular(cargar)
    assert len(r["kpis"]) == 7
    assert any("No pude calcularlo" in k["detalle"] for k in r["kpis"])
