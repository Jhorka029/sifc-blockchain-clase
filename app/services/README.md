# Servicios de emisión

- credential_service: crea y rellena el JSON-LD con funciones de cert-tools.
- issuance_service: valida idempotencia y registra solicitudes individuales o
  lotes por sección, con creación atómica de todos sus certificados.
- blockcerts_issuer_service: ejecuta el emisor aislado en un subproceso.
- issuer_runner: integra cert-issuer, guarda hashes y la prueba, y persiste la
  transacción firmada y todas las pruebas antes de un único broadcast por lote.
- blockchain_service: proveedor gratuito de testnet y seguimiento de confirmaciones.
- artifact_service: recupera los JSON-LD desde SQLite.
- worker: consume la cola SQLite y recupera trabajos al reiniciar.

El worker usa un bloqueo del sistema operativo sobre el volumen para serializar
las emisiones. Los resultados de broadcast inciertos no se reemiten a ciegas.
Las reglas académicas y el acceso a Supabase siguen siendo responsabilidad de SIFC.

La relación issuance_job_certificates conserva el orden estable por student.id.
issuer_runner entrega todos los documentos al CertificateBatchWebHandler oficial:
cada alumno tiene su target_hash y su prueba; merkle_root y transaction_id son
comunes. El seguimiento de confirmaciones actualiza todos los miembros juntos.
