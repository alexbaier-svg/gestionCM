# GestionCM — Sistema de Gestión de Centro Médico

## Objetivo del proyecto
Sistema web para gestionar la operación diaria de un centro médico:
- Mantenedor de médicos (datos generales).
- Mantenedor de boxes (salas/consultas).
- Asignación de médicos a boxes (regla fija por médico + ajuste manual diario).
- Importación de agendas diarias exportadas desde el sistema externo de citas (CSV).
- Exportación del listado/agenda diaria: médico, horas, box.

## Stack elegido
- **Backend/Frontend**: Python 3.13 + Django, con **pantallas propias simples** (templates +
  vistas a medida) como interfaz principal — no el Django Admin crudo. Se decidió así porque el
  usuario final no es técnico; el admin de Django expone demasiados tecnicismos (filtros,
  listas crudas, formularios genéricos). El admin (`/admin/`) se mantiene solo como herramienta
  de respaldo para el superusuario (crear cuentas, asignar grupos, depurar datos).
- **Import/Export**: `django-import-export` + `openpyxl` para importar/exportar Excel/CSV de la
  agenda diaria.
- **Base de datos**: SQLite en desarrollo local / offline. PostgreSQL en producción (Railway).
- **Despliegue**: Railway, ya configurado y en producción en `https://gestioncm.asisteme.cl`
  (dominio propio verificado, deploy automático desde GitHub en cada push a `master`).
  La configuración del servicio vive en `.railway/railway.ts` (Infraestructura como
  Código; reemplazó a `railway.json` el 21/12/2026, que Railway deja de leer el
  01/01/2027): `buildCommand` (collectstatic, debe ir en build porque el pre-deploy corre
  en un contenedor efímero distinto al que sirve tráfico), `preDeploy` (migrate) y
  `start` (gunicorn). Las variables de entorno **no** las maneja ese archivo
  (`managed: false`). Si se cambia, aplicar con `railway config plan` y luego
  `railway config apply` (requiere `npm install railway --no-save --no-package-lock`;
  **no** crear `package.json` en el repo, para que Railpack siga detectando Python).
- **Autenticación**: Sistema de usuarios de Django con grupos/roles.

## Diseño de la interfaz (decisión con el usuario)
- **Página principal** (`/`, pública, sin login): solo bienvenida + botón de iniciar sesión. No
  expone médicos, boxes ni horarios sin autenticarse (son datos de negocio sensibles, aunque no
  sean PHI de pacientes).
- Tras iniciar sesión: un panel simple con accesos a Médicos, Boxes, Distribución y Agenda
  diaria, según el rol del usuario.
- **Gestión de Médicos y Boxes**: pantallas propias (listar/crear/editar/eliminar) con solo los
  campos relevantes y lenguaje claro — nada de terminología técnica de Django.
