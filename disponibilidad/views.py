import datetime
from collections import defaultdict

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import redirect, render

from boxes.models import AsignacionBox, Box
from boxes.views import _clave_orden
from medicos.models import Medico

from .calculos import minutos_brutos, minutos_libres
from .forms import ImportarBloqueosForm, ImportarOfertaForm
from .importador import importar_bloqueos_xlsx, importar_oferta_xlsx
from .models import BloqueoMedico, OfertaDiaria, OfertaMedico

DIAS_SEMANA = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
HORA_INICIO_CENTRO = datetime.time(8, 0)
HORA_FIN_CENTRO = datetime.time(20, 0)
PASO_MINUTOS = 30


def _slots():
    slots = []
    actual = datetime.datetime.combine(datetime.date.today(), HORA_INICIO_CENTRO)
    fin = datetime.datetime.combine(datetime.date.today(), HORA_FIN_CENTRO)
    while actual < fin:
        siguiente = actual + datetime.timedelta(minutes=PASO_MINUTOS)
        slots.append((actual.time(), siguiente.time()))
        actual = siguiente
    return slots


def _medicos_del_box_ese_dia(box, dia, por_box):
    reglas = por_box.get(box.id, [])
    especificas = [a.medico for a in reglas if a.dia_semana == dia]
    if especificas:
        return especificas
    return [a.medico for a in reglas if a.dia_semana is None]


@login_required
@permission_required("disponibilidad.view_ofertamedico", raise_exception=True)
def mapa_calor(request):
    try:
        dia = int(request.GET.get("dia"))
        if not 0 <= dia <= 6:
            raise ValueError
    except (TypeError, ValueError):
        dia = datetime.date.today().weekday()

    piso = request.GET.get("piso", "todos")
    if piso not in ("1", "2", "todos"):
        piso = "todos"

    boxes = sorted(Box.objects.filter(activo=True), key=_clave_orden)
    if piso != "todos":
        boxes = [b for b in boxes if b.piso == int(piso)]

    por_box = defaultdict(list)
    for a in AsignacionBox.objects.select_related("medico", "box"):
        por_box[a.box_id].append(a)

    ofertas_por_medico = defaultdict(list)
    for o in OfertaMedico.objects.filter(dia_semana=dia):
        ofertas_por_medico[o.medico_id].append(o)

    bloqueos_por_medico = defaultdict(list)
    for b in BloqueoMedico.objects.filter(dia_semana=dia):
        bloqueos_por_medico[b.medico_id].append(b)

    def _disponible(medico, slot_inicio, slot_fin):
        cubierto = any(
            o.hora_inicio <= slot_inicio and slot_fin <= o.hora_fin
            for o in ofertas_por_medico.get(medico.id, [])
        )
        if not cubierto:
            return False
        for b in bloqueos_por_medico.get(medico.id, []):
            if b.tipo == BloqueoMedico.Tipo.DIA_COMPLETO:
                return False
            if b.hora_inicio <= slot_inicio < b.hora_fin:
                return False
        return True

    slots = _slots()
    filas = []
    for box in boxes:
        medicos = _medicos_del_box_ese_dia(box, dia, por_box)
        celdas = []
        for slot_inicio, slot_fin in slots:
            ocupantes = [m.nombre_completo for m in medicos if _disponible(m, slot_inicio, slot_fin)]
            celdas.append({"ocupado": bool(ocupantes), "medicos": ", ".join(ocupantes)})
        filas.append({"box": box, "celdas": celdas})

    contexto = {
        "dia": dia,
        "dias_tab": list(enumerate(DIAS_SEMANA)),
        "piso": piso,
        "slots": [s.strftime("%H:%M") for s, _ in slots],
        "filas": filas,
    }
    return render(request, "disponibilidad/mapa_calor.html", contexto)


