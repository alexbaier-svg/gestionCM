# Nuevo sistema de asignación de boxes: diseño acordado

Este documento resume lo que se decidió con el usuario entre el 23 y el 27/11/2026 para
rehacer la asignación de boxes. **Todavía no está aprobado para construirse**: el usuario
está revisando la maqueta. Si se decide implementar, este es el punto de partida.
Léelo junto con `CLAUDE.md`, `DOCUMENTACION.md` y la sección 4 de `REUNIONES.md` (bugs de
los importadores que no hay que repetir).

- **Maqueta clickeable** (datos ficticios): https://claude.ai/artifact/8VW2dzNXFrz8j9h6sJts2U
  Es privada del usuario. Tiene el tablero diario, la búsqueda rápida, las reglas por
  médico y los boxes libres; sirve de referencia para la interfaz y la lógica.

## 1. Por qué se rehace

El módulo actual (`boxes.AsignacionBox` + `boxes/distribucion` + mapa de calor de
`disponibilidad`) no permite trabajar como se necesita:

- La asignación solo se define **por día de la semana** (`AsignacionBox.dia_semana`); no
  se puede decir "lunes 8–13 box 5 y 14–18 box 9".
- La asignación **no se cruza con la oferta ni con los bloqueos**: la distribución muestra
  la regla, no lo que ocurre en una fecha concreta.
- `BloqueoMedico` guarda los bloqueos como **patrón semanal** (`dia_semana`) y no por
  fecha, así que no se puede decir "el jueves 3 este box queda libre porque el médico
  bloqueó".

