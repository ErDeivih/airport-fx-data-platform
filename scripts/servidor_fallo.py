"""Servidor HTTP local para el drill D1: 503, timeouts y respuestas lentas reales.

No simula nada dentro del cliente: es un servidor de verdad en localhost
contra el que corre el descargador HTTP real (timeout, reintentos y
backoff de ``fx.ingest.http_client``). Modos por prefijo de ruta:

- ``/fallo503``: responde 503 siempre (error explícito: el cliente falla
  rápido sin reintentar; decisión documentada en RB-01).
- ``/expira``: duerme 10 s antes de responder (el cliente agota su
  timeout y reintenta con backoff; aquí se cuentan los reintentos).
- ``/lento``: duerme ``--retardo`` segundos y responde 200 con la
  instantánea de ejemplo del proveedor pedido (éxito lento pero válido).

``GET /contador`` devuelve los hits por ruta para que el drill afirme
cuántas peticiones y reintentos llegaron de verdad.

Uso (lo arranca el drill, no hace falta a mano):

    uv run python -X utf8 scripts/servidor_fallo.py --puerto 0
    # imprime "listo <puerto>" en stdout cuando acepta conexiones
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLO = RAIZ / "datos-ejemplo"

HITS: dict[str, int] = {}
PAYLOADS: dict[str, object] = {}


def _proveedor_de_ruta(ruta: str) -> str:
    consulta = parse_qs(urlparse(ruta).query)
    return consulta.get("providers", ["ecb"])[0].lower()


class Manejador(BaseHTTPRequestHandler):
    server_version = "ServidorFallo/1.0"

    def _contar(self, clave: str) -> None:
        HITS[clave] = HITS.get(clave, 0) + 1

    def _responder(self, estado: int, cuerpo: bytes) -> None:
        try:
            self.send_response(estado)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self) -> None:  # noqa: N802 — firma de BaseHTTPRequestHandler
        camino = urlparse(self.path).path
        if camino == "/contador":
            self._responder(200, json.dumps(HITS).encode())
            return
        if camino.startswith("/fallo503"):
            self._contar("fallo503")
            self._responder(503, b'{"error":"fuera de servicio (simulacro D1)"}')
            return
        if camino.startswith("/expira"):
            self._contar("expira")
            time.sleep(10)
            proveedor = _proveedor_de_ruta(self.path)
            self._responder(200, json.dumps(PAYLOADS[proveedor]).encode())
            return
        if camino.startswith("/lento"):
            self._contar("lento")
            time.sleep(float(self.server.retardo))  # type: ignore[attr-defined]
            proveedor = _proveedor_de_ruta(self.path)
            self._responder(200, json.dumps(PAYLOADS[proveedor]).encode())
            return
        self._responder(404, b'{"error":"ruta desconocida"}')

    def log_message(self, formato: str, *args: object) -> None:
        sys.stderr.write(f"servidor-fallo: {formato % args}\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Servidor local de fallos para D1.")
    parser.add_argument("--puerto", type=int, default=0)
    parser.add_argument("--retardo", type=float, default=1.5)
    args = parser.parse_args(argv)

    for fichero in sorted(EJEMPLO.glob("*.json")):
        PAYLOADS[fichero.stem.split("_")[0].lower()] = json.loads(
            fichero.read_text(encoding="utf-8")
        )
    servidor = ThreadingHTTPServer(("127.0.0.1", args.puerto), Manejador)
    servidor.retardo = args.retardo  # type: ignore[attr-defined]
    puerto = servidor.server_address[1]
    print(f"listo {puerto}", flush=True)
    with contextlib.suppress(KeyboardInterrupt):
        servidor.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
