"""Comprueba que la documentación no se contradiga en aspectos críticos.

Este validador usa solo la biblioteca estándar para que pueda ejecutarse antes
de crear el entorno del proyecto. No demuestra que las fuentes externas sigan
vivas; demuestra que nuestros documentos locales están conectados, numerados y
alineados con varias decisiones cerradas.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

RAIZ = Path(__file__).resolve().parents[1]
DOCS = RAIZ / "docs"


def markdowns() -> list[Path]:
    """Devuelve los Markdown propios; excluye futuros entornos o datos."""
    return sorted([RAIZ / "README.md", RAIZ / "ESTADO-DEL-PROYECTO.md", *DOCS.rglob("*.md")])


def comprobar_enlaces(errores: list[str]) -> None:
    """Resuelve cada enlace relativo desde el documento que lo contiene."""
    patron = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
    for documento in markdowns():
        texto = documento.read_text(encoding="utf-8")
        for destino_crudo in patron.findall(texto):
            destino = destino_crudo.strip().split("#", 1)[0]
            if not destino or re.match(r"^(https?://|mailto:)", destino):
                continue
            ruta = (documento.parent / unquote(destino)).resolve()
            if not ruta.exists():
                errores.append(f"enlace roto: {documento.relative_to(RAIZ)} -> {destino_crudo}")


def comprobar_numeracion(errores: list[str]) -> None:
    """Evita dos contratos con el mismo número, una fuente fácil de confusión."""
    encontrados: dict[int, list[str]] = {}
    for ruta in DOCS.glob("[0-9][0-9]-*.md"):
        numero = int(ruta.name[:2])
        encontrados.setdefault(numero, []).append(ruta.name)

    for numero, nombres in encontrados.items():
        if len(nombres) > 1:
            errores.append(f"número {numero:02d} duplicado: {', '.join(sorted(nombres))}")

    indice = (DOCS / "README.md").read_text(encoding="utf-8")
    for numero, nombres in encontrados.items():
        for nombre in nombres:
            if f"]({nombre})" not in indice:
                errores.append(f"documento {numero:02d} fuera del índice: {nombre}")


def comprobar_decisiones_cerradas(errores: list[str]) -> None:
    """Busca frases exactas que reintroducirían contradicciones ya corregidas."""
    prohibidas = {
        "README.md": ["BCE vía Frankfurter v2"],
        "docs/00-vision-y-negocio.md": ["375 × 70 = **~26.000"],
        "docs/08-forecasting.md": ["Con ~26.000 series"],
        "docs/11-roadmap.md": ["~26.000 series", "No pases a la semana 4"],
        "docs/16-catalogo-operaciones.md": ["OP-02 (ventana 12 m)", "fct_demanda_diaria"],
        "docs/04-fuentes-de-datos.md": ["devuelve **253 entradas**"],
        "docs/02-arquitectura.md": ["fct_demanda_diaria"],
        "docs/05-modelo-de-datos.md": ["fct_demanda_diaria", "tipo_referencia_bce"],
        "docs/07-powerbi.md": ["fct_demanda_diaria", "[Demanda EUR]"],
    }
    for nombre, fragmentos in prohibidas.items():
        texto = (RAIZ / nombre).read_text(encoding="utf-8")
        for fragmento in fragmentos:
            if fragmento in texto:
                errores.append(f"decisión obsoleta en {nombre}: {fragmento!r}")


def comprobar_politica_fx(errores: list[str]) -> None:
    """Evita volver a usar el blended como referencia homogénea."""
    requisitos = {
        "README.md": ["ECB cuando cubre", "proveedor único aprobado"],
        "docs/02-arquitectura.md": ["ADR-011", "fallback de valoración"],
        "docs/04-fuentes-de-datos.md": [
            "providers=ECB",
            "provider_rate_type",
            "BAM",
            "`rate_type: null` es rechazo automático",
        ],
        "docs/05-modelo-de-datos.md": [
            "policy_version",
            "VALUATION_ONLY",
            "reference_family",
            "spread_vs_referencia_pct",
        ],
        "docs/16-catalogo-operaciones.md": [
            "config/fx_sources.yml",
            "BLENDED_FALLBACK",
            "`rate_type` nulo",
        ],
    }
    for nombre, fragmentos in requisitos.items():
        texto = (RAIZ / nombre).read_text(encoding="utf-8")
        for fragmento in fragmentos:
            if fragmento not in texto:
                errores.append(f"política FX incompleta en {nombre}: {fragmento!r}")


def comprobar_inventario_bidireccional(errores: list[str]) -> None:
    """Protege la dirección de stock, el contrato de negocio más delicado."""
    requisitos = {
        "README.md": ["COMPRA_DIVISA", "VENTA_DIVISA", "ETR/FAMILITUR"],
        "docs/02-arquitectura.md": ["ADR-010", "COMPRA_DIVISA", "VENTA_DIVISA"],
        "docs/04-fuentes-de-datos.md": ["estimaciones **mensuales, trimestrales y anuales**"],
        "docs/05-modelo-de-datos.md": [
            "fct_flujos_diarios",
            "ventas_no_atendidas",
            "silver_etr_viajes_emisores",
        ],
        "docs/06-simulador.md": ["FRONTUR no sustituye a ETR"],
        "docs/08-forecasting.md": ["demanda significa exclusivamente `VENTA_DIVISA`"],
        "docs/16-catalogo-operaciones.md": ["OP-06", "fct_flujos_diarios"],
    }
    for nombre, fragmentos in requisitos.items():
        texto = (RAIZ / nombre).read_text(encoding="utf-8")
        for fragmento in fragmentos:
            if fragmento not in texto:
                errores.append(f"contrato bidireccional ausente en {nombre}: {fragmento!r}")


def comprobar_estado_real(errores: list[str]) -> None:
    """Impide que el estado anuncie como presente un esqueleto aún ausente."""
    estado = (RAIZ / "ESTADO-DEL-PROYECTO.md").read_text(encoding="utf-8")
    artefactos = {
        "src": "Paquete Python `src/fx/` | ❌",
        "transform": "Proyecto dbt `transform/` | ❌",
        "tests": "Tests de producto `tests/` | ❌",
        "pyproject.toml": "CI, configuración y entorno bloqueado | ❌",
        ".git": "Repositorio Git | ❌",
    }
    for directorio, marca_ausente in artefactos.items():
        existe = (RAIZ / directorio).exists()
        if not existe and marca_ausente not in estado:
            errores.append(f"el estado no marca como ausente: {directorio}/")
        if existe and marca_ausente in estado:
            errores.append(f"el estado sigue marcando como ausente: {directorio}/")


def main() -> int:
    errores: list[str] = []
    comprobar_enlaces(errores)
    comprobar_numeracion(errores)
    comprobar_decisiones_cerradas(errores)
    comprobar_politica_fx(errores)
    comprobar_inventario_bidireccional(errores)
    comprobar_estado_real(errores)

    if errores:
        print(f"DOCUMENTACION: {len(errores)} fallo(s)")
        for error in errores:
            print(f"  X {error}")
        return 1

    print("DOCUMENTACION: OK - enlaces locales, numeracion, indice, estado y decisiones criticas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