El usuario pidió partir de cero en diseño e interfaz ("más profesional, intuitivo y fácil
de manejar"), **pero sin borrar datos**: se reutilizan los médicos, los boxes y las
asignaciones actuales, y cuando todo funcione se carga la lista nueva.

## 2. Decisiones tomadas

| Tema | Decisión |
|---|---|
| Quién usa la herramienta | **Solo el Administrador** asigna y edita. (Pendiente: si Recepción puede *ver* el tablero.) |
| Unidad de trabajo | El **turno**: un médico, en una fecha, en un horario. Sale de la oferta importada; el box se asigna al turno. |
| Cómo se asigna el box | Reglas por médico: **fijo**, **por día** o **por horario**, más **cambios de un solo día** (excepciones). |
| Bloqueos | Si el médico bloquea, su turno queda bloqueado y **el box aparece libre**, sin tocar sus reglas. |
| Origen de los bloqueos | Botón **"Actualizar bloqueos"** que pide subir el Excel `ExportarBloqueos-*.xlsx` (con arrastrar y soltar), usando el importador actual. Además, **"Marcar bloqueo" a mano** para avisos de último minuto. Más adelante, API de Sked24. |
| Box liberado | Queda libre. Existe una vista de **boxes libres** (pool) por día y horario. No se reasigna solo. |
| Búsqueda / ingreso | **Búsqueda rápida sin IA** (reglas fijas de interpretación) + formulario guiado. La API de Claude queda para una etapa posterior. |
| Datos actuales | **No se borran.** Las `AsignacionBox` actuales se convierten en reglas del sistema nuevo. |
| Librería de calendario | Empezar con **EventCalendar** (vkurko, licencia MIT, gratis, tiene vista de recursos en línea de tiempo). Si se queda corta, pasar a **FullCalendar Premium** (desde US$480; según terceros, pago único con un año de actualizaciones; confirmar en fullcalendar.io/premium). Su forma de uso es casi igual, así que el cambio es barato. Descartados Bryntum y DHTMLX (US$600–1.200 por desarrollador, demasiado). |
| Arquitectura | **Dentro del Django actual** (app nueva), no un frontend aparte. Interacción sin recargar la página donde haga falta (por ejemplo con HTMX o JS simple). |

## 3. Cómo se decide el box de un turno

Para cada bloque de 15 minutos del turno se busca, en este orden (gana la primera que
aplique):

1. **Cambio del día**: excepción para ese médico, esa fecha y ese horario.
2. **Regla por horario**: ese médico, ese día de la semana y ese rango de horas.
3. **Regla por día**: ese médico, ese día de la semana.
4. **Box fijo**: ese médico, todos los días.
5. Si nada aplica: **sin box** (se muestra como pendiente de asignar).

Bloques consecutivos con el mismo box, el mismo origen y el mismo estado de bloqueo se
unen en un solo segmento. Así un turno de 08:00 a 14:00 puede quedar en dos boxes
distintos si hay una regla por horario que cubre solo una parte.

**Bloqueo:** si un bloqueo del médico cubre el bloque, el segmento queda marcado como
*liberado* y **no ocupa** el box (no cuenta para choques ni para disponibilidad).

**Choque:** dos segmentos no liberados, de médicos distintos, en el mismo box y con
horarios que se cruzan.

**Disponibilidad de un box** en `[desde, hasta)`: se restan los segmentos ocupados (sin
contar los del propio médico cuando se está reasignando a ese médico). Resultado:
*libre todo el tramo*, *libre una parte* (con los subtramos libres) u *ocupado*.

La maqueta implementa exactamente esta lógica en JavaScript (funciones `boxDe`,
`segmentos` y `disponibilidad`); sirve de especificación.

## 4. Modelo de datos propuesto

Nombres en español y snake_case, como el resto del proyecto. App nueva sugerida:
`asignaciones` (para no mezclar con `boxes`, que sigue siendo el mantenedor de boxes).

- **`ReglaBox`**: `medico` FK, `box` FK, `tipo` (fijo / por_dia / por_horario),
  `dia_semana` (nulo si es fijo), `hora_inicio` y `hora_fin` (solo por horario),
  `creado_por`, `creado_en`.
  Validaciones: un solo fijo por médico; una sola regla por día por médico y día; reglas
  por horario sin traslape para el mismo médico y día.
- **`CambioDia`** (excepción): `medico`, `fecha`, `hora_inicio`, `hora_fin`, `box`,
  `creado_por`, `creado_en`, `nota` opcional.
- **`BloqueoFecha`**: `medico`, `fecha`, `hora_inicio`, `hora_fin`, `motivo`,
  `origen` (importado / manual), `creado_por` (si es manual).
  Al importar, los bloqueos importados de ese período se reemplazan; **los manuales se
  conservan** y, si el Excel trae uno equivalente (mismo médico, fecha y horario que se
  cruza), se marcan como confirmados en vez de duplicarse.
- **`TurnoOferta`** (oferta por fecha): `medico`, `fecha`, `hora_inicio`, `hora_fin`.
  Se genera al importar la oferta para un horizonte de semanas (por ejemplo las 4
  siguientes), llamando al importador **una vez por semana** con
  `importar_oferta_xlsx(..., fecha_referencia=lunes, solo_calcular=True)`, porque la
  vigencia `Validodesde`/`Validohasta` se evalúa por fecha (ver REUNIONES.md §4, bugs 2
  y 4). Hoy `OfertaMedico` es solo el patrón vigente y `OfertaDiaria` guarda conteos,
  no horas; ninguno sirve para el tablero por fecha.

Se mantienen sin cambios: `Medico` (ya tiene `duracion_consulta_min` e
`id_recurso_oferta`), `Box` (con `piso` y `area`), `OfertaMedico`, `BloqueoMedico` y
`OfertaDiaria` (las usan la oferta mensual y las reuniones; no romperlas).

**Reutilizar, no reescribir**, los importadores de `disponibilidad/importador.py`. Los
bloqueos `Range`/`WholeDay` y `Partial` ya se resuelven día por día a partir de la
semana de referencia: la fecha concreta es `lunes + dia_semana` de esa semana.

## 5. Migración de los datos actuales

1. `AsignacionBox` con `dia_semana` nulo → `ReglaBox` tipo **fijo**.
2. `AsignacionBox` con `dia_semana` → `ReglaBox` tipo **por día**.
3. Médicos con varias `AsignacionBox` sin día (más de un box "fijo"): no hay forma
   automática de saber cuál va; dejar la primera como fija y listar el resto para que el
   Administrador las revise.
4. Pendientes conocidos que van a aparecer como "sin box" o raros: Contreras Neira Paola
   (sin asignar) y "Box 203" del Dr. Beneyte (probable error de tipeo). Ver
   DOCUMENTACION.md §12.
5. No borrar `AsignacionBox` hasta que el usuario confirme que el sistema nuevo funciona.

Después, **importar la lista nueva de médicos** con su tiempo por consulta: actualizar
por RUT (o `id_recurso_oferta`), crear los nuevos y reportar los que no calzan, sin
borrar a nadie automáticamente.

## 6. Pantallas (según la maqueta)

1. **Tablero del día**: grilla de boxes × horas (08:00–20:00), agrupada por piso.
   - Colores: ocupado por regla; cambio solo de ese día (borde punteado); libre por
     bloqueo (rayado verde); choque (rojo).
   - Arriba: resumen del día (médicos que atienden, boxes en uso, turnos liberados,
     boxes con choque, turnos sin box) y la lista de turnos sin box con botón "Asignar".
   - Al tocar un turno: panel con médico, horario, box, **de dónde sale el box** y
     acciones (cambiar box, ver reglas, volver al box habitual, ver quién puede usar un
     box liberado).
2. **Asignar box**: búsqueda rápida (sección 7) + formulario guiado (médico, día, desde,
   hasta, piso). Muestra lo que entendió y las opciones ordenadas. Cada opción tiene dos
   botones: **"Solo el mié 2"** (crea `CambioDia`) o **"Todos los miércoles"** (crea
   `ReglaBox` por horario).
3. **Médicos y reglas**: la semana del médico con el box resultante por día, sus reglas
   (agregar/quitar) y sus cambios de un solo día.
4. **Boxes libres**: día + horario + piso → libres todo el tramo, libres una parte u
   ocupados, marcando los liberados por bloqueo.
5. **Actualizar bloqueos**: subir el Excel (arrastrar y soltar) → resumen de lo que
   cambió ("3 bloqueos nuevos, 2 boxes liberados: …"). Y **Marcar bloqueo** a mano.

Toda acción que modifica algo se puede **deshacer** desde el aviso que aparece después.

## 7. Búsqueda rápida (sin IA)

Se normaliza el texto (minúsculas, sin tildes) y se reconoce:

| Elemento | Formas aceptadas | Notas |
|---|---|---|
| Día | `lun`, `lunes`, `mar`, `martes`, `mie`, `mier`, `miércoles`, `jue`, `vie`, `sab`, `hoy`, fecha `2/12` | |
| Horario | `3 a 5`, `15-17`, `15:30 a 17`, `de 9 a 13`, `9h a 13h` | Horas de 1 a 7 se leen como tarde (13–19). |
| Piso | `piso 2`, `p2` | |
| Box | `box 5`, `box ecogine` | Para consultar un box puntual. |
| Médico | Apellido o nombre (prefijo de 3+ letras); también especialidad | Si coinciden varios, se pregunta cuál. |
| Recurrencia | `todos los`, `cada` | Sugiere la opción "todos los ...". |

Se ignoran palabras de relleno (`asignar`, `a`, `el`, `dr`, `dra`, `de`, `para`, ...).

- Si hay médico y día pero no horario, y ese día tiene un solo tramo de oferta, se usa
  ese tramo.
- Si no hay médico, se muestran los boxes libres para ese día y horario.
- Avisos: si el horario está fuera de la oferta del médico, o si el médico tiene un
  bloqueo ese día. Se permite asignar igual.
- Orden de las opciones: libres todo el tramo primero, luego su box habitual, luego más
  minutos libres y luego boxes del área de su especialidad.

## 8. Fases sugeridas

**Fase 1 (versión útil):**
- App `asignaciones` con los modelos de la sección 4 y la migración de la sección 5.
- Importación de oferta a `TurnoOferta` y de bloqueos a `BloqueoFecha` (reutilizando
  los importadores), con el botón "Actualizar bloqueos" y "Marcar bloqueo".
- Las cuatro pantallas de la sección 6 y la búsqueda rápida.
- **Pruebas automáticas** de la lógica de la sección 3 (precedencia, bloqueos, choques,
  disponibilidad) y del intérprete de la búsqueda. Hoy el proyecto no tiene tests; esta
  lógica es justo la que conviene cubrir.
- Permisos: todo detrás del rol Administrador.

**Fase 2:**
- Vista para imprimir o exportar el tablero del día.
- Importar la lista nueva de médicos con tiempo por consulta.
- Sugerencias cuando hay choque (proponer el box libre más cercano).

**Fase 3 (cuando haya condiciones):**
- **API de Sked24** para leer bloqueos (y oferta) sin archivo. Bloqueado hasta que
  soporte entregue los endpoints (ver REUNIONES.md, "Integración con Sked24").
- **Lenguaje natural con la API de Claude**: el modelo interpreta la frase y consulta al
  sistema con herramientas (buscar médico, boxes libres, oferta y bloqueos del día); **solo
  propone, el Administrador confirma**. Datos enviados: nombres de médicos, boxes y
  horarios, sin datos de pacientes. Costo estimado con Claude Opus 5.5 (US$4 / US$20 por
  millón de tokens de entrada/salida): unos US$0,05–0,08 por consulta, unos US$30–45 al
  mes con ~30 consultas diarias (menos con caché). Con Claude Haiku 5.5 sería cerca de
  US$1 al mes, entendiendo peor frases ambiguas; la elección es del usuario. Requiere una
  API key de Anthropic como variable de entorno en Railway.

## 9. Preguntas abiertas

- Comentarios del usuario sobre la maqueta (en revisión al 27/11/2026).
- ¿Recepción puede **ver** el tablero (solo lectura) o queda solo para el Administrador?
- ¿Cuántas semanas hacia adelante se cargan en `TurnoOferta`?
- ¿Las reglas necesitan fecha de vigencia (por ejemplo, "desde el 1 de enero el box
  cambia")? Hoy no se pidió.
- ¿Sked24 permite programar el envío del reporte de bloqueos por correo? Sería una
  alternativa a subir el archivo mientras no haya API.
- ¿Para qué se usará el tiempo por consulta dentro de esta herramienta, además del cálculo
  de oferta en citas que ya existe?
- Qué hacer con el módulo actual (distribución y mapa de calor) cuando el nuevo esté en
  uso: ¿reemplazarlo o mantenerlo un tiempo en paralelo?
