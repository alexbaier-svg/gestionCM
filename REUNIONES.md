# Reunión semanal/mensual — contexto para retomar en otro equipo

Este archivo existe para que una sesión de Claude Code/Antigravity en **otro
computador** (sin el historial de chat de este equipo) pueda retomar el trabajo de
construir las reuniones de "Reunión semanal" sin perder contexto. Léelo primero antes
de tocar nada de `presentacion/` o `disponibilidad/`.

## 0. Preparar cualquier computador (revisar al inicio de cada sesión)

Se trabaja desde distintos computadores (Windows) y no se sabe cuál será el próximo.
Al empezar, **comprobar** que todo esté, en vez de suponerlo. Así quedó resuelto el
21/12/2026 en un equipo que no tenía nada:

1. **Comprobar las herramientas** en PowerShell: `git --version`, `node --version`,
   `railway.cmd --version`, `python --version` (3.13). Si falta alguna:
   ```
   winget install --id Git.Git -e --silent --accept-package-agreements --accept-source-agreements
   winget install --id OpenJS.NodeJS.LTS -e --silent --accept-package-agreements --accept-source-agreements
   npm i -g @railway/cli        # Railway NO está en winget
   ```
2. **Refrescar el PATH** de la terminal: una terminal (o VS Code) abierta antes de
   instalar no ve los programas nuevos ("no se reconoce como nombre de un cmdlet",
   o `""node"" no se reconoce`). Correr esto o reiniciar VS Code por completo:
   ```
   $env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")
   ```
3. **Usar `railway.cmd`, no `railway`**: PowerShell suele tener bloqueados los scripts
   y `railway` abre `railway.ps1`. `railway.cmd` funciona siempre.
4. **Repo**: si no está, `git clone https://github.com/alexbaier-svg/gestionCM.git`; si
   está, `git fetch` + `git pull --ff-only`. El primer `git push` abre el navegador para
   entrar a GitHub (Git Credential Manager) y queda guardado. Desde Claude Code funciona
   con `$env:GIT_TERMINAL_PROMPT="1"; $env:GCM_INTERACTIVE="always"; git push origin master`.
