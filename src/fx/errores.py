"""Excepciones de dominio: permiten distinguir datos malos de fallos técnicos."""


class ConfiguracionInvalidaError(ValueError):
    """La política versionada es incompleta o contradictoria."""


class EsquemaInvalidoError(ValueError):
    """La fuente respondió, pero el contenido incumple el contrato."""


class EscrituraAtomicaError(OSError):
    """No se pudo publicar un archivo completo sin poner en riesgo el anterior."""
