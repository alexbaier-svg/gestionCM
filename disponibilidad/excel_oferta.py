"""Excel de oferta bruta por médico: mes elegido vs. mes anterior (sin bloqueos).

Lo descarga el botón «Descargar Excel» de la página Oferta médicos
(`?formato=xlsx`). Usa las mismas filas que muestra la página (respeta la búsqueda).
"""

import io

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.workbook.properties import CalcProperties

TOP = 10  # médicos que más suben y que más bajan
AZUL, VERDE, ROJO = "1E2761", "1E7A34", "C0392B"
LETRA = "Arial"
NUM = '#,##0;-#,##0;"-"'
DIF = '+#,##0;-#,##0;"-"'
PCT = '+0.0%;-0.0%;"-"'

_enc_font = Font(name=LETRA, bold=True, color="FFFFFF")
_enc_fill = PatternFill("solid", fgColor=AZUL)
_normal = Font(name=LETRA)
_negrita = Font(name=LETRA, bold=True)
_borde = Border(bottom=Side(style="thin", color="D0D5DD"))


def _encabezado(hoja, fila, textos):
    for col, texto in enumerate(textos, 1):
        celda = hoja.cell(fila, col, texto)
        celda.font, celda.fill = _enc_font, _enc_fill
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _anchos(hoja, anchos):
    for i, ancho in enumerate(anchos):
        hoja.column_dimensions[chr(ord("A") + i)].width = ancho


