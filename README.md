# SIFC · demostración blockchain

Sitio: https://sifc-blockchain-clase.onrender.com/

Adaptación académica de https://github.com/JhonTineo/blockcerts-api con interfaz visual, 20 certificados ficticios emitidos en Bitcoin Testnet3, cuatro transacciones y tres comparaciones original/alterado.

El panel y las evidencias son públicos. Para consultar la API y repetir verificaciones, usa Conectar con la API e introduce API_KEY desde Environment en tu servicio Render. La clave permanece en memoria en el navegador. No la publiques ni la agregues al código.

Este despliegue no emite nuevas transacciones: worker desactivado y sin clave privada del emisor. Render Free usa disco temporal; al reiniciar, se restaura la instantánea inicial de 20 certificados. Para guardar nuevas emisiones se necesita almacenamiento permanente y configurar al emisor.

Inicio: python scripts/start_cloud.py. Python 3.11; instalar con pip install --no-deps -r requirements-classroom.lock.txt. La dependencia pywin32 solo se instala en Windows.

La verificación integrada comprueba hash, Merkle, OP_RETURN, firmas, confirmaciones y perfil del emisor. No acredita estudios oficiales ni evalúa revocación.
