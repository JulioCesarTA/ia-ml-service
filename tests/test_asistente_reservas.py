"""Quién puede reservar por Telegram: estudiantes y administradores; el resto no ve el botón ni puede reservar."""
import base64

from app.application import asistente
from app.application.asistente import Asistente


class TelegramFalso:
    def __init__(self):
        self.enviados = []

    def enviar(self, cid, texto, botones=None):
        self.enviados.append((texto, botones))


def _asistente(tg):
    return Asistente(tg, identidad=None, propuestas=None, sagas=None, mcp=None, pagos=None, pagos_tg=None,
                     stripe_de_prueba=lambda: False)


def _botones(teclado):
    return [b["callback_data"] for fila in teclado for b in fila]


def test_el_administrador_ve_el_boton_de_reservar():
    assert "m:res" in _botones(asistente._teclado(["administrador"]))


def test_el_estudiante_ve_el_boton_de_reservar():
    assert "m:res" in _botones(asistente._teclado(["estudiante"]))


def test_cocina_y_caja_no_reservan():
    for rol in ("cocina_almacen", "cajero", "nutricionista"):
        assert "m:res" not in _botones(asistente._teclado([rol]))
        assert not asistente._puede_reservar([rol])


def test_el_administrador_puede_elegir_turno():
    tg = TelegramFalso()
    _asistente(tg)._elegir_turno("1", {"roles": ["administrador"]})
    enviados = tg.enviados
    assert enviados and "turno" in enviados[0][0].lower()


def test_un_cocinero_recibe_un_aviso_claro():
    tg = TelegramFalso()
    _asistente(tg)._elegir_turno("1", {"roles": ["cocina_almacen"]})
    enviados = [texto for texto, _ in tg.enviados]
    assert "solo para estudiantes y administradores" in enviados[0]


class IdentidadFalsa:
    PRIVILEGIADOS = {"administrador", "nutricionista", "cocina_almacen", "servicio_caja"}

    def __init__(self):
        self.chats = {}

    def buscar_por_email(self, email):
        return None   # nadie tiene ese correo

    def guardar_chat(self, cid, **datos):
        self.chats[cid] = datos
        return datos


def test_cu10_un_correo_desconocido_no_vincula_el_chat():
    tg, ident = TelegramFalso(), IdentidadFalsa()
    a = Asistente(tg, identidad=ident, propuestas=None, sagas=None, mcp=None, pagos=None, pagos_tg=None,
                  stripe_de_prueba=lambda: False)
    a._recibir_correo("99", "nadie@uagrm.edu.bo")
    assert "No encuentro ese correo" in tg.enviados[-1][0]
    assert "99" not in ident.chats   # el chat no queda vinculado a nadie



class TelegramSinFotos(TelegramFalso):
    def enviar_foto(self, cid, png, pie):
        raise ConnectionError("n8n notificar-foto: respondió 500")


class McpFalso:
    def consultar_menu(self, turno):
        return [{"id": "m1", "fecha": "2099-01-05", "porciones": {"plato-locro": {"cupo": 5, "disponibles": 5}}}]

    def consultar_beca(self, usuario):
        return {"tieneBeca": False}


class SagaFalsa:
    def reservar_y_pagar(self, datos):
        qr = "data:image/png;base64," + base64.b64encode(b"png").decode()
        return {"status": "PENDING_PAYMENT", "reservaId": "r1",
                "stripe": {"gatewayRef": "cs_1", "paymentUrl": "https://checkout.stripe.com/x", "qrDataUri": qr}}


class PagosTgFalso:
    def __init__(self):
        self.guardados = []

    def guardar_pago(self, *datos):
        self.guardados.append(datos)


def test_cu10_si_la_foto_del_qr_falla_igual_llega_el_enlace_de_pago():
    tg, pagos_tg = TelegramSinFotos(), PagosTgFalso()
    a = Asistente(tg, identidad=None, propuestas=None, sagas=lambda: SagaFalsa(), mcp=McpFalso(), pagos=None,
                  pagos_tg=pagos_tg, stripe_de_prueba=lambda: False)
    a._reservar("7", {"username": "estudiante.demo"}, "A", "2099-01-05", "plato-locro")   # no lanza
    assert "https://checkout.stripe.com/x" in tg.enviados[-1][0]
    assert pagos_tg.guardados       # el pago queda vigilado aunque la foto no salió
