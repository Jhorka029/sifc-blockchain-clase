# Nuevas funcionalidades visuales para la exposición

Abrir ABRIR-PROYECTO.cmd en la carpeta del proyecto. Inicia el servidor si hace falta y abre http://127.0.0.1:8000/.

- Panel inicial: resumen de los 20 originales, cuatro transacciones y tres alteraciones detectadas. La captura se identifica con su fecha; al conectar la API se consultan los contadores actuales.
- Comparador: http://127.0.0.1:8000/#lab. Tres casos: nota 17.0 → 20.0, identidad sustituida y nombre del curso cambiado. En pantallas amplias los certificados se muestran lado a lado; en móviles, uno debajo del otro.
- Informe visual: http://127.0.0.1:8000/evidence/. Incluye resumen, comparación, proceso de seguridad, transacciones y veinte recibos individuales.
- Cada caso permite abrir/imprimir el original y la copia alterada, guardarlos como PDF desde Imprimir, o descargar sus JSON-LD.
- Verificar ambos ahora recalcula los dos documentos y consulta la evidencia pública del original. Requiere conectar la API con la API_KEY de .env. El botón de conexión está arriba a la derecha.

## Archivos de los tres ejemplos

Dentro de comparisons/caso-1, caso-2 y caso-3 se encuentran:

- original.html y alterado.html: seis certificados visuales imprimibles.
- original.json y alterado.json: contenidos verificables.
- original-verificacion.json y alterado-verificacion.json: resultados capturados.

Las copias están marcadas como ejercicios con datos ficticios. Mantienen el identificador y la prueba del original; el hash recalculado cambia y no coincide con el de la prueba. No se publica una transacción nueva para estas copias. Los veinte originales y las cuatro transacciones existentes conservan su evidencia.

El informe ABRIR-EVIDENCIA.html del paquete puede abrirse sin servidor. Incluye los datos de presentación; mantener assets/ y el resto de las carpetas junto al HTML. Para volver a consultar la red o acceder al panel, iniciar la API local.

## Comprobaciones de esta actualización

38 pruebas automáticas, sin fallos; tres originales y tres copias comprobados con el verificador independiente; consulta doble en vivo comprobada en el navegador (original válido y copia rechazada).

---

# Guion de exposición: certificados en Bitcoin Testnet3

## Resultado comprobado

- 20 estudiantes ficticios, con nombres y notas distintos, repartidos en cuatro cursos de cinco alumnos.
- 20 certificados emitidos, con cuatro raíces de Merkle y cuatro transacciones confirmadas en Bitcoin Testnet3.
- 20 de 20 comprobaciones individuales satisfactorias; se rechazó un documento con la nota modificada.
- Verificación adicional fuera de la API y SQLite: 20 originales correctos y alteración rechazada.
- 38 pruebas automáticas, sin fallos ni omisiones.
- Comisiones totales de emisión: 8000 satoshis de testnet, sin dinero real.

La base contiene 42 registros: 20 emitidos en blockchain y 22 preparados sin emisión. Los preparados conservan las pruebas anteriores; no se cuentan como emitidos. En el panel, filtrar por Emitido en blockchain para mostrar exclusivamente los 20 definitivos.

## Abrir el proyecto

Carpeta: C:\Users\jordy\Downloads\blockcerts-api

```powershell
cd "$env:USERPROFILE\Downloads\blockcerts-api"
.\scripts\start-local.ps1
```

Si la API ya está ejecutándose, basta con abrir http://127.0.0.1:8000/.
Conectar con la API_KEY de .env; nunca utilizar issuer.wif como contraseña HTTP. La clave HTTP solo queda en memoria de la página; tras recargar, volver a conectar.

Informe navegable: http://127.0.0.1:8000/evidence/
Informe sin servidor: abrir ABRIR-EVIDENCIA.html del paquete exportado en el navegador. Los enlaces a exploradores y la verificación en vivo necesitan Internet; los archivos de evidencia son una captura fechada.

## Recorrido sugerido de 7 minutos

1. **Problema y objetivo (1 minuto).** Explicar que un certificado digital puede copiarse o modificarse. Se busca comprobar integridad, procedencia y registro de su huella en una blockchain pública de pruebas.
2. **Panel (1 minuto).** Mostrar 20 anclados en blockchain y el modo Bitcoin Testnet3. Aclarar la diferencia entre los documentos preparados y los emitidos.
3. **Certificado (1 minuto).** En Certificados, filtrar Emitido en blockchain. Abrir un alumno; mostrar curso, nota en JSON, hash, raíz de Merkle, transacción y descarga JSON-LD. La representación visual no es un PDF firmado.
4. **Blockchain pública (1 minuto).** Abrir el enlace de la transacción. Mostrar bloque, confirmaciones y salida OP_RETURN con la raíz. Explicar por qué cinco certificados de un curso comparten transacción y raíz, pero cada uno tiene su hash y prueba.
5. **Verificación (1 minuto).** En Verificar evidencia, seleccionar un emitido y pulsar Verificar ahora. Mostrar las comprobaciones de hash, Merkle, red, anclaje, firmas, confirmaciones y emisor. Se consulta la red, no solo una etiqueta en SQLite.
6. **Alteración (1 minuto).** Pulsar Demostrar alteración. Se cambia el nombre del curso solo en una copia en memoria. El hash deja de coincidir y la prueba falla; el original no se modifica. Alternativamente, cargar alteracion/certificado-alterado.json, que tiene la nota cambiada a 0.0.
7. **Cierre (1 minuto).** El certificado completo no se almacena en Bitcoin: se registra una raíz criptográfica del lote. La universidad sigue siendo responsable de la veracidad académica; la blockchain no decide si un alumno aprobó.