5. **Entorno de Python**: un `.venv` traído de otro computador **no sirve** (apunta al
   Python de otro usuario: `did not find executable at C:\Users\<otro>\...`). Recrearlo:
   ```
   python -m venv .venv --clear
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
6. **Railway** (NO copiar claves a mano; queda ligado a la cuenta). Lo hace el usuario,
   porque abre el navegador:
   ```
   railway.cmd login            # o: railway.cmd login --browserless
   railway.cmd link             # proyecto responsible-renewal, entorno production, servicio web
   ```
   Comprobar con `railway.cmd whoami` y `railway.cmd status`.
7. **Correr cosas contra producción**: usar `scripts\prod.ps1` (en el repo). Obtiene
   `DATABASE_PUBLIC_URL` en el momento y la deja solo en memoria (la interna
   `postgres.railway.internal` no resuelve fuera de Railway):
   ```
   .\scripts\prod.ps1 -Script C:\ruta\al\scratchpad\script.py
   .\scripts\prod.ps1 -Script manage -ManageArgs recalcular_oferta_mes,--mes,2026-12,--oferta,ExportarOferta-20261222.xlsx,--bloqueos,ExportarBloqueos-20261222.xlsx
   ```
   En PowerShell 5.1, un mensaje de commit con comillas dobles dentro de un here-string
   rompe los argumentos de git: escribirlo sin comillas.
8. Local (SQLite) sirve solo para **desarrollo de código** (importador, plantillas,
   modelos): `python manage.py migrate` + `python manage.py runserver`. No contiene
   reuniones ni datos reales, y no es necesario copiarlos desde producción (ver sección 2).
9. **Archivos que no viajan por git** (están en `.gitignore`): los Excel de
   Oferta/Bloqueos, `AGENDA.xlsx`, `BOX.xlsx`, los CSV de citas y la guía PDF de Sked24.
   El usuario los deja en la carpeta del equipo donde se trabaje; la oferta y los
   bloqueos de la semana además se suben por el importador del sitio.

**Nunca** commitear `DATABASE_URL`, contraseñas de Postgres, ni `SECRET_KEY` al repo —
están en `.gitignore` (`.env*`) a propósito. Si alguna vez quedan en un script de
`scratchpad`, ese directorio es temporal y fuera del repo, no se sube a git.

## 1. Qué es el sistema de "Reunión semanal"

App `presentacion/`. Modelos:
- `Reunion(fecha unique, titulo)` — una reunión por fecha.
- `Diapositiva(reunion FK, orden, titulo, plantilla, contexto JSONField)` — cada
  diapositiva referencia una plantilla HTML genérica en
  `presentacion/templates/presentacion/diapositivas/` y le pasa datos vía `contexto`.

No hay UI de edición: las reuniones se construyen/corrigen con scripts Python corridos
vía `manage.py shell -c "..."` (ver patrón más abajo) **directamente contra el Postgres
de producción**, que es la **única fuente de verdad** de las reuniones. No se mantiene
una copia local de reuniones ni de datos reales (decisión del 06/10/2026): evita tener
dos bases que se desalineen y no trae a disco/OneDrive datos de contacto del personal
médico.

Relaciones útiles: `Reunion.diapositivas` (related_name; no `diapositiva_set`).

## 2. Patrón de trabajo para construir/corregir una reunión

1. **Leer primero** el estado actual en producción (solo lectura): `Reunion` por fecha y
   el `contexto` de la diapositiva a tocar.
2. Escribir un script Python autocontenido en el scratchpad de la sesión (no en el
   repo) que haga el cálculo o cree/actualice `Reunion`/`Diapositiva`. Modificar solo
   las claves necesarias del `contexto`, sin reemplazarlo completo.
3. Correrlo contra producción con `scripts\prod.ps1` (sección 0, punto 7) y verificar
   el `contexto` guardado:
   ```
   .\scripts\prod.ps1 -Script RUTA_SCRATCHPAD\script.py
   ```
   Para comprobar que las diapositivas se ven, renderizar el visor con el cliente de
   pruebas de Django (`Client().force_login(superusuario)` y
   `/presentacion/<id>/?diapositiva=N` para N = 1..total) y buscar las cifras en el
   HTML: solo lectura, sin tocar el sitio.
4. Local solo se usa para probar **cambios de código** (plantillas, importador). Si la
   plantilla cambia, hay commit + push a `master` para que Railway la despliegue.

Notas: `railway link` queda asociado a la carpeta; si en una terminal aparece "No linked
project found", repetir `railway link` (proyecto `responsible-renewal`, entorno
`production`, servicio `web`).

## 3. Estructura estándar de una reunión semanal

Tomando como referencia la reunión del 25/08/2026 (fijada como estándar), el orden de
diapositivas es:
1. Ocupación Infraestructura (`ocupacion_infraestructura.html`) — % ocupación por mes,
   lista de ingresos de médicos nuevos si aplica.
2. Oferta por Especialidad — semana actual (`oferta_especialidad.html`).
3. Comparativo Bloqueos Semanas (`comparativo_mensual.html`) — semana actual vs.
   anterior.
4. Meta del mes en curso (`meta_agosto.html` — el nombre de archivo quedó así pero se
   usa para cualquier mes) — tabla de ventas semanales + meta + consultas diarias
   necesarias.
5. Proyección del mes (`meta_agosto.html`, título "Proyección Diciembre") — venta
   proyectada al cierre vs. presupuesto y vs. real del mismo mes del año anterior.
   Agregada en la reunión del 14/12/2026 a pedido de gerencia; el usuario la considera
   muy útil. Ver "Diapositiva de Proyección" más abajo.
6. Experiencia Paciente (`experiencia_paciente.html`) — Total/ACHS/No Ley, acumulado
   mes.
7. Usabilidad Autopago (`usabilidad_autopago_semanal.html`) — **serie histórica
   semanal + promedio** (nunca reemplazar por un solo dato: siempre agregar la semana
   nueva a la lista `stats` existente y recalcular el promedio).

El **Comparativo Venta año contra año** (`meta_venta.html`) NO va en las reuniones
semanales: solo en las de cierre de mes (decisión del usuario, 18/10/2026).

### Formato de números y etiquetas (decisión del usuario, 16/11/2026)

- **Decimales con coma, miles con punto** (formato chileno): `6,6%`, `26,1% de bloqueo`,
  `-0,6 pts`, `3.208`. Las plantillas muestran el `contexto` tal cual (strings), así que
  el formato se escribe al armar la reunión, no lo pone la plantilla.
  El comando `actualizar_reunion` ya escribe con coma (helper `_dec`); si se arma o
  corrige una diapositiva con un script propio, usar el mismo formato.
- Rangos de fechas en etiquetas como días, no "semanas": `ACUMULADO NOVIEMBRE (DEL 2 AL
  21 NOV)`, no `(SEMANAS 2 AL 21)`.

### Cálculo de "Consultas diarias necesarias" (diapositiva de Meta)

`(meta del mes − suma de ventas semanales cargadas) ÷ días hábiles lunes a viernes que
quedan en el mes, contando desde el lunes de la semana de la reunión`, redondeado.
Ej. reunión 16/11/2026: (9.562 − 4.527) ÷ 11 = 458. `venta_total` debe ser siempre la
suma de `ventas_semanales`. Confirmar con el usuario la venta de la semana antes de
cargarla (en la reunión del 16/11 se cargó un valor errado y hubo que corregirlo).

### Diapositiva de Proyección (consultas médicas del mes)

Gerencia envía una tabla "Actividad / Real '26 / Py '26 / Ppto '26 / Real '25 / Var %"
y pide comparar contra la proyección. Usar la línea **CONSULTAS MÉDICAS**. Su "Real '26"
suele venir atrasado respecto de nuestras ventas (el 14/12 traían 3.394 y nosotros
3.642): proyectar siempre con **nuestras** ventas semanales.

Método (acordado con el usuario el 14/12/2026):
1. **Tasa de venta** = ventas reales del mes ÷ oferta efectiva (oferta − bloqueos) de
   esas mismas semanas, sacada del historial `OfertaDiaria`. Ej. 1–12 dic: 3.642 ÷ 5.010
   = 72,7%.
2. **Oferta efectiva que queda**: suma por día de `OfertaDiaria` desde el lunes de la
   reunión hasta fin de mes (ya excluye feriados). La semana en curso sale de la
   importación de ese lunes; las siguientes se regeneran con los mismos archivos
   (`recalcular_oferta_mes --solo-lunes ... --guardar-historial`).
3. **24 y 31 de diciembre = media jornada**: su oferta efectiva se cuenta a la mitad.
   Revisar con el usuario si hay otros días de jornada reducida.
4. **Venta proyectada por semana** = oferta efectiva × tasa (redondeo half-up).
   Proyección del mes = ventas reales + proyectadas.
5. Variación % = (proyección − referencia) ÷ referencia, contra el presupuesto y
   contra el real del mismo mes del año anterior (ambos los da el usuario o la tabla
   de gerencia).

Contexto de la diapositiva (`meta_agosto.html`, sin cambios de código):
- `kpis`: Proyección del mes, Presupuesto, Real mismo mes año anterior (azul `#1E2761`)
  y "VAR % VS REAL 2025" (verde `#1E7A34` si es positiva, rojo `#C0392B` si es negativa).
