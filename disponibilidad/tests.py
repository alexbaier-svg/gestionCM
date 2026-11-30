import datetime
import io

from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from medicos.models import Medico

from .models import OfertaDiaria


class ExcelOfertaMensualTests(TestCase):
    def setUp(self):
        usuario = User.objects.create_user("recep", password="x")
        usuario.user_permissions.add(Permission.objects.get(codename="view_ofertamedico"))
        self.client.force_login(usuario)
        sube = Medico.objects.create(nombre_completo="SUBE ANA", rut="1")
        baja = Medico.objects.create(nombre_completo="BAJA LUIS", rut="2")
        nuevo = Medico.objects.create(nombre_completo="NUEVO PEDRO", rut="3")
        nov, dic = datetime.date(2026, 11, 2), datetime.date(2026, 12, 7)
        for medico, o_nov, o_dic in ((sube, 10, 30), (baja, 50, 20)):
            OfertaDiaria.objects.create(medico=medico, fecha=nov, oferta=o_nov, bloqueos=5)
            OfertaDiaria.objects.create(medico=medico, fecha=dic, oferta=o_dic, bloqueos=5)
        OfertaDiaria.objects.create(medico=nuevo, fecha=dic, oferta=12, bloqueos=0)

    def test_descarga_excel_solo_oferta_bruta(self):
        r = self.client.get(reverse("disponibilidad:oferta_mensual"), {"mes": "2026-12", "formato": "xlsx"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("oferta_bruta_2026-12.xlsx", r["Content-Disposition"])
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["Resumen", "Detalle por médico"])

        det = wb["Detalle por médico"]
        encabezado = [c.value for c in det[1]]
        self.assertEqual(encabezado[2:4], ["Oferta Noviembre 2026", "Oferta Diciembre 2026"])
        self.assertFalse(any("loque" in (v or "") for v in encabezado))  # sin bloqueos
        filas = {det.cell(i, 1).value: (det.cell(i, 3).value, det.cell(i, 4).value) for i in range(2, 5)}
        self.assertEqual(filas, {"BAJA LUIS": (50, 20), "NUEVO PEDRO": (0, 12), "SUBE ANA": (10, 30)})

        # Mayores cambios: primero los que suben (mayor a menor), luego los que bajan.
        res = wb["Resumen"]
        orden = [res.cell(r, 1).value for r in range(9, 12)]
        fila_de = {det.cell(i, 1).value: i for i in range(2, 5)}
        esperado = [f"='Detalle por médico'!A{fila_de[n]}" for n in ("SUBE ANA", "NUEVO PEDRO", "BAJA LUIS")]
        self.assertEqual(orden, esperado)
        self.assertEqual(len(res._charts), 1)
