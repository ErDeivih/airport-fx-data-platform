# Fixtures de Frankfurter

Cada fichero de esta carpeta declara **de dónde sale**. La distinción importa: una
respuesta capturada es evidencia; una construida a mano es un caso de prueba. Solo
la primera sirve para afirmar cómo se comporta la API.

| Fichero | Origen | Qué fija |
|---|---|---|
| `ecb_domingo_expandido.json` | Capturado | Se pide domingo y el proveedor devuelve la observación del viernes: `fecha_solicitada` ≠ `fecha_efectiva` |
| `ecb_sin_expandir.json` | Capturado | Sin `expand=providers` no hay atribución, y la cadena debe detenerse |
| `bam_fecha_anterior_expandido.json` | Capturado | BAM con `transfer rate` y un día de desfase: familia distinta de ECB |
| `blended_domingo_expandido.json` | **Construido a mano** | Una fila con **dos** proveedores debe rechazarse. Los valores son plausibles pero no observados: no se use como evidencia de nada |

> ⚠️ **Pendiente antes de cerrar OP-01**
> Las tres capturadas se transcribieron sin guardar la URL ni el hash de la
> respuesta original. Al implementar el cliente HTTP hay que volcar de nuevo las
> respuestas crudas con su `_source_url` y su `_source_hash`, y anotar aquí la
> fecha de captura. Una fixture sin procedencia demuestra menos de lo que parece.
