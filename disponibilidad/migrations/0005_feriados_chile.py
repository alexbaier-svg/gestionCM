"""Carga los feriados legales de Chile 2026 y 2027 (se pueden editar en /admin/)."""

import datetime

from django.db import migrations

FERIADOS = [
    ("2026-01-01", "Año Nuevo"),
    ("2026-04-03", "Viernes Santo"),
    ("2026-04-04", "Sábado Santo"),
    ("2026-05-01", "Día del Trabajo"),
    ("2026-05-21", "Día de las Glorias Navales"),
    ("2026-06-21", "Día de los Pueblos Indígenas"),
    ("2026-06-29", "San Pedro y San Pablo"),
    ("2026-07-16", "Virgen del Carmen"),
    ("2026-08-15", "Asunción de la Virgen"),
    ("2026-09-18", "Independencia Nacional"),
    ("2026-09-19", "Día de las Glorias del Ejército"),
    ("2026-10-12", "Encuentro de Dos Mundos"),
    ("2026-10-31", "Día de las Iglesias Evangélicas"),
    ("2026-11-01", "Día de Todos los Santos"),
    ("2026-12-08", "Inmaculada Concepción"),
    ("2026-12-25", "Navidad"),
    ("2027-01-01", "Año Nuevo"),
    ("2027-03-26", "Viernes Santo"),
    ("2027-03-27", "Sábado Santo"),
    ("2027-05-01", "Día del Trabajo"),
    ("2027-05-21", "Día de las Glorias Navales"),
    ("2027-06-21", "Día de los Pueblos Indígenas"),
    ("2027-06-28", "San Pedro y San Pablo"),
    ("2027-07-16", "Virgen del Carmen"),
    ("2027-08-15", "Asunción de la Virgen"),
    ("2027-09-18", "Independencia Nacional"),
    ("2027-09-19", "Día de las Glorias del Ejército"),
    ("2027-10-11", "Encuentro de Dos Mundos"),
    ("2027-10-31", "Día de las Iglesias Evangélicas"),
    ("2027-11-01", "Día de Todos los Santos"),
    ("2027-12-08", "Inmaculada Concepción"),
    ("2027-12-25", "Navidad"),
]


def cargar(apps, schema_editor):
    Feriado = apps.get_model("disponibilidad", "Feriado")
    for fecha, nombre in FERIADOS:
        Feriado.objects.get_or_create(fecha=datetime.date.fromisoformat(fecha), defaults={"nombre": nombre})


def quitar(apps, schema_editor):
    Feriado = apps.get_model("disponibilidad", "Feriado")
    Feriado.objects.filter(fecha__in=[datetime.date.fromisoformat(f) for f, _ in FERIADOS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("disponibilidad", "0004_feriado"),
    ]

    operations = [
        migrations.RunPython(cargar, quitar),
    ]