@login_required
@permission_required("disponibilidad.view_ofertamedico", raise_exception=True)
def oferta_por_medico(request):
    q = request.GET.get("q", "").strip()
    medicos = Medico.objects.filter(activo=True)
    if q:
        medicos = medicos.filter(nombre_completo__icontains=q)
    medicos = medicos.order_by("nombre_completo")

    ofertas_por_medico = defaultdict(lambda: defaultdict(list))
    for o in OfertaMedico.objects.all():
        ofertas_por_medico[o.medico_id][o.dia_semana].append(o)

    bloqueos_por_medico = defaultdict(lambda: defaultdict(list))
    for b in BloqueoMedico.objects.all():
        bloqueos_por_medico[b.medico_id][b.dia_semana].append(b)

    filas = []
    for medico in medicos:
        duracion = medico.duracion_consulta_min or 15
        celdas = []
        for dia in range(7):
            ofertas = ofertas_por_medico[medico.id].get(dia, [])
            bloqueos = bloqueos_por_medico[medico.id].get(dia, [])
            brutos = minutos_brutos(ofertas)
            libres = minutos_libres(ofertas, bloqueos)
            celdas.append({
                "oferta": brutos // duracion,
                "bloqueos": (brutos - libres) // duracion,
            })
        filas.append({"medico": medico, "celdas": celdas})

    contexto = {
        "filas": filas,
        "dias_semana": DIAS_SEMANA,
        "q": q,
    }
    return render(request, "disponibilidad/oferta_por_medico.html", contexto)


MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]


