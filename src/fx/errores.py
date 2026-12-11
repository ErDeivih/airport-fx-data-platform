"""Excepciones de dominio: permiten distinguir datos malos de fallos técnicos."""


class ConfiguracionInvalidaError(ValueError):
    """La política versionada es incompleta o contradictoria."""


class EsquemaInvalidoError(ValueError):
    """La fuente respondió, pero el contenido incumple el contrato."""


class EscrituraAtomicaError(OSError):
    """No se pudo publicar un archivo completo sin poner en riesgo el anterior."""


class FuenteNoDisponibleError(ConnectionError):
    """Fallo técnico al contactar con la fuente (red, timeout, HTTP 5xx).

    Se distingue de EsquemaInvalidoError a propósito: aquí no hay dato que
    juzgar, así que la respuesta correcta es reintentar más tarde, no corregir
    ninguna validación.
    """
