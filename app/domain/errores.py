"""Errores del negocio que los adaptadores de entrada traducen a su protocolo (por ejemplo, a códigos HTTP)."""


class DatoInvalido(ValueError):
    """La petición no cumple una regla del negocio (HTTP 400)."""


class ImagenIlegible(DatoInvalido):
    """El archivo subido no es una imagen que se pueda leer (HTTP 400). El detalle técnico no se muestra al usuario."""

    def __init__(self, mensaje: str = "No se pudo leer la imagen"):
        super().__init__(mensaje)


class NoConfigurado(RuntimeError):
    """Falta configurar un servicio externo para poder hacerlo (HTTP 503)."""