@login_required
@permission_required("disponibilidad.view_ofertamedico", raise_exception=True)
def oferta_mensual(request):
    meses = sorted(
        {(f.year, f.month) for f in OfertaDiaria.objects.dates("fecha", "month")}, reverse=True
    )
    hoy = datetime.date.today()
    elegido = (hoy.year, hoy.month)
    try:
        anio, mes = (int(x) for x in request.GET.get("mes", "").split("-"))
        if (anio, mes) in meses:
            elegido = (anio, mes)
    except ValueError:
        pass
    if elegido not in meses and meses:
        elegido = meses[0]

    q = request.GET.get("q", "").strip()
    filas, totales, dias_cargados = [], {"oferta": 0, "bloqueos": 0, "efectiva": 0}, 0
    if meses:
        diarias = OfertaDiaria.objects.filter(fecha__year=elegido[0], fecha__month=elegido[1])
        dias_cargados = diarias.values("fecha").distinct().count()
        por_medico = defaultdict(lambda: [0, 0])
        for medico_id, oferta, bloqueos in diarias.values_list("medico_id", "oferta", "bloqueos"):
            por_medico[medico_id][0] += oferta
            por_medico[medico_id][1] += bloqueos
        anterior = (elegido[0] - 1, 12) if elegido[1] == 1 else (elegido[0], elegido[1] - 1)
        tiene_anterior = anterior in meses
        previo = defaultdict(int)
        if tiene_anterior:
            previas = OfertaDiaria.objects.filter(fecha__year=anterior[0], fecha__month=anterior[1])
            dias_previos = previas.values("fecha").distinct().count()
            for medico_id, oferta in previas.values_list("medico_id", "oferta"):
                previo[medico_id] += oferta

            # Quién aparece / deja de aparecer, sobre todos los médicos (sin el filtro de búsqueda).
            nuevos_ids = [m for m, v in por_medico.items() if v[0] > 0 and previo.get(m, 0) == 0]
            salen_ids = [m for m, v in previo.items() if v > 0 and por_medico.get(m, [0, 0])[0] == 0]
            nombres = dict(Medico.objects.filter(id__in=nuevos_ids + salen_ids).values_list("id", "nombre_completo"))
            aparecen = sorted(nombres[m] for m in nuevos_ids)
            dejan = sorted(nombres[m] for m in salen_ids)

        medicos = Medico.objects.filter(activo=True).prefetch_related("especialidades")
        if q:
            medicos = medicos.filter(nombre_completo__icontains=q)
        for medico in medicos.order_by("nombre_completo"):
            oferta, bloqueos = por_medico.get(medico.id, [0, 0])
            totales["oferta"] += oferta
            totales["bloqueos"] += bloqueos
            totales["efectiva"] += oferta - bloqueos
            prev = previo.get(medico.id, 0)
            filas.append({
                "medico": medico,
                "especialidad": ", ".join(e.nombre for e in medico.especialidades.all()),
                "oferta": oferta,
                "bloqueos": bloqueos,
                "efectiva": oferta - bloqueos,
                "dif": oferta - prev,
                "estado": "nuevo" if oferta and not prev else ("sale" if prev and not oferta else ""),
            })
        if tiene_anterior:
            totales["dif"] = totales["oferta"] - sum(
                previo.get(m.id, 0) for m in medicos
            )
        else:
            aparecen = dejan = None
            dias_previos = 0

    contexto = {
        "meses": [{"valor": f"{a}-{m:02d}", "texto": f"{MESES[m - 1].capitalize()} {a}"} for a, m in meses],
        "mes_elegido": f"{elegido[0]}-{elegido[1]:02d}",
        "filas": filas,
        "totales": totales,
        "dias_cargados": dias_cargados,
        "q": q,
        "tiene_anterior": bool(meses) and tiene_anterior,
        "mes_anterior_texto": f"{MESES[anterior[1] - 1].capitalize()} {anterior[0]}" if meses else "",
        "dias_previos": dias_previos if meses else 0,
        "aparecen": aparecen if meses else None,
        "dejan": dejan if meses else None,
    }
    if request.GET.get("formato") == "pdf":
        return _pdf_oferta_mensual(contexto)
    if request.GET.get("formato") == "xlsx" and meses:
        from django.http import HttpResponse

        from .excel_oferta import generar_excel_oferta_mensual

        respuesta = HttpResponse(
            generar_excel_oferta_mensual(contexto),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        respuesta["Content-Disposition"] = (
            f'attachment; filename="oferta_bruta_{contexto["mes_elegido"]}.xlsx"'
        )
        return respuesta
    return render(request, "disponibilidad/oferta_mensual.html", contexto)


def _pdf_oferta_mensual(contexto):
    import io

    from django.http import HttpResponse
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    estilos = getSampleStyleSheet()
    mes_texto = next((m["texto"] for m in contexto["meses"] if m["valor"] == contexto["mes_elegido"]), "")
    con_dif = contexto["tiene_anterior"]
    verde, rojo, gris = colors.HexColor("#1e7a34"), colors.HexColor("#c0392b"), colors.HexColor("#6b7280")

    def con_signo(n):
        return f"+{n}" if n > 0 else str(n)

    elementos = [Paragraph(f"Oferta médicos — {mes_texto}", estilos["Title"])]
    nota = f"Días con oferta cargada en el mes: {contexto['dias_cargados']}."
    if con_dif:
        nota += (f" «Dif.» = oferta de este mes menos la de {contexto['mes_anterior_texto']}"
                 f" ({contexto['dias_previos']} días cargados).")
    elementos += [Paragraph(nota, estilos["Normal"]), Spacer(1, 8)]

    if con_dif:
        for titulo, nombres, color in (
            ("Aparecen este mes", contexto["aparecen"], verde),
            ("Ya no aparecen", contexto["dejan"], rojo),
        ):
            texto = ", ".join(nombres) if nombres else "ninguno"
            elementos.append(Paragraph(
                f'<b><font color="{color.hexval()}">{titulo} ({len(nombres)}):</font></b> {texto}',
                estilos["Normal"],
            ))
        elementos.append(Spacer(1, 8))

    encabezado = ["Médico", "Especialidad", "Oferta"] + (["Dif."] if con_dif else []) + ["Bloqueos", "Efectiva"]
    datos = [encabezado]
    estilo_celdas = []
    for i, fila in enumerate(contexto["filas"], start=1):
        celdas = [fila["medico"].nombre_completo, fila["especialidad"] or "—", fila["oferta"] or "—"]
        if con_dif:
            if fila["estado"] == "nuevo":
                texto, color = f"+{fila['dif']} nuevo", verde
            elif fila["estado"] == "sale":
                texto, color = f"{fila['dif']} ya no aparece", rojo
            elif fila["dif"]:
                texto, color = con_signo(fila["dif"]), (verde if fila["dif"] > 0 else rojo)
            else:
                texto, color = "0", gris
            celdas.append(texto)
            estilo_celdas.append(("TEXTCOLOR", (3, i), (3, i), color))
        celdas += [fila["bloqueos"] if fila["oferta"] else "—", fila["efectiva"] if fila["oferta"] else "—"]
        datos.append(celdas)
    t = contexto["totales"]
    total = ["Total", "", t["oferta"]] + ([con_signo(t["dif"])] if con_dif else []) + [t["bloqueos"], t["efectiva"]]
    datos.append(total)

    columnas = [210, 190, 50] + ([90] if con_dif else []) + [55, 55]
    tabla = Table(datos, colWidths=columnas, repeatRows=1)
    tabla.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e2761")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (0, -1), (-1, -1), 0.8, colors.black),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#f5f6f8")]),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("TEXTCOLOR", (0, 1), (-1, -2), colors.black),
        *estilo_celdas,
    ]))
    elementos.append(tabla)

    buffer = io.BytesIO()
    SimpleDocTemplate(
        buffer, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24,
        title=f"Oferta médicos {mes_texto}",
    ).build(elementos)
    respuesta = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    respuesta["Content-Disposition"] = f'attachment; filename="oferta_medicos_{contexto["mes_elegido"]}.pdf"'
    return respuesta