## Transacciones públicas utilizadas

| Lote | Identificador de transacción | Bloque de la captura | Consulta pública |
|---|---|---|---|
| 1 | f8bb9b60c9fe53a4f18bcb6b0b320bcac05b396516f80bb32d35a6e7e9257173 | 5222995 | [Blockstream](https://blockstream.info/testnet/tx/f8bb9b60c9fe53a4f18bcb6b0b320bcac05b396516f80bb32d35a6e7e9257173) · [mempool.space](https://mempool.space/testnet/tx/f8bb9b60c9fe53a4f18bcb6b0b320bcac05b396516f80bb32d35a6e7e9257173) |
| 2 | df9b6b6ddbae25fea36f40d8c91ffab9c6071533521f8372485bde929e8952c3 | 5223001 | [Blockstream](https://blockstream.info/testnet/tx/df9b6b6ddbae25fea36f40d8c91ffab9c6071533521f8372485bde929e8952c3) · [mempool.space](https://mempool.space/testnet/tx/df9b6b6ddbae25fea36f40d8c91ffab9c6071533521f8372485bde929e8952c3) |
| 3 | 09d3889315603e3a260fe25135491b9d2425fc9a94a04f6e4d0734ab0f4e71c3 | 5222995 | [Blockstream](https://blockstream.info/testnet/tx/09d3889315603e3a260fe25135491b9d2425fc9a94a04f6e4d0734ab0f4e71c3) · [mempool.space](https://mempool.space/testnet/tx/09d3889315603e3a260fe25135491b9d2425fc9a94a04f6e4d0734ab0f4e71c3) |
| 4 | d964269817dd0df4d4d2596fe9f61d5463d698a46f8af44ce66d0122d7b0c889 | 5222995 | [Blockstream](https://blockstream.info/testnet/tx/d964269817dd0df4d4d2596fe9f61d5463d698a46f8af44ce66d0122d7b0c889) · [mempool.space](https://mempool.space/testnet/tx/d964269817dd0df4d4d2596fe9f61d5463d698a46f8af44ce66d0122d7b0c889) |

Perfil público del emisor de demostración: https://gist.githubusercontent.com/Jhorka029/c21d07637163dea21aa5f2ccfd2546fb/raw/issuer-testnet.json

Cada verificación exportada tiene su propio checked_at y número de confirmaciones. La colección se completó en 29/10/2026 12:51 (Lima, UTC-5); los exploradores muestran el estado actual. El informe puede reutilizar recibos exitosos de la misma colección para tolerar fallos temporales del proveedor.

## Repetir la comprobación sin la API

Con el entorno Python del proyecto instalado:

```powershell
C:\Users\jordy\Downloads\blockcerts-api\.venv\Scripts\python.exe verificar_sin_api.py .
```

Ejecutar desde la carpeta de evidencia descomprimida. El programa comprueba el JSON-LD, la prueba de Merkle, OP_RETURN, las firmas Bitcoin y el perfil capturado sin leer SQLite ni consultar la API. Debe terminar con 20/20 originales correctos y ALTERACION: RECHAZADA.

Esta comprobación usa las transacciones y confirmaciones capturadas; no afirma observar confirmaciones nuevas sin Internet.

## Archivos para llevar a clase

- ABRIR-EVIDENCIA.html: informe navegable con los 20 resultados y enlaces públicos.
- manifest.json y certificados.csv: inventario de los 20 certificados finales.
- certificados/: documentos originales JSON-LD con pruebas individuales.
- verificaciones/: resultados de la consulta en vivo de cada certificado.
- transacciones/: JSON y bytes hexadecimales públicos de las cuatro transacciones.
- alteracion/: documento modificado y verificación que lo rechaza.
- issuer-testnet.json: copia del perfil público consultado.
- verificar_sin_api.py: comprobador independiente de la API y SQLite.
- capturas PNG: panel, resultado válido y alteración detectada.

## Reproducir los ejemplos o actualizar las evidencias

Desde el repositorio, con la API iniciada:

```powershell
.\.venv\Scripts\python.exe scripts/classroom_demo.py --require-blockchain --output data/classroom
.\.venv\Scripts\python.exe scripts/collect_classroom_evidence.py --output data/nueva-evidencia
```

Los request_id son estables: repetir classroom_demo.py recupera los mismos trabajos y no vuelve a gastar monedas. Para una nueva emisión se debe usar un identificador de solicitud nuevo de forma deliberada. El reintento explícito de un fallo solo está permitido si nunca se guardó una transacción firmada ni una prueba emitida; los resultados inciertos no se reemiten a ciegas.

## Alcance de la entrega

Demostración académica funcional en una blockchain pública real de pruebas. Los datos son ficticios y los documentos no acreditan estudios oficiales. La comprobación integrada cubre los certificados de este registro y el emisor configurado; no implementa revocación ni reemplaza una validación institucional. Un portal de producción requiere cuentas, permisos, custodia operativa de claves y su propio despliegue. No se enviaron criptomonedas de mainnet.

La firma portable en Windows se probó y se utilizó para estas transacciones. El lock de clase instala el conjunto ejercitado con --no-deps; safe-pysha3, declarada por otros adaptadores del paquete upstream, sigue sin instalarse y no se importa en esta ruta. Esto puede aparecer como aviso en pip check.

No compartir .env ni secrets/issuer.wif. Los ZIP de entrega excluyen esos secretos.