- **Boxes por piso**: los boxes se organizan en **Piso 1** (Box 1 a 7, trauma) y **Piso 2**
  (Box 8 a 31, incluye áreas Pediatría/Oftalmología/Ginecología/Urología/Otorrino y "Box
  Ecogine"), reflejando la distribución real del centro (visto en `BOX.xlsx`).
- **Visualización de distribución**: vista de solo lectura agrupada por piso, mostrando cada box
  y su(s) médico(s) asignado(s). Sin drag & drop — se evaluó y se descartó por complejidad
  innecesaria para el objetivo de "simple y limpio".
- **Agenda diaria**: vista web simple (lista médico + horas + box para una fecha, pensada para
  imprimir) y también descarga en Excel — ambos formatos, no uno solo.

## Roles de usuario
- **Administrador**: gestiona médicos, boxes, asignaciones e importación de agendas. Acceso total.
- **Recepción/Secretaría**: solo visualiza y exporta la agenda diaria, sin editar médicos/boxes.
- **Médico**: consulta únicamente su propia agenda (filtrado por usuario vinculado a su registro de médico).

## Importación de agendas (archivo externo)
Origen: export de citas de un sistema clínico externo (ej. `ExportarCitas-YYYYMMDD.csv`).

**Detalles técnicos del archivo observados:**
- Codificación **UTF-16**, separado por comas, con 65 columnas.
- Columnas relevantes: `Profesional/Recurso`, `No. Documento Profesional`, `Especialidad`,
  `Servicio`, `Área`, `Fecha desde`, `Hora desde`, `Fecha hasta`, `Hora hasta`, `Estado`.
- **No trae columna de Box** — la asignación a box es responsabilidad de este sistema, no del
  archivo importado.
- El campo `Profesional/Recurso` mezcla médicos (ej. "Roberto Maestre Bravo") y
  recursos/equipos (ej. "Scanner Los Andes", "Resonador Los Andes"). Al importar, solo se
  procesan filas donde el recurso corresponde a un médico registrado en el mantenedor
  (matching por RUT en `No. Documento Profesional` cuando esté disponible, o por nombre).

**Privacidad (decisión tomada con el usuario):** el archivo trae datos de pacientes (RUT,
nombre, teléfono, email, dirección, fecha de nacimiento). **Se descartan explícitamente al
importar** — el sistema NO almacena PHI de pacientes, solo médico + especialidad + fecha/hora +
estado de la cita. Esto es intencional por privacidad/cumplimiento; no agregar campos de
paciente sin que el usuario lo pida explícitamente.

## Lógica de asignación de box
Modelo **mixto**, acordado con el usuario:
1. Cada médico tiene uno o más boxes "por defecto" configurados en su ficha (regla fija).
2. Al importar una agenda diaria, el sistema propone automáticamente el box según esa regla.
3. El administrador puede reasignar manualmente el box de un bloque específico si hay conflicto
   de horario o disponibilidad (ej. dos médicos con el mismo box por defecto a la misma hora).

## Modelo de datos
- `Medico`: nombre, RUT, especialidad(es), datos de contacto, usuario vinculado (para rol
  Médico).
- `Box`: nombre/número, **piso** (1 o 2), ubicación, área (ej. Imágenes, Consulta,
  Procedimientos).
- `AsignacionBox`: relación Médico ↔ Box "por defecto" (regla fija), con día de semana opcional
  (nulo = todos los días).
- `BloqueAgenda`: médico, box (nullable hasta asignar/confirmar), fecha, hora_inicio, hora_fin,
  especialidad, estado, origen (importado/manual), id_externo (para deduplicar reimportaciones).
- `ImportacionAgenda`: registro de cada archivo importado (fecha, usuario, cantidad de filas
  procesadas/omitidas) para trazabilidad.

## Datos reales ya cargados en producción
- 80 médicos reales (cargados desde `AGENDA.xlsx`, hoja "Médicos CM", vía el comando
  `cargar_medicos_excel`), con sus boxes por defecto ya asignados (incluye reglas por día de
  semana). Pendiente de revisión manual: Contreras Neira Paola (RUT 173466722) tenía un valor de
  box ambiguo en la planilla original y quedó sin asignar.
- Los archivos fuente (`AGENDA.xlsx`, `BOX.xlsx`, los CSV de citas) **no se versionan** — están
  en `.gitignore` porque traen datos de contacto del personal médico y/o de pacientes.

## Estado del proyecto (al 21/12/2026)
En producción, con datos reales cargados y uso semanal. Las pantallas propias ya
reemplazaron al admin de Django como interfaz principal. Además de lo descrito arriba,
el sistema tiene:
- App `disponibilidad`: importación de Oferta y Bloqueos (Excel de Sked24), mapa de calor,
  alertas y el menú **Oferta médicos** (historial mensual por médico, exportable a PDF).
- App `presentacion`: la **Reunión semanal** de gestión (diapositivas armadas con scripts
  directamente contra la base de producción; no tiene pantalla de edición).
- Rol **Reuniones**, además de Administrador, Recepción y Médico.

## Documentos de referencia: leer antes de trabajar en cada tema
`CLAUDE.md` es lo único que se carga solo. Según la tarea, **leer primero**:
- **Reunión semanal / cifras de oferta y bloqueos** → `REUNIONES.md`. Tiene cómo conectarse
  a producción sin guardar credenciales, la estructura estándar de diapositivas, los
  comandos `recalcular_oferta_mes` y `actualizar_reunion`, los bugs de los importadores
  que no hay que repetir, el formato de números (**decimales con coma**: `6,6%`,
  `-0,6 pts`; miles con punto: `3.208`) y el cálculo de "consultas diarias necesarias".
- **Nuevo sistema de asignación de boxes** → `ASIGNACION_BOXES.md`. Diseño acordado pero
  **todavía no aprobado para construir**: el usuario está revisando la maqueta clickeable
  (enlace dentro del documento). No implementar sin su confirmación.
- **Sistema en general** (modelos, pantallas, roles, despliegue) → `DOCUMENTACION.md`
  (su texto principal es de julio 2026; lo más nuevo está en los otros dos documentos).

## Pendientes al 21/12/2026
- **Usabilidad Autopago, semana del 14 al 19 de diciembre** (al 21/12/2026): falta el
  dato. Cuando llegue, agregarlo a la diapositiva 8 de la reunión del **21/12/2026**
  (después de "7 al 12 Dic") y recalcular el promedio de diciembre. (La de 16–21 Nov ya
  estaba cargada.)
- Última reunión creada: **21/12/2026** (resumen del 1 al 19 dic; la del 14/12 se armó
  pero no se realizó).
- **Maqueta de asignación de boxes**: esperando comentarios del usuario
  (ver `ASIGNACION_BOXES.md`, sección 9, para las preguntas abiertas).
- **API de Sked24**: sin avance; falta que soporte entregue los endpoints. La guía en PDF
  (`API Guide _ Sked24 Support Portal.pdf`) está en la carpeta pero no en el repositorio.
- Datos por revisar: Contreras Neira Paola sin box; "Box 203" del Dr. Beneyte (probable
  error de tipeo); médicos creados con RUT provisorio `SIN-RUT-xxxx` (ver `REUNIONES.md`).

## Mantener los `.md` al día (regla del usuario, 21/12/2026)
Se trabaja desde **distintos computadores** y no se sabe cuál será el próximo. Lo único
que viaja entre ellos es el repositorio: el historial de chat y la memoria de Claude
**no**. Por eso, en **cada sesión de trabajo**:
- Al empezar: `git fetch` + `git pull --ff-only` (el otro equipo puede haber subido
  cambios, incluidos estos `.md`) y leer el documento del tema antes de tocar nada.
- Al terminar: actualizar los `.md` con lo decidido, lo hecho y lo pendiente (fechas
  absolutas, ej. "21/12/2026", nunca "la semana pasada") y subirlos con commit + push.
  Un cambio solo en documentación también despliega en Railway, pero sin efecto en el
  sitio.
- Qué va en cada uno: estado general y pendientes → `CLAUDE.md`; reuniones, cifras y
  cómo preparar un computador → `REUNIONES.md`; sistema y despliegue →
  `DOCUMENTACION.md`; asignación de boxes → `ASIGNACION_BOXES.md`.

## Notas para trabajar en cualquier computador
- **Preparar un equipo nuevo** (o uno donde falte algo): seguir `REUNIONES.md`,
  sección 0. Hay que comprobar, no suponer, que estén Git, Node.js, Railway CLI y el
  `.venv`: en el equipo usado el 21/12/2026 no había ninguno de los tres programas y el
  `.venv` copiado de otro computador no funcionaba.
- Git no tiene identidad configurada; los commits se firman con la misma de los
  anteriores: `git -c user.name="Baier" -c user.email="WG23343@woodgrain.com" commit ...`.
- Hacer `git fetch` antes de subir: desde otros equipos también se suben cambios a
  `master`.
- Cada push a `master` despliega solo en Railway; subir solo cuando el usuario lo pida.
- Node.js sirve para revisar JavaScript (`node --check`) antes de publicar y para
  `railway config plan/apply`.

## Convenciones
- Idioma de la interfaz y del código de dominio (modelos, variables de negocio): español.
- Nombres de tablas/campos en snake_case en español (ej. `nombre_medico`, `hora_inicio`).