@login_required
def alertas(request):
    pares_con_oferta = set(OfertaMedico.objects.values_list("medico_id", "dia_semana"))
    bloqueos_sin_oferta = [
        {
            "medico": b.medico.nombre_completo,
            "dia": DIAS_SEMANA[b.dia_semana],
            "hora_inicio": b.hora_inicio,
            "hora_fin": b.hora_fin,
            "tipo": b.get_tipo_display(),
            "motivo": b.motivo,
        }
        for b in BloqueoMedico.objects.select_related("medico").order_by(
            "medico__nombre_completo", "dia_semana"
        )
        if (b.medico_id, b.dia_semana) not in pares_con_oferta
    ]
    return render(request, "disponibilidad/alertas.html", {"bloqueos_sin_oferta": bloqueos_sin_oferta})


@login_required
@permission_required("disponibilidad.add_ofertamedico", raise_exception=True)
def importar_oferta(request):
    if request.method == "POST":
        form = ImportarOfertaForm(request.POST, request.FILES)
        if form.is_valid():
            creadas, omitidas = importar_oferta_xlsx(request.FILES["archivo"].read())
            messages.success(
                request,
                f"Oferta importada: {creadas} franjas cargadas, {omitidas} filas omitidas "
                f"(recursos sin médico asociado).",
            )
            return redirect("disponibilidad:mapa_calor")
    else:
        form = ImportarOfertaForm()
    return render(request, "disponibilidad/importar_oferta.html", {"form": form})


@login_required
@permission_required("disponibilidad.add_bloqueomedico", raise_exception=True)
def importar_bloqueos(request):
    if request.method == "POST":
        form = ImportarBloqueosForm(request.POST, request.FILES)
        if form.is_valid():
            hoy = datetime.date.today()
            creados, omitidos = importar_bloqueos_xlsx(
                request.FILES["archivo"].read(),
                fecha_referencia=hoy,
                fecha_hasta_referencia=hoy + datetime.timedelta(days=6),
            )
            messages.success(
                request,
                f"Bloqueos importados: {creados} franjas cargadas, {omitidos} filas omitidas "
                f"(recursos sin médico asociado).",
            )
            return redirect("disponibilidad:alertas")
    else:
        form = ImportarBloqueosForm()
    return render(request, "disponibilidad/importar_bloqueos.html", {"form": form})