def generar_excel_oferta_mensual(contexto):
    """Devuelve los bytes del .xlsx a partir del contexto de la vista oferta_mensual."""
    mes = next((m["texto"] for m in contexto["meses"] if m["valor"] == contexto["mes_elegido"]), "")
    anterior = contexto["mes_anterior_texto"] if contexto["tiene_anterior"] else ""
    filas = contexto["filas"]

    wb = Workbook()
    # Las fórmulas no traen valor guardado: que Excel las calcule al abrir.
    wb.calculation = CalcProperties(fullCalcOnLoad=True)
    res = wb.active
    res.title = "Resumen"
    det = wb.create_sheet("Detalle por médico")
    D = "'Detalle por médico'!"

    # ---------- Detalle ----------
    if anterior:
        _encabezado(det, 1, ["Médico", "Especialidad", f"Oferta {anterior}", f"Oferta {mes}",
                             "Diferencia", "Variación %", "Estado"])
    else:
        _encabezado(det, 1, ["Médico", "Especialidad", f"Oferta {mes}"])
    det.row_dimensions[1].height = 32
    for i, f in enumerate(filas, 2):
        det.cell(i, 1, f["medico"].nombre_completo)
        det.cell(i, 2, f["especialidad"])
        if anterior:
            det.cell(i, 3, f["oferta"] - f["dif"])
            det.cell(i, 4, f["oferta"])
            det.cell(i, 5, f"=D{i}-C{i}")
            det.cell(i, 6, f'=IF(C{i}=0,"",E{i}/C{i})')
            det.cell(i, 7, f'=IF(AND(C{i}=0,D{i}>0),"Nuevo",IF(AND(C{i}>0,D{i}=0),"Ya no aparece",""))')
        else:
            det.cell(i, 3, f["oferta"])
    ultima = len(filas) + 1
    total = ultima + 1
    det.cell(total, 1, "Total")
    for col in ("CDE" if anterior else "C"):
        det[f"{col}{total}"] = f"=SUM({col}2:{col}{ultima})"
    if anterior:
        det[f"F{total}"] = f'=IF(C{total}=0,"",E{total}/C{total})'
    ncols = 7 if anterior else 3
    for fila in det.iter_rows(min_row=2, max_row=total, max_col=ncols):
        for celda in fila:
            celda.font = _negrita if celda.row == total else _normal
            celda.border = _borde
            celda.number_format = {3: NUM, 4: NUM, 5: DIF, 6: PCT}.get(celda.column, "General")
    _anchos(det, [40, 30, 16, 16, 12, 12, 14][:ncols])
    det.freeze_panes = "C2"
    det.auto_filter.ref = f"A1:{chr(ord('A') + ncols - 1)}{ultima}"

    # ---------- Resumen ----------
    res.sheet_view.showGridLines = False
    titulo = f"Oferta bruta por médico: {mes}" + (f" vs. {anterior}" if anterior else "")
    res["A1"] = titulo
    res["A1"].font = Font(name=LETRA, bold=True, size=14, color=AZUL)
    nota = (f"Citas que caben en la oferta de cada médico (sin descontar bloqueos). "
            f"Días con oferta cargada: {mes} {contexto['dias_cargados']}")
    if anterior:
        nota += f", {anterior} {contexto['dias_previos']}"
    nota += ". Si un mes aún no termina de importarse, sus números son parciales o proyección."
    if contexto["q"]:
        nota += f" Filtrado por búsqueda: «{contexto['q']}»."
    res["A2"] = nota
    res["A2"].font = Font(name=LETRA, italic=True, size=9, color="6B7280")
    _anchos(res, [40, 30, 16, 16, 12, 14])

    if not anterior:
        res["A4"], res["B4"] = "Oferta bruta total", f"={D}C{total}"
        res["A4"].font, res["B4"].font, res["B4"].number_format = _negrita, _normal, NUM
        res["A6"] = "No hay mes anterior cargado para comparar."
        res["A6"].font = _normal
        return _guardar(wb)

    _encabezado(res, 4, ["", anterior, mes, "Diferencia", "Variación %"])
    res["A5"] = "Oferta bruta total"
    res["B5"], res["C5"] = f"={D}C{total}", f"={D}D{total}"
    res["D5"], res["E5"] = "=C5-B5", '=IF(B5=0,"",D5/B5)'
    for col, formato in zip("ABCDE", ["General", NUM, NUM, DIF, PCT]):
        res[f"{col}5"].font = _negrita if col == "A" else _normal
        res[f"{col}5"].number_format = formato
        res[f"{col}5"].border = _borde

    # El orden de los mayores cambios se calcula aquí; los valores vienen del detalle por fórmula.
    con_dif = [(f["dif"], i + 2) for i, f in enumerate(filas) if f["dif"]]
    suben = sorted((x for x in con_dif if x[0] > 0), key=lambda x: -x[0])[:TOP]
    bajan = sorted((x for x in con_dif if x[0] < 0), key=lambda x: x[0])[:TOP]

    r0 = 8
    res.cell(r0 - 1, 1, f"Mayores cambios de oferta bruta (hasta {TOP} que suben y {TOP} que bajan)").font = \
        Font(name=LETRA, bold=True, size=12, color=AZUL)
    _encabezado(res, r0, ["Médico", "Especialidad", f"Oferta {anterior}", f"Oferta {mes}", "Aumento", "Disminución"])
    r = r0 + 1
    for _, fd in suben + bajan:
        res.cell(r, 1, f"={D}A{fd}")
        res.cell(r, 2, f"={D}B{fd}")
        res.cell(r, 3, f"={D}C{fd}")
        res.cell(r, 4, f"={D}D{fd}")
        res.cell(r, 5, f"=IF({D}E{fd}>0,{D}E{fd},0)")
        res.cell(r, 6, f"=IF({D}E{fd}<0,{D}E{fd},0)")
        for c in range(1, 7):
            celda = res.cell(r, c)
            celda.font, celda.border = _normal, _borde
            celda.number_format = {3: NUM, 4: NUM, 5: DIF, 6: DIF}.get(c, "General")
        res.cell(r, 5).font = Font(name=LETRA, color=VERDE)
        res.cell(r, 6).font = Font(name=LETRA, color=ROJO)
        r += 1
    if r == r0 + 1:
        res.cell(r, 1, "Sin cambios de oferta entre ambos meses.").font = _normal
        return _guardar(wb)

    grafico = BarChart()
    grafico.type = "bar"
    grafico.grouping = "clustered"
    grafico.overlap = 100
    grafico.gapWidth = 40
    grafico.title = f"Mayores cambios de oferta bruta: {mes} vs. {anterior} (citas)"
    grafico.add_data(Reference(res, min_col=5, max_col=6, min_row=r0, max_row=r - 1), titles_from_data=True)
    grafico.set_categories(Reference(res, min_col=1, min_row=r0 + 1, max_row=r - 1))
    for serie, color in zip(grafico.series, (VERDE, ROJO)):
        serie.graphicalProperties.solidFill = color
        serie.graphicalProperties.line.solidFill = color
    grafico.x_axis.scaling.orientation = "maxMin"  # el mayor aumento arriba
    grafico.x_axis.tickLblPos = "low"  # nombres a la izquierda aunque haya barras negativas
    grafico.y_axis.number_format = "+#,##0;-#,##0;0"
    grafico.y_axis.majorGridlines = None
    grafico.x_axis.delete = False
    grafico.y_axis.delete = False
    grafico.legend.position = "b"
    grafico.legend.overlay = False
    grafico.title.overlay = False
    grafico.roundedCorners = False
    grafico.height, grafico.width = 13, 22
    res.add_chart(grafico, "H4")
    return _guardar(wb)


def _guardar(wb):
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