- `kpi_destacado`: "VAR % VS PRESUPUESTO", con el supuesto en `detalle` (ej. "Se vende
  el 72,7% de la oferta efectiva (real 1-12 Dic); 24 y 31 Dic media jornada").
- `ventas_semanales`: semanas reales marcadas "(real)" y futuras "(proyección)", con
  venta y oferta efectiva; `venta_total` = proyección. Todo en formato chileno (`8.438`,
  `-5,3%`).

Resultado del 14/12/2026: proyección **8.438** vs. presupuesto 8.914 (**-5,3%**) y vs.
real dic 2025 7.397 (**+14,1%**). Sin media jornada habría sido 8.664 (-2,8% / +17,1%).
La proyección de gerencia ese día era 8.303.

Para insertarla en una reunión ya creada, correr las diapositivas siguientes un lugar
(`orden` + 1, de la última hacia atrás) y crearla con `orden` = posición de Meta + 1.

### Usabilidad Autopago: el dato llega con desfase

El % de la semana recién terminada suele no estar disponible el día de la reunión: es
normal que la serie llegue atrasada (en la reunión del 16/11 llegaba hasta 2–7 nov y
faltaba 9–14 nov). No inventar ni arrastrar el dato: agregar la semana faltante cuando el
usuario lo entregue (ver también la nota de pendientes: la de noviembre puede llegar a
fin de mes).

### Cierre de mes

Mismo esquema, más el Comparativo Venta año contra año (venta del mes vs. mismo mes del
año anterior), pero: Oferta por Especialidad es del **mes completo** (proyección al
cierre, no solo la semana), se agrega Comparativo Oferta/Bloqueos mes vs. mes anterior,
y la sección de Metas pasa a mostrar venta **real final** del mes (no parcial).

## 4. Lógica de cálculo de Oferta/Bloqueos — bugs ya corregidos (no repetir)

Todo vive en `disponibilidad/importador.py`. **Tres bugs reales** se encontraron y
corrigieron en esta app durante el desarrollo — quedan documentados porque si alguien
"simplifica" el importador sin saber esto, los vuelve a introducir:

1. **Matching por nombre exacto fallaba** con variantes de nombre (agregar/quitar un
   segundo nombre). Se resolvió con `_ResolvedorMedicos`: usa primero
   `Medico.id_recurso_oferta` (ID numérico estable del sistema externo, aprendido y
   guardado la primera vez que el nombre calza), luego nombre exacto normalizado, luego
   subconjunto de palabras si resuelve sin ambigüedad.
2. **Vigencia de Oferta ignorada**: un mismo médico puede tener varias filas de
   "oferta" en el archivo con rangos `Validodesde`/`Validohasta` distintos (plantillas
   de semanas distintas, incluso futuras) — sumarlas todas duplica su disponibilidad.
   Se filtra por si una fecha de referencia cae dentro del rango.
3. **Vigencia de Bloqueos mal calculada** (el más grave, corregido último): a
   diferencia de Oferta, cada fila de Bloqueos tiene un rango acotado al evento puntual
   (una licencia de un día, una cirugía de una tarde), no una plantilla de semanas. Hay
   además **tres tipos**: `Partial` (recurrente, desglosado en la hoja
   `HorariosBloqueos`), `WholeDay` y `Range` (día/hora puntual, **sin fila en
   `HorariosBloqueos`** — el propio rango `Validodesde`/`Validohasta`, con hora
   incluida, ES el período bloqueado). Los tipos `WholeDay`/`Range` se estaban
   descartando por completo. Ahora se filtra por **traslape de rango** con toda la
   semana que se está importando (no por si una sola fecha cae dentro), y se generan
   bloqueos día por día a partir del propio rango cuando no hay horario desglosado.

Si una semana muestra "pocos bloqueos" y no tiene sentido, **sospechar primero de este
tercer punto** antes de asumir que los datos están bien.

4. **Vigencia de Oferta por día, no por semana** (corregido 11/2026): la vigencia
   `Validodesde`/`Validohasta` se evalúa para la fecha concreta de cada día de la
   semana (`inicio_semana + día`), no solo para el lunes. Si no, un médico que atiende
   un solo día queda fuera de la semana.
5. **Semana de la importación**: la semana se asigna según el día en que se importa
   (domingo → lunes siguiente). Un archivo no se puede separar por semana: el del 28/09
   incluye 1–3 oct.
6. **Cuidado con alias**: en `importador.py` la función de `calculos` se importa como
   `lunes_de_semana` porque una variable local `inicio_semana` la tapó y provocó un
   error 500 al importar. No volver a nombrar así una variable local.

### Historial y menú "Oferta médicos"

- Cada importación de oferta/bloqueos regraba `OfertaDiaria` (ver `DOCUMENTACION.md`).
  El menú `/disponibilidad/oferta-medicos/` lee de ahí. El historial de un mes refleja
  el plantel de médicos **vigente al momento de la última importación** de cada semana.
- Los importadores aceptan `solo_calcular=True`: devuelven las filas sin escribir las
  tablas vigentes. Úsalo en scripts para recalcular semanas de otro periodo (proyección
  del mes, comparativos) sin pisar la oferta actual. Para el historial de una semana
  se llama a `calculos.guardar_historial_semana(lunes, ofertas=..., bloqueos=...)`.
- Cuando se agrega o quita un médico del plantel, hay que **reimportar** oferta y
  bloqueos y luego recalcular las reuniones afectadas (la del cierre de mes con la
  proyección y la semanal en curso). Para eso hay dos comandos en el repo:
  1. `recalcular_oferta_mes` (`disponibilidad`): calcula el mes semana por semana y por
     especialidad desde los Excel (rutas locales; los `.xlsx` no se versionan) y deja un
     JSON. Con `--guardar-historial` regraba `OfertaDiaria`. Con `--solo-lunes` recalcula
     una semana con otros archivos (ej. comparar con una semana ya cerrada usando los
     archivos de esa fecha) y `--salida` mezcla con el JSON existente.
  2. `actualizar_reunion` (`presentacion`): escribe esos números en las diapositivas
     (semanal: 2, 3 y 4; cierre: 6 y 7). Ver el encabezado de cada archivo.

  Ejemplo completo (noviembre 2026):
  ```
  DATABASE_URL="<DATABASE_PUBLIC_URL>" DJANGO_SETTINGS_MODULE=config.settings python manage.py recalcular_oferta_mes --mes 2026-11 --oferta ExportarOferta-20261110.xlsx --bloqueos ExportarBloqueos-20261109.xlsx --salida semanas_nov.json --guardar-historial
  DATABASE_URL="<DATABASE_PUBLIC_URL>" DJANGO_SETTINGS_MODULE=config.settings python manage.py actualizar_reunion --semanas semanas_nov.json --semanal 2026-11-09 --semana-anterior 2026-11-02 --cierre 2026-11-02 --mes-anterior-oferta 14200 --mes-anterior-bloqueos 1389
  ```
  Ojo: `semanas_nov.json` y los Excel quedan en tu carpeta local (no se suben a git).
  Los 14.200/1.389 son la oferta/bloqueos de octubre usados como mes anterior.
- Criterio de cálculo: solo servicios "Consulta*" cuentan como oferta (los
  "Procedimiento"/Dolor no); sábado incluido; % bloqueos = bloqueos / oferta bruta;
  meta de bloqueos 15%.
- **Feriados** (desde el 30/11/2026): los días de la tabla `Feriado` (editable en
  `/admin/`, cargada con los feriados de Chile 2026–2027) no cuentan oferta ni en el
  historial ni en `recalcular_oferta_mes`, porque Sked24 no los bloquea. Octubre 2026 no
  se recalculó (decisión del usuario): su historial sigue incluyendo el 12/10 y el 31/10.

### Plantel de médicos incluidos en el cálculo (decisiones del usuario, 11/2026)

- Se incluyen solo los médicos registrados en el mantenedor y `activo=True`. Agregados
  recientemente: Sampayo, cirujanos vasculares, Barra y Bizama, Lucas López, nutriólogos
  y psicólogos, Carlos Domínguez, Marco Antonio Oñate, Kenny Ramos Perozo.
- Excluidos a pedido: Camila López Netle, Camila Águila, Felipe Ahumada, Ayelen Palacios,
  Victoria Benavente, Bettina Schmith, Patricia Riquelme, Sofía Catalán, Héctor Figueroa
  (ecografista), Enid. Sebastián Soto es Gastroenterología (no Medicina Interna).
- **RUT provisorios**: varios médicos nuevos se crearon con RUT `SIN-RUT-xxxx` porque el
  campo es obligatorio y único. Pendiente que el usuario entregue los RUT reales
  (Sampayo, Arancibia, Salgado, Cassina, Barra Friz, López Ponce de León, Domínguez
  Varas, Bobadilla, Sandoval Arellano, Oñate, Ramos Perozo) y confirme el segundo
  apellido de Oñate.

### Integración con Sked24 (explorada 15/11/2026, sin resultado)

El sistema externo de citas es Sked24. Su API nueva (`https://proxy1.sked24api.io/v1`
y `/v2`) usa el encabezado `Ocp-Apim-Subscription-Key` (clave de suscripción) y
`Authorization: Bearer <ApiKey>`. Prueba hecha: la clave de suscripción es válida
(sin ella da 401), pero `/v1/Resources` y otros endpoints devuelven 500 con cualquier
Bearer y `/v2/*` da 404; no se conocen las rutas reales (Swagger solo en QA). Pendiente:
pedir a soporte de Sked24 la lista de endpoints y revisar el error 500. **Las claves
NO están en el repo ni en este archivo**; si se retoma, guardarlas como variables de
entorno (Railway / local) y regenerarlas, porque se compartieron en un chat.

## 5. Checklist — qué pedirle al usuario antes de armar la reunión

**Siempre:**
- Archivos `ExportarOferta-YYYYMMDD.xlsx` y `ExportarBloqueos-YYYYMMDD.xlsx` subidos
  por el importador del sitio (no por script salvo que el usuario no tenga acceso al
  sitio en ese momento).

**Cada semana:**
- Experiencia Paciente (Total / ACHS / No Ley, acumulado del mes).
- % Usabilidad Autopago de la semana.
- Venta de la semana (para la tabla de Metas).
- Para la Proyección: presupuesto del mes y real del mismo mes del año anterior
  (línea Consultas Médicas de la tabla de gerencia) y si hay días de media jornada.

**Cada mes (cierre):**
- Venta real final del mes y del mismo mes año anterior.
- Meta del mes siguiente, venta más alta del mismo mes año anterior, consultas diarias
  necesarias para la meta.
- % Ocupación Infraestructura del mes siguiente (y si hay ingresos/egresos de médicos
  que informar).

### Lecciones de la reunión del 21/12/2026 (resumen de varias semanas)

- **Semanas sin reunión**: cuando no hubo reunión (el 14/12 se armó pero no se realizó),
  la siguiente resume el mes hasta el sábado anterior. Estructura usada el 21/12:
  Ocupación · Oferta **acumulada del 1 al 19** · Oferta proyección de la semana en curso ·
  Comparativo con **todas** las semanas del mes + la en curso · Meta · Proyección ·
  Experiencia · Autopago. Script de referencia: se armó desde el historial
  `OfertaDiaria` (agrupado con `grupo()` de `recalcular_oferta_mes`), copiando el
  `contexto` de la reunión anterior y cambiando solo las claves necesarias.
- **Los Excel de Sked24 solo traen lo vigente desde hoy**: no sirven para recalcular
  semanas ya pasadas (con los archivos del 22/12, la semana 14–19 daba 2.615 de oferta
  en vez de 3.536). Las semanas pasadas salen del historial `OfertaDiaria`, que guarda lo
  importado el lunes de cada semana. Si un lunes no se importó, esa semana queda con la
  proyección calculada antes.
- **Agrupación de especialidades**: "Cirugía Coloproctología" (Bello, Inostroza Levy) se
  contaba en Cirugía y Coloproctología mostraba solo a Alcalde (100% de bloqueo con 8
  cupos). Corregido el 21/12/2026 en `grupo()`; las reuniones hasta el 14/12 quedaron
  con la agrupación antigua. Si una especialidad sale con 100% y muy pocos cupos,
  revisar la agrupación antes de presentarla.
- Antes de validar un cálculo nuevo, recalcular un período ya publicado y comprobar que
  da lo mismo (el 21/12: 1–12 dic = 5.520 / 510, igual a la reunión del 14/12).

## 6. Pendientes conocidos (al 21/12/2026)

- **Usabilidad Autopago 14–19 dic**: falta; agregarla a la diapositiva 8 de la reunión
  del 21/12/2026 y recalcular el promedio de diciembre. Noviembre está completo (4
  semanas, promedio 60,64%). Sigue faltando el dato de 1–3 oct.
- **Reuniones creadas hasta ahora**: 12/10, 19/10, 26/10, cierre de octubre (02/11),
  09/11, 16/11, 23/11, cierre de noviembre (30/11), 14/12 (armada, no realizada) y
  **21/12** (resumen del 1 al 19 dic; id 20 en el sitio). La siguiente: cierre de
  diciembre, con la venta real final del mes.
- Plantilla `meta_agosto.html`: el título del gráfico es `titulo_grafico` y por defecto
  "Meta" (no fijar el mes en el título).

- **~33 nombres de médicos** aparecen bloqueados en los archivos de Bloqueos pero no
  existen en el mantenedor `Medico` (ej. Andrés Jorquera Escanilla, Fernando Riquelme
  Pereira, Glenda Cedeño Medina, Joaquín Cristi Pereira, entre otros). El usuario
  decidió explícitam, al 05/10/2026, **no agregarlos** ("estos no corresponden") —
  seguir calculando solo con los médicos ya cargados a menos que el usuario pida lo
  contrario.
- Revisar el caso de **Fisiatría al 100% de bloqueo** en la semana del 5-10 de octubre
  (puede ser legítimo — un solo médico con un bloqueo de día completo — pero vale la
  pena confirmarlo con el usuario si se repite).
- Ver también la sección "Pendientes" de `DOCUMENTACION.md` para temas del resto del
  sistema (no específicos de reuniones).
