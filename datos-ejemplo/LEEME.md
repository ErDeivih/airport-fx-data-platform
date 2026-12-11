# Datos de ejemplo (reales, instantánea pequeña)

Tres respuestas reales de Frankfurter v2 descargadas el 2026-12-11 para la
fecha solicitada **2026-08-14** (un viernes, así que la fecha efectiva
coincide salvo en BAM/CBE, que publican con un día de retraso: 2026-08-13).

| Fichero | Grupo | URL de origen |
|---|---|---|
| `ecb_2026-08-14.json` | ECB: GBP, USD, CHF, SEK, THB, TRY, JPY | `https://api.frankfurter.dev/v2/rates?date=2026-08-14&base=EUR&quotes=GBP,USD,CHF,SEK,THB,TRY,JPY&providers=ECB&expand=providers` |
| `bam_2026-08-14.json` | BAM: MAD | `https://api.frankfurter.dev/v2/rates?date=2026-08-14&base=EUR&quotes=MAD&providers=BAM&expand=providers` |
| `cbe_2026-08-14.json` | CBE: EGP | `https://api.frankfurter.dev/v2/rates?date=2026-08-14&base=EUR&quotes=EGP&providers=CBE&expand=providers` |

Origen y licencia: tipos de cambio institucionales servidos por
[Frankfurter](https://frankfurter.dev/) (datos del BCE y bancos centrales).
Son datos públicos de mercado, sin datos personales.

Uso: `uv run fx ingesta --ejemplo` carga esta instantánea sin red.
Para una fecha distinta o datos frescos, usa `--vivo` (requiere internet).
