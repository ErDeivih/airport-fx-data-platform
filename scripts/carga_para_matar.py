"""Hijo de escritura para el drill D3: publica particiones con el código real.

Usa ``publicar_particion`` y ``escribir_archivo_atomico`` de verdad (los
mismos temporales ``.*.tmp`` y el mismo ``os.replace`` que la carga
real), pero con un volumen sintético grande para mantener la ventana de
escritura abierta el tiempo suficiente para matarlo desde fuera con
``Popen.kill()`` (TerminateProcess en Windows: muerte inmediata sin
``finally`` ni limpieza, como un kill -9). Escribe además el marcador
``estado/carga_en_curso.json`` con el formato real y no lo retira: eso
es exactamente lo que deja una carga muerta a mitad de escritura.

Lo arranca el drill D3, no hace falta a mano:

    uv run python -X utf8 scripts/carga_para_matar.py --raiz <dir>
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fx.ingest.loader import huella_logica, publicar_particion  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Hijo de escritura lenta para D3.")
    parser.add_argument("--raiz", required=True)
    parser.add_argument("--filas", type=int, default=300_000)
    parser.add_argument("--particiones", type=int, default=8)
    parser.add_argument("--pausa", type=float, default=0.2)
    args = parser.parse_args(argv)

    raiz = Path(args.raiz)
    marcador = raiz / "estado" / "carga_en_curso.json"
    marcador.parent.mkdir(parents=True, exist_ok=True)
    marcador.write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "inicio": datetime.now(UTC).isoformat(timespec="seconds"),
                "fecha_solicitada": "2099-01-01",
                "nota": "drill D3: carga sintética para matar",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    for i in range(args.particiones):
        filas = [
            {
                "quote": f"S{(j % 9):02d}",
                "fecha_efectiva": "2099-01-01",
                "rate": 1.0 + j * 1e-6,
                "base": "EUR",
                "proveedor": "KILL",
            }
            for j in range(args.filas)
        ]
        publicar_particion(
            raiz
            / "bronze"
            / "tipos_cambio"
            / "provider=KILL"
            / f"fecha_efectiva=2099-01-{i + 1:02d}",
            filas=filas,
            crudo={"nota": "sintético del drill D3"},
            manifiesto={
                "proveedor": "KILL",
                "fecha_solicitada": "2099-01-01",
                "fecha_efectiva": f"2099-01-{i + 1:02d}",
                "huella_logica": huella_logica(filas),
            },
        )
        time.sleep(args.pausa)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
