# Plantilla de certificado de curso

course-completion-v1.json define la versión de la plantilla y el contexto JSON-LD
de los campos académicos. credential_service utiliza cert-tools para construir
la credencial y rellenarla con los datos validados.

Los campos de alumno, curso, horas, fecha y nota tienen términos JSON-LD definidos
para que queden incluidos en la normalización y el hash. La plantilla es lógica;
no es un archivo Word ni una plantilla de PDF.

No modificar una plantilla ya usada sin incrementar su versión. El JSON-LD
exacto se guarda en SQLite antes de emitir y nunca se reconstruye desde los datos
actuales de Supabase para comprobar un certificado anterior.
