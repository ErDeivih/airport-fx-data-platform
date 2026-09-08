"""Valida el contrato máquina ↔ contenido de la guía de aprendizaje."""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SITIO = RAIZ / "learning-site"
MANIFIESTO = SITIO / "content" / "manifest.json"


def main() -> int:
    errores: list[str] = []
    requeridos = [
        RAIZ / "docs" / "22-contrato-guia-aprendizaje.md",
        SITIO / "package.json",
        SITIO / "app" / "learning-data.ts",
        SITIO / "app" / "learning-guide.tsx",
        MANIFIESTO,
    ]
    for ruta in requeridos:
        if not ruta.is_file():
            errores.append(f"artefacto de aprendizaje ausente: {ruta.relative_to(RAIZ)}")

    if MANIFIESTO.is_file():
        try:
            manifiesto = json.loads(MANIFIESTO.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errores.append(f"manifest.json no es JSON válido: {exc}")
        else:
            if manifiesto.get("project_state") != "PRE_OP_NO_DATA":
                errores.append("la guía debe declarar PRE_OP_NO_DATA antes de la extracción")
            modulos = manifiesto.get("modules", [])
            ids = [modulo.get("id") for modulo in modulos if isinstance(modulo, dict)]
            esperados = [f"{numero:02d}" for numero in range(9)]
            if ids != esperados:
                errores.append(f"módulos esperados {esperados}; encontrados {ids}")
            if len(ids) != len(set(ids)):
                errores.append("hay identificadores de módulo duplicados")

            contenido = (
                (SITIO / "app" / "learning-data.ts").read_text(encoding="utf-8")
                if (SITIO / "app" / "learning-data.ts").is_file()
                else ""
            )
            for modulo in modulos:
                if not isinstance(modulo, dict):
                    errores.append("cada módulo del manifiesto debe ser un objeto")
                    continue
                identificador = modulo.get("id")
                if f"id: '{identificador}'" not in contenido:
                    errores.append(f"módulo {identificador!r} no aparece en learning-data.ts")
                for evidencia in modulo.get("evidence", []):
                    if not (RAIZ / evidencia).is_file():
                        errores.append(
                            f"evidencia inexistente del módulo {identificador}: {evidencia}"
                        )

    agentes = (RAIZ / "AGENTS.md").read_text(encoding="utf-8")
    for fragmento in (
        "docs/22-contrato-guia-aprendizaje.md",
        "scripts/validar_guia.py",
        "learning-site",
    ):
        if fragmento not in agentes:
            errores.append(f"AGENTS.md no obliga a mantener la guía: {fragmento!r}")

    if errores:
        print(f"GUIA: {len(errores)} fallo(s)")
        for error in errores:
            print(f"  X {error}")
        return 1

    print("GUIA: OK - 9 módulos, evidencias y contrato agente ↔ guía alineados")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
